# Testing

## Existing baseline

- `github-activity-generator-main/test_contribute.py` uses standard-library `unittest`. It covers Git command handling, filesystem safety and cleanup, preservation after failures, identity/URL validation, locking, commit-date semantics, frequency/date boundaries, and CLI arguments.
- `github-activity-generator-main/.github/workflows/build.yml` targets Python 3.8–3.11, installs Flake8, lints the two Python files, and runs `python -m unittest test_contribute`.
- Audit environment: Python 3.13.2 and Git 2.52.0.windows.1. `python -m unittest test_contribute` completed with **72 tests run, 2 skipped, OK**. `pytest` was unavailable. No coverage measurement was run.
- Tests use temporary directories and real Git operations, so they create temporary files/repositories even though they do not target project files by design. Check side effects before running under a strict read-only constraint.

## Future strategy (planned)

- Preserve and run CLI regression tests while extracting the engine boundary; add service tests for structured results, progress, and error mapping.
- Test FastAPI validation, job state transitions, concurrency, failures, and local-only behavior. Use fakes for slow/failure-prone Git cases where practical and focused integration tests against temporary repositories.
- Test SQLite schema creation/migration, persistence, and errors using temporary databases.
- Add frontend tests for form validation, API loading/error/progress states, and history; run TypeScript checks and the Vite production build.
- Add Windows packaging smoke and end-to-end checks for startup, browser/API connectivity, generation, persistence, shutdown, and user-data preservation.
- Report exact commands, environment, pass/fail/skip counts, and limits. Measure coverage before stating a percentage. Do not install dependencies without authorization.
