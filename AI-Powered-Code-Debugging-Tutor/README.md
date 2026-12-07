# AI-Powered Code Debugging Tutor — basic Django app

This version lets students create accounts and private submissions, run Python/C/C++/Java code inside short-lived Docker containers, and request local AI tutoring through Ollama. Each account can save a learning goal, experience level, preferred hint style, previous tutor sessions, and feedback. Later tutor requests use that student's profile and recent history to personalize hints. Java code must declare `public class Main`; JavaScript can be saved but not run.

## Requirements

- Python 3.11 or newer
- Docker Desktop (or Docker Engine) running locally

## Setup (Windows PowerShell)

Open PowerShell in this project folder and run:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python manage.py migrate
docker pull python:3.12-slim
docker pull gcc:14
docker pull eclipse-temurin:21-jdk-noble
ollama pull qwen2.5-coder:3b

# Set this only if you want to use a different model already installed in Ollama.
$env:OLLAMA_MODEL = "qwen2.5-coder:3b"
python manage.py runserver
```

Docker and Ollama need internet for the first image/model downloads. Once downloaded, both can run locally offline. Keep Ollama running while using the tutor. Check installed models with `ollama list`; set `OLLAMA_MODEL` to the exact model name shown there. The default model is `qwen2.5-coder:3b`. Ollama runs on `http://127.0.0.1:11434` by default; override `OLLAMA_BASE_URL` if needed. `OLLAMA_NUM_CTX` defaults to 16,384 and can be lowered if the computer runs out of memory. The C and C++ options use GCC 14 (C17 and C++17); Java uses JDK 21.

On macOS/Linux, activate the environment with `source .venv/bin/activate` instead of the PowerShell activation command.

Open `http://127.0.0.1:8000/` and create an account with an email address. Sign in, then select **New submission** to save a title, language, code, structured test cases, and optional notes. On Python, C, C++, or Java submissions, choose **Run code** to run the program once per saved case and compare trimmed output with expected output. Without saved cases, it runs once with empty input and shows output without pass/fail. Each case has a 10-second limit, including compilation for C/C++/Java. For Java, submit a `Main` class with `public static void main(String[] args)`. For password reset locally, request a reset link and copy it from the terminal running Django; the development email backend prints messages there. The SQLite database is created as `db.sqlite3` in this folder.

On a submission detail page, set **Personalize your tutor** with your goal, current coding level, and preferred hint style, then choose **Get tutor hints**. By default, the app uses Ollama on this computer and does not call the OpenAI API. It stores your profile, parser notes, test outcomes, hint, and optional feedback in the app database. Future hints use the five most recent tutor sessions and five other submission summaries from that same signed-in account. The profile lasts until the student or administrator deletes the account/database; students can change their preferences at any time. If you set `OLLAMA_BASE_URL` to a remote server, code sent for analysis will be sent to that server.

## Debugging tutor graph

```mermaid
flowchart LR
    A[Student clicks Get tutor hints] --> B[Load this student's profile and recent sessions]
    B --> C[Code Parser]
    C -->|purpose, entry point, likely risks| D[Test Runner in Docker]
    D -->|saved cases and program output| E[Socratic Tutor via local Ollama]
    E -->|adapted hint| F[Show hint and request feedback]
    F --> G[Save tutor session and feedback]
    G -. used on next request .-> B
```

- **Load learner context:** reads only the signed-in student's saved preferences and the five most recent tutor sessions from their account.
- **Code Parser:** asks the local model to inspect source statically and summarize likely risks. It does not execute code.
- **Test Runner:** calls the existing Docker runner once per saved test case. Submitted code is still never run on the Django host.
- **Socratic Tutor:** uses the student's level, goal, preferred hint style, prior results, and feedback along with current parser/test results. It gives a guided prompt rather than a complete solution.
- **Save session:** records a code fingerprint, parser notes, test outcomes, hint, and optional feedback so a later request can adapt. It does not keep another copy of the source code.

If Docker cannot run a test, that infrastructure error is passed along so the tutor can point to the setup issue instead of guessing about the program.

## Code execution safety

Submitted code is passed as data into a fresh container and never evaluated by Django on the host. Each run disables networking, uses a read-only root filesystem and non-root user, drops Linux capabilities, sets `no-new-privileges`, and applies CPU, memory, process, temporary-storage, log, and wall-clock limits. A small executable temporary filesystem is enabled so C/C++ binaries can be built and run inside the container. Docker's Python SDK options support these container controls ([SDK documentation](https://docker-py.readthedocs.io/en/stable/containers.html)); Docker documents read-only root filesystems and network isolation as container controls ([Docker run documentation](https://docs.docker.com/engine/containers/run/)).

This is a beginner local prototype, not a hardened public code execution service. Do not expose it to public traffic. A deployed system should move execution to a separately isolated worker/VM, keep the Docker socket away from the public web process, rate-limit runs, and receive a security review.

## Project map

- `config/settings.py`: Django apps, middleware, templates, and local SQLite configuration.
- `config/urls.py`: maps signup, login, logout, password reset, submission, edit, delete, and admin pages.
- `tutor/models.py`: database models for student-owned submissions and their structured test cases.
- `tutor/forms.py`: submission fields, test case formset, and learner profile preferences.
- `tutor/views.py`: account creation and owner-filtered submission views and actions.
- `tutor/code_runner.py`: launches Python, C, C++, and Java cases in restricted Docker containers.
- `tutor/agents.py`: the LangGraph Code Parser → Test Runner → Socratic Tutor workflow using local Ollama.
- `tutor/migrations/`: creates the submission, account relationship, and structured test case tables.
- `templates/tutor/`: student-facing HTML pages.
- `static/tutor/styles.css` and `static/tutor/submissions.css`: responsive visual styling.
- `static/tutor/test_cases.js`: adds input/output rows to submission forms.
- `static/tutor/execution.css`: styles run controls and results.

## Staged plan

1. Connect a real email provider and deploy with a persistent production database.
2. Add JavaScript execution using a compatible isolated runtime image.
3. Deploy Ollama as a reachable private inference service and move code execution into a separately isolated worker before public launch.

This is a local learning scaffold. Before deployment, configure a private secret key, production settings, authentication, and database backups.
