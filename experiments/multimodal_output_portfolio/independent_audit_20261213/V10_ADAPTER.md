# Frozen V10 dependence audit adapter

This study reuses real V10 model weights and data from source commit
`b06697dcd64f41ab740f00a82ea3be3b0047927a`. It changes only the first-action
selection rule applied to an existing approximate finite-scenario planner.
The protocol was frozen before any new-method terminal scoring:
`V10_DEPENDENCE_PROTOCOL.json`, SHA256
`25d37a3b722acb9e3a406228b4d42f962d32cee598b8dcfa0ac4f3c6dd52b1f2`.

## Verified original-model replay

The additional two-sentence subset passed the complete export gate on the
authorized ROG host using NumPy 2.3.5. All ten frozen generator parameter
digests, the original train/development refit digests, reserve-planner digests,
and scenario-memory digests matched the published source. Both original
equal-spend and cap-only policies reproduced the archived numerical results.
The receipt is `results/v10_additional_export_summary.json`.

The exporter created 3,240 pair cases: 216 source clips evaluated through ten
models and three within-actor pairings. There are 27 actor clusters, not 6,480
independent observations. Every cached original route equals a live call to
the original `deliver` implementation, including its MAC accounting. The
original archive retains aggregate path counts, so archival comparison of
paths is an aggregate comparison; exact per-case route equality is between
the new cache adapter and the live original implementation.

Maximum decoded-output versus full-path scoring-table error was
`3.3306690738754696e-16`. Export wall time was 19.864965 seconds and total
process CPU time was 196.790806 seconds. CPU time sums CPU work across the
host's parallel numerical execution. These measurements include extra
counterfactual computations; they are not online latency estimates.

The reproduced equal-MAC original Bellman minus precommitted-first-group CE
difference is `-0.00008227279576938122`, with the original 27-actor bootstrap
95% interval `[-0.00022710914350067916, 0.000059347076109455956]`. The original
cap-only difference is `-0.00016081514267894917`, interval
`[-0.00041272363685867326, 0.00010269609086434284]`. Lower CE is better. These
reproduced intervals include zero. New robust-policy performance belongs in
its separate cloud receipt and must not be inferred from proxy optimization.

The compressed numerical cache is 6,515,634 bytes, SHA256
`121201c690226dfd11392e12cff953e18e16c72693db53e99a4f9d353870294e`.
It contains numerical predictions and loss tables, with actor group indexes;
it excludes raw media, source names, prompts, and raw actor IDs.

## Information boundary and cache schema

| Field | Shape per case | Authorized use |
|---|---|---|
| `visible_forecast` | `2 × 8 × 17` | First-stage scenario planning |
| `visible_early` | `2 × 17` | Already-visible continuation score component |
| `stage2_benefits` | `4 × 2 × 4 × 5` | Reveal the chosen active-mask and chosen first-action slice only after first-group selection |
| `scoring_terminal_loss` | `2 × 17` | Score already-chosen paths only |
| `original_paths` | `2 × 2 × 2` | Replay gate: budget mode, method, request |
| `reserved` | `2` | Original reserved budget for each mode |
| `case_index` | `3` | Model index, pairing index, actor group index |

Budget modes are `equal, limit`; original methods are `Bellman, precommitted`.
For late benefits, the first axis is the active-request bit mask `0..3`, the
third axis indexes first actions `1..4`, and the final axis indexes final
actions `0..4`. A first action of zero leaves that request inactive. Distinct
active masks preserve the original small-batch floating-point execution
order and the original visibility rule. All model heads share state updates,
so alternate first decoder choices do not alter the hidden-state trajectory.

`plan_groups` accepts only forecasts and fixed menus/costs. `continue_groups`
accepts the chosen first-group menus and visible conditional benefit tables.
`score_selected` alone accepts terminal loss. The adapter evaluates each
counterfactual first group using its own legally active late block. This is
offline counterfactual evaluation, not an observation of all branches in a
real deployed request.

## Registered comparison

The new methods are the original independent-scenario Bellman planner,
fixed-marginal robust pure selection, and fixed-marginal robust mixed
selection. For every pair, all three use the original hard budget and exact
reserved total MAC. No additional paths or reduced-cost substitutions are
allowed. The original precommitted first group determines the reserved spend.

The ambiguity set contains every coupling of the same two uniform eight-point
marginals, including their independent product. It does not fit a correlation
parameter or assert that the empirical within-actor pairing establishes a
specific deployment law. Assignment solves give sharp worst/best values of
each supplied group table. The mixed solver solves controller and nature LPs
independently and checks a saddle certificate.

Mixed selection assumes one common coupling is chosen before a private draw
of the first group. Its reported actual performance is the exact weighted
expectation of `exp(1.5 × terminal_loss)`, followed by the same CE transform.
It is not the average of group CEs and not a single sampled deployment.

The scenario-wise continuation maximum inherits the original approximation
that sampled future feedback identifies the scenario. Neither marginal
calibration nor that information sufficiency is established by solving the
transport problem. Proxy robustness does not prove a true-output improvement.
All heldout actors have been used repeatedly by previous research, so this is
an exploratory audit. The six-sentence extension was registered in advance
and shares the same actor population.

## Running

`export_v10_scenarios.py` requires NumPy and a source directory containing the
14 exact files listed in `V10_EXPORT_EXPECTATIONS.json`. It reads authorized
copies of the original CACHE, EXTRA, and ten-model WORK. It reconstructs only
the original train/development regressions and rejects any digest or replay
mismatch before publishing a usable numerical cache. Output directories must
be new. No original source, dataset or checkpoint is modified.

```bash
python export_v10_scenarios.py \
  --source PINNED_SOURCE --cache CACHE --extra EXTRA --work WORK \
  --subset additional --output NEW_EXPORT_DIRECTORY

python run_v10_dependence.py \
  --cache NEW_EXPORT_DIRECTORY/scenarios.npz \
  --receipt NEW_EXPORT_DIRECTORY/summary.json \
  --output NEW_AUDIT_DIRECTORY
```

The second command requires NumPy and SciPy and needs no raw media, model
weights or original import closure. It imports only the frozen exporter
chooser helper and `joint_dependence.py`. The runner writes a numerical
ledger and public summary with source hashes, per-case mixture weights,
legal groups, prefix-selected continuation paths, coupling certificates,
actor-level results, and separate controller CPU/wall measurements.

Local non-data tests cover the fixed-MAC menu, active-mask information
boundary, correct exponential-moment mixture scoring, and the transport
solver. Passing those tests is separate from the mandatory real-data replay
gate. `V10_RUNNER_MANIFEST.json` records the frozen code and protocol hashes.
