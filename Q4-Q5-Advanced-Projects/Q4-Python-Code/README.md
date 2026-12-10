# Q4 – Advanced Python Project: DocuLens

**Source Repository:** https://github.com/varshith125/doculens1.git

---

## 1. Project Overview

**DocuLens** is a local, privacy-focused identity document and passport scanning application built with Python, FastAPI, ONNX-based OCR models, computer vision, and a React + TypeScript frontend.

It was developed to extract structured identity fields (such as surname, given names, document number, nationality, date of birth, sex, date of issue, date of expiry, and place of birth) from photographs, scanned images, or PDFs of passports and ID cards without sending any user document to external cloud OCR or AI services.

Unlike template-bound parsers that hardcode fixed coordinates per country, DocuLens combines:
- Adaptive image preparation and perspective correction
- Multi-tier local OCR (RapidOCR with PP-OCRv6 ONNX models, plus optional Tesseract fallback)
- Semantic caption matching via a local multilingual MiniLM sentence-embedding model
- Geometric layout analysis and Machine-Readable Zone (MRZ) parsing and cross-checking
- Evidence-first reporting where every field carries its status (`validated`, `detected`, `uncertain`, `conflicting`, or `not_detected`), confidence, and supporting OCR readings

---

## 2. Main Features and Functionality

- **Template-Free Field Extraction:** Reads passports and ID cards with varied layouts (captions above, beside, or below values; multi-column layouts; bilingual or non-English captions).
- **Document Boundary Detection and Straightening:** Detects document edges using contour, luminance, adaptive contrast, morphological gradient, and bounded GrabCut proposals; applies rotation (`0°`, `90°`, `180°`, `270°`), perspective correction, and fine deskewing. Allows manual four-corner crop overrides from the UI.
- **Multi-Format Input Support:** Accepts single images (`JPEG`, `PNG`, `WebP`), front-and-back image pairs, or 1-to-2-page `PDF` files (automatically splitting page 1 as front and page 2 as back).
- **Three-Tier Local OCR with Budgets:**
  1. Primary detection and recognition with PP-OCRv6 models via RapidOCR (ONNX Runtime).
  2. Targeted enlargement and rereading using a medium recognition model under configurable time budgets (`zoom_recovery_seconds` and `field_recovery_seconds`).
  3. Optional Tesseract 5 fallback for difficult MRZ lines or unclear text regions.
- **MRZ Parsing and Cross-Validation:** Supports TD1, TD2, and TD3 MRZ formats, validates ICAO check digits, corrects common OCR substitutions (such as `0` vs `O`) where valid, and compares MRZ fields against printed values while flagging disagreements as `conflicting`.
- **Ephemeral In-Memory Privacy Design:** Uploaded files, previews, and results live strictly in RAM (`ScanStore`). Completed scans are deleted immediately upon delivery of the final `/api/v1/scans/{scan_id}` response (or pruned automatically after `retention_seconds`, default 60s).
- **Interactive Review and Export UI:** Displays side-by-side document previews with bounding boxes, lets users inspect raw OCR evidence and uncertainty notes, and exports results to JSON, PDF, or Excel workbooks.

---

## 3. Technologies and Python Libraries Used

| Category | Technologies / Libraries |
|---|---|
| **Backend Web & API** | Python (`>=3.11,<3.14`), FastAPI, Uvicorn, Starlette, Pydantic, `pydantic-settings`, `python-multipart` |
| **Image & PDF Processing** | OpenCV (`opencv-python-headless`), NumPy, Pillow, `pypdfium2` |
| **Local OCR & Language AI** | RapidOCR (`rapidocr[rtl]==3.10.0`), ONNX Runtime (`onnxruntime`), `tokenizers`, `lingua-language-detector`, Tesseract OCR (optional system binary) |
| **Matching & Reference Data** | `RapidFuzz`, `pycountry`, `PyYAML` |
| **Frontend UI** | React 19, TypeScript, Vite 6, Tailwind CSS 4, Framer Motion, GSAP, `jspdf`, `jszip`, Lucide React |
| **Testing & Tooling** | `pytest`, `httpx`, `ruff`, `psutil`, Vitest, Testing Library, ESLint, Jupyter notebooks |
| **Packaging & Deployment** | Docker, Docker Compose (read-only root FS + `/tmp` tmpfs), Caddy (Oracle Cloud guide) |

---

## 4. Project Folder Structure

