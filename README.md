# ClaimSense

ClaimSense is a learning/demo project that processes fictional motor-insurance claims. It combines document extraction with OpenAI, policy-clause retrieval, deterministic claim rules, fraud signals, LangGraph orchestration, and human review.

> **Prototype notice:** The policy wording and sample identities are fictional. This project is not an insurance system or a real policy-adjudication tool.

## What it does

1. Extracts structured data from a claim form, surveyor report, and optional police FIR.
2. Checks policy validity and vehicle details against SQLite reference data.
3. Retrieves relevant clauses from `data/policy_wording.md` and asks an LLM for a structured coverage assessment.
4. Calculates depreciation, deductibles, and payable amounts with Python rules.
5. Compares documents for inconsistencies and calculates fraud-risk signals.
6. Routes claims for automatic approval, adjuster review, or SIU review.
7. Pauses the LangGraph run for a human decision when required, then writes a customer letter.

## Current architecture

```text
Streamlit portal
       |
       v
FastAPI (localhost:8000)
       |
       +--> local PDF storage: data/uploads/<claim_id>/
       +--> SQLite: data/claims.db
       +--> LangGraph SQLite checkpoints: data/checkpoints.db
       |
       v
Synchronous claim graph
  intake -> policy_check -> coverage_check? -> assess_amount?
         -> fraud_check -> route_claim -> human_review? -> finalize
```

 The LangGraph SQLite checkpointer stores graph state so a claim paused for human review can be resumed locally.

The policy embedding index is cached in `data/policy_index.json` and rebuilt when the policy wording or embedding model changes.

## Project layout

| Path | Purpose |
| --- | --- |
| `app/api.py` | FastAPI endpoints for claim submission, status, and review |
| `app/graph.py` | LangGraph state, nodes, routing, and SQLite checkpointer |
| `app/service.py` | Runs or resumes the graph; shared by API, CLI, and evaluations |
| `app/intake.py` | Reads PDFs and extracts typed document fields |
| `app/judgments.py` | Coverage, consistency, and customer-letter prompts |
| `app/policy_rag.py` | Policy clause parsing, embedding, and retrieval |
| `app/rules.py` | Deterministic policy, amount, fraud-score, and routing rules |
| `app/llm.py` | OpenAI Responses API and embedding calls, usage accounting, LangSmith wrapper |
| `app/db.py` | SQLite schema and database access |
| `app/schemas.py` | Pydantic input/output models |
| `app/config.py` | Models, prices, paths, and business thresholds |
| `ui/portal.py` | Streamlit claimant, adjuster, SIU, and dashboard views |
| `scripts/generate_data.py` | Generates fictional policies, sample PDFs, and evaluation labels |
| `scripts/process_claim.py` | Runs sample claims from the terminal |
| `scripts/review_claim.py` | Resumes a paused claim from the terminal |
| `evals/run_evals.py` | Runs the labelled-claim evaluation |

## Requirements and local setup

Use Python 3.12 and PowerShell from the repository root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `OPENAI_API_KEY` in `.env` before processing claims. The default models are `gpt-4.1-mini` and `text-embedding-3-small`; override them with `OPENAI_MODEL` and `EMBEDDING_MODEL`. `USD_TO_INR` controls the configured USD-to-INR conversion used by usage reporting.

### LangSmith tracing

`app/llm.py` wraps the OpenAI client with LangSmith's `wrap_openai`. To enable traces, set `LANGSMITH_TRACING=true`, `LANGSMITH_API_KEY`, and `LANGSMITH_PROJECT` in `.env`. The traces can contain the actual prompts, extracted claim data, and PDF content sent to the model. Enable tracing on real claims only when your data-handling requirements allow it; otherwise set `LANGSMITH_TRACING=false`.

## Generate sample data

Sample data is fictional and can be generated without an OpenAI key:

```powershell
python -m scripts.generate_data
```

**This command is destructive.** It deletes and recreates `data/claims.db`, `data/checkpoints.db`, and `data/sample_claims/`, and rewrites the evaluation-label file. Back up any local data you want to keep before running it.

## Run the application

Start the API in one terminal:

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn app.api:app --reload
```

The API is available at `http://localhost:8000`; interactive API documentation is at `http://localhost:8000/docs`.

Start the Streamlit portal in a second terminal:

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run ui/portal.py
```

The portal expects the API at `http://localhost:8000`. Set `API_URL` to override it.

## API endpoints

| Method and path | Description |
| --- | --- |
| `GET /health` | API health and configured model |
| `POST /claims` | Submit claim-form and survey-report PDFs; FIR is optional |
| `GET /claims/samples` | List generated sample claim IDs |
| `POST /claims/sample/{claim_id}` | Process a generated sample claim |
| `GET /claims?status=PENDING_ADJUSTER` | List claims, optionally filtered by status |
| `GET /claims/{claim_id}` | Retrieve a claim and its audit trail |
| `POST /claims/{claim_id}/review` | Submit an adjuster/SIU decision and resume the graph |

Review request example:

```json
{
  "decision": "APPROVE",
  "reviewer": "Asha Verma (Adjuster)",
  "approved_amount": 90000,
  "notes": ""
}
```

`decision` must be `APPROVE` or `REJECT`. Notes are required when the reviewer overrides the AI recommendation. An approval amount cannot exceed the policy IDV.

## Command-line processing

Process one sample claim, several claims, or all generated samples:

```powershell
python -m scripts.process_claim CLM-1001
python -m scripts.process_claim CLM-1001 CLM-1014
python -m scripts.process_claim --all
```

Resume a claim that is waiting for review:

```powershell
python -m scripts.review_claim CLM-1008 APPROVE 90000 "Asha Verma (Adjuster)"
python -m scripts.review_claim CLM-1014 REJECT 0 "Asha Verma (Adjuster)" "Reason for the decision"
```

## Evaluation

Run the evaluation against the 20 generated sample claims:

```powershell
python -m evals.run_evals
```

This calls the configured OpenAI models, so it requires a valid API key and incurs API usage. It reports route/recommendation accuracy, fraud precision and recall, payable-amount accuracy, cost, and latency. Per-claim results are written under `evals/results_*.csv`.

The label file is named `data/eval_labels.json`, but its contents are CSV and the evaluation runner reads it with Python's `csv` module.

## Data and privacy

- `data/claims.db` stores policies, garages, prior claims, claim records, and audit events.
- `data/checkpoints.db` stores LangGraph checkpoints.
- `data/uploads/` stores uploaded PDFs locally.
- Claim PDFs and extracted details can contain personal information. The API and portal currently have no authentication or authorization; the portal's role selector is only a UI choice. Do not expose this demo publicly or use it with real claims without adding appropriate access controls, secure storage, and retention controls.
- When LangSmith tracing is enabled, prompt and model-call data is sent to the configured LangSmith workspace.

## Current limitations

- Claim submission and human-review resumption are synchronous API operations; long-running requests can time out.
- Upload validation checks the filename extension, but does not enforce a file-size limit or verify the PDF content.
- Storage and graph checkpoints use local filesystem/SQLite paths, so this setup is not suitable for multiple API or worker instances.
- The project has no automated test suite in the repository. `evals/run_evals.py` is an LLM evaluation, not a unit-test substitute.
