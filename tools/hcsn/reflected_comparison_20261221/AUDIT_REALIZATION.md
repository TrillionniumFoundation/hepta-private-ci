# Saved-feature realization diagnostics

`audit_realization_bound.py` implements the saved-data application of
[`DIRECT_REALIZATION_BOUND.md`](DIRECT_REALIZATION_BOUND.md). It has no model
dependency and does not run training, a body forward, a body JVP/VJP, a new
finite difference, or a regression solve. It does calculate fixed-head logits,
softmax probabilities, CE, and the analytic output error/feature gradient.
Those operations are counted separately from model work.

## Invocation and inputs

Run this only after the actual comparison execution has been recovered and
its inputs preserved. The output directory must not already exist and must
be outside the execution directory.

```sh
python audit_realization_bound.py \
  --execution /absolute/path/to/recovered/execution \
  --output /absolute/path/to/new/realization_audit
```

The script reads the original `direct_search/INITIAL.f64le`, the 24 rounds'
`BASELINE.csv`, `direct/TARGETS.json`, `direct/DIRECT_SUMMARY.json`,
`SELECTION.json`, and actual candidate records, parameters and predictions.
It reads no development predictions. Every read file is hashed, including
the scripts and their mathematical note; these identities are rechecked at
the end. Candidate fixed-head parameter bit patterns must match the initial
head. Stored logits and CE are independently checked against the saved
features under that head, with stated binary64 consistency tolerances.

The original whole-vector feature cap, per-example beta, stored adjusted
displacement and `alpha = cap * beta` are checked. The target is never
redefined for a coefficient-search tau or chosen after observing a candidate.
The script does not regenerate a target trajectory or audit the full body:
`audit_direct_algebra.py` separately handles the saved reachability and
regression evidence, and `audit_comparison_records.py` handles selection,
parameter-coordinate, prediction and work-ledger consistency.

## Calculated quantities

For each actually evaluated candidate with complete original targets, the
script computes the exact CE decomposition from the stored target:

\[
\Delta L=-D+q^Tz+D_{KL}(p_{target}\Vert p_{free}),\qquad
U=\min\{q^Tz+\operatorname{osc}(z)^2/8,\max_jz_j-z_y\}.
\]

It retains the signed linear term, KL remainder, both upper bounds, the
computed sufficient gap `D - U`, original target drop, actual CE change, L2
and infinity feature errors, both sufficient radii, and radius/error ratios.
The stored target handles cap/beta multiplication association directly;
the nominal ray target, direction-solve residual budget and association
difference are additional diagnostics. No unverified regression-residual to
feature-error conversion is used.

At batch level `mean(D - U) > 1e-10` is the mathematical sufficient condition
for the registered CE gate. It does not establish the separate correct-count
gate. Passing/failing this computed condition is reported independently of
the observed CE change and of evidence consistency. A loose bound can fail
while the candidate's CE improves. A bound failure alone never makes this
audit's consistency checks fail.

The beta diagnostics report the quantities at each **saved** beta: the ray
displacement, ray realization error, error divided by `t * ||d||`, and radius
divided by `t`. They do not run a counterfactual beta sweep or estimate a
causal effect of changing beta. Ratios with zero/nonpositive denominators or
nonfinite results are `null`; missing candidates, incomplete targets and
nonpositive radius budgets are never converted to zero measurements.

## Evidence, arithmetic and costs

`REPORT.json` retains round/candidate availability, batch results, head
constants, input/source identities, operation counters and consistency status.
`EXAMPLE_DIAGNOSTICS.jsonl.gz` retains every available per-example calculation.
`CHECKS.jsonl.gz` retains all consistency checks. `RECEIPT.json` binds the report
hash and elapsed wall/CPU time. Illegal or unattempted candidates retain their
native status and no bound. Unexpected missing/partial records prevent a
complete passing report, while already calculated rows remain in the output.

Operation counters record actual affine-head, CE, softmax/log-probability,
analytic output error, head-gradient/projection and radius calculations.
The pairwise head constants evaluate a 10-by-10 matrix, including diagonal
and symmetric entries, in both L2 and L1 norms. A residual-product row counts
the residual expression, which contains the saved direction-system product
and the projected output error. Counts are operation/row counts, not FLOPs.
All solver and body-work counters remain zero. Timing begins immediately
after importing `time`, includes subsequent imports, argument parsing and
report writing, and excludes interpreter startup and the final receipt write.

All bounds and decomposition checks are ordinary binary64 diagnostics. The
reported `5e-12` consistency margins are not interval-error enclosures, and
neither a positive computed gap nor an error/radius ratio is presented as a
formal floating-point implication. The underlying real-arithmetic theorem,
evidence consistency, actual observed CE, and correct-count acceptance remain
distinct statements. This analysis supplies no test-quality or speed result.

This source was prepared before access to the comparison results. Static
parsing is permitted during review; no synthetic or model data is needed.
