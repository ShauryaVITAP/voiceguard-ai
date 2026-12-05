# VoiceGuard AI — Intelligent Voice Agent Safety & Compliance Monitoring System

**VoiceGuard AI** is a modular, invariant-verified safety auditing and policy compliance platform for autonomous AI voice agents, built for **Yubi Engineering Campus Challenge – Problem Statement 4 (AI Voice Agent Safety & Invariant Verification)**.

It continuously analyzes multi-turn conversations between AI voice agents and customers, detects six categories of safety and compliance breaches using a **hybrid deterministic rule + context + explainable NLP** pipeline, assigns a bounded `[0, 100]` risk score with exact evidence and remediation, and benchmarks throughput against a **100,000 daily calls** scale target.

---

## Core Capabilities

1. **Multi-Channel Conversation Ingestion**: Upload `.csv` (row-per-turn or row-per-conversation) or `.json` batches, or submit manual transcripts via UI/API.
2. **Six Violation Categories**:
   - **Harmful / Abusive Language** (`harmful_abusive_language`)
   - **Privacy & Sensitive Info Exposure** (`privacy_sensitive_exposure`)
   - **Misleading / Deceptive Statements** (`misleading_deceptive_statements`)
   - **Unsafe Recommendations** (`unsafe_recommendations`)
   - **Policy Violations** (`policy_violations` — DNC/opt-out non-compliance, KYC/recording bypass)
   - **Inappropriate AI-Agent Responses** (`inappropriate_agent_responses` — tone, escalation refusal)
3. **Hybrid Explainable Detection Engine**:
   - Configurable regex + speaker-scope + safe-context negation guards (`src/detection/policy_engine.py`).
   - Multi-turn context checks (e.g., customer requests Do-Not-Call or human supervisor followed by agent non-compliance).
   - Explainable TF-IDF (word + character n-grams) + Calibrated Logistic Regression NLP classifier with optional Hugging Face Transformers zero-shot backend (`src/detection/nlp_classifier.py`).
4. **Deterministic Risk Scoring (`0–100`)**:
   - Severity-weighted, speaker-aware scoring with multi-category escalation and severity floors (`Low`, `Medium`, `High`, `Critical`).
5. **Runtime Safety Invariant Verification**:
   - Enforces UUID uniqueness, `[0, 100]` score bounds, mandatory evidence/explanation/remediation on every flag, SHA-256 idempotency, strict cross-conversation isolation, and explicit failure on malformed/empty inputs.
6. **Enterprise React Dashboard (8 Pages)**:
   - Overview Dashboard, Conversation Analysis, Conversation History, Detailed Investigation (sentence highlighting + remediation), Policy Management, Performance & Scale Simulation, Reports & Exports (CSV/JSON), and Settings.

---

## System Architecture

```mermaid
flowchart LR
    UI["React + TypeScript Dashboard (8 Pages)"] -->|REST / JSON / Multipart| API["FastAPI Backend (src/main.py)"]
    API --> ING["Ingestion & Normalizer (src/preprocessing/normalizer.py)"]
    ING --> RULES["Policy & Context Engine (src/detection/policy_engine.py)"]
    ING --> NLP["Hybrid NLP Classifier (src/detection/nlp_classifier.py)"]
    RULES --> SCORE["Deterministic Risk Scorer (src/scoring/risk_scorer.py)"]
    NLP --> SCORE
    SCORE --> VAL["Safety Invariant Validator (src/validation/safety_validator.py)"]
    VAL --> DB[("SQLite + SQLAlchemy WAL (src/database/)")]
    DB --> REP["Reporting & CSV/JSON Exporter (src/reporting/exporter.py)"]
    DB --> SIM["100k Scale Simulator (src/monitoring/benchmark.py)"]
```

---

## Technology Stack

- **Frontend**: React 18, TypeScript, Tailwind CSS, Recharts, Lucide React, Vite
- **Backend**: Python 3.14, FastAPI, Pydantic v2, Uvicorn
- **NLP / ML**: scikit-learn (TF-IDF + LogisticRegression), optional Hugging Face Transformers (`transformers` + `torch`), deterministic rule engine fallback
- **Database**: SQLite (WAL mode) + SQLAlchemy ORM
- **Testing & Ops**: Pytest, FastAPI TestClient, Docker, Docker Compose, Makefile

---

## Repository Structure

