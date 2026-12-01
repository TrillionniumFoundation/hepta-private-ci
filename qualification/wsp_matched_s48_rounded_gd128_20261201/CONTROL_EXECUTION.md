# DRAFT once-only public control ownership

Only the two public methods in test_matched_gd128.py may run, in one
unittest process, after independent review and a FROZEN control plan.
Original arrays, NumPy, models, private paths, provider tasks and the
original-data run.py entry are excluded.

control_once.py and observe_once.py derive from the already reviewed
RN49 owner/observer at b1db7cbecbb5ca7034587ec9c9e7f8d9037b0e3e.
Only schema names, the test filename, expected control receipt names and
the endpoint/failure counter checks change. The process ownership logic
and limits remain the same. The old RN49 controls are not called.

The child installs15/16CPU seconds,20wall,512MiB AS and256KiB per log.
The observer accepts at most20 inclusiveCPU/30wall with a2-second cleanup
reserve and1MiB complete outputs. It holds the session-leader identity
until wait4. Known reaped control child and original owner exit are
required before traversing output. Unknown never qualifies or retries.

The observer's wait4(owner) already includes the test child waited by that
owner. Add observer self exactly once; do not add the nested child usage
again. A separate external wait4 observer will retain the final observer
write/interpreter tail. Source bytes are authenticated before and after.
All original stdout/stderr, owner/observer returns and any failures remain.

Exactly three manufactured core invocations occur inside the two methods:
one complete128-step2D endpoint and two predetermined first-step failures.
The completed primitive totals expected are2759+74+73=2906; total attempted
2907. This is not an execution or timing measurement of the original
657x147 workload. Per-control timing excludes printing; full process
cost covers it. No assumption of original runtime feasibility follows.

The local public-control source/output paths in the DRAFT plan are
proposed preparation locations, not original GD host authorization.
Neither tests nor any scientific source have been imported or executed
during this source preparation.
