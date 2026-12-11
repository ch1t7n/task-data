"""
Step 2 - AI-assisted extraction with Claude (Anthropic Messages API).

For each paper the page-delimited text layer from Step 1 is inserted into
prompts/extraction_prompt.md, sent with prompts/system_prompt.md, and the model
is constrained to the JSON schema in prompts/extraction_schema.json (structured
outputs). Optionally the rendered images of table pages are attached so the
model can recover symbols lost from the text layer (µ, °, ′, ³).

The raw API response and the parsed records are stored unchanged in
extraction/llm_raw/<paper>.json so the run is auditable and can be replayed;
pipeline/accuracy.py compares these records with the manually verified set.

Credentials: the Anthropic SDK resolves ANTHROPIC_API_KEY / ANTHROPIC_AUTH_TOKEN /
an `ant auth login` profile. If none is available the script reports that and
exits without writing anything (it never fabricates output).

Usage:
    pip install anthropic
    python pipeline/extract_llm.py               # all papers, text only
    python pipeline/extract_llm.py --images      # also attach table-page images
    python pipeline/extract_llm.py --paper Ghosh_2017
"""
import argparse
import base64
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import EFFORT, INTERIM, LLM_RAW, MAX_TOKENS, MODEL, PAPERS, PROMPTS  # noqa: E402

# Pages that hold the data tables (used only with --images)
TABLE_PAGES = {"Pandey_2012": [3, 10], "Ghosh_2017": [3, 4, 5, 6],
               "Sarkar_2011": [5, 10, 14, 15, 16, 22, 23, 24]}


def build_paper_text(paper):
    pages = json.loads((INTERIM / paper / "pages.json").read_text(encoding="utf-8"))
    return "\n\n".join(f"=== PAGE {p['page']} ===\n{p['text']}" for p in pages)


def build_request(paper, with_images):
    system = (PROMPTS / "system_prompt.md").read_text(encoding="utf-8")
    template = (PROMPTS / "extraction_prompt.md").read_text(encoding="utf-8")
    schema = json.loads((PROMPTS / "extraction_schema.json").read_text(encoding="utf-8"))
    user_text = template.replace("{paper_id}", paper).replace("{paper_text}", build_paper_text(paper))
    content = []
    if with_images:
        for pg in TABLE_PAGES.get(paper, []):
            png = INTERIM / paper / f"page_{pg:02d}.png"
            content.append({"type": "text", "text": f"Rendered image of PDF page {pg}:"})
            content.append({"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                         "data": base64.b64encode(png.read_bytes()).decode()}})
    content.append({"type": "text", "text": user_text})
    return system, content, schema


def run(paper, with_images):
    try:
        import anthropic
    except ImportError:
        sys.exit("The 'anthropic' package is not installed: pip install anthropic")

    system, content, schema = build_request(paper, with_images)
    try:
        client = anthropic.Anthropic()
    except TypeError:  # raised when no credential can be resolved at all
        sys.exit("No Anthropic credential found (ANTHROPIC_API_KEY / ANTHROPIC_AUTH_TOKEN / ant auth login). "
                 "LLM step not run; nothing written.")
    try:
        # Streaming because input (whole paper) and output (hundreds of records) are long.
        # Server-side refusal fallback is enabled (beta) so a classifier false positive
        # does not silently drop a paper.
        with client.beta.messages.stream(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=system,
            messages=[{"role": "user", "content": content}],
            output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": schema}},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        ) as stream:
            msg = stream.get_final_message()
    except TypeError as e:  # SDK raises this at request time when no credential resolves
        if "authentication" not in str(e).lower():
            raise
        sys.exit("No Anthropic credential found (ANTHROPIC_API_KEY / ANTHROPIC_AUTH_TOKEN / ant auth login). "
                 "LLM step not run; nothing written.")
    except anthropic.AuthenticationError:
        sys.exit("No valid Anthropic credential found (ANTHROPIC_API_KEY / ant auth login). "
                 "LLM step not run; nothing written.")
    except anthropic.RateLimitError as e:
        sys.exit(f"Rate limited: {e}")
    except anthropic.APIStatusError as e:
        sys.exit(f"API error {e.status_code}: {e.message}")
    except anthropic.APIConnectionError as e:
        sys.exit(f"Network error: {e}")

    if msg.stop_reason == "refusal":
        sys.exit(f"{paper}: model declined the request ({msg.stop_details}); nothing written.")
    if msg.stop_reason == "max_tokens":
        print(f"WARNING {paper}: output hit max_tokens - records may be truncated.")
    text = next(b.text for b in msg.content if b.type == "text")
    parsed = json.loads(text)
    LLM_RAW.mkdir(parents=True, exist_ok=True)
    out = {
        "paper": paper, "model": msg.model, "request_id": getattr(msg, "_request_id", None),
        "timestamp_utc": dt.datetime.utcnow().isoformat(timespec="seconds"),
        "with_images": with_images, "stop_reason": msg.stop_reason,
        "usage": msg.usage.to_dict() if hasattr(msg.usage, "to_dict") else str(msg.usage),
        "prompt_files": ["prompts/system_prompt.md", "prompts/extraction_prompt.md", "prompts/extraction_schema.json"],
        "parsed": parsed,
    }
    path = LLM_RAW / f"{paper}.json"
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"[extract_llm] {paper}: {len(parsed.get('records', []))} records -> {path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--paper", choices=PAPERS)
    ap.add_argument("--images", action="store_true", help="attach rendered table pages")
    ap.add_argument("--dry-run", action="store_true", help="build prompts only, print sizes")
    a = ap.parse_args()
    for p in ([a.paper] if a.paper else PAPERS):
        if a.dry_run:
            system, content, _ = build_request(p, a.images)
            n = sum(len(c.get("text", "")) for c in content)
            print(f"[dry-run] {p}: system {len(system)} chars, user text {n} chars, "
                  f"{sum(c['type'] == 'image' for c in content)} images")
            continue
        run(p, a.images)


if __name__ == "__main__":
    main()
