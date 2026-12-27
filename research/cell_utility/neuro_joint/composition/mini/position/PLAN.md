# How much of the 146-byte position prior survives compression and repeated release?

Retain the [same three-way donor rotations](../decompose/PLAN.md),
fifth-action cut, original calibration and test identities, mixture
weight 4/(m+4), and one trial per local calibration task under all 16
existing allocations. Measure m=0,8,16 with m=16 primary. No new
sources. No global validation or additional hyperparameter search.
Earlier results informed the choice of common categories.

## Releases

Trusted donor owner counts assistant actions by forecast position until
first END, including that END. Each fit identity has up to four trials.
The receiver gets no input keys, task counts, rare-row list or grouping
metadata derived from the observed values. Use a fixed 19-byte header
and exactly three rows. Compare:

* Original 9 classes, uint16 per field. Then 8-bit saturation or
  5-bit rounded counts with a fixed step of eight (saturate at 31).
* Four public bins: reply, read family, all other tools, END. Decode the
  other-tool mass uniformly across classes 2..7 before the original
  per-position half-count smoother. Compare 8 and 5 bits, plus unbounded
  intermediate counts. Retain pure local, uniform mixture, pooled
  conditional and original position baselines. Charge all delivered
  bytes, excluding local calibration, identity authentication and transport.

## Ideal task-level guarantee and limits

Adjacency is replacement of a single fixed source identity's entire
contribution (all up to four trials), including the all-empty value.
The public roster and withdrawal schedule do not change. Bound L1
sensitivity by 24. Consider independent two-sided geometric noise formed
by the difference of two geometric failure counts with success
probability 1/(1+b), b positive integer. Prove the single- and
multi-release privacy bounds, then postprocess by saturation, packing,
aggregation and scoring. Use seeded reproducible integer simulation
only on the public archive. Public seeds and released comparison
statistics are **not** an operational privacy deployment.

For each source, simulate 64 draws at b=3,6,12,24 on its full fit data.
Use paired draws for comparing encodings of the same dimensionality.
The primary is four groups, five bits, b=6. Simulate withdrawing the
first three blinded fit identities per source. Compare one final
publication after withdrawal, initial and final batched publication,
and four publications after each successive change including initial.
Use b=6R for R=1,2,4 to keep the composed bound under four. Also price
keeping b=6 at every release. Reuse each realized source snapshot at
both receivers. Demonstrate why reusing the same noise after a change
is unsafe. Count transmissions separately from statistical releases.
No claim of retroactive deletion, untrusted-party protection or identity
privacy for the schedule.

## Decision

Fresh one-shot primary must stay within +.005 Brier and -.02 absolute
hit of the unprotected 146-byte position prior overall and in each
domain, and beat both local-only and uniform mixture by .001 Brier
overall. Report all failures. Include delayed withdrawal, all controls,
task-weighted hit and Brier, population hit, unseen input and output
combinations, 5th/95th draw quantiles and paired 4,000-task-resample
intervals (seed 2412800) after averaging allocations and noise.
Random draws use deterministic substreams rooted at 2412799.
Check dense vs compressed scoring and canonical wire round trips.
No inference about new users, actual tool success or live bandwidth.