```text
doculens1/
├── ARCHITECTURE.md                  # Detailed internal architecture notes
├── README.md                        # Setup, usage, and benchmark summary
├── Dockerfile                       # Container image bundling backend, frontend build, models, Tesseract
├── docker-compose.yml               # Local read-only container setup on port 8000
├── start.ps1                        # Windows launcher for backend + built frontend
├── .env.example                     # Example environment variables (DOCULENS_* prefix)
│
├── backend/
│   ├── pyproject.toml               # Python dependencies, pytest, and ruff configuration
│   ├── requirements-lock.txt        # Pinned dependency lockfile
│   ├── app/
│   │   ├── main.py                  # FastAPI app factory, middleware, lifespan, and /api/v1 routes
│   │   ├── core/
│   │   │   ├── config.py            # Pydantic Settings & ImagePreparationSettings
│   │   │   ├── middleware.py        # RequestGuard (upload size cap, origin/HTTPS enforcement)
│   │   │   ├── security.py          # HMAC-SHA256 signed HttpOnly session cookies
│   │   │   └── store.py             # Thread-safe in-memory ScanStore with capacity & TTL pruning
│   │   ├── schemas/
│   │   │   ├── models.py            # ScanOptions, ScanResult, FieldValue, MRZResult, OCRLine, Evidence
│   │   │   └── field_semantics.py   # Canonical field definitions and semantic descriptors
│   │   ├── services/
│   │   │   ├── pipeline.py          # End-to-end scan orchestrator and stage transitions
│   │   │   ├── imaging.py           # Image/PDF decoding, boundary detection, cropping, deskew, quality
│   │   │   ├── ocr.py               # RapidOCR engine wrapper, warmup, and serialization
│   │   │   ├── tesseract.py         # Optional Tesseract fallback engine
│   │   │   ├── field_recovery.py    # Targeted crop/enlargement recovery for uncertain fields
│   │   │   ├── mrz_recovery.py      # Multi-variant MRZ band rereading
│   │   │   ├── output.py            # Final result assembly, coordinate mapping, warnings
│   │   │   └── scan_review.py       # Missing-field reasons, multi-document checks, guidance
│   │   ├── extractors/
│   │   │   ├── field_extractor.py   # Main extraction & MRZ-vs-print reconciliation
│   │   │   ├── label_matcher.py     # Multilingual and fuzzy/damaged caption recognition
│   │   │   ├── dynamic_extractor.py # Semantic + spatial pairing of captions and values
│   │   │   ├── layout_graph.py      # Text line grouping, reading alignment, spatial graph
│   │   │   ├── spatial_matcher.py   # Geometric candidate scoring
│   │   │   ├── association_assignment.py # Conflict-free 1-to-1 caption/value assignment
│   │   │   ├── mrz_parser.py        # TD1, TD2, TD3 MRZ line parser and check-digit validator
│   │   │   ├── mrz_anchor.py        # Uses validated MRZ to recover unlabeled printed values
│   │   │   ├── semantic_model.py    # ONNX MiniLM multilingual caption embedding encoder
│   │   │   └── layout_fallback.py   # Conservative fallback for low-caption passport layouts
│   │   └── patterns/                # Regex/rule modules for dates, passports, Emirates ID, months, multilingual text
│   └── tests/                       # 56 pytest test modules
│
├── frontend/
│   ├── package.json                 # Vite + React + TypeScript + Vitest scripts
│   └── src/
│       ├── App.tsx                  # Main application layout and routing
│       ├── services/api.ts          # Fetch client for /api/v1 endpoints with session cookies
│       ├── hooks/                   # useScan (polling/cancellation), useBackendHealth, useObjectUrl
│       ├── components/              # UploadArea, CropEditor, DocumentViewer, Progress, Results, ExportMenu
│       ├── lib/                     # Export helpers (JSON/PDF/XLSX), field formatting, review logic
│       ├── types/scan.ts            # TypeScript contracts mirroring backend schemas
│       └── test/                    # 19 Vitest test suites
│
├── models/                          # Model README and local semantic/Arabic model assets
├── scripts/                         # Functional tests, benchmarks, synthetic passport generator, setup
├── testing-reports/                 # 4 Jupyter notebooks + timing/accuracy JSONs and Markdown notes
├── docs/                            # API contract, field mapping, architecture reviews
└── deploy/oracle/                   # Docker Compose + Caddy setup for HTTPS deployment
```

---

## 5. System Architecture Explanation

DocuLens runs as a **single FastAPI process** that both serves the `/api/v1` JSON API and mounts the compiled React frontend (`frontend/dist`) in production:

