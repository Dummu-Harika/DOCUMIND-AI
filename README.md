# PDF RAG Chatbot – AI Document Intelligence Assistant

A local, single-user Flask application for uploading PDF files and asking questions grounded in their contents. PDF text is extracted page by page, split into overlapping chunks, embedded with Sentence Transformers, stored in persistent ChromaDB, retrieved by cosine distance, and passed to a configurable Groq chat model with source metadata.

## Features

- Multiple PDF uploads, drag-and-drop UI, 20 MB limit and PDF signature/MIME checks.
- Page-aware text extraction, overlapping chunks and persistent vector storage.
- Semantic retrieval with configurable top-k and optional cosine-distance threshold.
- Groq-powered answers with filename/page references and a no-context fallback.
- Document listing, per-document chat scope and deletion of associated vectors.
- Modular Flask Blueprints, environment configuration, logging and pytest suite.
- Safe frontend rendering via `textContent`; document excerpts are treated as untrusted prompt data.

## Technology

Python 3.12, Flask 3, Groq Python SDK, Sentence Transformers (`all-MiniLM-L6-v2`), ChromaDB, PyMuPDF, Bootstrap 5, vanilla JavaScript and pytest.

## Architecture

See [docs/architecture.md](docs/architecture.md) for indexing and question-answering flows, and [docs/setup.md](docs/setup.md) for detailed Windows setup.

## Folder structure

```text
pdf-rag-chatbot/
├── app/
│   ├── routes/              # HTTP endpoints / blueprints
│   ├── services/            # PDF, chunking, embedding, vector, retrieval, LLM, RAG
│   ├── utils/               # Upload validation and IDs
│   ├── templates/           # Single-page UI
│   └── static/              # CSS and JavaScript
├── docs/
├── tests/
├── instance/                # Runtime uploads, metadata and ChromaDB (gitignored)
├── .env.example
├── config.py
├── requirements.txt
└── run.py
```

## Windows installation (PowerShell)

```powershell
cd path\to\pdf-rag-chatbot
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

Add your Groq key to `GROQ_API_KEY` in `.env`; set `GROQ_MODEL` to a model currently enabled for your Groq account. Never commit `.env`. The embedding model is downloaded on first use and may require internet access and several hundred MB of disk space. PyTorch/Sentence Transformers installation can take time.

Start the server:

```powershell
python run.py
```

Open http://127.0.0.1:5000. The app binds to localhost only. Stop with Ctrl+C.

## How to use

1. Add a PDF using the upload panel or drag-and-drop area.
2. Wait for indexing to complete; the document appears in the left panel.
3. Choose a specific PDF in **Chat scope**, or leave **All indexed documents** selected.
4. Ask a question. Answers include source filename and page number where retrieved context was used.
5. Delete documents from the list when no longer needed; associated ChromaDB chunks are deleted too.

The current implementation extracts embedded PDF text. It does not perform OCR. A scanned/image-only PDF returns a clear no-extractable-text response and must be OCR-processed before upload.

## API documentation

All JSON errors use an `error` field. Upload uses multipart form data with field name `file`.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Web interface |
| POST | `/api/documents/upload` | Upload and index a PDF; `201` on success |
| GET | `/api/documents/` | List indexed document metadata |
| GET | `/api/documents/<document_id>` | Get one document; `404` if absent |
| DELETE | `/api/documents/<document_id>` | Delete metadata and vectors |
| POST | `/api/chat` | JSON `{ "question": "...", "document_id": "optional-id" }` |
| GET | `/api/health` | Basic process/configuration health |

Chat response: `{ "answer": "...", "sources": [{"document_id":"...","filename":"...","page_number":1,"distance":0.12}] }`.

## Configuration

See `.env.example`. `SIMILARITY_THRESHOLD` is optional and is a maximum Chroma cosine distance (lower is more similar). Leave it blank initially; tune it against representative documents and questions. `CHUNK_SIZE`, `CHUNK_OVERLAP`, and `TOP_K` are configurable. `MAX_UPLOAD_SIZE` is bytes; default is 20 MiB.

## Tests

```powershell
pytest -q
```

The suite uses fake embedding/vector/LLM services for API tests and a temporary ChromaDB collection for vector tests. It does not require a real Groq key. PDF tests use generated temporary PDFs. Tests involving optional heavy dependencies are skipped if PyMuPDF is unavailable; install all requirements for the full suite. The real Groq service is intentionally not called by tests.

## Troubleshooting

- **Missing Groq key:** set `GROQ_API_KEY` in `.env`, restart the app.
- **Invalid model ID / access:** check the model ID and account availability in Groq settings; set `GROQ_MODEL` accordingly.
- **Groq 429:** wait for rate limits to reset or review account limits.
- **Scanned PDF:** OCR is not included; convert it to a searchable PDF with an OCR tool before upload.
- **Embedding model download fails:** verify network access, disk space and model identifier; the model is cached by Sentence Transformers.
- **ChromaDB errors:** stop the app and back up `instance/` before attempting database repair. Do not delete the directory unless you accept losing the local index.
- **PowerShell activation blocked:** run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that PowerShell window, then activate the venv.

## Security and deployment limitations

This is intentionally a local single-user application, not a public multi-tenant service. Before public deployment, add authentication and authorization, per-user document ownership and collection/tenant isolation, CSRF protection for cookie-authenticated state-changing routes, HTTPS, secure secret management, rate limiting, malware scanning, stricter request/MIME handling, audit logging, retention controls, background job processing, resource quotas, production WSGI hosting, reverse-proxy limits, backups and monitoring. Add a durable transactional metadata database and transactional cleanup/reconciliation rather than relying on the local JSON registry. Never expose the Flask development server to the internet. Prompt-injection defenses are layered but cannot guarantee that an LLM will always ignore malicious document content; treat model output as untrusted.
