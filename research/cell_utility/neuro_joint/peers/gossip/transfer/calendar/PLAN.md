# Cold start in the original archive calendar

Remove the shifted-clock provisioning assumption in [sequence](../sequence/README.md).
Use only the same three public simulated archives, with the same disjoint 92 fit,
93 validation and 93 score-task identities. The blinded identity roster and
its original allocation to fit, validation or score are pre-registered offline.
Do not infer availability from a task's identity or blind order. Treat the naive
recorded timestamps as one consistent simulator clock; report the limitation.

## Training snapshots

Take the previous two ownership regimes with the first two previous assignment
seeds 2412426 and 2412427, canonical and first permuted layout per seed. Use
one-minute boundaries as the primary snapshot clock. At a score start t use
the latest minute boundary <= t. Only fit and validation trials whose recorded
end is **strictly before** that boundary may supply any input or label to a
snapshot. A trial still in progress is completely absent. Refit from the eligible
rows. Also run five-minute boundaries with the same rule, and audit coverage
with a zero-lag cutoff t, without claiming compute can finish at t. No scoring
task trains the component models. Do not import a completed later version.

* No local training rows at all: output exactly 1/2 (tie is a miss). Keep these
  cases in the primary score. If only validation rows are available, allow a
  local refit on them but no fit prior or peer selection.
* Only receivers with an eligible fit trial contribute to the Ward tree.
  A receiver needs fit, another active peer and at least four distinct local
  validation tasks to select peers under the primary rule. Otherwise return
  local refit. Separately measure eligibility and a permissive arm requiring
  only one validation task. Treat these as distinct levels of support, not
  evidence the selected peers are good. Use the original local fine counts,
  frozen fit priors and quadratic selection under the current snapshot.
* Compress the active set in fixed order, retaining original relative layout.
  Use the same Ward reductions with at most 16 groups, eight-bit upload and
  six-bit download, support fallback, route mapping and 19-byte headers.
  Check equality to the earlier wire and assignments with all 48 active.
  Charge bytes on each distinct evaluated boundary, even on repeated tables.
  Distinguish peer frames from a priced 48-recipient membership notice and
  trusted fixture costs. Assume no transmission or fitting latency beyond the
  prescribed cut. Do not claim a live online deployment.

## Prediction clocks and decision

Use four separately reset single-trial sequences in honest recorded order,
as in sequence. Every receiver sees one trial per score identity per run.
Carry the local regularized blend across model versions, with lambda 1/4.
Allow prior score feedback only if end < current start, and compute its A,B
from the **actual earlier forecasts**, not by replaying them with the new
snapshot. A task without a candidate uses identical components and contributes
zero A,B. Gate selection sees no identifiers, duration or domain. Verify
simulated assistant actions using the same independent visible event parser.
Test early/late boundary exclusion, untrained ties, duplicate feedback,
and that future training label changes cannot affect a prior snapshot.

Report per-domain and total task, trial and action coverage of the 372 score
trials, availability of any completed fit/validation data, all receivers,
home receivers, and no-data, no-fit, no-validation, one to three validation
tasks and strict eligibility strata. For the latter strata do not treat
eligibility as independent of time. Cover all 740 fit/validation trials,
including those never eligible by the last score snapshot. Keep all early
failures and ineligible rows in the total score. Report the number of effective
settlements, first eight starts of each domain, and hit and Brier for local,
strict pure peer, fixed half, causal blend, and permissive half.
Primary requires the one-minute causal blend to improve overall task Brier
over local refit and fixed half, within +0.001 Brier per domain of both and
no more than 0.5 percentage points hit loss overall or per domain in both
allocations. Report failures and timing sensitivity. Same historical data
as before, not a fresh test, reliable source of true user timestamps,
or evidence of successful tool execution.
