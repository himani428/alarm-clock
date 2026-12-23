# Requirements
**Functional:** set (24h/12h, label, weekdays), list, show, edit, enable, disable, delete (confirmed), foreground runner with ring, snooze (default 5 min) and dismiss.
**Non-functional:** no database or web; atomic JSON storage; testable time logic; readable monochrome output; Linux, macOS, Windows.
**Edge cases:** invalid input, midnight, DST gap/overlap, restart, missed alarm, duplicate firing, corrupt file, concurrent commands.
**Excluded:** daemon/OS service, custom sounds, interactive menu, per-alarm time zones.
**Acceptance:** alarms persist; each occurrence is resolved once; over 10 minutes late is reported as missed; unanswered alarms stay pending; a corrupt file is never overwritten.
