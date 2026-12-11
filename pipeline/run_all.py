"""
Run the whole pipeline end to end.

    python pipeline/run_all.py            # deterministic steps (no API needed)
    python pipeline/run_all.py --llm      # also call Claude for the AI extraction (needs ANTHROPIC_API_KEY)

Order: ingest -> [LLM extraction] -> verified records -> figure digitising -> QAQC -> accuracy -> Excel export
"""
import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def step(title, script, *args):
    print(f"\n=== {title} ===")
    r = subprocess.run([sys.executable, str(script), *args], cwd=ROOT)
    if r.returncode != 0:
        sys.exit(f"step failed: {title}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", action="store_true")
    ap.add_argument("--images", action="store_true")
    a = ap.parse_args()
    step("1 Ingest PDFs", HERE / "ingest.py")
    if a.llm:
        step("2 AI extraction (Claude)", HERE / "extract_llm.py", *(["--images"] if a.images else []))
    else:
        print("\n=== 2 AI extraction skipped (run with --llm and an Anthropic credential) ===")
    step("3a Verified records", ROOT / "extraction" / "verified" / "verified_records.py")
    step("3b Digitise vector figures", HERE / "digitise_figures.py")
    step("4 QAQC", HERE / "qaqc.py")
    step("5 Accuracy", HERE / "accuracy.py")
    step("6 Excel export", HERE / "export_excel.py")
    print("\nDone. See outputs/, qaqc/.")


if __name__ == "__main__":
    main()
