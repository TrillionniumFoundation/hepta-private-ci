# Fixed paired CPU timing after verified cloud inactivity — v2

2026-12-09 (user date). This is a new timing study, declared before its warmup or
48 real fits. It does not alter the original 18-fit grid or native quality phase.
Its concrete motivation is observed variation in single-fit wall time while
runtime adapters and cloud-control work were active. No fastest-run selection,
adaptive repeat count, changed objective, improved gate or quality tuning is
allowed.

## Preconditions and execution units

Use the same ROG CPU, Python environment, NumPy/Torch versions, single BLAS/Torch
thread, original immutable fit data and original coordinate maps as the 18-fit
study. The coordinator must finish this task's cloud computation and verify that its
cloud resources are inactive, by a successful release receipt or by an authorized
provider inventory confirming the original runtime is absent. Stop this task's
overlapping new computation on the measured ROG host before this study begins. This does not
authorize stopping unrelated user jobs. Record any remaining shared-machine
load; neither a release receipt nor a low load average proves exclusive CPU use.

Before launching, provide one immutable readiness JSON with schema
`hepta.hcsn.paired-timing-readiness.v2`, fields `cloud_resources_inactive: true`,
`resource_resolution: "release_receipt"` or `"provider_confirmed_absent"`,
`concurrent_new_compute: false`, `resource_observation_utc`,
`execution_window_id`, and an `evidence` list of actual release-or-provider-absence/load observations. A failed release command
must remain recorded as failed; provider-confirmed absence is not described as
a successful active release. The original runtime/request identity and the
official account inventory observation must be included in the readiness evidence.
Its SHA is supplied separately on the command line and recorded. The runner
requires the flags; the coordinator is responsible for their observed truth and
for maintaining the execution window. No new cloud/compute job overlaps any of
the four rounds. Record CPU affinity and load snapshots rather than silently
changing affinity to select a favorable core.

Run four serial round entries, each under a fresh output directory. Each round
contains the six structure/lambda cells and both solvers, 12 real fits. Each fit
retains the original 240-second solver budget; do not silently shorten it to fit
a remote command timeout. Use a detached native job if necessary. All four
rounds must reach terminal records for the complete timing result. No automatic
retry or replacement of an unsuccessful round/fit is permitted under this
identity; all failures and elapsed costs remain visible.

## Fixed 48-fit schedule

Cell order is H48 lambda indices 0,1,2, then H48+Q48 indices 0,1,2. The three
lambdas remain `[1e-6,1e-4,1e-2]`. Rounds are 0,1,2,3. Within cell j of round r,
use analytic then autograd when `(r+j)%2==0`, otherwise autograd then analytic.
Thus every round contains three AB and three BA pairs, and each cell has two of
each order across four rounds. All 24 pairs and all 48 fits are reported.

Only explicit Newton-CG (A) and matched-autograd-gradient Newton-CG (B) are timed.
The actual LBFGS arm remains in the original 18-fit convergence/quality study and
is not repeated. Both paired arms use byte-identical frozen `ce_newton.py` and
the existing `torch_callback`/`prepare`/`write_head` helpers from the v2 runner.
Same starts, objective, lambda, options, bias gauge, HVP, preconditioner, damping,
line search, 1e-8 terminal gradient gate and final diagnostics remain in effect.
All solves are fresh from the parent, never warm-started from another result.

## Fixed setup and synthetic warmup

Each round imports/configures the frameworks, verifies immutable inputs and
prepares each structure once. These preparation and main-process times are
recorded separately. Then run exactly two small synthetic warmups, A then B:
32 rows, four normal features from NumPy default_rng seed 20261209, an intercept,
three classes with label `i%3`, all-zero parent, lambda .1. Use the same Options
except a 30-second warmup budget. Require both warmups to pass the external
gradient gate before starting the real round. Record their CPU/wall time,
HVP/outer/backward counts, actual input SHA and outcomes. Four completed rounds
therefore have eight separately charged synthetic warmup fits in addition to
the 48 real fits. No real-data warmup is hidden or discarded.

The original 18-fit runner's per-outer-step disk progress callback is disabled
for both paired arms. The solver retains all steps in its returned record, saved
after the timer. This removes asynchronous per-step disk synchronization from
the derivative/solver comparison; it changes neither numerical rules nor data.

## Timing scopes and retained evidence

For each real fit start both `time.perf_counter()` and `time.process_time()` before
creating the autograd callback (if any) and before entering solve. Stop only
after solve returns, including the final independent objective/gradient check.
Hence callback/tensor setup, all HVP/line-search work and terminal diagnostics
are charged. `process_time` measures this process's CPU consumption, while wall
time includes waiting and scheduling; neither is device energy.

Save actual F64 coefficients, actual F32 heads and complete solver records.
Materialization, file writes, input preparation, warmup and imports are outside
the paired solver scope but included in the separately reported main-operation
cost. Main timing starts after Python/module import, so it is not mislabeled as
complete interpreter/transport cold start. Log start/finish UTC and Linux load
snapshots outside each timed solver interval. No native model forward,
calibration, validation scoring or public-test file access is performed here.

## Fixed summary rules

Report every per-fit wall/CPU time, convergence, objective, gradient maximum,
HVP/outer/backward count, callback setup, final diagnostic scope and pair order.
For each cell, report all four paired B/A ratios plus their geometric mean,
median and range. Also report geometric mean across all 24 pairs and total
charged CPU/wall costs. Do not choose fastest rounds or remove slow pairs as
outliers. If any real fit fails its original gate, retain its costs and state;
do not present an all-grid matched-solution speed conclusion.
Paired objective agreement requires absolute gap at most
`1e-10 * (1 + max(abs(objective_A), abs(objective_B)))`; report the actual gaps.

Compare each saved raw head and objective with the corresponding original v2
18-grid result. Report numerical/byte equality or differences; do not inherit
the old head's quality for a different F32 artifact. A timing result for these
small frozen-feature CPU solves is not whole-network, GPU, encoder or multimodal
training acceleration. Matching source does not guarantee equal floating-point
trajectories across analytic and autograd derivatives; HVP/outer counts explain
that difference separately from time per derivative call.
