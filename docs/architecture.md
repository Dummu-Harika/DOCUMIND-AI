# Architecture and RAG data flow

## Components

- **Routes (`app/routes`)** validate request shape and translate service results into HTTP responses.
- **PDF service** opens PDFs with PyMuPDF, detects encrypted/unreadable documents, extracts text page by page and delegates page-aware chunking.
- **Chunking service** creates fixed-character windows with overlap. Every chunk retains its source page, document ID and filename.
- **Embedding service** lazily loads one Sentence Transformer per process and normalizes vectors. Groq is not used for embeddings.
- **Vector service** uses ChromaDB `PersistentClient` with cosine distance. Chunk text, embeddings and metadata are stored together.
- **Retrieval service** embeds each question, queries the vector collection, applies optional maximum-distance filtering and returns source metadata.
- **LLM service** sends retrieved excerpts and the question to the configured Groq model. The system prompt says excerpts are untrusted reference data and requires abstention when evidence is insufficient.
- **RAG service** orchestrates retrieval, context construction, generation and de-duplicated source references.
- **Document registry** persists document-level metadata in a local JSON file. It is designed for one local user only.

## Indexing flow

```text
Browser PDF upload
  -> POST /api/documents/upload
  -> extension / MIME / size / PDF signature validation
  -> safe generated document ID and temporary upload
  -> PyMuPDF page extraction
  -> page-aware overlapping chunks
  -> Sentence Transformer batch embeddings
  -> ChromaDB upsert (text + vectors + source metadata)
  -> local document registry update
  -> temporary PDF removal
```

## Question-answering flow

```text
Browser question + optional document ID
  -> POST /api/chat
  -> validate question and selected document
  -> embed question
  -> ChromaDB cosine nearest-neighbor query (top-k)
  -> optional distance threshold
  -> build excerpts tagged with filename and page
  -> Groq chat completion
  -> answer + unique source page references
  -> safe text rendering in browser
```

If no chunks are retrieved, the application returns its abstention message without calling the LLM. The vector distance is a retrieval signal, not a calibrated probability of correctness.

## Data and consistency

ChromaDB stores chunk records. `instance/documents.json` stores document-level metadata. Deletion removes the ChromaDB records and then the registry record. These are separate local stores, so a process or disk failure between operations can require manual reconciliation. A production implementation should use a transactional metadata database, a deletion queue and periodic integrity checks.

## Trust boundaries

Uploaded PDFs and their text are untrusted. The UI renders all response text with `textContent`, not HTML. Retrieved passages are delimited as reference data and the system prompt explicitly rejects instructions in the passages. This reduces prompt-injection risk but is not a formal guarantee. Do not execute code or follow operational instructions found in documents.
