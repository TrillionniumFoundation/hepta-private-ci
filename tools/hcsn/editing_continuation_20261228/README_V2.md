# Verified-byte session readback, version 2

Use `session_v2.LocalSession` for the current research interface. It inherits
the frozen v1 transition behavior and binds both implementations plus the
[v2 readback protocol](READBACK_V2.json) in its source identity.

Independent review found a time-of-check/time-of-use defect in v1 cold
readback: the marker and transition were hashed, then reopened for JSON
parsing. Replacing a file between these operations could make the parser use
bytes different from those whose identity had been verified. Version 2 parses
the verified byte buffers directly. The original `session.py`, `qualify.py`,
protocol and evidence remain unchanged.

The [fault controls](readback_checks_v2.py) replace a copied marker, transition
and state after the first marker read or after the first transition read. The
replacement has internally consistent hashes and the same declared model,
head, generation and cursor, but changes the state. Both attempts must reject
under the original trusted marker digest. The main live session is unchanged.
No extra neural forward is used in those controls; additional checkpoint
loads, validation and snapshot construction are counted.

Run the separate tiny qualification:

```bash
python -m tools.hcsn.editing_continuation_20261228.qualify_v2 \
  --output research/hcsn_continuation_20261228/editing/results/new_v2_run
```

The recorded `local_v2` run passes 56 checks: the original 54 finite-session
checks plus both read-replacement controls. The v1 0.1B run remains a v1
functional result; there was no additional v2 0.1B model run. Version 2 source
bindings are distinct, so an old v1 record is not silently relabelled or
automatically admitted as a v2 record.

The unchanged limits from [v1](README.md) still apply: one base-to-head
transition, caller-owned objects, identical body/encoder/profile, a trusted
expected identity, and local in-process adoption. Preparation/adoption
artifacts must remain externally immutable during those operations. This
repair is not a multi-file filesystem transaction, distributed fencing,
hardware migration or production authorization mechanism.

This filesystem interface is explicitly POSIX-specific (`O_NOFOLLOW`,
directory synchronization and hard-link publication). The recorded executions
are on Linux; Windows support and cross-platform recovery are not claimed.
