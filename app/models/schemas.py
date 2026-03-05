"""
Pydantic schemas for the Paper-to-Project pipeline.
Defines data structures exchanged between pipeline stages.
"""

from __future__ import annotations
from typing import Optional
from enum import Enum
from pydantic import BaseModel, Field, model_validator


# ──────────────────────────────────────────────────────
#  ENUMS
# ──────────────────────────────────────────────────────
class DiagramType(str, Enum):
    ARCHITECTURE = "architecture"
    FLOWCHART = "flowchart"
    SEQUENCE = "sequence"
    DATA_FLOW = "data_flow"
    BLOCK_DIAGRAM = "block_diagram"
    COMPARISON = "comparison"
    PIPELINE = "pipeline"


class LatexTemplate(str, Enum):
    IEEE = "ieee"
    ACM = "acm"


class PipelineStatus(str, Enum):
    QUEUED = "queued"
    INGESTING = "ingesting"
    MAPPING = "mapping"
    GENERATING_DIAGRAMS = "generating_diagrams"
    GENERATING_VISUALS = "generating_visuals"
    WRITING_LATEX = "writing_latex"
    ENHANCING_PDF = "enhancing_pdf"
    ASSEMBLING = "assembling"
    COMPLETE = "complete"
    FAILED = "failed"


# ──────────────────────────────────────────────────────
#  INPUT / REQUEST
# ──────────────────────────────────────────────────────
class PipelineRequest(BaseModel):
    """User's initial request to process a paper."""
    paper_text: Optional[str] = Field(None, description="Raw paper text (if not uploading PDF)")
    pdf_path: Optional[str] = Field(None, description="Path to uploaded PDF")
    template: LatexTemplate = Field(LatexTemplate.IEEE, description="LaTeX template style")
    generate_visuals: bool = Field(True, description="Generate AI images for complex concepts")
    generate_drawio: bool = Field(True, description="Generate editable Draw.io diagrams")
    custom_instructions: Optional[str] = Field(None, description="Any additional user instructions")


# ──────────────────────────────────────────────────────
#  PAPER ANALYSIS RESULT -- Output of Ingestion Agent
# ──────────────────────────────────────────────────────
class PaperSection(BaseModel):
    """A single section identified in the paper."""
    section_id: str
    title: str
    content: str
    level: int = Field(1, description="Heading level: 1=section, 2=subsection, 3=subsubsection")
    order: int = Field(0, description="Order in the paper")


class PaperMetadata(BaseModel):
    """Metadata extracted from the paper."""
    title: str = ""
    authors: list[str] = Field(default_factory=list)
    abstract: str = ""
    keywords: list[str] = Field(default_factory=list)
    institution: str = ""


class PaperAnalysis(BaseModel):
    """Complete analysis of the paper from the Ingestion Agent."""
    metadata: PaperMetadata
    sections: list[PaperSection] = Field(default_factory=list)
    raw_text: str = ""
    thesis_statement: str = ""
    methodology_summary: str = ""


# ──────────────────────────────────────────────────────
#  DIAGRAM PLAN -- Output of Logic Mapper Agent
# ──────────────────────────────────────────────────────
class DiagramEntity(BaseModel):
    """An entity (node) in a diagram."""
    entity_id: str
    label: str
    entity_type: str = "component"  # component, database, api, actor, hardware, cloud
    description: str = ""
    group: Optional[str] = None     # logical container name


class DiagramRelationship(BaseModel):
    """A directed relationship (edge) between entities."""
    source_id: str
    target_id: str
    label: str = ""
    protocol: Optional[str] = ""    # e.g., HTTPS, JSON, gRPC

    @model_validator(mode="before")
    @classmethod
    def _coerce_nulls(cls, data):
        """Coerce None values to empty strings for optional text fields."""
        if isinstance(data, dict):
            for key in ("label", "protocol"):
                if data.get(key) is None:
                    data[key] = ""
        return data


class DiagramPlan(BaseModel):
    """A plan for one diagram to be generated."""
    diagram_id: str
    title: str
    diagram_type: DiagramType
    target_section: str             # section_id where this diagram belongs
    caption: str = ""
    entities: list[DiagramEntity] = Field(default_factory=list)
    relationships: list[DiagramRelationship] = Field(default_factory=list)
    context_text: str = ""          # relevant text excerpt


class MappingResult(BaseModel):
    """Complete output from the Logic Mapper Agent."""
    diagrams: list[DiagramPlan] = Field(default_factory=list)
    reasoning: str = ""             # explanation of why each diagram was chosen


# ──────────────────────────────────────────────────────
#  GENERATED ARTIFACTS
# ──────────────────────────────────────────────────────
class GeneratedDiagram(BaseModel):
    """A completed diagram file."""
    diagram_id: str
    title: str
    drawio_filename: str = ""
    image_filename: str = ""
    figure_label: str = ""          # LaTeX label, e.g., fig:architecture
    caption: str = ""
    target_section: str = ""


class GeneratedLatex(BaseModel):
    """Generated LaTeX content."""
    main_tex: str = ""
    references_bib: str = ""
    preamble: str = ""


# ──────────────────────────────────────────────────────
#  PIPELINE RESULT
# ──────────────────────────────────────────────────────
class PipelineResult(BaseModel):
    """Final output of the entire pipeline."""
    status: PipelineStatus = PipelineStatus.QUEUED
    paper_analysis: Optional[PaperAnalysis] = None
    mapping_result: Optional[MappingResult] = None
    diagrams: list[GeneratedDiagram] = Field(default_factory=list)
    latex: Optional[GeneratedLatex] = None
    zip_path: str = ""
    enhanced_pdf_path: str = ""
    overleaf_url: str = ""
    overleaf_files: list[dict] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    progress_pct: int = 0
    current_stage: str = ""


# ──────────────────────────────────────────────────────
#  LIVE UPDATE MODEL (for WebSocket / SSE)
# ──────────────────────────────────────────────────────
class ProgressUpdate(BaseModel):
    """Sent to the frontend via WebSocket during processing."""
    job_id: str
    status: PipelineStatus
    progress_pct: int
    current_stage: str
    message: str = ""
    artifact: Optional[str] = None  # filename just produced
