"""
ZIP Assembler Agent
===================
Stage 6: Packages all generated artifacts into a project ZIP.

New ZIP structure (3 core deliverables + LaTeX bonus):
  project.zip/
  ├── original_paper.pdf              # 1. Original untouched PDF
  ├── enhanced_paper.pdf              # 2. PDF with diagrams inserted as pages
  ├── diagrams/                       # 3. Editable Draw.io diagrams + PNGs
  │   ├── fig_1_arch.drawio
  │   ├── fig_1_arch.png
  │   └── ...
  ├── latex/                          # Bonus: LaTeX project for Overleaf
  │   ├── main.tex
  │   ├── references.bib
  │   └── figures/
  │       └── *.png
  └── README.md
"""

import zipfile
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional

from app.models.schemas import (
    PaperAnalysis,
    GeneratedLatex,
    GeneratedDiagram,
)
from app.config import OUTPUT_DIR

logger = logging.getLogger(__name__)


def _generate_readme(
    analysis: PaperAnalysis,
    diagrams: list[GeneratedDiagram],
    has_enhanced_pdf: bool = False,
) -> str:
    """Generate a README.md for the project ZIP."""
    title = analysis.metadata.title or "Research Paper"
    authors = ", ".join(analysis.metadata.authors) if analysis.metadata.authors else "—"
    date = datetime.now().strftime("%Y-%m-%d %H:%M")

    diagram_list = "\n".join(
        f"  - `diagrams/{d.drawio_filename}` — {d.title}"
        for d in diagrams
    ) or "  (none generated)"

    enhanced_note = ""
    if has_enhanced_pdf:
        enhanced_note = """
### enhanced_paper.pdf
This is the original paper with **generated diagrams inserted as new pages**
right after the relevant sections. Open it to see the diagrams in context
with the paper content.
"""

    return f"""# {title}

**Authors:** {authors}
**Generated:** {date}
**Tool:** Paper-to-Project Pipeline v1.0

---

## What's Inside

### original_paper.pdf
The original untouched research paper.
{enhanced_note}
### diagrams/
Editable Draw.io diagrams and their PNG renders.
{diagram_list}

### latex/ (Overleaf-ready)
A complete LaTeX project you can upload directly to Overleaf.
- `latex/main.tex` — Main document
- `latex/references.bib` — Bibliography
- `latex/figures/` — Diagram images referenced by LaTeX

---

## How to Use

### Quick View
Open `enhanced_paper.pdf` — diagrams are already inserted in context.

### Edit Diagrams
1. Open any `diagrams/*.drawio` file at [draw.io](https://app.diagrams.net/)
2. Edit visually (drag, resize, recolor, add labels)
3. Export as PNG to replace the image

### Use with Overleaf
1. Extract the `latex/` folder (or upload the whole ZIP)
2. Go to [Overleaf](https://www.overleaf.com/) → New Project → Upload
3. Upload the ZIP or the `latex/` folder contents
4. Compile and edit!

### Local LaTeX Compilation
```bash
cd latex/
pdflatex main.tex
bibtex main
pdflatex main.tex
pdflatex main.tex
```

---

*Generated automatically by the Paper-to-Project Pipeline.*
"""


async def assemble_zip(
    analysis: PaperAnalysis,
    latex: GeneratedLatex,
    diagrams: list[GeneratedDiagram],
    output_dir: Optional[str] = None,
    project_name: Optional[str] = None,
    original_pdf_path: Optional[str] = None,
    enhanced_pdf_path: Optional[str] = None,
) -> str:
    """
    Package all artifacts into a project ZIP file.

    The ZIP contains 3 core deliverables:
      1. original_paper.pdf — the source paper
      2. enhanced_paper.pdf — paper with diagram pages inserted
      3. diagrams/ — editable .drawio files + .png renders
    Plus a bonus latex/ folder for Overleaf users.

    Returns: Path to the created ZIP file.
    """
    out = Path(output_dir) if output_dir else OUTPUT_DIR
    out.mkdir(parents=True, exist_ok=True)
    figures_dir = out / "figures"

    # Determine project name
    if not project_name:
        title = analysis.metadata.title or "paper_project"
        project_name = "".join(
            c if c.isalnum() or c in " _-" else "_"
            for c in title
        ).strip()[:60]

    zip_filename = f"{project_name}.zip"
    zip_path = out / zip_filename

    logger.info(f"Assembling ZIP: {zip_path}")

    has_enhanced = False

    with zipfile.ZipFile(str(zip_path), "w", zipfile.ZIP_DEFLATED) as zf:

        # ── 1. ORIGINAL PDF ──
        if original_pdf_path and Path(original_pdf_path).exists():
            zf.write(original_pdf_path, "original_paper.pdf")
            logger.info("  + original_paper.pdf")

        # ── 2. ENHANCED PDF (with diagrams inserted) ──
        if enhanced_pdf_path and Path(enhanced_pdf_path).exists():
            zf.write(enhanced_pdf_path, "enhanced_paper.pdf")
            has_enhanced = True
            logger.info("  + enhanced_paper.pdf")

        # ── 3. DIAGRAMS FOLDER ──
        for diag in diagrams:
            # .drawio file
            drawio_path = figures_dir / diag.drawio_filename
            if drawio_path.exists():
                zf.write(str(drawio_path), f"diagrams/{diag.drawio_filename}")
                logger.info(f"  + diagrams/{diag.drawio_filename}")

            # .png image
            if diag.image_filename:
                img_path = figures_dir / diag.image_filename
                if img_path.exists():
                    zf.write(str(img_path), f"diagrams/{diag.image_filename}")
                    logger.info(f"  + diagrams/{diag.image_filename}")

        # ── 4. LATEX FOLDER (for Overleaf) ──
        if latex.main_tex:
            zf.writestr("latex/main.tex", latex.main_tex)
            logger.info("  + latex/main.tex")

        if latex.references_bib:
            zf.writestr("latex/references.bib", latex.references_bib)
            logger.info("  + latex/references.bib")

        # Copy diagram PNGs into latex/figures/ so LaTeX \includegraphics works
        for diag in diagrams:
            if diag.image_filename:
                img_path = figures_dir / diag.image_filename
                if img_path.exists():
                    zf.write(str(img_path), f"latex/figures/{diag.image_filename}")

        # ── 5. README ──
        readme = _generate_readme(analysis, diagrams, has_enhanced)
        zf.writestr("README.md", readme)
        logger.info("  + README.md")

    file_size = zip_path.stat().st_size
    logger.info(f"✓ ZIP assembled: {zip_path} ({file_size:,} bytes)")

    return str(zip_path)
