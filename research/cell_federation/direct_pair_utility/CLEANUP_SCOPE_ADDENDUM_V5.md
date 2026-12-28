# DirectPair cleanup completion scope, V5 successor

Status: source-only successor of the unexecuted V4 cleanup freeze. No V4 or
V5 build, control or style command has run when this addendum is frozen.
The original V3 result remains 15 PASS plus D08 ERROR. V4 source bytes and
CLEANUP_REPAIR_PROTOCOL_V4.md remain immutable historical review inputs.

This addendum narrows the cleanup completion statement in V4. A returned
SIGKILL request and an actual collector wait4 result do not reconstruct a
missing command-child completion record or that child's final owned cost.
An ESRCH response also does not reconstruct those missing original bytes.

## Separate observations and supported scope

The new hepta-direct-owned-cleanup-v3 frame records:

- collector_reaped: this call actually received wait4 for the original
  collector PID. A stored Popen returncode alone is not this observation.
- group_signal_acknowledged: the owned killpg call returned successfully.
  A separate signal.group_absent records an actual ProcessLookupError.
  Neither field claims that all possible descendants have been reaped.
- original_wait4_confirmed: run_owned retained and validated the original
  command receipt with scope_complete exactly true, the original child PID
  equal to its returned wait4 PID, and the bound original input/output bytes.
  Merely retaining an incomplete receipt does not satisfy this condition.
- cleanup_confirmed: for a started collector, the actual collector reap,
  acknowledged group signal or observed group absence, and the original
  complete command-child wait4 record are all required.
- unknown_group_tail: remains true when that supported completion is not
  established, including a missing original child record after collector
  recovery. The separate collector and signal facts remain preserved.

The stated cleanup_scope is collector-and-its-direct-command-child-only.
Even the normal successful case does not certify arbitrary descendants,
escaped process groups, background services, full lifecycle cost, or
production authority. A call that never created a collector still has the
existing no-process branch; it does not assert that a child executed.

There are no new signal targets, privilege changes, retries or waits. An
actual collector reap still prevents reuse of its PID for later signalling.
An unreaped same handle remains quarantined. A reaped collector plus a
missing original command result leaves the durable attempt pending/failed
and cost incomplete; it does not reset the claim or authorize another arm.

## Unchanged eight-case roster

The seven C cases and the existing D08 case remain exactly the V4 roster.
Only assertions about these separate completion fields change.

| Case | Required observation within the existing case |
| --- | --- |
| C01 | Synthetic EPERM is preserved; simulated collector reap cannot clear the unknown original-child tail. |
| C02 | Synthetic EINTR then the same collector result records both waits and a signal acknowledgement; missing original child still means cleanup_confirmed=false and unknown_group_tail=true. |
| C03 | Synthetic ECHILD has no collector reap; quarantine and refusal of a new launch remain unchanged. |
| C04 | Actual isolated cleanup-file publication with injected acknowledgement loss retains the original frame; its simulated collector reap and signal acknowledgement leave the missing original-child tail unknown. |
| C05 | Request-write failure does not suppress the simulated signal/wait and final publication; missing original child still prevents completion. |
| C06 | An already-reaped input handle causes no new signal or wait and does not claim a newly observed reap. |
| C07 | The same one real local helper and collector provide both the actual original child wait4 and the actual collector wait4. Completion is asserted only in the stated collector plus direct-command-child scope. |
| D08 | The same one Parent is interrupted before its original wait4 marker. Require actual collector reap and separately retain the second signal outcome, but always require cleanup_confirmed=false and unknown_group_tail=true. No Candidate or Observer is started. |

C01-C06 remain explicitly synthetic syscall/rusage controls with isolated
real file IO. C07 adds no paired task or Observer. D08 still has one native
Memory/risk/prefix context, six fixture source records, one setup, one
make-request call, Parent=1, Candidate=0, Observer=0 and one owner child.
No scenario, process count, deadline, quality rule, cost axis or risk amount
is added or changed. The other fifteen V3 controls and the 187-test crate
gate are not selected again.

## Same limited execution sequence, new source identity

After independent review of this successor, use source-freeze-v5 and a new
build-v5 receipt/output directory for the same actual locked/offline Cargo
build in V4's protocol. Explicit target-v3 cache reuse is unchanged; all
Rust/build/dependency bytes must still match V3 before controls. The old
build-v3 binary and every old source/result archive remain untouched.

Run the unchanged run_cleanup_controls_v4.py once with the V5 inventory,
the actual successful V5 build receipt, the immutable original V3 result,
and a new private controls-v5 output directory. Its v4 roster/schema name
identifies the fixed eight-case runner, not a claim that the unexecuted V4
implementation was tested. The source inventory identifies the exact V5
implementation. Retries remain zero.

Seal the actual new outcomes and preserve every failure. Style/Bazel gates
remain pending under the existing protocol; do not test after style.
All pre-commit receipts retain tested_source_commit=null, and all reward,
adoption, full-cost and lifecycle-utility authority flags remain false.
