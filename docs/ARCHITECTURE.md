# Architecture

## Current state (verified)

The application source is in `github-activity-generator-main/`. It is currently a Python CLI, not a browser application. `contribute.py` contains argument parsing, validation, orchestration, filesystem handling, and Git operations. `main()` checks Git and identity, derives a new target directory, rejects an existing target, acquires an advisory per-path lock, initializes branch `main`, appends dated lines to `README.md`, and creates commits. With a remote URL, it configures `origin` and pushes `main`.

Git subprocesses use argument arrays and explicit working directories. Both author and committer dates are set. Some failures before a commit trigger cleanup; later failures preserve and report the local repository. The CLI is synchronous and communicates with process exit, stdout, and stderr. `test_contribute.py` uses `unittest`. The inspected project has no frontend, HTTP API, database, job service, or application packaging configuration.

## Intended architecture (planned)

- **Frontend:** React + TypeScript + Vite, served to the local browser.
- **Backend:** Python + FastAPI on the local machine; it owns validation, orchestration, and local resource access.
- **Generation engine:** Reuse the existing Python behavior through a callable service boundary; do not rebuild its Git/date generation logic as part of the UI.
- **Jobs:** In-process background jobs with observable progress and terminal states. Restart recovery and cancellation semantics are unresolved.
- **History:** SQLite for generation records and outcomes.
- **Distribution:** Windows-first bundled application that starts the local backend and frontend. Packaging/runtime details are unresolved.

The frontend should use the local API rather than invoke the CLI or Git directly. The backend should expose structured inputs, progress, and outcomes instead of requiring the frontend to parse CLI text. These are target constraints, not existing features.
