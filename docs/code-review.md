# Code review (self-review, AI assisted)
**Fixed:** SIGTERM skipped cleanup and left `runner.lock`; SIGTERM and SIGHUP now stop the runner cleanly.

**Checked:** failed transactions do not save; corrupt files are preserved; alarms changed during ringing are not overwritten; labels are escaped in output.

**Open:**
- SIGKILL or power loss can leave a lock file (delete it by hand).
- One unanswered alarm blocks others until answered; others over 10 minutes late are then reported missed.
- A large backward clock change delays recurring alarms until their stored instant.
- Not tested: Windows, macOS, audible output, interactive Ctrl+C, a type checker.

**Trade-offs:** foreground process over OS service; terminal bell over audio libraries; polling over event scheduling.
