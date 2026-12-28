# Exact owned-child cost and cleanup amendment

Independent source review found that the first caller used a parent-process
`RUSAGE_CHILDREN` difference. Another builder or unrelated reaped child could
contribute to that value. It therefore could not serve as the actual Rust
child's separate CPU cost. No new Memory/Cell controls had run on that source.

The revised runner obtains exit status and rusage only through
`os.wait4(owned_pid, WNOHANG)`. It never calls `Popen.poll()` or `Popen.wait()`
on the owned process. After wait4 it explicitly sets the Popen return code
from that same observed status. An unreaped Popen is retained in a bounded
private table so destruction cannot silently consume its exit status.
The table also reserves at most 64 concurrent/uncertain child slots; this
implementation cap is not an authorization to start additional experiments.

The receipt contains the exact PID, raw wait status, wait4 observation count
and that PID's user/system CPU, faults, I/O and context-switch counts.
`ru_maxrss` retains its platform-native units. Missing/lost wait status is
unknown and never replaced by a global-process estimate or a zero.
The builder requires this v2 receipt, the matching PID and confirmed authority
completion before issuing an origin.

Signal, bounded wait4, each child pipe close, selector close, each output
flush/fsync/close and final receipt publication have separate error handling.
The first exception and later cleanup exceptions remain in the receipt;
later cleanup steps are attempted even when an earlier one fails.
A known wait4 exit can establish child quiescence despite an unrelated
logging error, but that error still rejects issuance. If exact child
termination cannot be confirmed, the source-authority dispatch remains
unresolved. A later harness cleanup does not silently reopen that registry.

The original 30-second build boundary and at most two-second termination
wait are unchanged. Blocking filesystem operations are not a hard real-time
guarantee; the final real clock guard remains mandatory.
Receipt wall time ends before publication of that receipt. The outer
caller/control records full elapsed time including evidence writes and
failures. Nested costs must not be added as if they were disjoint phases.

The original 16 model/owner controls retain their scientific conditions.
A separate finite zero-model process-control source will cover exact-PID
accounting, cleanup-error continuation and unknown termination before any
actual Memory run. Those controls are not HIA, Cell or training evidence.
