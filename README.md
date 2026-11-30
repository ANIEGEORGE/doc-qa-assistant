# Doc QA Assistant

Ask questions about your PDFs and get answers with page-level sources. When the documents don't contain the answer, it says so.

**Stack:** FastAPI, PostgreSQL + pgvector, SQLAlchemy, Google Gemini, Docker.

## How it works

```mermaid
flowchart LR
  A[PDF upload] --> B[Extract text per page] --> C[Chunk: 300 chars, 60 overlap] --> D[Embed] --> E[(Postgres + pgvector)]
  Q[Question] --> F[Embed] --> G[Cosine search, top k] --> E
  G --> H{Top score >= MIN_SCORE?}
  H -- no --> I[I don't know]
  H -- yes --> J[Gemini answers from sources only] --> K[Answer + citations]
```

## Run it (Windows PowerShell)

You need Docker Desktop (running) and a Gemini API key.

```powershell
copy .env.example .env     # then put your key in .env
docker compose up --build
```

Open http://localhost:8000 (simple UI) or http://localhost:8000/docs (all endpoints).

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | /documents | Upload a PDF (max 10 MB) |
| GET | /documents | List documents |
| GET | /documents/{id}/chunks | Inspect chunks |
| DELETE | /documents/{id} | Delete a document and its chunks |
| GET | /search?q= | Retrieval only, with scores |
| GET | /ask?q= | Answer with sources |
| GET | /health, /version, /db-health | Status (no key needed) |

## Design choices

- **Two layers against made-up answers:** a score gate (`MIN_SCORE`) and a prompt that allows only the sources. A score gate alone can't reject questions that are on-topic but unanswered by the document. This does not guarantee correct answers, so the evaluation measures it.
- **Overload handling:** two tries on a 5xx error, then a fallback model. A 404 or 429 goes straight to the fallback.
- **Prompt injection:** the prompt tells the model to treat document text as data. This lowers the risk but doesn't remove it.
- **Access:** set `APP_API_KEY` to require an `X-API-Key` header.

## Evaluation

40 questions (28 answerable, 12 not) on a fictional 5-page PDF, `sample_docs/sample_scheme.pdf`.

1. Make sure it is the **only** uploaded document (delete others with `DELETE /documents/{id}`).
2. Upload it, then run `python eval/run_eval.py`. It waits 6 seconds between questions, so allow about 5 minutes.
3. Read `eval/results.md`, check failed answers by hand, and paste your numbers below.

The pass check is a simple keyword match. It can pass a wrong answer or fail a correct one, and it doesn't check citations. The sample document is small and clean, so results will not carry over to messy real PDFs.

### My results

| Metric | Result |
|---|---|
| Correct page in the top 3 sources | 28/28 |
| Answerable questions passing the keyword check | 28/28 |
| Unanswerable questions refused | 12/12 |

Run with `MIN_SCORE=0.55` on a small, fictional 5-page PDF. The score gate alone blocked 4 of the 12 unanswerable questions; the model refused the other 8. The lowest answerable top score (0.581) was below the highest unanswerable one (0.685), so no score cutoff separates them. The check is keyword-based and doesn't verify citations, so these results don't show accuracy on real-world documents.

### Choosing MIN_SCORE

Use the threshold table in `results.md`. Prefer a value that blocks no answerable question. Tuning and testing on the same 40 questions makes the result look better than it would on new questions.

## Tests

```powershell
pip install -r requirements-dev.txt
python -m pytest
```

API tests are skipped unless `TEST_DATABASE_URL` points to a **throwaway** pgvector database (they drop its tables):

```powershell
docker compose up -d db
docker compose exec db createdb -U docqa docqa_test
```

The database port is not exposed to your laptop. To run the API tests from Windows, add `ports: ["127.0.0.1:5433:5432"]` under `db` in `docker-compose.yml`, then:

```powershell
$env:TEST_DATABASE_URL="postgresql+psycopg://docqa:docqa-local-only@localhost:5433/docqa_test"
python -m pytest
```

## Deploy

You need a host that runs a Dockerfile (for example Render) and a Postgres database with the pgvector extension (for example Neon). Check their current free-plan limits and terms yourself.

1. Push this folder to GitHub. Confirm `.env` is **not** in the commit.
2. Create the database and copy its connection string. Change the start from `postgresql://` to `postgresql+psycopg://`.
3. Create a web service from your repo using the Dockerfile.
4. Set these environment variables on the host: `DATABASE_URL`, `GEMINI_API_KEY`, `GEMINI_CHAT_MODEL`, `GEMINI_FALLBACK_MODEL`, `MIN_SCORE`, `APP_API_KEY`.
5. Set the health check path to `/health`, deploy, and test upload and ask.

**Always set `APP_API_KEY` on a public server.** Without it, anyone can use your Gemini quota and delete documents. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(32))"`.

## Limitations

- One shared API key; no user accounts, and all users see all documents.
- No rate limiting.
- Scanned PDFs are not supported (no OCR).
- No database migrations or vector index; fine for small collections.
- Original PDF files are not stored.
- Don't upload private or company documents: text is sent to Google, and free-tier data terms may allow it to be used to improve their products. Check the current terms.
