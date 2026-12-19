# Controlled Cell birth, split and prune

This experiment adds a bounded structure-learning mechanism to the earlier
fixed-expert benchmark. A leaf is a fitted affine ridge head. A split replaces
one leaf with two fitted children and an axis/threshold route; a prune replaces
an internal subtree with one fitted head. The tree has at most four leaves.

This is a NumPy research prototype. It does not instantiate native Cell
services, adopt model artifacts, call third-party agents, transmit messages,
grant training authority or produce a Chain useful-work receipt.

## Reproduce

From the repository root, using Python with NumPy, SciPy and threadpoolctl:

```sh
python3 experiments/trace_useful_learning_v1/circuit_growth/run_growth.py \
  --output experiments/trace_useful_learning_v1/circuit_growth/evidence
```

An existing output directory is rejected to preserve prior evidence. Use a new
output path for a reproduction. The first written files pin the protocol,
source hash and environment; each completed seed/scenario saves its results.
All twenty main seeds are specified before the run. Development seeds 7011 and
7013 are separate; their original outputs remain in `development/`.

## Experimental commitments

- Three scenarios: stationary quadrant discontinuities, discontinuities followed
  by a linear task after round 4, and a linear/noise control.
- Eight rounds of non-IID user groups. Every policy uses the two most recent
  training blocks and the same ridge rule per leaf.
- At most one frozen proposal per adaptive policy per round. Training-only
  search uses six axes and three observed quantiles. A fresh user validation
  window then accepts or rejects that proposal.
- A paired empirical-Bernstein comparison uses bounded losses aggregated by
  user; alpha is 0.05 divided by the maximum of 24 comparisons in one study.
  `THEORY.md` gives the assumptions and finite-horizon proof.
- The gate baseline is the current-round **refitted** model. Refits themselves
  are not gated. The structural comparison is not a guarantee against the
  previous round's model, initial model or a static scheduler.
- Complexity costs 0.025 per extra leaf, in dimensionless proxy units. Real
  fitting, search, validation and prediction costs are recorded separately.
- Strong baselines know the generating partition; one additionally knows the
  change point. Their extra information is explicit. All policies share
  training rows and a four-leaf ceiling; actual parameters and computation differ.
- Final users are independent of training and validation. Old-task and new-axis
  panels are evaluated only after learning ends. The old-task panel compares
  saved round-4 and final models on the same users; it is not a retention gate.

## Interpretation

The experiment can show structure changes within this engineered finite tree
class and the stated local proposal comparison under independent synthetic
validation. Every accepted/rejected proposal, training candidate and NoUpdate
is retained. It cannot show spontaneous neural organization, arbitrary graph
discovery, cross-model latent alignment, real-user usefulness, long-term
knowledge retention or an independent foundation model.

In the drift scenario, pruning is resource reclamation for the new objective.
Read old-task diagnostics alongside current-task gains. Refit and prune effects
are not separately randomized, so total forgetting is not attributed to
pruning alone. Clipped loss can saturate at one; `metrics_seed.csv` also retains
unclipped MSE so this saturation does not erase the magnitude of failure.

Results are in `evidence/RESULTS.md`, alongside raw per-study metrics, actual
final models, source/data fingerprints, every proposal and compressed per-user
final metrics. Synthetic groups are not physical users. Local Python timings
make no native, GPU or WAN performance claim.

The two full event tables are now stored as `round_states.csv.gz` and
`proposal_events.csv.gz` in both evidence directories. The lossless conversion
record in `storage_conversion.json` pins the original and compressed hashes,
byte lengths and row counts. Decompression reproduces every original CSV byte.
Historical source hashes and `serialization_record.json` remain unchanged;
this storage change does not rerun, select or alter the recorded experiments.
