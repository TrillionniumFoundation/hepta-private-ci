# Live feedback execution and retention V1

This is the caller for OWNER_PROTOCOL_V1.json and the separately registered
OWNER_LEASE_ORDER_PROTOCOL_V1.json. Both remain prospective until their exact
frozen commands have been independently reviewed. Source preparation only
parses Python/JSON and compares files and Git blobs; it executes no model,
Cell, control, risk snapshot or compilation.

## Two separate entry points

run_lease_order.py runs one G01 qualification process. It constructs two real
ports/registries and two Event-coordinated threads. There is no readout or
Cell dispatch in that control. Any unknown thread completion retains its
independent file and does not authorize reuse. The original crossed-role
source remains preserved and is not deliberately deadlocked.

run_live_controls.py requires the actual successful G01 result from the
source manifest's fixed lease_order_output directory. Its original FINISH,
result digest, source-manifest identity, child exit and completion status are
checked. It does not rerun G01. It then starts exactly one qualification
process for L01, L02, L03, L04 in that order.

live_qualify.py imports the two risk modules only from the already pinned
external source directory after complete byte preflight. It verifies every
loaded project source and both actual risk modules. The existing Q01 risk
database is read in place; no ledger, allocation, trial or refund is created.
A risk snapshot is continuity observation, not statistical authorization.

## Actual work and costs

On full success the four live cases contain 128 actual Rust processes and
128 raw predictions. Their original journals contain 384 public API requests
and 384 returns. The two internal artifact decodes per process are separately
source-implied; they are not additional predictions or instrumented API calls.

There are 245 actual host exact_integer_step pair requests/returns:
240 in the two main trajectories, then 1, 2 and 2 in the failure controls.
No HIA/native Cell call, new parallel Cell worker, Picard iteration or training
update is included. Closed-form U checks run only after actual Rust output
and never supply the owner's readout.

The original risk prefix is observed 249, 4, 5 and 6 times, respectively.
The 264 read-only snapshot returns are separate from model/Cell work.
There are 122 transition publications, five cold initializations and two
closure publications. New contexts each begin at the cold center while the
same L01 owner retains all consumed origins, attempt labels and global clocks.

Full qualification PID cost uses the previously reviewed exact owned-PID
wait4 executor. Actual Rust PID usage remains separately retained; it is not
added to an enclosing process or phase total. Host pair, owner operation,
readback and output work remain in their recorded scopes. Cache observations
are retained to distinguish interval reuse from actual recomputation.

## Failure and bounded publication

Any unexpected case or retention failure stops subsequent cases. The actual
attempted-case list is distinct from successfully published case summaries;
a summary-write failure cannot relabel a performed case as unattempted.
Original files, partial prefixes and observed counters remain at their paths.
Unmatched requests and missing completion/usage remain unknown.

Unknown live threads skip all shared owner, registry, worker, journal and
global-counter access. Independent create-only evidence is used and patches
remain installed until process termination. Exit itself does not prove the
governed resources were quiescent.

Every successful main transition is stored in its own bounded JSON file.
The 120 complete transition objects, final owners, per-worker requests and
returns, per-readout originals and authority/risk journals remain separate.
The result references retained cost files rather than assembling a giant
trajectory. The existing 1 MiB per-control JSON bound is retained.

A failure before Live publication keeps the preceding state and poisons the
owner; real unpublished readouts remain consumed and charged. A failure after
Live publication keeps the new state and clock and poisons the owner.
No retry, reset, deadline extension or threshold change is authorized.
