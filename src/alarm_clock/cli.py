import os
import signal
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

import typer
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.table import Table

from .core import DAYS, GRACE, Alarm, AlarmError, Store, find, parse_days, parse_time

app = typer.Typer(help="A quiet, reliable terminal alarm clock.")
console = Console()


def store() -> Store:
    home = os.environ.get("ALARM_HOME") or typer.get_app_dir("alarm-clock")
    return Store(Path(home) / "alarms.json")


def now() -> datetime:
    return datetime.now(UTC)


def show_table(alarms: list[Alarm]) -> None:
    if not alarms:
        console.print('No alarms yet. Try: alarm set 07:30 --label "Morning"')
        return
    table = Table("ID", "Time", "Label", "Repeat", "Status", "Next", box=None)
    for a in alarms:
        due = a.due_at()
        table.add_row(
            str(a.id),
            a.at,
            escape(a.label),
            ",".join(DAYS[d] for d in a.days) or "once",
            "on" if a.enabled else "off",
            due.astimezone().strftime("%a %d %b %H:%M") if due else "-",
            style=None if a.enabled else "dim",
        )
    console.print(table)


@app.callback(invoke_without_command=True)
def home(ctx: typer.Context) -> None:
    if ctx.invoked_subcommand is None:
        console.print(Panel(datetime.now().strftime("%H:%M  ·  %A %d %B"), expand=False))
        show_table(store().load())


@app.command("set")
def set_alarm(at: str, label: str = "Alarm", repeat: str = "") -> None:
    """Create an alarm."""
    with store().edit() as alarms:
        new_id = max((a.id for a in alarms), default=0) + 1
        alarm = Alarm(new_id, parse_time(at), label, parse_days(repeat))
        alarm.schedule(now())
        alarms.append(alarm)
    console.print(f"Alarm {new_id} set. It rings only while 'alarm run' is open.")


@app.command("list")
def list_alarms() -> None:
    show_table(store().load())


@app.command()
def show(alarm_id: int) -> None:
    show_table([find(store().load(), alarm_id)])


@app.command()
def edit(
    alarm_id: int,
    at: str = typer.Option(None, "--time"),
    label: str = typer.Option(None),
    repeat: str = typer.Option(None, help='Use "" for one-time.'),
) -> None:
    with store().edit() as alarms:
        alarm = find(alarms, alarm_id)
        if label is not None:
            alarm.label = label
        if at is not None or repeat is not None:
            alarm.at = parse_time(at) if at is not None else alarm.at
            alarm.days = parse_days(repeat) if repeat is not None else alarm.days
            if alarm.enabled:
                alarm.schedule(now())
    console.print("Updated.")


@app.command()
def enable(alarm_id: int) -> None:
    with store().edit() as alarms:
        find(alarms, alarm_id).schedule(now())
    console.print("Enabled.")


@app.command()
def disable(alarm_id: int) -> None:
    with store().edit() as alarms:
        find(alarms, alarm_id).disable()
    console.print("Disabled.")


@app.command()
def delete(alarm_id: int, yes: bool = typer.Option(False, "--yes", "-y")) -> None:
    find(store().load(), alarm_id)
    if not yes:
        typer.confirm(f"Delete alarm {alarm_id}?", abort=True)
    with store().edit() as alarms:
        alarms.remove(find(alarms, alarm_id))
    console.print("Deleted.")


def interrupt(*_: object) -> None:
    raise KeyboardInterrupt


def beep(stop: threading.Event) -> None:
    while not stop.is_set():
        console.bell()
        stop.wait(2)


def ask(alarm: Alarm, minutes: int) -> int:
    """Ring until answered. Returns snooze minutes, or 0 to dismiss."""
    body = f"{alarm.at}  {escape(alarm.label)}"
    console.print(Panel(body, title="ALARM", border_style="bold white"))
    stop = threading.Event()
    threading.Thread(target=beep, args=(stop,), daemon=True).start()
    try:
        while True:
            choice = input(f"[s] snooze {minutes} min   [d] dismiss: ").strip().lower()
            if choice in ("s", "d"):
                return minutes if choice == "s" else 0
    finally:
        stop.set()


def tick(snooze: int) -> None:
    for alarm in store().load():
        due = alarm.due_at()
        if not due or due > now():
            continue
        missed = now() - due > GRACE
        if missed:
            when = due.astimezone().strftime("%a %H:%M")
            console.print(f"Missed: {escape(alarm.label)} ({when})")
        minutes = 0 if missed else ask(alarm, snooze)
        with store().edit() as alarms:
            current = next((a for a in alarms if a.id == alarm.id), None)
            # Skip if changed or removed from another terminal while ringing.
            if current and current.due_at() == due:
                current.resolve(now(), minutes)


@app.command()
def run(snooze: int = typer.Option(5, min=1, max=120)) -> None:
    """Watch for alarms. Ctrl+C to stop."""
    lock = store().path.with_name("runner.lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
    except FileExistsError:
        raise AlarmError(f"Already running? If not, delete {lock}.") from None
    for name in ("SIGTERM", "SIGHUP"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), interrupt)
    try:
        console.print("Watching. Ctrl+C to stop.", style="dim")
        while True:
            tick(snooze)
            time.sleep(1)
    except (KeyboardInterrupt, EOFError):
        console.print("\nStopped. Unanswered alarms stay pending.")
    finally:
        lock.unlink(missing_ok=True)


def main() -> None:
    try:
        app()
    except (AlarmError, OSError) as exc:
        console.print(f"Error: {exc}", markup=False)
        raise SystemExit(1) from None
