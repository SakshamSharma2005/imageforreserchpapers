"""
Shared OpenRouter Client with Rate Limiting & Retry
=====================================================
Uses the OpenAI-compatible API at https://openrouter.ai/api/v1.

Provides:
  1. Text generation (chat completions)
  2. SVG diagram generation for professional visuals
  3. Draw.io (mxGraph XML) generation for editable diagrams
  4. Rate limiting and exponential-backoff retry
"""

import asyncio
import random
import re
import time
import logging
import openai

from app.config import (
    OPENROUTER_API_KEY,
    OPENROUTER_MODEL,
    OPENROUTER_BASE_URL,
)

# Import OPENROUTER_VISUAL_MODEL safely (may not exist in older configs)
try:
    from app.config import OPENROUTER_VISUAL_MODEL
except ImportError:
    OPENROUTER_VISUAL_MODEL = OPENROUTER_MODEL

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────
#  RATE LIMITER
# ──────────────────────────────────────────────────────
_MIN_INTERVAL = 1.5          # seconds between calls
_MAX_RETRIES = 5             # retry up to 5 times on transient errors
_INITIAL_BACKOFF = 5.0       # first retry waits 5 s
_BACKOFF_MULTIPLIER = 2.0    # doubles each time
_MAX_BACKOFF = 120.0         # cap at 2 min
_JITTER_RANGE = 0.25         # ±25 % jitter

_last_call_time: float = 0.0
_lock = asyncio.Lock()


def _get_client() -> openai.OpenAI:
    """Return a configured OpenAI client pointing at OpenRouter."""
    return openai.OpenAI(
        api_key=OPENROUTER_API_KEY,
        base_url=OPENROUTER_BASE_URL,
        default_headers={
            "HTTP-Referer": "https://paper-to-project.local",
            "X-Title": "Paper-to-Project Pipeline",
        },
    )


def _is_retryable(error_str: str) -> bool:
    markers = ("429", "rate limit", "too many requests", "503",
               "overloaded", "internal error", "server error",
               "ResourceExhausted", "capacity", "timeout")
    low = error_str.lower()
    return any(m.lower() in low for m in markers)


