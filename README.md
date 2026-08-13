# Tbilisi MEP Electrical Jobs

A local FastAPI web application that collects, classifies, deduplicates, and ranks public Georgian electrical-engineering vacancies. MEP electrical roles receive the highest ranking; Solar/PV remains available as a separate secondary category.

## Start on Windows

Open PowerShell in this folder and run:

```powershell
.\run.ps1
```

The first run creates `.venv`, installs dependencies, creates the SQLite database, and starts the site at **http://127.0.0.1:8000**.

Manual setup:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Run tests:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## How it works

- SQLite retains every discovered vacancy and its source links.
- Title terms receive more weight than description terms.
- MEP plus electrical signals receive a ranking bonus.
- Duplicates are detected using normalized URLs and normalized title/company/location fingerprints.
- Updates run in a background thread; one failed collector does not stop the others.
- Listings are never deleted because a source temporarily fails.
- Only real vacancies collected from enabled hiring websites are stored and displayed.

Edit keyword weights in `config/keywords.yaml`. The database is stored at `data/jobs.db`.

See `SOURCE_SUPPORT.md` for source-policy and implementation status.