1. **Web Client (`frontend/src/`):** A React + TypeScript single-page app handles file selection, optional manual crop corner adjustment, session establishment, job submission, 250 ms polling of scan stages, and side-by-side result inspection and export.
2. **Security & Guard Middleware (`backend/app/core/`):**
   - `TrustedHostMiddleware` and `CORSMiddleware` restrict allowed hosts and origins.
   - `RequestGuard` enforces upload payload limits and optional HTTPS requirements.
   - `Sessions` issues and verifies HMAC-SHA256 signed `doculens_session` `HttpOnly`, `SameSite=Strict` cookies (`path=/api/v1`), ensuring each browser session can only access or delete its own scan.
3. **Ephemeral Job Store & Worker (`store.py`, `main.py`):**
   - `ScanStore` holds active `ScanJob` records in RAM (capped at `max_active_scans=8` and `max_storage_mb=160` MB for previews; 1 active scan per session).
   - A `ThreadPoolExecutor` (`workers=1` by default, since OCR inference is CPU-bound and serialized) runs `pipeline.run_scan()` asynchronously while a background `asyncio` task prunes expired jobs every `min(15, retention_seconds)` seconds.
4. **Vision, OCR & Extraction Pipeline (`services/` + `extractors/` + `patterns/`):**
   - `imaging.py` decodes images/PDFs, handles EXIF orientation, detects document boundaries, computes perspective transforms/homographies, and assesses blur/brightness/contrast.
   - `ocr.py` loads local PP-OCRv6 models (and optional Arabic recognizer) via RapidOCR + ONNX Runtime; `tesseract.py` acts as a fallback tier.
   - `extractors/` turns raw `OCRLine` boxes into structured fields by combining `label_matcher`, `semantic_model` (MiniLM ONNX), `layout_graph`, `association_assignment`, and `mrz_parser`, then reconciles printed values with MRZ checksums.

---

## 6. Architecture Flow Diagram

```mermaid
flowchart TD
    UI["React + TypeScript Frontend<br/>(frontend/src/components & services/api.ts)"]
    API["FastAPI Backend & Middleware<br/>(backend/app/main.py, RequestGuard, Sessions)"]
    STORE["In-Memory ScanStore<br/>(RAM only, TTL & capacity limits)"]
    EXEC["ThreadPoolExecutor Worker<br/>(services/pipeline.py)"]

    IMG["Image & PDF Preparation<br/>(services/imaging.py: decode, crop, deskew, quality)"]
    OCR["Local OCR Engines<br/>(RapidOCR PP-OCRv6 ONNX + Tesseract fallback)"]
    EXT["Field & MRZ Extraction<br/>(extractors/*: semantic MiniLM, layout graph, MRZ parser)"]
    OUT["Result Assembler<br/>(services/output.py & scan_review.py)"]

    UI -->|"POST /api/v1/session (HttpOnly cookie)"| API
    UI -->|"POST /api/v1/scans (multipart front/back/PDF + options)"| API
    API -->|"Validate magic bytes, PDF pages, size"| STORE
    API -->|"Submit scan job"| EXEC
    EXEC --> IMG
    IMG --> OCR
    OCR --> EXT
    EXT -->|"Uncertain fields / invalid MRZ"| OCR
    EXT --> OUT
    OUT -->|"Store ScanResult + JPEG previews"| STORE
    UI -->|"GET /api/v1/scans/{id} (poll stage / fetch result)"| API
    API -->|"Read job, return result + previews, delete from RAM"| STORE
```

---

## 7. Component Communication

- **Frontend ↔ Backend (`/api/v1`):**
  - During development, Vite (`127.0.0.1:5173`) proxies `/api/v1` requests to FastAPI (`127.0.0.1:8000`). In Docker/production, FastAPI serves `frontend/dist` directly on port `8000` so everything stays same-origin.
  - Before uploading, `frontend/src/services/api.ts` calls `GET /api/v1/health` (to confirm OCR and caption model readiness and supported languages) and `POST /api/v1/session` (to obtain the signed session cookie).
  - Uploads are sent via `FormData` to `POST /api/v1/scans`, returning HTTP `202` with `{scan_id, status, stage}`.
  - `useScan` polls `GET /api/v1/scans/{scan_id}` until `status` becomes `completed` or `failed`. Once delivered, the backend immediately calls `store.delete(scan_id, owner)` so no document data remains in memory.
  - A synchronous adapter endpoint (`POST /api/v1/extract`) also exists for single-file programmatic extraction, waiting up to 300 seconds over the same worker queue before deleting the job.
- **Pipeline ↔ Services & Extractors:**
  - `pipeline.py` orchestrates `imaging.py` -> `ocr.py` -> `extractors/field_extractor.py` -> `services/field_recovery.py` / `mrz_recovery.py` -> `services/output.py`, updating `job.stage` in place as each phase completes.
  - Coordinate transforms (`original_to_processed` and `processed_to_original` 3×3 homographies) are passed through so all bounding boxes match the corrected preview image.

