# Sahaya AI

Sahaya AI is a local Streamlit application backed by a FastAPI service and
Ollama. Chat, assistant prompts, PDF extraction, summaries, and PDF question
answering run through the local backend. No paid API or hosted service is
required.

## Requirements

- Python 3.11 or newer
- Ollama
- The `llama3.2:3b` model

Install the Python dependencies from the project root:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Run each service independently

Keep each process in its own PowerShell terminal.

### 1. Ollama

Install Ollama, then download the model once:

```powershell
ollama pull llama3.2:3b
```

Ollama normally starts as a background service on Windows. If it is not
running, start it in a terminal:

```powershell
ollama serve
```

Its local API is expected at `http://localhost:11434`.

### 2. FastAPI backend

From the project root:

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

The API listens only on this computer. Interactive API documentation is at
`http://127.0.0.1:8000/docs`; ReDoc is at `http://127.0.0.1:8000/redoc`.

### 3. Streamlit frontend

In another terminal, from the project root:

```powershell
.\.venv\Scripts\Activate.ps1
python -m streamlit run app.py
```

Open the address printed by Streamlit, usually `http://localhost:8501`. The
frontend calls `http://127.0.0.1:8000` by default. To use a different backend
address, set `SAHAYA_API_URL` before starting Streamlit:

```powershell
$env:SAHAYA_API_URL = "http://127.0.0.1:8000"
python -m streamlit run app.py
```

## Local document handling

PDFs are sent only to the local backend. Extracted pages stay in temporary
backend memory, are removed when cleared, and expire after 30 minutes. The
backend accepts PDFs up to 20 MB, 500 pages, and 1,000,000 extracted text
characters. Restarting the backend clears temporary documents.

## Tests

Run the backend and PDF tests from the project root:

```powershell
python -m unittest discover -s tests -v
```
