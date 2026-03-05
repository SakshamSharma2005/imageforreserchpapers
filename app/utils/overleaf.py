"""
Overleaf Integration Utility
=============================
Generates Overleaf-compatible data for one-click project creation.
Uses base64 data URIs so content is embedded directly — no public URL needed.
"""

import base64
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

OVERLEAF_ENDPOINT = "https://www.overleaf.com/docs"


def build_overleaf_snip_data(
    latex_dir: str,
    project_name: str = "Paper-to-Project",
) -> dict:
    """
    Read LaTeX files from disk and build Overleaf form-post data.

    Returns a dict with:
      - endpoint: Overleaf POST URL
      - project_name: display name
      - files: list of {name, data_uri} for each .tex/.bib file
    """
    latex_path = Path(latex_dir)
    files = []

    # Collect .tex and .bib files
    for ext in ("*.tex", "*.bib"):
        for fpath in sorted(latex_path.glob(ext)):
            try:
                content = fpath.read_text(encoding="utf-8")
                encoded = base64.b64encode(content.encode("utf-8")).decode("utf-8")
                mime = "application/x-tex" if fpath.suffix == ".tex" else "application/x-bibtex"
                data_uri = f"data:{mime};base64,{encoded}"
                files.append({
                    "name": fpath.name,
                    "data_uri": data_uri,
                })
                logger.info(f"  Overleaf file: {fpath.name} ({len(content)} chars)")
            except Exception as e:
                logger.warning(f"  Skipping {fpath.name}: {e}")

    return {
        "endpoint": OVERLEAF_ENDPOINT,
        "project_name": project_name,
        "files": files,
    }
