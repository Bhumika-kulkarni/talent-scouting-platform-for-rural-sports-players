# Talent scouting platform for rural sports players

A full-stack Python Flask + MySQL web application connecting rural athletes across villages and districts with verified coaches and talent scouts, featuring English, Kannada, and Hindi language support.

## Features

- **Homepage (`index.html`)**: Green, dark blue, and white responsive Bootstrap 5 UI with sports cards, About section, Contact section, and language switcher.
- **Player Portal**: Registration (Werkzeug password hashing, CSRF protection), secure login, athlete dashboard, edit profile, performance tracking, and tournament achievements.
- **Coach / Scout Portal**: Coach registration, secure login, scout dashboard, player search & filtering by sport/district/keyword, performance & achievement inspection, and shortlist management.
- **Multilingual UI**: Full **English**, **Kannada (ಕನ್ನಡ)**, and **Hindi (हिन्दी)** support persisted across sessions.

## Local Setup (Windows PowerShell)

1. Create and activate virtual environment (or run directly via `.\venv\Scripts\python.exe`):
   ```powershell
   .\venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and fill in your MySQL credentials (`MYSQL_USER`, `MYSQL_PASSWORD`, `SECRET_KEY`).
3. Initialize the `rural_sports_db` MySQL database:
   ```powershell
   .\venv\Scripts\python.exe init_db.py
   ```
4. Run the application:
   ```powershell
   .\venv\Scripts\python.exe app.py
   ```
5. Open `http://127.0.0.1:5000/` in your browser.

## GitHub & Render Deployment

- `.gitignore` excludes `.env`, `venv/`, and `__pycache__/` so secrets are never pushed to GitHub.
- `Procfile` (`web: gunicorn app:app`) and `render.yaml` are included for Render deployment.
- In Render Dashboard, create a **Web Service** from your GitHub repository, configure `SECRET_KEY`, `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, and `MYSQL_DB` pointing to your hosted MySQL database, and run `python init_db.py` once to initialize tables.