---

## 8. Step-by-Step Execution Workflow

1. **Health & Session Check:** Client calls `GET /api/v1/health` and `POST /api/v1/session` to get a signed `doculens_session` cookie.
2. **Upload Validation:** `POST /api/v1/scans` reads `front` (and optional `back`) into memory up to `max_upload_mb` (32 MB), validates file magic bytes (`JPEG`, `PNG`, `WebP`, or `PDF`), splits 2-page PDFs into front/back pages via `pypdfium2` (rejecting >2 pages), and parses `ScanOptions` (`language`, `date_order`, per-side `rotation` and `corners`).
3. **Queuing (`queued`):** `ScanStore.create()` clears any previous scan for that session, enforces capacity limits, and submits `run_scan()` to the executor.
4. **Document Detection & Alignment (`detecting_document`, `correcting_alignment`):** Decodes images, applies EXIF and requested rotation, detects edges/folds or uses manual corners, straightens perspective, and checks blur/contrast/brightness.
5. **Text Reading (`reading_text`, `rereading_text`):** Runs PP-OCRv6 detection and recognition; if regions are small or low-confidence, performs measured enlargement and rereading within `zoom_recovery_seconds` (6.0s default).
6. **MRZ Checking (`checking_mrz`):** Detects TD1/TD2/TD3 MRZ rows, validates check digits, and runs multi-variant contrast rereading or Tesseract fallback if checksums fail (`mrz_recovery.py`).
7. **Field Matching & Recovery (`recovering_fields`, `validating_fields`):** Recognizes captions via `label_matcher` + `semantic_model`, pairs captions and values via `layout_graph` and `association_assignment`, runs targeted field recovery within `field_recovery_seconds` (5.0s default), and reconciles printed fields with validated MRZ data.
8. **Result Delivery & Cleanup (`preparing_results`, `completed`):** Formats `ScanResult` + Base64 JPEG previews (`original` / `corrected`), returns them on the next `GET /api/v1/scans/{scan_id}` poll, and deletes the job and buffers from memory immediately.

---

## 9. Installation and Setup Instructions

### Option A: Docker (Recommended Quick Start)

Requires Docker Desktop (2–3 GB free RAM recommended).

```bash
docker run -p 8000:8000 varshith6166/doculens:latest
```

Or build from the repository with `models/` populated:

```bash
git clone https://github.com/varshith125/doculens1.git
cd doculens1
docker compose up -d
```

### Option B: Local Development from Source (Windows PowerShell)

Requires **Python 3.12** (supported `>=3.11,<3.14`) and **Node.js 22**.

```powershell
git clone https://github.com/varshith125/doculens1.git
cd doculens1

# 1. Create virtual environment and install backend + dev dependencies
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".\backend[dev]"

# 2. Configure environment and download semantic caption model (~450 MB)
Copy-Item .env.example backend\.env
.\.venv\Scripts\python.exe scripts\setup_semantic_model.py

# 3. Build frontend assets
Push-Location frontend
npm.cmd ci
npm.cmd run build
Pop-Location
```

*(Optional: Place PP-OCRv6 medium/Arabic models in `models/` as documented in `models/README.md` and configure their paths in `backend\.env`; otherwise RapidOCR uses its default downloaded models.)*

---

## 10. How to Run the Project

- **Docker:** Open `http://localhost:8000` after starting the container. Stop with `Ctrl+C` or `docker compose down`.
- **Installed Local Build (Windows):**
  ```powershell
  .\start.ps1
  ```
  Then open `http://127.0.0.1:8000`.
- **Frontend + Backend Development Mode (two terminals):**
  - Terminal 1 (backend): `cd backend; ..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000`
  - Terminal 2 (frontend dev server): `cd frontend; npm.cmd run dev` (open `http://127.0.0.1:5173`)

---

## 11. Actual Inputs and Outputs

### Input

- **Files:** Multipart form upload (`front` required, `back` optional) in `JPEG`, `PNG`, `WebP`, or `PDF` (1–2 pages, max 32 MB per side, max 40 MP original / 16 MP working size).
- **Options (`options` JSON form field):**
  ```json
  {
    "front": { "rotation": 0, "corners": null },
    "back": { "rotation": 0, "corners": null },
    "language": "latin",
    "date_order": "dmy"
  }
  ```

### Output

