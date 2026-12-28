# Boundary-only feedback learning

This module identifies six directed feedback weights, three regenerative gains,
and twelve hidden recovery values from sampled boundary outputs of a known
three-neuron HCSN ODE. It retains the financial field from commit `0640b7a9`,
while extending that older one-edge ODE to a full three-node graph. The newer
calendar-time renewal process is a separate model.

Self-connections are known to be zero. The saved run identifies 21 unknowns
from four training trajectories. At the finer noise-free grid, maximum errors
are 1.57371e-7 for W, 3.35827e-6 for g, and 3.40662e-7 for the twelve recovery
values at the cropped start t=0.2. All 14 panels are retained, including noisy
cases that exceed the nominal noise-free accuracy targets.

The first boundary jet recovers x and z on a declared monotone chart without
knowing W, g or h. Integral regression then eliminates recovery and solves the
linear parameters. Four training trajectories and fourteen frozen grid/noise
panels are retained. Two new initial conditions use only a short observed
boundary prefix before free prediction; hidden initial recovery is not supplied
to the predictor.

- [Theory and quantitative conditions](THEORY_ZH.md)
- [Frozen protocol](protocol.json)
- [Results and limitations](RESULTS_ZH.md)
- [All fourteen fitted cases and holdouts](run_v1/summary.json)
- [Independent first-jet checks](checks_results.json)
- [Exact rational chart and guard bounds](run_v1/exact_bounds.json)
- [Independent mathematical and raw-data review](INDEPENDENT_REVIEW_ZH.md)
- [Post-review state-adoption guard](adoption.py)
- [Guard controls, without new trajectories](adoption_checks_results.json)
- [Exact publication file list, sizes and hashes](ARTIFACT_MANIFEST.json)

The independent review recomputed all 14 coefficient-error triples and all
eight held-out prediction RMSE pairs from retained raw arrays, with exact
agreement. Two previously unseen initial conditions receive only boundary
observations through t=2; forecasts thereafter use the learned parameters and
known external drive. Their clean-fit boundary RMSEs are 1.50e-10 and 1.47e-10,
versus 4.81e-6 and 1.33e-5 for independently initialized zero-edge controls.

Run the supplied frozen experiment in a fresh output directory:

```sh
python research/hcsn_continuation_20261218/boundary_learning/experiment.py --output /absolute/path/to/new-output
```

The runner checks all frozen source hashes and refuses to overwrite results.
`checks.py` likewise refuses to overwrite its finite-check record. `plot.py`
only reads saved results and does not integrate or refit the model.

For new observed prefixes, use `adoption.infer_admissible_prefix` to enforce
the parameter and invariant-box premises before adopting a reconstructed
state. This adapter was added after independent review; the frozen v1 solver
and saved results are unchanged. Eight saved prediction states pass and all
13 declared invalid-state/parameter controls reject. The proof still requires
the matching fixed profile and budgets; this is not a general invariant-box
certificate for arbitrary supplied models.

The complete experiment took 49.5693 CPU wall seconds. This small study has no
same-task BP timing baseline, GPU scaling result or end-to-end semantic task.

`reference/liquidity_field.py` and `reference/liquidity_field_table_v1.json`
are unchanged copies from the pinned source commit. The two other reference
JSON files preserve its exact real-arithmetic A/R sign bounds. Their scope is
the saved approximate field, not an all-input floating-point execution proof.

![Retained fit errors and new-prefix forecasts](boundary_learning_results.png)
