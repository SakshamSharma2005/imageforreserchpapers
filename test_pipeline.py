"""
End-to-End Pipeline Test
========================
Runs the full Paper-to-Project pipeline on the DocVQA PDF
directly (without the web server) to verify everything works.
"""

import asyncio
import sys
import os
import logging

# Add project root to path
sys.path.insert(0, os.path.dirname(__file__))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)-25s | %(levelname)-7s | %(message)s",
    datefmt="%H:%M:%S",
)

from app.models.schemas import PipelineRequest, LatexTemplate
from app.pipeline import PipelineOrchestrator


async def main():
    print("=" * 60)
    print("  Paper-to-Project Pipeline — E2E Test")
    print("=" * 60)

    pdf_path = None
    paper_text = None

    # Try PDF first
    candidate = r"F:\imagethroughpapers\Newest_DocVQA__1_.pdf"
    if os.path.exists(candidate):
        pdf_path = candidate
        print(f"\n📄 Input: {pdf_path}")
        print(f"   Size: {os.path.getsize(pdf_path):,} bytes\n")
    else:
        # Fallback: extract text with pdfplumber from any PDF, or use embedded sample
        pdfs = [f for f in os.listdir(r"F:\imagethroughpapers") if f.endswith(".pdf")]
        if pdfs:
            pdf_path = os.path.join(r"F:\imagethroughpapers", pdfs[0])
            print(f"\n📄 Input: {pdf_path}")
        else:
            print("\n📄 No PDF found — using embedded sample text from DocVQA-C paper")
            paper_text = SAMPLE_TEXT

    # Build request
    request = PipelineRequest(
        pdf_path=pdf_path,
        paper_text=paper_text,
        template=LatexTemplate.IEEE,
        generate_visuals=True,
        generate_drawio=True,
    )

    # Run pipeline
    orch = PipelineOrchestrator()
    result = await orch.run(request)

    # Report results
    print("\n" + "=" * 60)
    print(f"  Status: {result.status.value}")
    print("=" * 60)

    if result.paper_analysis:
        pa = result.paper_analysis
        print(f"\n📝 Paper Analysis:")
        print(f"   Title:    {pa.metadata.title[:70]}...")
        print(f"   Authors:  {', '.join(pa.metadata.authors) if pa.metadata.authors else '(parsed from text)'}")
        print(f"   Sections: {len(pa.sections)}")
        print(f"   Thesis:   {pa.thesis_statement[:100]}...")

    if result.mapping_result:
        mr = result.mapping_result
        print(f"\n🗺️  Diagram Mapping:")
        print(f"   Diagrams planned: {len(mr.diagrams)}")
        for d in mr.diagrams:
            print(f"     • {d.diagram_id}: {d.title} ({d.diagram_type.value})")

    if result.diagrams:
        print(f"\n📊 Generated Diagrams:")
        for d in result.diagrams:
            print(f"     • {d.drawio_filename} — {d.title}")

    if result.latex:
        print(f"\n📄 LaTeX Output:")
        print(f"   main.tex:       {len(result.latex.main_tex):,} chars")
        print(f"   references.bib: {len(result.latex.references_bib):,} chars")

    if result.enhanced_pdf_path:
        esize = os.path.getsize(result.enhanced_pdf_path) if os.path.exists(result.enhanced_pdf_path) else 0
        print(f"\n📑 Enhanced PDF:")
        print(f"   Path: {result.enhanced_pdf_path}")
        print(f"   Size: {esize:,} bytes")

    if result.zip_path:
        size = os.path.getsize(result.zip_path)
        print(f"\n📦 ZIP Package:")
        print(f"   Path: {result.zip_path}")
        print(f"   Size: {size:,} bytes")
        # List ZIP contents
        import zipfile
        with zipfile.ZipFile(result.zip_path) as zf:
            print(f"   Contents:")
            for info in zf.infolist():
                print(f"     {'📁' if info.is_dir() else '📄'} {info.filename}  ({info.file_size:,} bytes)")

    if result.errors:
        print(f"\n⚠ Errors:")
        for e in result.errors:
            print(f"   • {e}")

    print(f"\n✅ Pipeline complete!")
    print(f"   To start the web server: python -m app.main")
    print(f"   Then open: http://localhost:8000")


if __name__ == "__main__":
    asyncio.run(main())
