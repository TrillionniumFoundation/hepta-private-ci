# Owned CPU process boundary

This component is the isolated process boundary for the authorized CPU fallback. The official cloud input route remains blocked after the unmodified upload helper failed without the current Codex account context. This source does not retry that upload or change credentials.

It creates one new owned directory and records the claim before forking. The fresh scientific child establishes one process group, one CPU affinity, four single-thread environment settings, 2 GiB address space, a 32 MiB file limit, and a per-process CPU backstop. The scientific entry still must enforce its whole 480 CPU / 540 wall budget including all waited descendants. The parent phases retain the original 120 CPU, 125 hard CPU, and 135 wall contract.

The outer owner becomes a Linux child subreaper. It holds the science leader unreaped while it kills and reaps same-group descendants. Keeping that leader anchors the group identity during signals. After reaping the leader it sends no further group signal, so a later reused numeric PGID cannot be killed. A leader that exits successfully but leaves an orphan is recorded as a failure even after cleanup succeeds.

The nine controls execute only tiny standard-library children. They exercise normal completion and resource inheritance, nonzero exit, timeout with a grandchild, a lingering orphan after a successful leader, an injected first pidfd failure, an exec failure, create-only ownership, rejection of expanded wall limits, and preservation of actual waited cost after an injected pidfd close acknowledgement failure. They read no graph, model, hidden state, score, or optimizer input.

This is a cooperative authenticated-source boundary, not an operating-system security sandbox. Descendants may not create another group or session. Arbitrary kernel hangs, external deletion, hostile processes, and owner crashes are not certified; uncertain cleanup remains UNKNOWN and forbids continuation. Process-result metadata is local evidence, not a host signature. The sole executor must recover the original h terminal identity independently.

A separately reviewed launcher will bind the actual source, profile, request, four complete output artifacts, and scientific driver. This process-only draft cannot authorize an actual experiment.
