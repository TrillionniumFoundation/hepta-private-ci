# Pocket4 metadata A: final source static review

Only source was read; no probe, Pocket4 read, subprocess, fixture, or model was executed by this reviewer.

Source SHA256: `18a6c0d406bf03cc82b5432b3ae04f7ce89740a7d50a741fdc2215ef527fb7fa` (24505 bytes).

No blocking issue found in the three requested changes. `command_once` consumes stdout and stderr incrementally with one combined cap; reads at most one excess byte to detect overflow, refuses before retaining it, and never exports either raw stream. Both exact commands disable pagers; the system-command IPC allowance is explicit and the Python probe contains no direct socket call. Both commands have unique roles and are sequential; exceptional cleanup kills only its own process and does not advance to the next command.

The final limits use parent AS 128 MiB and child AS 128 MiB, covering the fork/preexec interval within the stated nominal 256 MiB envelope. Parent CPU 3 seconds and two direct children at 1 second form nominal 5-second partitions, with a separate observed CPU acceptance check. This is not a proof of cgroup or exact subsecond aggregate enforcement; the source explicitly marks actual cgroup values unverified. Child NPROC 1 is a descendant refusal mechanism for the ordinary uid-1000 execution contract; an inability to start internal workers must remain a recorded failure.

The added fstat-error close and redacted outer setup exception do not broaden read scope. HFX files are O_PATH metadata only, journal payload access is at most its first two bytes, configuration/proc values are projected through a whitelist, and current PID/config binding does not assert historical-failure attribution. Terminal success still needs the original durable exit 0, not merely an emitted RESULT.
