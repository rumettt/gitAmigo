# Implementation plan

Milestones are ordered; acceptance criteria describe outcomes, not existing functionality.

## 1. Engine boundary

- **Status: complete (2026-12-06).** Added the `gitamigo_service` package with explicit configuration, structured results/progress, typed failures, validation, Git, locking, filesystem, and generation orchestration modules. `contribute.py` now parses CLI arguments and adapts them to the service, passing the current working directory as `output_directory`. The service accepts a caller-supplied destination and has no CLI, terminal, or current-working-directory dependency. Progress callback exceptions are logged by exception type only, with no exception message or traceback, and cannot interrupt generation. CLI remote push continues through the same Git commands.
- **Behavior decisions:** Frequency is the independent probability of generating commits on each eligible day: draw uniformly from 0–99 and select the day when the draw is less than the configured frequency. Thus 0 never selects a day, 20/50/80 select each day with those probabilities, and 100 always selects it. This intentionally corrects the original 0–100 off-by-one behavior. Negative `days_before` and `days_after` CLI inputs retain the original `SystemExit` messages and process exit code 1; service validation remains typed and independent of CLI behavior.
- **Verification:** After the Phase 1 review fixes, `python -m unittest discover -v` passed (28 tests, including deterministic frequency boundaries at 0, 80, and 100, independent daily draws, and separate negative-day CLI exit/message regressions); `python contribute.py --help` exited 0; in-memory Python compilation and `git diff --check` passed. Python 3.8–3.11 compatibility was not verified in this environment.
- **Remaining scope:** API endpoints, jobs, history, frontend, and packaging remain future milestones.

- Inventory and preserve current CLI behavior and safety semantics.
- Define a callable generation service with structured result/error reporting and a progress contract.
- Keep the CLI working through the service; avoid changing defaults or generation semantics without an explicit decision.
- **Accept when:** existing CLI tests pass, service behavior is covered, and failures still preserve or clean repositories according to the intended policy.

## 2. FastAPI and in-process jobs

- Add validated API models and endpoints to start a generation, inspect a job, and obtain progress/results.
- Keep Git and filesystem work in the backend; isolate and validate output paths.
- Define job state transitions, exception handling, and shutdown behavior.
- **Accept when:** API tests cover valid/invalid requests, progress and terminal states, failures, and concurrent requests without blocking the API event loop.

## 3. SQLite history

- Persist generation inputs, timestamps, status, output path, and useful error/result metadata.
- Define schema versioning and behavior when the database is unavailable or corrupt.
- **Accept when:** history survives backend restart and database operations are tested with temporary databases.

## 4. React + TypeScript + Vite frontend

- Implement the local generation flow, progress display, result/error handling, and history view against the API.
- **Accept when:** TypeScript/build checks pass and UI tests cover form validation, API states, and history rendering.

## 5. Windows-first bundling

- Bundle and launch the frontend and Python backend as a local application; document runtime dependencies and data locations.
- Define loopback binding, startup readiness, browser launch, shutdown, and upgrade behavior.
- **Accept when:** a clean Windows environment can install or launch the bundle, use generation/history end-to-end, and leave user data intact on update/uninstall.

## Cross-cutting gates

- Before implementation, investigate source and Git status, propose a scoped plan, and obtain approval unless the work is already explicitly authorized.
- Do not install dependencies, change engine semantics, or perform destructive Git operations without authorization.
- For each milestone, run relevant tests, review the diff, and report exact commands and outcomes. Do not claim unrun checks.
