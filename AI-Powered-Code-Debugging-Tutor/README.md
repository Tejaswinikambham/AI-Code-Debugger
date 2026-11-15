# AI-Powered Code Debugging Tutor — basic Django app

This version lets students create an account, sign in, reset their password by email, and save, edit, and delete code submissions. New accounts require a unique email address. Students can save multiple structured input/expected-output test cases with each submission. Each student's history and detail pages are private to their account. **The app does not execute code, run tests, use Docker, call an AI model, or include LangGraph.**

## Requirements

- Python 3.11 or newer

## Setup (Windows PowerShell)

Open PowerShell in this project folder and run:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

On macOS/Linux, activate the environment with `source .venv/bin/activate` instead of the PowerShell activation command.

Open `http://127.0.0.1:8000/` and create an account with an email address. Sign in, then select **New submission** to save a title, language, code, structured test cases, and optional notes. Add more case rows with **Add case**. Your home page lists only your submissions; selecting one opens its details, where you can edit or delete it. Test cases are saved but not run. To test password reset locally, request a reset link and copy it from the terminal running Django; the development email backend prints messages there. The SQLite database is created as `db.sqlite3` in this folder.

## Project map

- `config/settings.py`: Django apps, middleware, templates, and local SQLite configuration.
- `config/urls.py`: maps signup, login, logout, password reset, submission, edit, delete, and admin pages.
- `tutor/models.py`: database models for student-owned submissions and their structured test cases.
- `tutor/forms.py`: submission fields, test case formset, and validation.
- `tutor/views.py`: account creation and owner-filtered submission views and actions.
- `tutor/migrations/`: creates the submission, account relationship, and structured test case tables.
- `templates/tutor/`: student-facing HTML pages.
- `static/tutor/styles.css` and `static/tutor/submissions.css`: responsive visual styling.
- `static/tutor/test_cases.js`: adds input/output rows to submission forms.

## Staged plan

1. Add email verification and connect a real email provider for deployment.
2. Design a separately isolated execution service before implementing code execution; never run submitted code inside Django.
3. Add a guided tutor workflow and AI hints after the data and safety boundaries are ready.

This is a local learning scaffold. Before deployment, configure a private secret key, production settings, authentication, and database backups.
