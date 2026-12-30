# R17 direct-candidate comparison: frozen development protocol

Date: 2026-12-14 (America/New_York). Frozen before implementing or timing this
direct-candidate runner. R17 A/B cloud results are known development evidence.
On that host, Engine A's median-CPU run at width 256 spends 0.1923 seconds in
exact state updates, 0.1522 in recurrence and 0.1962 in certification, within
0.5631 seconds total; floating resolve costs 0.0301 seconds. At width 8,
recurrence costs 0.3797 seconds while complete floating resolve costs 0.3144.
These concrete remaining costs motivate replacing recurrence, while retaining
the exact state and certificate.

## Fixed mathematical problem and lineage

Use the unchanged exposed R13 dataset, R15 event stream, ridge 16 and R16
exact binary-row state. Keep R17's frozen Engine A as the certificate. Its
offline-input manifest SHA256 is
`aef4124d487bc436b051826ed039d9c39418b7401e8bf15a278b6e78363e1145`.
Verify the seven frozen R17 execution files and all upstream input hashes.
The explicit one-LF R16 recovery remains in force; do not alter historical
source or metadata. This is development-panel implementation work.

## Compared programs

1. RLS_A: the unchanged R16 measured runner selecting frozen R17 Engine A,
   with original RLS recurrence, candidate/fallback certification and refusals.
2. DIRECT_A: maintain the same exact integer state, but after each update
   compute a floating Cholesky candidate from copies of that state's exact
   Gram/RHS. Candidate copies, integer-to-float conversion and solve are all
   measured. Apply the same exact Engine A certificate before each action.
   A refusal remains an abstention; do not repeat the identical fresh solve
   as a nominal fallback. Record this zero-fallback policy explicitly.
3. FLOAT_RESOLVE: the inherited floating-resolve program, for computational
   comparison only. It is not a correctness oracle.

DIRECT_A does not maintain an unused inverse. The event schedule, query
cadence, row bookkeeping, moment snapshots, independent reconstruction and
timing boundaries otherwise match the original runner. The initial candidate
is zero for the initial zero-RHS system. Withdrawals use the updated exact
state before computing a candidate and issuing a decision.

## Correctness and allowed semantic changes

Run a small independent Fraction oracle through online insertion and deletion,
including ties, zero features, complete deletion and per-version candidates.
Every accepted action must match the exact rational ridge action. The integer
certificate is the acceptance authority; floating solve/argmax never is.

The RLS_A control must reproduce all frozen R16 Q24 predictions, proposals and
statuses at the measured widths. DIRECT_A candidates, proposals, statuses and
refusal sets may differ. Record every difference and refused row. Whenever
RLS_A and DIRECT_A both accept a query at the same exact state, their actions
must agree. Save any disagreement and stop rather than change expectations.
Floating-resolve disagreements are diagnostics and are never promoted to
false-certificate counts without an exact oracle.

## Timing and budget

Use complete widths 8 and 256, three repeats, all three programs, randomized
within each width/repeat using seed 17018. These widths test the concrete
small- and large-batch recurrence costs. No extra width-1 replay or original
slow R16 object certificate is required. Each measured run also supplies its
complete semantic comparison; avoid duplicate full semantic-only passes.
Preserve every CPU/wall time, phase cost, candidate-solve count,
certificate/fallback cost, refusal and output digest.

All state initialization, membership checks, exact moments, copying,
conversion, candidate calculation, certification, actual fallback if used,
snapshots and ordinary loop overhead are inside the measured program.
Independent reconstruction, unit oracle, serialization and cloud startup are
outside it, as declared in R16/R17. Record total child runtime separately.
Prefer HeptaRuntime Kaggle CPU, one numerical thread, with a 600-second task
budget. Stop optional expansion after this comparison resolves the concrete
recurrence question. The root agent schedules formal cloud execution.

Report all three timing samples, medians and within-repeat ratios. Compare
against same-host floating and RLS_A controls. Do not multiply speed ratios
from different hosts into an apparent end-to-end speedup. Retain any loss of
coverage or slower program. This comparison cannot establish BP training
advantage, task utility, privacy, consensus safety or model generalization.
