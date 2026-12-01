# One public RN49 control process

Status: FROZEN FOR ONE PUBLIC CONTROL PROCESS; NOT RUN at freeze. This document schedules exactly the two new public
controls already specified by PROTOCOL.json. It does not authorize private
arrays, generation of H, models, provider calls, or the later 129717-dot
consumer. No original four Fraction controls are rerun.

## Source and entry

The reviewed production primitive and independent Fraction reference remain
byte-for-byte unchanged. The test fixture arithmetic is unchanged. The only
post-review test/proof edit narrows the FMA sentence: fusing the indicated
multiplication with the -1 addition would retain the exact small result;
other FMA schedules are not excluded by that fixture.

The new ordinary public owner is adapted from the completed public capital
control owner at hepta-private-ci commit
50f4323d4fa1932943685746f4e1a49e1b97d124,
qualification/wsp_public_capital_replay_20261201/source/control_once.py,
Git blob 356e493197193e4fe406b2ecfa2bd4c30091c5a6. Its old execution does not
qualify these new wrappers or controls.

CONTROL_PLAN.json names a fixed source directory and a create-only output
directory. The command is:

    python3 -B SOURCE/observe_once.py SOURCE/CONTROL_PLAN.json PLAN_SHA256 OUTPUT

The observer and owner reject DRAFT. Source, plan, interpreter identity and
actual single-CPU affinity are recorded before starting the one test process.
There is no workflow, automatic retry, changed identity or replacement tree.

## Limits and accounting

The test process installs CPU soft/hard 15/16 seconds, 512 MiB address space,
zero core dumps, and 256 KiB per output log. It receives one CPU from the
observer and installs the same affinity. Its parent observes a 20-second
wall deadline and retains a 2-second emergency reap allowance inside the
larger outer deadline.

The observer admits only a 20-second total inclusive CPU result and a
30-second total wall result. It begins group termination at most 28 seconds
after observer entry, reserving 2 seconds for emergency reap. Its time
includes source admission and the post-exit readback. Both supervising
processes have a 1/2-second self CPU reserve after their child is launched;
each checks that setup CPU has not consumed 1 second before launch. The
control owner initially needs CPU hard >=16 and file hard >=256 KiB so its
one test child can install its own limits. These are separate per-process
limits, not a claimed cgroup aggregate CPU implementation. Any observed
over-budget result fails qualification.

The test child remains in the dedicated owner's process group. The outer
observer may kill that group only while its session leader is its own
unreaped child; it never signals a numeric PGID after reap. No reviewed
control source starts another process. These are cooperative source-bound
ownership guarantees, not containment of arbitrary adversarial code.

Linux wait4(owner) includes the control child that the owner already
waited. The observer adds its own CPU once and never adds the nested child
CPU again. The observer records its final write/interpreter tail as
excluded. If owner death prevents a complete waited child receipt, it keeps
the observed wait4 usage but does not call that the whole descendant cost.
A parent execution receipt, when available, can measure the observer's
tail separately; do not add overlapping inclusive totals.

The whole completed output cap is 1 MiB, including source copies, logs and
receipts. Child logs each have a 256 KiB hard file limit. Owner outer logs
are bounded by the 64 KiB owner file limit after child launch. Complete
output and final-receipt reserve are independently checked after known
reap. This is not an aggregate filesystem quota or a reason to discard a
failure prefix if a partial failed output exceeds the accepted cap.

## Completion and failure

An owner PASS requires one child, exit 0, reaped, within body limits, two
exact PASS JSON records in the frozen order, unittest "Ran 2 tests"/"OK",
the 4096/200704/200704/401408 capacity census, and unchanged source bytes.

An observer PASS additionally requires its own child owner exit 0, the
same request identity, complete waited control-child ownership, source
readback, total budget and output cap. A successful primitive return,
finished first control, or complete capacity prefix does not substitute
for either terminal receipt.

Known-reaped, known-child-complete output is fully inventoried. Unknown
owner/child state does not permit traversal of a tree potentially still
being written. Owned stdout/stderr and error receipts are retained.
After any failure or unknown outcome, stop this identity; do not retry
controls, tune operands, select a different reduction tree or infer zero
unobserved work.

## Interpretation

The public 4096 dense dots are one fixed timing/counter sample. They do
not prove the future private workload fits 300 CPU / 360 wall seconds.
No private workload threshold will be tuned from its values. The actual
target NumPy word comparison and all prior source-path requirements remain
separate gates. This component says nothing about generation of H,
checkpoint quality, trading returns, or a universal NumPy-wheel equivalence.
