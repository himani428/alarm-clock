# Alarm Clock
A monochrome Python CLI alarm clock: one-time and weekly alarms, snooze, JSON storage.

## Install
    python -m venv .venv
    source .venv/bin/activate      # Windows: .venv\Scripts\activate
    pip install -e ".[dev]"

## Use
    alarm set 06:45 --repeat mon,tue,wed,thu,fri --label "Workday"
    alarm                          # clock and overview
    alarm list
    alarm show 1
    alarm disable 1
    alarm enable 1
    alarm delete 1
    alarm edit 1 --time 7:15am
    alarm run --snooze 5           # must stay open to ring

## Design
```mermaid
flowchart LR
  CLI[cli.py: commands and runner] --> Core[core.py: rules and store] --> File[(alarms.json)]
```
Data lives in the OS app directory, or `ALARM_HOME` if set. More in `docs/`.

## Test
    pytest && ruff check . && ruff format --check .

## Limitations and next steps
- No background service; a sleeping computer does not wake. Over 10 minutes late counts as missed.
- Sound is the terminal bell, which may be muted.
- After a time zone change, each alarm's already scheduled instant is unchanged until it fires.
- A killed process can leave a lock file; the error names it.
- Next: OS service, richer audio, stale-lock detection, interactive menu.
