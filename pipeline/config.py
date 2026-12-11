"""Shared paths and constants for the extraction / QAQC pipeline."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAPERS_DIR = ROOT / "papers"
INTERIM = ROOT / "data" / "interim"
PROMPTS = ROOT / "prompts"
LLM_RAW = ROOT / "extraction" / "llm_raw"
VERIFIED_CSV = ROOT / "extraction" / "verified" / "verified_records.csv"
FIGURES_CSV = ROOT / "extraction" / "figures" / "figure_digitised.csv"
QAQC_DIR = ROOT / "qaqc"
OUTPUTS = ROOT / "outputs"

PAPERS = ["Pandey_2012", "Ghosh_2017", "Sarkar_2011"]

# LLM settings (used only when an API credential is available)
MODEL = "claude-opus-5-5"
MAX_TOKENS = 64000
EFFORT = "high"

# A page whose text layer has fewer characters than this is OCR'd with tesseract
OCR_MIN_CHARS = 200
RENDER_DPI = 150
