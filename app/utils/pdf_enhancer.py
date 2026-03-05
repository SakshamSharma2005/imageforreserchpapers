"""
PDF Enhancer Utility
====================
Takes the original PDF and inserts generated diagram images as new pages
after the relevant sections. Produces an "enhanced" version of the paper
with diagrams styled to match academic publication standards.

Uses PyMuPDF (fitz) for PDF manipulation.
Diagrams are inserted using clean academic formatting — no headers, no
branding footers, just properly captioned figures that look like they
belong in the original paper.
"""

import re
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


def _find_section_page(doc, section_title: str) -> Optional[int]:
    """
    Search the PDF for a page containing the section title text.
    Returns the 0-based page index, or None if not found.
    """
    clean_title = section_title.strip()

    # Exact match (case-insensitive)
    for page_idx in range(len(doc)):
        page_text = doc[page_idx].get_text()
        if clean_title.lower() in page_text.lower():
            return page_idx

    # Partial match (first few significant words)
    words = clean_title.split()
    if len(words) > 2:
        short_title = " ".join(words[:3])
        for page_idx in range(len(doc)):
            page_text = doc[page_idx].get_text().lower()
            if short_title.lower() in page_text:
                return page_idx

    return None


def enhance_pdf(
    original_pdf_path: str,
    diagrams: list,
    sections: list,
    figures_dir: str,
    output_path: str,
) -> str:
    """
    Create an enhanced PDF by inserting diagram images after relevant sections.

    Diagrams are formatted in clean academic style:
    - White page background matching the paper
    - Diagram centered with proper margins
    - "Figure N: Caption" below in standard academic format
    - No branding, no colored bars — looks native to the paper

    Args:
        original_pdf_path: Path to the original paper PDF
        diagrams: list of GeneratedDiagram objects
        sections: list of PaperSection objects
        figures_dir: Directory containing the generated PNG images
        output_path: Where to save the enhanced PDF

    Returns:
        Path to the enhanced PDF
    """
    import fitz

    if not Path(original_pdf_path).exists():
        logger.error(f"Original PDF not found: {original_pdf_path}")
        return ""

    doc = fitz.open(original_pdf_path)
    fig_dir = Path(figures_dir)

    # Map diagrams to sections
    section_diagram_map: dict[str, list] = {}
    for diag in diagrams:
        if diag.target_section:
            section_diagram_map.setdefault(diag.target_section, []).append(diag)

    # Find page indices for each section
    section_pages: dict[str, int] = {}
    for sec in sections:
        page_idx = _find_section_page(doc, sec.title)
        if page_idx is not None:
            section_pages[sec.section_id] = page_idx

    # Build insertion list
    insertions = []
    for section_id, diags in section_diagram_map.items():
        if section_id in section_pages:
            page_idx = section_pages[section_id]
            for diag in diags:
                img_path = fig_dir / diag.image_filename
                if img_path.exists():
                    insertions.append((page_idx, diag, str(img_path)))

    if not insertions:
        logger.warning("No diagram insertions found — copying original PDF")
        doc.save(output_path)
        doc.close()
        return output_path

    # Sort ascending by page index for front-to-back insertion
    insertions.sort(key=lambda x: x[0])

    # Get page dimensions from original (use first page as reference)
    ref_page = doc[0]
    page_width = ref_page.rect.width
    page_height = ref_page.rect.height

    logger.info(f"Inserting {len(insertions)} diagram pages into PDF...")

    # Track figure numbers for proper academic numbering
    figure_number = 1
    offset = 0

    for insert_after_page, diag, img_file_path in insertions:
        try:
            actual_page = insert_after_page + offset

            # Create a new blank white page
            new_page = doc.new_page(
                pno=actual_page,
                width=page_width,
                height=page_height,
            )

            # White background (clean, matching paper)
            new_page.draw_rect(new_page.rect, color=None, fill=(1.0, 1.0, 1.0))

            # ── Layout calculations ──
            # Academic margins (matching typical IEEE/ACM paper layout)
            margin_x = 54       # ~0.75 inch
            margin_top = 72     # ~1 inch from top
            margin_bottom = 72  # ~1 inch from bottom

            # Caption area at bottom (figure label + caption text)
            caption_height = 50

            # Available area for the diagram image
            img_area_left = margin_x
            img_area_top = margin_top
            img_area_right = page_width - margin_x
            img_area_bottom = page_height - margin_bottom - caption_height

            img_area_width = img_area_right - img_area_left
            img_area_height = img_area_bottom - img_area_top

            # Load image to get aspect ratio
            try:
                img_doc = fitz.open(img_file_path)
                img_page = img_doc[0]
                img_w = img_page.rect.width
                img_h = img_page.rect.height
                img_doc.close()

                # Calculate scaled dimensions maintaining aspect ratio
                scale_w = img_area_width / img_w
                scale_h = img_area_height / img_h
                scale = min(scale_w, scale_h, 1.0)  # Don't upscale beyond original

                scaled_w = img_w * scale
                scaled_h = img_h * scale
            except Exception:
                scaled_w = img_area_width * 0.85
                scaled_h = img_area_height * 0.85

            # Center the image horizontally and vertically in the available area
            img_x = img_area_left + (img_area_width - scaled_w) / 2
            img_y = img_area_top + (img_area_height - scaled_h) / 2

            img_rect = fitz.Rect(
                img_x,
                img_y,
                img_x + scaled_w,
                img_y + scaled_h,
            )

            # Optional: thin border around image for definition
            border_rect = fitz.Rect(
                img_rect.x0 - 0.5,
                img_rect.y0 - 0.5,
                img_rect.x1 + 0.5,
                img_rect.y1 + 0.5,
            )
            new_page.draw_rect(border_rect, color=(0.85, 0.85, 0.85), width=0.5)

            # Insert the diagram image
            new_page.insert_image(img_rect, filename=img_file_path)

            # ── Caption in academic format ──
            caption_text = diag.caption or diag.title
            if len(caption_text) > 150:
                caption_text = caption_text[:147] + "..."

            # "Figure N: Caption text" — standard academic format
            fig_label = f"Figure {figure_number}."
            full_caption = f"{fig_label} {caption_text}"

            # Center the caption below the image
            caption_y = img_rect.y1 + 15

            # Figure number in bold
            new_page.insert_text(
                fitz.Point(margin_x, caption_y),
                fig_label,
                fontsize=10,
                fontname="helv",  # Helvetica Bold approximation
                color=(0.0, 0.0, 0.0),
            )

            # Caption text (regular weight)
            fig_label_width = len(fig_label) * 5.5  # approximate width
            new_page.insert_text(
                fitz.Point(margin_x + fig_label_width + 2, caption_y),
                caption_text,
                fontsize=10,
                fontname="helv",
                color=(0.15, 0.15, 0.15),
            )

            offset += 1
            logger.info(f"  ✓ Inserted Figure {figure_number}: {diag.title} (after page {insert_after_page + 1})")
            figure_number += 1

        except Exception as e:
            logger.error(f"  ✗ Failed to insert {diag.diagram_id}: {e}")

    # Save the enhanced PDF
    try:
        doc.save(output_path, deflate=True)
        file_size = Path(output_path).stat().st_size
        logger.info(
            f"✓ Enhanced PDF saved: {output_path} ({file_size:,} bytes, "
            f"{figure_number - 1} figures inserted, {len(doc)} total pages)"
        )
    except Exception as e:
        logger.error(f"Failed to save enhanced PDF: {e}")
        return ""
    finally:
        doc.close()

    return output_path