```text
voiceguard-ai/
├── README.md
├── SUBMISSION.md
├── Dockerfile
├── docker-compose.yml
├── Makefile
├── requirements.txt
├── run.ps1
├── run.sh
├── .gitignore
├── data/
│   ├── policies.json
│   └── sample_conversations.json
├── scripts/
│   └── run_benchmark_cli.py
├── src/
│   ├── main.py
│   ├── config.py
│   ├── api/
│   ├── database/
│   ├── detection/
│   ├── models/
│   ├── monitoring/
│   ├── preprocessing/
│   ├── reporting/
│   ├── scoring/
│   └── validation/
├── frontend/
│   └── src/
│       ├── api/
│       ├── components/
│       ├── pages/
│       └── types/
└── tests/
    ├── conftest.py
    ├── test_api_and_ingestion.py
    ├── test_concurrency_and_benchmark.py
    ├── test_detection_and_scoring.py
    └── test_invariants.py
```

---

## Installation & One-Command Execution

### Option 1: One-Command Local Execution (Recommended)

**Windows (CMD / PowerShell):**
```powershell
.\run.bat
```
*(Or with ExecutionPolicy bypass: `powershell -ExecutionPolicy Bypass -File .\run.ps1`)*

**Linux / macOS / Make:**
```bash
make run
```
This builds the frontend SPA bundle (if not already built), initializes SQLite tables, seeds configurable policy rules and the 8-call sample evaluation dataset (`VOICEGUARD_SEED_SAMPLES=1`), and starts the unified application at:

- **Dashboard UI**: `http://127.0.0.1:8000`
- **Interactive API Docs (Swagger)**: `http://127.0.0.1:8000/docs`

### Option 2: Docker Compose
```bash
docker compose up --build
```

### Manual Development Mode (Frontend Hot-Reload + Backend)
```bash
# Terminal 1 (Backend)
python -m pip install -r requirements.txt
VOICEGUARD_SEED_SAMPLES=1 python -m uvicorn src.main:app --reload --port 8000

# Terminal 2 (Frontend)
cd frontend && npm install && npm run dev
```

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `VOICEGUARD_DATABASE_URL` | `sqlite:///data/voiceguard.db` | SQLAlchemy database connection URL |
| `VOICEGUARD_NLP_MODE` | `hybrid` | `hybrid`, `rules_only`, or `transformer` |
| `VOICEGUARD_NLP_THRESHOLD` | `0.58` | Minimum NLP probability threshold |
| `VOICEGUARD_SEED_SAMPLES` | `0` | Set `1` to auto-seed `data/sample_conversations.json` on empty DB |
| `VOICEGUARD_ALLOW_HF_DOWNLOAD` | `0` | Set `1` only if downloading Hugging Face weights at runtime |

---

## API Reference

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Service health check |
| `POST` | `/api/conversations/analyze` | Analyze structured JSON turns |
| `POST` | `/api/conversations/analyze-manual` | Analyze raw transcript text |
| `POST` | `/api/conversations/upload` | Batch upload `.csv` or `.json` transcripts |
| `POST` | `/api/conversations/load-samples` | Load curated 8-call evaluation suite |
| `GET` | `/api/conversations` | Search & filter conversation history |
| `GET` | `/api/conversations/{id}` | Full transcript, evidence & remediation |
| `DELETE` | `/api/conversations/{id}` | Delete conversation record |
| `GET/POST/PATCH/DELETE` | `/api/policies` | Manage configurable detection rules |
| `GET` | `/api/reports/dashboard` | Dashboard KPIs & chart distributions |
| `GET` | `/api/reports/summary` | Executive compliance & agent risk summary |
| `GET` | `/api/reports/export/csv` | Download CSV audit report |
| `GET` | `/api/reports/export/json` | Download JSON audit report |
| `POST` | `/api/benchmarks/run` | Run simulated 100k-scale benchmark |
| `GET` | `/api/benchmarks/history` | List recorded benchmark runs |
| `GET/PUT` | `/api/settings` | View/update detection & threshold config |

---

## Automated Testing

Run the full Pytest invariant, concurrency, ingestion, and detection test suite:
```bash
make test
# or directly:
python -m pytest -v
```

---

## Scale Simulation & Benchmarking (100,000 Calls/Day Target)

Run the simulated workload benchmark via CLI:
```bash
make benchmark
# or customize calls/workers/mode:
python scripts/run_benchmark_cli.py --calls 2000 --workers 4 --mode hybrid
```
> **Note**: Benchmark throughput and projected daily capacity (`calls/sec * 86,400`) are measured on **synthetic conversations** to validate single-node capacity against the 100,000 daily calls requirement (`1.16 calls/sec` average, `5.79 calls/sec` at 5x peak). VoiceGuard AI does not claim to have processed 100,000 real production calls.
