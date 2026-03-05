"""
PDF Reader Utility
==================
Extracts text, metadata, and optionally images from PDF files.
Supports pdfplumber (primary), PyPDF2 (fallback), and PyMuPDF.
"""

import io
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


def extract_text_from_pdf(pdf_path: str, max_pages: int = 50) -> dict:
    """
    Extract text from a PDF file.

    Returns:
        {
            "text": str,            # full concatenated text
            "pages": list[str],     # per-page text
            "page_count": int,
            "metadata": dict,
        }
    """
    path = Path(pdf_path)
    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    # Try pdfplumber first (best text extraction)
    try:
        return _extract_with_pdfplumber(path, max_pages)
    except Exception as e:
        logger.warning(f"pdfplumber failed: {e}, trying PyPDF2...")

    # Fallback to PyPDF2
    try:
        return _extract_with_pypdf2(path, max_pages)
    except Exception as e:
        logger.warning(f"PyPDF2 failed: {e}, trying PyMuPDF...")

    # Fallback to PyMuPDF
    return _extract_with_pymupdf(path, max_pages)


def _extract_with_pdfplumber(path: Path, max_pages: int) -> dict:
    import pdfplumber

    pages_text = []
    metadata = {}

    with pdfplumber.open(str(path)) as pdf:
        metadata = pdf.metadata or {}
        for i, page in enumerate(pdf.pages):
            if i >= max_pages:
                break
            text = page.extract_text() or ""
            pages_text.append(text)

    full_text = "\n\n".join(pages_text)
    return {
        "text": full_text,
        "pages": pages_text,
        "page_count": len(pages_text),
        "metadata": metadata,
    }


def _extract_with_pypdf2(path: Path, max_pages: int) -> dict:
    import PyPDF2

    pages_text = []
    metadata = {}

    with open(str(path), "rb") as f:
        reader = PyPDF2.PdfReader(f)
        metadata = reader.metadata or {}
        for i, page in enumerate(reader.pages):
            if i >= max_pages:
                break
            text = page.extract_text() or ""
            pages_text.append(text)

    full_text = "\n\n".join(pages_text)
    return {
        "text": full_text,
        "pages": pages_text,
        "page_count": len(pages_text),
        "metadata": dict(metadata) if metadata else {},
    }


def _extract_with_pymupdf(path: Path, max_pages: int) -> dict:
    import fitz  # PyMuPDF

    pages_text = []
    metadata = {}

    doc = fitz.open(str(path))
    metadata = doc.metadata or {}
    for i, page in enumerate(doc):
        if i >= max_pages:
            break
        text = page.get_text() or ""
        pages_text.append(text)
    doc.close()

    full_text = "\n\n".join(pages_text)
    return {
        "text": full_text,
        "pages": pages_text,
        "page_count": len(pages_text),
        "metadata": metadata,
    }


def extract_images_from_pdf(pdf_path: str, output_dir: str, max_images: int = 30) -> list[str]:
    """
    Extract embedded images from PDF and save to output_dir.
    Returns list of saved image file paths.
    """
    import fitz

    path = Path(pdf_path)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    saved = []
    doc = fitz.open(str(path))

    img_count = 0
    for page_num, page in enumerate(doc):
        for img_index, img in enumerate(page.get_images(full=True)):
            if img_count >= max_images:
                break
            xref = img[0]
            base_image = doc.extract_image(xref)
            if base_image:
                ext = base_image.get("ext", "png")
                img_bytes = base_image["image"]
                img_path = out / f"extracted_p{page_num + 1}_i{img_index + 1}.{ext}"
                img_path.write_bytes(img_bytes)
                saved.append(str(img_path))
                img_count += 1

    doc.close()
    logger.info(f"Extracted {len(saved)} images from PDF")
    return saved