`GET /api/v1/scans/{scan_id}` returns `JobResponse` containing `result` (`ScanResult`) and `previews` (`[{side, variant, jpeg_base64}]`). From the repository's specimen fixture (`backend/tests/fixtures/specimen-000-fields.json`), extracted passport field values follow this structure:

```json
{
  "document_number": "AZ0177167",
  "surname": "Lindqvist",
  "given_names": "Hugo",
  "nationality": "Canadian",
  "date_of_birth": "1970-02-23",
  "sex": "F",
  "place_of_birth": "Stonebridge",
  "date_of_issue": "2021-02-28",
  "date_of_expiry": "2031-02-27",
  "issuing_authority": "Ministry of Specimens"
}
```

In the full API response, each field in `result.fields` includes `value`, `status` (`validated`, `detected`, `uncertain`, `conflicting`, `not_detected`), `confidence`, `source`, `selection_basis`, `bounding_box`, `reason`, and `evidence[]`, alongside `mrz`, `images`, `ocr_lines`, `unassigned_text`, `missing_fields`, `guidance`, `warnings`, and `timings_ms`.

---

## 12. Error Handling and Important Implementation Details

- **Explicit HTTP Error Codes:**
  - `401`: Missing or expired `doculens_session` cookie.
  - `413`: Upload exceeds `max_upload_mb` (32 MB).
  - `415`: Invalid file signature (not JPEG, PNG, WebP, or PDF).
  - `422`: Invalid `ScanOptions`, unsupported OCR language, >2-page PDF, or unreadable document in `/extract`.
  - `429`: `ScanStore` active scan capacity (`max_active_scans=8`) or preview memory cap (`max_storage_mb=160` MB) reached.
  - `503` / `504`: OCR engine not ready, or synchronous `/extract` timeout (300s).
- **No Disk Spooling:** `MultiPartParser.spool_max_size` is raised above the maximum upload size so Starlette keeps uploaded identity files in RAM rather than spooling temp files to disk. The Docker setup mounts the container filesystem as `read_only: true` with only `/tmp` as `tmpfs`.
- **No Silent Fabrication:** If printed text and MRZ disagree, DocuLens preserves both pieces of evidence and sets `status="conflicting"`; if a field cannot be read reliably, it marks uncertainty instead of guessing missing characters.

---

## 13. Testing Information

*(Note: Tests in `doculens1` were inspected in the cloned repository; they were not executed locally in this documentation task because the full OCR/semantic model weights and Node test environment were not provisioned in this workspace.)*

- **Automated Test Suites Present in Repository:**
  - **Backend (`backend/tests/`):** 56 test files containing **552 `def test_` functions** (using `pytest` and `httpx`), covering API endpoints (`test_api.py`), adaptive page preparation, image cropping/homographies, MRZ parsing and recovery, bilingual/multilingual caption matching, date rules, privacy/memory cleanup (`test_scan_privacy_speed.py`), and OCR integration tests (`@pytest.mark.integration`).
  - **Frontend (`frontend/src/test/`):** 19 test files containing **91 test cases** (`it(...)` / `test(...)` using Vitest and Testing Library), covering API health checks, document viewer, crop/results UI, review state, and PDF/Excel export.
  - **Functional & Evaluation Scripts (`scripts/` & `testing-reports/`):** `scripts/functional_tests.py`, `scripts/evaluate_accuracy.py`, `scripts/benchmark_scan_speed.py`, and four reproducible Jupyter notebooks (`testing-reports/01_unit_tests.ipynb` through `04_real_documents.ipynb`).
- **Commands to Run Verification Locally:**
  ```powershell
  cd backend; ..\.venv\Scripts\python.exe -m pytest -q
  cd frontend; npm.cmd test; npm.cmd run lint; npm.cmd run build
  ```
- **Repository-Reported Metrics (from `testing-reports/README.md`, recorded 12 November 2026):** The repository's saved report notebooks document `752` unit tests (`665` backend + `87` frontend parametrized items), `23/23` functional checks, `99.7%` field accuracy on 24 generated passports across 8 photo conditions, and `80%` field accuracy on 16 real-world sample images.

---

## 14. Future Improvements

- Support optional GPU / DirectML ONNX Runtime execution providers to reduce scan latency on supported hardware beyond single-worker CPU inference.
- Add configurable multi-worker / distributed job queues for multi-user or high-concurrency deployments (currently intentionally bounded to a single-process in-memory `ScanStore`).
- Expand language-specific OCR recognition packs beyond Latin and Arabic.
- Add automated calibration of visual localization confidence scores (`ImageResult.processing_confidence` is currently `null` because scores are heuristic rankings rather than calibrated probabilities).
