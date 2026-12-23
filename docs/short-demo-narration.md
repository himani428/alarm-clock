# Short demo (about 2–3 minutes)
**0:00, show `docs/requirements.md`.** "The brief was one line: a Python CLI alarm clock. So I first used AI to turn it into requirements, including what to leave out: no database, no daemon, no web."

**0:30, show `core.py`.** "Time rules and storage live here, with no terminal code. Each alarm stores its next instant in UTC, so a restart knows what is due. Snooze is stored separately, so it never moves the weekly schedule. Writes are locked and atomic."

**1:10, run** `alarm set 06:45 --repeat mon,fri --label Workday`, `alarm list`, `alarm set 25:00`. "Here is a recurring alarm, and a clear error for a bad time."

**1:40, run** `alarm set HH:MM` (one minute ahead), then `alarm run`. Press `s`, stop with Ctrl+C, run `alarm list`. "The snooze is saved, so it survives a restart." Run `alarm run` again and press `d` when it rings after five minutes (pause the recording).

**2:20, run** `pytest` and show `docs/code-review.md`. "Tests inject time, so none of them wait. Running the real app showed that a termination signal left a stale lock, which I fixed. It is still a foreground app, and I have not tested it on Windows or macOS."