async def openrouter_generate(
    prompt: str,
    system_prompt: str = "You are a helpful expert assistant.",
    model: str | None = None,
    temperature: float = 0.3,
    max_tokens: int = 8192,
) -> str:
    """
    Call OpenRouter (OpenAI-compatible) with rate limiting and retry.
    """
    global _last_call_time

    if not OPENROUTER_API_KEY:
        raise ValueError("No OpenRouter API key configured")

    client = _get_client()
    use_model = model or OPENROUTER_MODEL
    backoff = _INITIAL_BACKOFF

    for attempt in range(_MAX_RETRIES + 1):
        # ── rate limit ──
        async with _lock:
            now = time.monotonic()
            elapsed = now - _last_call_time
            if elapsed < _MIN_INTERVAL:
                wait = _MIN_INTERVAL - elapsed
                logger.debug(f"OpenRouter rate limit: waiting {wait:.1f}s")
                await asyncio.sleep(wait)
            _last_call_time = time.monotonic()

        # ── call ──
        try:
            response = await asyncio.to_thread(
                lambda: client.chat.completions.create(
                    model=use_model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
            )
            text = response.choices[0].message.content.strip()
            logger.debug(f"OpenRouter call OK ({use_model})")
            return text

        except Exception as e:
            error_str = str(e)

            if _is_retryable(error_str) and attempt < _MAX_RETRIES:
                jitter = backoff * _JITTER_RANGE * (2 * random.random() - 1)
                retry_delay = min(backoff + jitter, _MAX_BACKOFF)
                logger.warning(
                    f"OpenRouter transient error (attempt {attempt + 1}/{_MAX_RETRIES + 1}): "
                    f"{error_str[:120]}… — retrying in {retry_delay:.0f}s"
                )
                await asyncio.sleep(retry_delay)
                backoff = min(backoff * _BACKOFF_MULTIPLIER, _MAX_BACKOFF)
                continue

            if attempt >= _MAX_RETRIES:
                logger.error(f"OpenRouter failed after {_MAX_RETRIES + 1} attempts: {error_str[:200]}")
            raise


# ══════════════════════════════════════════════════════
#  SVG DIAGRAM GENERATION
# ══════════════════════════════════════════════════════

SVG_SYSTEM_PROMPT = """You are an expert technical diagram artist who creates publication-quality SVG diagrams for top-tier academic research papers (IEEE, ACM, NeurIPS, CVPR level).

Your diagrams must look like they were hand-crafted by a senior researcher using professional diagramming tools — NOT auto-generated.

━━━ SVG TECHNICAL CONSTRAINTS ━━━
Our renderer supports ONLY these SVG elements. Do NOT use anything else:
• <rect> with x, y, width, height, rx, ry, fill, stroke, stroke-width, opacity
• <text> with x, y, fill, font-size, font-family, text-anchor, font-weight
• <tspan> for multi-line text within <text>
• <line> with x1, y1, x2, y2, stroke, stroke-width
• <circle> with cx, cy, r, fill, stroke, stroke-width
• <ellipse> with cx, cy, rx, ry, fill, stroke, stroke-width
• <polygon> with points, fill, stroke (USE THIS for arrowheads)
• <g> for grouping elements

DO NOT USE: <path>, <marker>, <defs>, <use>, <clipPath>, <filter>, <linearGradient>,
<radialGradient>, <foreignObject>, <image>, <pattern>, transform attributes.

━━━ VISUAL DESIGN RULES ━━━

LAYOUT:
• Canvas: width="1200" height="800" minimum. Use larger if needed (up to 1600x1000)
• White background: start with <rect x="0" y="0" width="1200" height="800" fill="#FFFFFF"/>
• Generous padding: 60px from all edges
• Component spacing: minimum 40px between elements
• Visual hierarchy: important components are larger, central
• Align elements on a grid — nothing should look randomly placed

COMPONENT BOXES:
• Rounded rectangles: rx="10" ry="10"
• Min size: 140x55 for simple labels, 180x70 for components with descriptions
• Border: stroke-width="2"
• Drop shadow effect: draw a slightly offset dark rect (opacity="0.08") behind each box
• Text centered both horizontally and vertically within boxes

COLOR PALETTE (use these exact professional colors):
• Primary components:  fill="#E3F2FD" stroke="#1565C0" text="#0D47A1"
• Process/Method:      fill="#E8F5E9" stroke="#2E7D32" text="#1B5E20"
• Data/Input/Output:   fill="#FFF3E0" stroke="#E65100" text="#BF360C"
• Storage/Database:    fill="#F3E5F5" stroke="#6A1B9A" text="#4A148C"
• Decision/Control:    fill="#FBE9E7" stroke="#BF360C" text="#BF360C"
• External/API:        fill="#E0F7FA" stroke="#00838F" text="#006064"
• Highlight/Key:       fill="#FFFDE7" stroke="#F9A825" text="#F57F17"
• Neutral/Container:   fill="#F5F5F5" stroke="#757575" text="#424242"

ARROWS & CONNECTIONS:
• Use <line> for connections with stroke-width="2"
• Add arrowheads using <polygon> triangles (8x6 px) at the end of each line
• Arrow color: #546E7A (blue-grey)
• For data flow: use solid lines
• Label connections: place <text> at midpoint of the line

TYPOGRAPHY:
• Title: font-size="22" font-weight="bold" font-family="Helvetica, Arial, sans-serif"
• Component labels: font-size="13" font-weight="bold"
• Descriptions: font-size="11" font-weight="normal"
• Arrow labels: font-size="10"
• All text: font-family="Helvetica, Arial, sans-serif"
• Use text-anchor="middle" for centered text

GROUPING & CONTAINERS:
• Group related components inside a container rect with very light fill (opacity="0.3")
  and a thin border (stroke-width="1")
• Container label at top-left in bold, font-size="14"
• Add 20px internal padding within containers

PROFESSIONAL TOUCHES:
• Add a subtle title bar: wide rect at top with light fill containing the diagram title
• Group components in logical layers (input → processing → output, left to right OR top to bottom)
• Maintain visual balance — don't cluster everything on one side
• Number components if it shows a sequence/pipeline
• Use consistent sizing within the same category of components

━━━ OUTPUT FORMAT ━━━
• Output ONLY the SVG code — no markdown, no explanation, no backticks
• Start with: <svg xmlns="http://www.w3.org/2000/svg" width="..." height="...">
• End with: </svg>
• Every attribute must be unique per element (no duplicate attributes)"""


async def generate_svg_diagram(
    title: str,
    diagram_type: str,
    entities: list[dict],
    relationships: list[dict],
    context: str = "",
) -> str:
    """
    Generate a professional, publication-quality SVG diagram.
    Uses OPENROUTER_VISUAL_MODEL for best results.
    """
    visual_model = OPENROUTER_VISUAL_MODEL or OPENROUTER_MODEL

    # Build rich entity descriptions
    entity_lines = []
    for i, e in enumerate(entities, 1):
        desc = e.get('description', '')
        etype = e.get('entity_type', 'component')
        group = e.get('group', '')
        line = f"  {i}. {e.get('label', 'Unknown')} (type: {etype})"
        if desc:
            line += f" — {desc}"
        if group:
            line += f" [group: {group}]"
        entity_lines.append(line)

    rel_lines = []
    for r in relationships:
        src = r.get('source_label', r.get('source_id', '?'))
        tgt = r.get('target_label', r.get('target_id', '?'))
        label = r.get('label', '')
        proto = r.get('protocol', '')
        line = f"  • {src} → {tgt}"
        if label:
            line += f": {label}"
        if proto:
            line += f" [{proto}]"
        rel_lines.append(line)

    prompt = f"""Create a publication-quality SVG diagram for an academic research paper.

DIAGRAM TITLE: {title}
DIAGRAM TYPE: {diagram_type}

COMPONENTS ({len(entities)} total):
{chr(10).join(entity_lines)}

CONNECTIONS ({len(relationships)} total):
{chr(10).join(rel_lines)}

PAPER CONTEXT:
{context[:800]}

REQUIREMENTS:
- This is a "{diagram_type}" diagram. Layout accordingly:
  • "architecture" → layered blocks showing system structure, group by subsystem
  • "pipeline" → left-to-right or top-to-bottom sequential flow with numbered steps
  • "flowchart" → decision diamonds, process boxes, start/end ovals
  • "data_flow" → show data transformations with labeled arrows
  • "comparison" → side-by-side columns or structured table layout
  • "block_diagram" → hierarchical blocks with clear grouping
  • "sequence" → vertical timeline with interactions between components
- Make it look like it belongs in a top-tier venue paper (CVPR, NeurIPS, ACL)
- Every component must be clearly labeled and visually distinct
- Show ALL {len(relationships)} connections with labeled arrows
- Use the shadow effect (offset rect with low opacity) on key components

Generate the complete SVG now."""

    svg_text = await openrouter_generate(
        prompt=prompt,
        system_prompt=SVG_SYSTEM_PROMPT,
        model=visual_model,
        temperature=0.2,
        max_tokens=16384,
    )

    # Clean up: strip markdown fences if any
    if "```" in svg_text:
        svg_text = re.sub(r"```(?:svg|xml)?\s*", "", svg_text)
        svg_text = svg_text.rstrip("`").strip()

    # Ensure it starts with <svg
    svg_start = svg_text.find("<svg")
    if svg_start > 0:
        svg_text = svg_text[svg_start:]

    # Ensure it ends with </svg>
    svg_end = svg_text.rfind("</svg>")
    if svg_end > 0:
        svg_text = svg_text[:svg_end + 6]

    return svg_text


# ══════════════════════════════════════════════════════
#  DRAW.IO (mxGraph XML) GENERATION
# ══════════════════════════════════════════════════════

DRAWIO_SYSTEM_PROMPT = """You are an expert at creating professional draw.io diagrams (mxGraph XML format) for academic research papers. Your diagrams are indistinguishable from those created by senior researchers.

━━━ OUTPUT FORMAT ━━━
Output ONLY valid mxGraph XML. Start with <mxGraphModel> and end with </mxGraphModel>.
No markdown fences, no explanation.

━━━ STRUCTURE ━━━
<mxGraphModel dx="1400" dy="900" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="1400" pageHeight="900">
  <root>
    <mxCell id="0"/>
    <mxCell id="1" parent="0"/>
    <!-- Your cells here -->
  </root>
</mxGraphModel>

━━━ STYLE GUIDE FOR PROFESSIONAL DIAGRAMS ━━━

COMPONENT BOXES (rounded, shadowed, clean):
style="rounded=1;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;strokeWidth=2;fontFamily=Helvetica;fontSize=12;shadow=1;arcSize=12;"

CONTAINER/GROUP (dashed outline for grouping):
style="rounded=1;whiteSpace=wrap;html=1;fillColor=#f5f5f5;strokeColor=#666666;strokeWidth=2;fontFamily=Helvetica;fontSize=14;fontStyle=1;verticalAlign=top;align=center;spacingTop=8;container=1;collapsible=0;dashed=1;dashPattern=5 5;arcSize=8;"

DATABASE/STORAGE:
style="shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=8;fillColor=#e1d5e7;strokeColor=#9673a6;strokeWidth=2;fontFamily=Helvetica;fontSize=12;shadow=1;"

DIAMOND/DECISION:
style="rhombus;whiteSpace=wrap;html=1;fillColor=#fff2cc;strokeColor=#d6b656;strokeWidth=2;fontFamily=Helvetica;fontSize=11;shadow=1;"

PROCESS/METHOD (green):
style="rounded=1;whiteSpace=wrap;html=1;fillColor=#d5e8d4;strokeColor=#82b366;strokeWidth=2;fontFamily=Helvetica;fontSize=12;shadow=1;arcSize=12;"

INPUT/OUTPUT (orange):
style="rounded=1;whiteSpace=wrap;html=1;fillColor=#fff2cc;strokeColor=#d6b656;strokeWidth=2;fontFamily=Helvetica;fontSize=12;shadow=1;arcSize=12;"

EDGE/CONNECTION:
style="endArrow=classic;html=1;rounded=1;strokeWidth=2;strokeColor=#333333;fontFamily=Helvetica;fontSize=10;fontColor=#333333;labelBackgroundColor=#FFFFFF;jumpStyle=arc;jumpSize=6;"

TITLE TEXT:
style="text;html=1;align=center;verticalAlign=middle;resizable=0;points=[];autosize=0;strokeColor=none;fillColor=none;fontFamily=Helvetica;fontSize=18;fontStyle=1;"

━━━ COLOR PALETTE ━━━
Use these professional draw.io color pairs (fill, stroke):
• Blue:    #dae8fc, #6c8ebf  (primary components)
• Green:   #d5e8d4, #82b366  (processing/methods)
• Orange:  #fff2cc, #d6b656  (data/IO)
• Red:     #f8cecc, #b85450  (errors/alerts)
• Purple:  #e1d5e7, #9673a6  (storage/database)
• Teal:    #b1ddf0, #10739e  (external/API)
• Gray:    #f5f5f5, #666666  (containers/neutral)

━━━ LAYOUT RULES ━━━
1. Title at top center (y=10, width spanning most of page)
2. Group related entities in dashed containers
3. Minimum box size: 160x60 for labeled components
4. Spacing: at least 40px between boxes, 80px between groups
5. For pipelines/flowcharts: arrange top-to-bottom or left-to-right
6. For architecture: use layered layout (input layer → process layer → output layer)
7. For comparisons: side-by-side columns with clear headers
8. Label ALL edges with descriptive text
9. Use HTML formatting in values: <b>Title</b><br/><font style="font-size:9px;">description</font>
10. Every entity_id in relationships MUST have a matching mxCell vertex

━━━ PROFESSIONAL QUALITY CHECKLIST ━━━
✓ Consistent spacing and alignment
✓ Color-coded by entity type
✓ Groups/containers for subsystems
✓ Shadows on boxes (shadow=1)
✓ Rounded corners (rounded=1;arcSize=12)
✓ Labeled edges with clean routing
✓ Title prominently at top
✓ No overlapping elements
✓ Balanced visual composition"""


async def generate_drawio_xml(
    title: str,
    diagram_type: str,
    entities: list[dict],
    relationships: list[dict],
    context: str = "",
) -> str:
    """
    Generate professional mxGraph XML for a draw.io diagram.
    Uses OPENROUTER_VISUAL_MODEL for best results.
    """
    visual_model = OPENROUTER_VISUAL_MODEL or OPENROUTER_MODEL

    # Build rich descriptions
    entity_lines = []
    for i, e in enumerate(entities, 1):
        desc = e.get('description', '')
        etype = e.get('entity_type', 'component')
        eid = e.get('entity_id', f'e{i}')
        group = e.get('group', '')
        line = f"  {i}. entity_id=\"{eid}\" — {e.get('label', 'Unknown')} (type: {etype})"
        if desc:
            line += f" — {desc}"
        if group:
            line += f" [group: {group}]"
        entity_lines.append(line)

    rel_lines = []
    for r in relationships:
        src = r.get('source_id', '?')
        tgt = r.get('target_id', '?')
        src_label = r.get('source_label', src)
        tgt_label = r.get('target_label', tgt)
        label = r.get('label', '')
        proto = r.get('protocol', '')
        line = f"  • {src_label} (id={src}) → {tgt_label} (id={tgt})"
        if label:
            line += f": {label}"
        if proto:
            line += f" [{proto}]"
        rel_lines.append(line)

    prompt = f"""Create a professional draw.io diagram (mxGraph XML) for an academic paper.

DIAGRAM TITLE: {title}
DIAGRAM TYPE: {diagram_type}

ENTITIES ({len(entities)} total):
{chr(10).join(entity_lines)}

RELATIONSHIPS ({len(relationships)} total):
{chr(10).join(rel_lines)}

PAPER CONTEXT:
{context[:800]}

REQUIREMENTS:
1. Create a "{diagram_type}" diagram with professional layout:
   • "architecture" → layered blocks, group by subsystem, show hierarchy
   • "pipeline" → sequential left-to-right or top-to-bottom flow, numbered steps
   • "flowchart" → diamond decisions, rounded process boxes, oval start/end
   • "data_flow" → data transformation chain with descriptive arrow labels
   • "comparison" → structured side-by-side columns with clear headers
   • "sequence" → vertical timeline with labeled interactions
2. Every entity must appear as a vertex cell with proper styling based on its type
3. Every relationship must appear as an edge cell connecting the correct vertices
4. Use containers/groups to organize related components
5. Add the title prominently at the top
6. Use HTML-formatted labels: <b>Label</b><br/><font style="font-size:9px;">description</font>
7. Professional color coding based on entity types
8. This should look like it was carefully drawn by a researcher, not auto-generated

Output ONLY the mxGraphModel XML — no explanation, no markdown fences."""

    xml_text = await openrouter_generate(
        prompt=prompt,
        system_prompt=DRAWIO_SYSTEM_PROMPT,
        model=visual_model,
        temperature=0.15,
        max_tokens=16384,
    )

    # Clean up
    if "```" in xml_text:
        xml_text = re.sub(r"```(?:xml|drawio)?\s*", "", xml_text)
        xml_text = xml_text.rstrip("`").strip()

    # Ensure starts with <mxGraphModel
    start = xml_text.find("<mxGraphModel")
    if start > 0:
        xml_text = xml_text[start:]

    # Ensure ends with </mxGraphModel>
    end = xml_text.rfind("</mxGraphModel>")
    if end > 0:
        xml_text = xml_text[:end + 15]

    return xml_text
