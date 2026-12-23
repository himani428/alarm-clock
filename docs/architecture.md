# Architecture
- `core.py`: model, parsing, scheduling rules, JSON store. No terminal code.
- `cli.py`: Typer commands, Rich output, ringing loop.

**Decisions:** each alarm stores its next instant in UTC, which covers restarts and duplicates. Snooze is stored separately so it never shifts the weekly schedule. A lock file serialises writes; `os.replace` makes them atomic. The runner polls once a second (sleeping, not busy), so clock changes are noticed. Dataclasses replace Pydantic: the model is small. Two modules replace a deeper tree.

**Failures:** corrupt JSON or a held lock stops with a message; no audio leaves the visual alert and terminal bell.
