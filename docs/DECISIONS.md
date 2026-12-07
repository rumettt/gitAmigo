# Architectural decisions

## Confirmed direction

| Decision | Direction | Current implementation |
| --- | --- | --- |
| Product | Windows-first local browser application | Not present |
| Frontend | React, TypeScript, Vite | Not present |
| Backend | Python, FastAPI | Not present |
| Generation | Reuse existing Python engine and preserve behavior | CLI in `github-activity-generator-main/contribute.py` |
| History | SQLite | Not present |
| Background work | In-process jobs | Not present |
| Distribution | Bundled Windows application | Not present |

These are confirmed target directions, not shipped components.

## Unresolved

- Which generation settings and validation rules should the browser expose?
- Should remote push be available in the UI, and what explicit confirmation should precede it?
- What job states, progress granularity, cancellation behavior, and restart recovery are required?
- Where should SQLite data and generated repositories live, and what retention/deletion controls should exist?
- Which loopback host/port and local API protection model should be used?
- Which Windows packaging technology, supported Windows versions, and Git distribution strategy should be used?
- How should upgrades/uninstallation treat history and generated repositories?
- Which frontend/backend test tools and CI checks should be adopted?

Record a decision here when explicitly agreed. Do not present proposals as confirmed decisions.
