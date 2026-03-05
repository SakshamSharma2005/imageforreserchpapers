"""
Configuration — API keys, model settings, paths.
Uses environment variables with sensible defaults.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ──────────────────────────────────────────────────────
#  PATHS
# ──────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"
TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"
OUTPUT_DIR.mkdir(exist_ok=True)

# ──────────────────────────────────────────────────────
#  AI API KEYS
# ──────────────────────────────────────────────────────
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GROK_API_KEY = os.getenv("GROK_API_KEY", "")          # Groq API
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")  # OpenRouter API
NANO_BANANA_API_KEY = os.getenv("NANO_BANANA_API_KEY", "")  # Image gen

# ──────────────────────────────────────────────────────
#  MODEL CONFIGURATION
# ──────────────────────────────────────────────────────
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
GEMINI_VISION_MODEL = os.getenv("GEMINI_VISION_MODEL", "gemini-2.0-flash")
GROK_MODEL = os.getenv("GROK_MODEL", "llama-3.3-70b-versatile")  # Groq model
GROK_BASE_URL = os.getenv("GROK_BASE_URL", "https://api.groq.com/openai/v1")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "anthropic/claude-sonnet-4")
OPENROUTER_VISUAL_MODEL = os.getenv("OPENROUTER_VISUAL_MODEL", "anthropic/claude-sonnet-4")
OPENROUTER_BASE_URL = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")

# ──────────────────────────────────────────────────────
#  PIPELINE SETTINGS
# ──────────────────────────────────────────────────────
MAX_PDF_PAGES = int(os.getenv("MAX_PDF_PAGES", "50"))
MAX_DIAGRAMS = int(os.getenv("MAX_DIAGRAMS", "15"))
LATEX_TEMPLATE = os.getenv("LATEX_TEMPLATE", "ieee")   # "ieee" or "acm"
IMAGE_FORMAT = os.getenv("IMAGE_FORMAT", "png")        # "png" or "pdf"
IMAGE_DPI = int(os.getenv("IMAGE_DPI", "300"))

# ──────────────────────────────────────────────────────
#  OVERLEAF
# ──────────────────────────────────────────────────────
OVERLEAF_ENDPOINT = "https://www.overleaf.com/docs"

# ──────────────────────────────────────────────────────
#  DIAGRAM STYLING
# ──────────────────────────────────────────────────────
DIAGRAM_STYLE = {
    "font": "Helvetica",
    "header_color": "#f5f5f5",
    "stroke_width": 2,
    "arrow_style": "endArrow=classic;html=1;rounded=1;",
    "default_box_width": 140,
    "default_box_height": 60,
    "h_spacing": 200,
    "v_spacing": 120,
    "palette": {
        "blue":    ("#dae8fc", "#6c8ebf"),
        "green":   ("#d5e8d4", "#82b366"),
        "orange":  ("#fff2cc", "#d6b656"),
        "red":     ("#f8cecc", "#b85450"),
        "purple":  ("#e1d5e7", "#9673a6"),
        "teal":    ("#b1ddf0", "#10739e"),
        "gray":    ("#f5f5f5", "#666666"),
    },
}

# ──────────────────────────────────────────────────────
#  FASTAPI
# ──────────────────────────────────────────────────────
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*").split(",")
