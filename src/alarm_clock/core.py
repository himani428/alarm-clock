import json
import os
import re
import tempfile
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, time, timedelta, tzinfo
from pathlib import Path

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
GRACE = timedelta(minutes=10)


class AlarmError(Exception):
    pass


def parse_time(text: str) -> str:
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s*([ap]m)?", text.strip().lower())
    if not m or (m[2] is None and m[3] is None):
        raise AlarmError(f"Invalid time '{text}'. Try 07:30 or 7:30pm.")
    hour, minute, half = int(m[1]), int(m[2] or 0), m[3]
    if minute > 59 or (half and not 1 <= hour <= 12) or hour > 23:
        raise AlarmError(f"Time out of range: '{text}'.")
    if half:
        hour = hour % 12 + (12 if half == "pm" else 0)
    return f"{hour:02}:{minute:02}"


def parse_days(text: str) -> list[int]:
    if not text.strip():
        return []
    names = [part.strip().lower() for part in text.split(",")]
    if any(name not in DAYS for name in names):
        raise AlarmError(f"Invalid days '{text}'. Use a list like mon,wed,fri.")
    return sorted({DAYS.index(name) for name in names})


def next_occurrence(
    at: str, days: list[int], after: datetime, tz: tzinfo | None = None
) -> datetime:
    """First matching wall-clock time strictly after `after` (tz None = system zone)."""
    start = after.astimezone(tz).date()
    for offset in range(9):
        day = start + timedelta(days=offset)
        if days and day.weekday() not in days:
            continue
        local = datetime.combine(day, time.fromisoformat(at), tzinfo=tz)
        instant = local.astimezone(UTC)
        if instant > after:
            return instant
    raise AlarmError("No upcoming occurrence.")


@dataclass
class Alarm:
    id: int
    at: str
    label: str = "Alarm"
    days: list[int] = field(default_factory=list)
    enabled: bool = True
    next_at: datetime | None = None
    snooze_at: datetime | None = None

    def due_at(self) -> datetime | None:
        times = [t for t in (self.next_at, self.snooze_at) if t]
        return min(times) if self.enabled and times else None

    def schedule(self, now: datetime, tz: tzinfo | None = None) -> None:
        self.enabled, self.snooze_at = True, None
        self.next_at = next_occurrence(self.at, self.days, now, tz)

    def disable(self) -> None:
        self.enabled, self.next_at, self.snooze_at = False, None, None

    def resolve(self, now: datetime, snooze: int = 0, tz: tzinfo | None = None) -> None:
        """Dismiss (snooze=0) or snooze the ringing occurrence."""
        self.snooze_at = now + timedelta(minutes=snooze) if snooze else None
        if self.next_at and self.next_at <= now:
            self.next_at = next_occurrence(self.at, self.days, now, tz) if self.days else None
        self.enabled = bool(self.next_at or self.snooze_at)


class Store:
    def __init__(self, path: Path):
        self.path = path

    def load(self) -> list[Alarm]:
        if not self.path.exists():
            return []
        try:
            alarms = []
            for raw in json.loads(self.path.read_text(encoding="utf-8")):
                for key in ("next_at", "snooze_at"):
                    if raw[key]:
                        raw[key] = datetime.fromisoformat(raw[key])
                        if raw[key].tzinfo is None:
                            raise ValueError("timestamp without zone")
                alarm = Alarm(**raw)
                parse_time(alarm.at)
                if not all(d in range(7) for d in alarm.days):
                    raise ValueError("bad weekday")
                alarms.append(alarm)
            return alarms
        except (OSError, ValueError, TypeError, KeyError, AlarmError) as exc:
            raise AlarmError(f"Cannot read {self.path}: {exc}. File left as is.") from exc

    def _save(self, alarms: list[Alarm]) -> None:
        data = [asdict(a) for a in alarms]
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(data, handle, indent=2, default=datetime.isoformat)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, self.path)
        finally:
            Path(tmp).unlink(missing_ok=True)

    @contextmanager
    def edit(self):
        """Locked read-modify-write; nothing is saved if the block raises."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lock = self.path.with_suffix(".lock")
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
        except FileExistsError as exc:
            msg = f"Storage is busy. Retry, or delete {lock} if no alarm is running."
            raise AlarmError(msg) from exc
        try:
            alarms = self.load()
            yield alarms
            self._save(alarms)
        finally:
            lock.unlink(missing_ok=True)


def find(alarms: list[Alarm], alarm_id: int) -> Alarm:
    for alarm in alarms:
        if alarm.id == alarm_id:
            return alarm
    raise AlarmError(f"No alarm with ID {alarm_id}.")
