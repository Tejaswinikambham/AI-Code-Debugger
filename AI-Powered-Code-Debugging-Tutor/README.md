# AI-Powered Code Debugging Tutor

A local Django learning app for private code submissions, topic folders, isolated code runs, and a personalized tutor chat. LangGraph coordinates three tutor agents; every AI agent uses the local Ollama model. Docker is used only when the student explicitly clicks **Run code**.

## Features

- Student accounts and private submissions.
- Optional topic folders, each with multiple problems and one shared tutor conversation.
- Independent submissions keep their own chat.
- Python, C, C++, and Java execution in short-lived Docker containers. Java submissions should use `public class Main`.
- Run results are saved and supplied to the tutor only while they still match the current source and test cases.
- Saved learning profile, current chat, recent chats across submissions, and recent run outcomes help personalize responses.
- Dark/light theme and Indian local time display.

## Requirements

- Python 3.11 or newer.
- Docker Desktop for code execution.
- Ollama and a locally downloaded chat model for tutor chat.

Chat requires Ollama but does not require Docker. Docker is required only for **Run code**. Docker images and the Ollama model need internet for their first download; after download, local runs can work offline.

## Setup on Windows PowerShell

Open PowerShell in this project folder:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
ollama pull qwen2.5-coder:3b
python manage.py migrate
```

Start Docker Desktop before running code. Pull the runner images once:

```powershell
docker pull python:3.12-slim
docker pull gcc:14
docker pull eclipse-temurin:21-jdk-noble
```

Keep Ollama running while using chat. If you have a different model installed, set its exact name before starting Django:

```powershell
$env:OLLAMA_MODEL = "qwen2.5-coder:3b"
python manage.py runserver
```

The defaults are `OLLAMA_MODEL=qwen2.5-coder:3b`, `OLLAMA_BASE_URL=http://127.0.0.1:11434`, and `OLLAMA_NUM_CTX=16384`. You can lower the context size if Ollama runs out of memory. On macOS/Linux, activate the environment with `source .venv/bin/activate`.

Open `http://127.0.0.1:8000/` and create an account. Password-reset emails are printed in the Django terminal while the console email backend is configured.

## Organizing problems

From the workspace, create a topic folder such as **Python loops**. Create a submission and choose that folder in **Topic folder**. Or leave that field blank to keep the problem independent. Add more submissions to an existing folder from its page. Each folder has one shared chat; choose a problem in that folder before sending a message. Independent submissions have their own chat.

## Tutor workflow

```mermaid
flowchart LR
    A[Student question] --> B[Load folder or problem context]
    B --> C[Code Analyst: Ollama]
    C --> D[Learning Coach: Ollama]
    D --> E[Socratic Tutor: Ollama]
    E --> F[Save reply in folder or problem chat]
    G[Student clicks Run code] --> H[Restricted Docker runner]
    H --> I[Save latest results]
    I -. included in next tutor turn .-> B
```

- **Code Analyst** reads the selected problem, tests, and matching saved run results. It never executes source code.
- **Learning Coach** uses the profile and recent cross-submission history to tailor explanations without assuming mastery from a single message.
- **Socratic Tutor** responds to the student's actual question; it does not have to produce a forced hint format.
- All three agents call Ollama locally through `ChatOllama`. LangGraph coordinates the steps and passes state between them.
- The graph reads saved run results. Docker is not started by chat messages.

## Code execution safety

Student code is passed to a fresh Docker container and never executed by Django on the host. The runner disables networking, uses a read-only root filesystem and non-root user, drops Linux capabilities, applies CPU, memory, process, temporary-storage, log, and wall-clock limits, and removes the container after each run.

This is a local learning prototype, not a hardened public code execution service. Before public deployment, move execution to a separately isolated worker/VM, keep the Docker socket away from the public web process, add rate limits, configure production secrets and a persistent database, and review security.

## Main project files

- `tutor/models.py`: users' submissions, folders, profiles, saved run results, and chat messages.
- `tutor/views.py`: owner-checked submission/folder pages, saved runs, and chat endpoints.
- `tutor/agents.py`: Ollama-powered LangGraph workflow.
- `tutor/code_runner.py`: Docker execution for Python, C, C++, and Java.
- `tutor/forms.py`: submission, folder, profile, and test-case forms.
- `templates/tutor/`: workspace, folder, submission, and chat pages.
- `static/tutor/`: theme, form, folder, chat, and execution styling/scripts.
- `tutor/migrations/`: schema changes; apply them with `python manage.py migrate`.

## Configuration before deployment

The included settings are for local development (`DEBUG=True`, SQLite, and console email). Before deployment, use environment variables for the secret key and database, set `DEBUG=False`, configure allowed hosts, email through Brevo or another provider, and arrange persistent database storage and backups. Local Ollama is not automatically reachable by a hosted web app; deployment needs a private, reachable Ollama service or another approved inference host.
