# VoiceGuard AI — Submission Report

**Candidate:** Shaurya Yadav | **Institution:** VIT-AP University | **Roll Number:** 23BCE8115  
**Problem:** Problem 4 – AI Voice Agent Safety & Invariant Verification  
**GitHub Repository:** `<GITHUB_REPO_URL>` | **Target Commit Hash:** `<FINAL_COMMIT_HASH>`

## 1. Problem Definition
Autonomous voice agents in lending, collections, support, and healthcare can expose PII, solicit OTPs/CVVs, make deceptive promises, ignore Do-Not-Call (DNC) requests, or deliver abusive or unsafe advice. At a target scale of **100,000 daily calls** (~1.16 calls/s avg; ~5.80 calls/s at 5x peak), manual QA leaves compliance blind spots. Enterprises need a deterministic, explainable, invariant-verified auditing system with bounded scoring and strict failure safety.

## 2. Solution Approach & Use Case
**VoiceGuard AI** audits multi-turn transcripts (manual, CSV, or JSON) across six categories: harmful/abusive language, privacy/PII exposure, misleading statements, unsafe recommendations, policy violations, and inappropriate agent responses.  
**Use Case:** A financial collections/support compliance team routes call transcripts through VoiceGuard AI. When an agent requests an OTP or ignores a DNC opt-out, the engine highlights exact offending sentences, assigns a `Critical` (`>=75`) or `High` (`>=50`) score, recommends remediation, and exports CSV/JSON audit reports.

## 3. User Interface Design
Built with **React 18, TypeScript, Tailwind CSS, Recharts, and Lucide React**, the light-themed dashboard provides eight SQLite-backed pages:
- **Overview Dashboard**: KPIs, category bar chart, risk donut, daily trends, synthetic filter.
- **Conversation Analysis**: Manual input and batch CSV/JSON uploader.
- **Conversation History**: Search, risk/category/date filters, delete.
- **Detailed Investigation**: Transcript view with highlighted evidence and remediation.
- **Policy Management**: Live rule toggles, weights, regexes, safe-context exclusions.
- **Performance & Scale**: Simulated 100k-call benchmark runner and history chart.
- **Reports & Exports**: Compliance rate, top violations, agent risk table, CSV/JSON export.
- **Settings**: Runtime NLP mode and risk threshold configuration.

## 4. System Architecture & Technical Approach
FastAPI (`src/main.py`, `src/api/`) separates routes from domain modules:
- **Preprocessing (`src/preprocessing/`)**: NFKC normalization, speaker mapping, SHA-256 hashing.
- **Hybrid Detection (`src/detection/`)**: Configurable regex rules with safe-context negation guards (`"never ask for OTP"` is safe), multi-turn context checks (DNC/escalation follow-through), and an explainable TF-IDF + Logistic Regression classifier (`random_state=42`) with optional Hugging Face Transformers fallback.
- **Scoring & Validation (`src/scoring/`, `src/validation/`)**: Deterministic `[0, 100]` severity-weighted scorer and runtime invariant validator.
- **Persistence & Reporting (`src/database/`, `src/reporting/`)**: SQLAlchemy ORM on SQLite (WAL mode) with CSV/JSON exporters.

## 5. Invariants, Concurrency & Edge Conditions
Twenty `pytest` tests (`tests/`) verify all 10 invariants:
1. Canonical UUIDv4 per conversation.
2. Finite risk scores in `[0.0, 100.0]`.
3. Non-empty `evidence`, `explanation`, and `remediation` per flag.
4. Empty/malformed/oversized (`>200k` chars) inputs return HTTP 400/422, never marked safe.
5. Deterministic output for identical transcript and policy fingerprint.
6. `DatabaseOperationError` returns HTTP 500, never silent success.
7. Stateless per-request analyzer prevents cross-conversation leakage.
8. `(content_hash, policy_fingerprint)` idempotency returns cached analysis (`is_duplicate=true`).
9. SQLite WAL (`busy_timeout=30000`) + write lock handles concurrent threads safely.
10. Zero-turn payloads fail explicitly.

## 6. Empirical Benchmarks & Performance Metrics
Measured locally via `scripts/run_benchmark_cli.py` on **2,000 synthetic calls** (4 workers; simulated extrapolation, not 100k real calls):

| Mode | Throughput | Projected Daily | P50 / P95 / P99 (ms) | Peak / RSS (MB) | 100k Est. |
|---|---:|---:|---:|---:|---:|
| **Hybrid (Rules + NLP)** | 76.84 calls/s | 6,638,976 | 18.50 / 207.97 / 422.68 | 3.78 / 171.75 | 21.69 min |
| **Rules + Context Only** | 1,277.41 calls/s | 110,368,224 | 0.71 / 1.28 / 93.81 | 3.69 / 167.48 | 1.30 min |

Both exceed 100k/day requirements (`1.16/s` avg; `5.80/s` 5x peak). All 20 Pytest tests passed in `3.01s`.

## 7. Trade-Off Analysis & Scalability Limits
- **TF-IDF vs. Transformers**: TF-IDF runs offline in 18.5 ms median without GPU cost; transformers add latency and remain optional with fallback.
- **SQLite WAL vs. Distributed DB**: WAL suffices for single-node evaluation; multi-node scale requires PostgreSQL via `VOICEGUARD_DATABASE_URL` and Redis/Kafka worker queues.
- **Python GIL**: CPU-bound TF-IDF tokenization limits threads; multi-process Uvicorn workers bypass the GIL.

## 8. AI Assistance Audit Log
AI tools scaffolded FastAPI routes, React UI, and tests. Real debugging resolved:
1. **NLP Thread Contention**: Initial 2,000-call hybrid benchmark triggered `sklearn.utils.parallel` warnings (`63.73 calls/s`). Replaced `FeatureUnion.transform()` with lock-free `scipy.sparse.hstack` and `softmax`, reaching `76.84 calls/s` with zero warnings.
2. **Cold PyTorch Import Timeout**: `/api/settings` timed out (`>5s`) eagerly importing `transformers`/`torch`. Fixed by checking local Hugging Face cache metadata (`<1 ms`) lazily.
3. **TypeScript Build**: `tsc` caught unused `React` import in `App.tsx` and unused `setEndDate` in `ConversationHistory.tsx`; wired end-date input and rebuilt cleanly.
