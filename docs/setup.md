# Detailed Windows setup (Python 3.12)

1. Install 64-bit Python 3.12 and ensure the Python launcher (`py`) is available.
2. Open PowerShell and change to the project directory.
3. Create and activate a virtual environment:

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   If activation is blocked for this session only:

   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\.venv\Scripts\Activate.ps1
   ```

4. Upgrade pip and install dependencies:

   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

5. Create the environment file:

   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```

6. Add your Groq API key to `GROQ_API_KEY`. Keep the key private. Confirm `GROQ_MODEL` is a model ID available to your Groq account. Keep `EMBEDDING_MODEL` at the default unless you intentionally change embedding dimensions/model.
7. Run tests:

   ```powershell
   pytest -q
   ```

8. Start the local server:

   ```powershell
   python run.py
   ```

9. Visit `http://127.0.0.1:5000`.

On first indexing, Sentence Transformers downloads the embedding model if it is not cached. Allow network access and enough disk space. ChromaDB and document metadata are stored below `instance/`; back up this directory if the local index matters.
