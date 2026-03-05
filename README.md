# Paper-to-Project Pipeline

> Transform research papers into professional, diagram-rich LaTeX projects — automatically.

Upload a research paper (PDF) and the pipeline will:

1. **Analyze** the paper — extract sections, thesis, methodology, and key findings
2. **Plan diagrams** — identify where architecture diagrams, flowcharts, comparisons, and pipelines would strengthen the paper
3. **Generate Draw.io diagrams** — produce editable `.drawio` XML files with professional styling
4. **Render visuals** — convert diagrams to high-resolution PNG images
5. **Write LaTeX** — generate a complete IEEE/ACM-formatted LaTeX project with figures, references, and proper academic structure
6. **Build enhanced PDF** — insert generated diagrams into the original paper at contextually appropriate positions
7. **Package everything** — deliver a ZIP containing the original paper, enhanced PDF, diagrams, and the complete LaTeX project

---

## Features

- **Multi-provider AI** — Uses OpenRouter (Claude Sonnet), Groq (LLaMA 3.3 70B), and Gemini as cascading fallbacks; works in fully offline local mode if no API keys are configured
- **Professional diagrams** — AI-generated Draw.io diagrams with academic color palettes, proper typography, and research-grade layouts
- **Real-time progress** — WebSocket-powered live progress updates in the browser
- **Overleaf-ready** — Generated LaTeX projects can be directly imported into Overleaf
- **No external rendering dependencies** — Pure Python SVG-to-PNG rendering (no Cairo/Inkscape required)

---

## Quick Start

### Prerequisites

- **Python 3.10+** (tested on 3.13)
- A research paper in PDF format

### 1. Clone the repository

```bash
git clone https://github.com/SakshamSharma2005/imageforreserchpapers.git
cd imageforreserchpapers
```

### 2. Create a virtual environment

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Open `.env` and add your API keys (see [Configuration](#configuration) below).  
**The pipeline works without any API keys** using local heuristic analysis, but AI-powered analysis produces significantly better results.

### 5. Start the server

```bash
python -m app.main
```

Open **http://localhost:8000** in your browser.

### 6. Upload a paper

Use the web UI to upload a PDF. The pipeline will process it and provide a downloadable ZIP with all generated assets.

---

## Configuration

Copy `.env.example` to `.env` and configure:

| Variable | Description | Required |
|---|---|---|
| `OPENROUTER_API_KEY` | [OpenRouter](https://openrouter.ai/) API key (primary AI provider) | No |
| `GROK_API_KEY` | [Groq](https://console.groq.com/) API key (fallback provider) | No |
| `GEMINI_API_KEY` | [Google Gemini](https://ai.google.dev/) API key (second fallback) | No |
| `OPENROUTER_MODEL` | Model for text generation (default: `anthropic/claude-sonnet-4`) | No |
| `OPENROUTER_VISUAL_MODEL` | Model for diagram generation (default: `anthropic/claude-sonnet-4`) | No |
| `GROK_MODEL` | Groq model name (default: `llama-3.3-70b-versatile`) | No |
| `MAX_PDF_PAGES` | Maximum PDF pages to process (default: `50`) | No |
| `MAX_DIAGRAMS` | Maximum diagrams to generate (default: `15`) | No |
| `LATEX_TEMPLATE` | LaTeX template style: `ieee` or `acm` (default: `ieee`) | No |
| `IMAGE_DPI` | Output image DPI (default: `300`) | No |
| `API_HOST` | Server bind address (default: `0.0.0.0`) | No |
| `API_PORT` | Server port (default: `8000`) | No |

### AI Provider Priority

The pipeline tries providers in this order and falls back automatically:

1. **OpenRouter** (Claude Sonnet 4) — best quality
2. **Groq** (LLaMA 3.3 70B) — fast fallback
3. **Gemini** (Gemini 2.0 Flash) — free-tier fallback
4. **Local heuristics** — always works, no API key needed

---

## Project Structure

```
imageforreserchpapers/
├── app/
│   ├── main.py              # FastAPI server & API endpoints
│   ├── config.py             # Configuration & environment variables
│   ├── pipeline.py           # Pipeline orchestrator
│   ├── agents/
│   │   ├── ingestion.py      # Stage 1: Paper analysis & text extraction
│   │   ├── logic_mapper.py   # Stage 2: Diagram opportunity identification
│   │   ├── diagram_gen.py    # Stage 3: Draw.io XML generation
│   │   ├── visual_gen.py     # Stage 4: SVG → PNG rendering
│   │   ├── latex_writer.py   # Stage 5: LaTeX document generation
│   │   └── assembler.py      # Stage 6: ZIP packaging
│   ├── models/
│   │   └── schemas.py        # Pydantic data models
│   └── utils/
│       ├── gemini_client.py   # Google Gemini API client
│       ├── openrouter_client.py # OpenRouter API client (text + visual)
│       ├── pdf_reader.py      # PDF text extraction
│       ├── pdf_enhancer.py    # Diagram insertion into PDF
│       └── overleaf.py        # Overleaf integration utilities
├── frontend/
│   └── index.html            # Web UI (single-page app)
├── output/                   # Generated output (git-ignored)
├── .env.example              # Environment template
├── requirements.txt          # Python dependencies
├── test_pipeline.py          # End-to-end pipeline test
└── README.md
```

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/process` | Upload a PDF and start the pipeline |
| `GET` | `/api/status/{job_id}` | Check processing status |
| `GET` | `/download/{filename}` | Download the generated ZIP |
| `WS` | `/ws/{job_id}` | WebSocket for real-time progress |
| `GET` | `/` | Frontend UI |

### Example: Process a paper via cURL

```bash
curl -X POST http://localhost:8000/api/process \
  -F "file=@paper.pdf" \
  -F "template=ieee" \
  -F "generate_visuals=true"
```

---

## Running Tests

Run the end-to-end pipeline test (requires a PDF in the project root):

```bash
python test_pipeline.py
```

---

## Output Contents

Each processed paper produces a ZIP containing:

| File | Description |
|---|---|
| `original_paper.pdf` | The uploaded research paper |
| `enhanced_paper.pdf` | Original paper with diagrams inserted at relevant positions |
| `diagrams/*.drawio` | Editable Draw.io diagram files |
| `diagrams/*.png` | Rendered diagram images (300 DPI) |
| `latex/main.tex` | Complete LaTeX document |
| `latex/references.bib` | BibTeX references |
| `latex/figures/*.png` | Figures for LaTeX compilation |
| `README.md` | Project summary |

---

## Troubleshooting

| Issue | Solution |
|---|---|
| `ModuleNotFoundError` | Run `pip install -r requirements.txt` inside the virtual environment |
| All AI providers return errors | Check your API keys in `.env`. The pipeline will still work using local mode. |
| Diagrams look basic/template-like | Ensure at least one AI provider (preferably OpenRouter) has available credits |
| Port 8000 already in use | Set `API_PORT=8080` in your `.env` file |
| PDF extraction returns empty text | The PDF may be image-based (scanned). OCR support is not yet included. |

---

## License

MIT

---

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/improvement`)
3. Commit your changes (`git commit -m "Add improvement"`)
4. Push to the branch (`git push origin feature/improvement`)
5. Open a Pull Request
