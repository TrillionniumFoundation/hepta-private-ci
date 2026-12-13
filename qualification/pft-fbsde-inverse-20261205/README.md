# PFT boundary inversion and decentralized qualification

Completed research experiments, 2026-12-05. This package contains six experiments, their full numerical records, independent reviews and a completed hepta-runtime Kaggle reproduction of the first three experiments.

## Experiments and evidence

| Experiment | Code and notes | What was established |
| --- | --- | --- |
| Endpoint identifiability and baselines | [endpoint_inverse.py](endpoint_inverse.py), [BASELINES.md](BASELINES.md) | Exact endpoint fits can have different generalization; same-width feature baselines; sufficient-statistic equivalence and retention assumptions |
| Brownian drift and variance inverse | [analytic_boundary_inverse.py](analytic_boundary_inverse.py), [ANALYTIC_INVERSE.md](ANALYTIC_INVERSE.md) | Conditional direct parameter inversion, independent finite-difference PDE checks, sampled passage times, noise, reset/dual and interval feasibility |
| Four-process neighbor ring | [peer_stats_ring.py](peer_stats_ring.py), [PEER_RING.md](PEER_RING.md) | Peer statistical agreement, necessity of cross terms, provenance guards and a coherent poisoned contribution |
| External terminal-label bridge | [terminal_supervised_inverse.py](terminal_supervised_inverse.py), [terminal_supervised_notes.md](terminal_supervised_notes.md) | Independent teacher labels, repeated-label probability estimation, restricted dynamics learning, calibrated uncertainty and model misspecification |
| Spatial generator-field inverse | [field_generator_inverse.py](field_generator_inverse.py), [FIELD_GENERATOR.md](FIELD_GENERATOR.md) | Two observed value functions identify a one-dimensional coefficient field under rank conditions; derivative noise can make the inverse unstable |
| Real finite-volume observer and native inverse | [experiments/native_finite_first_hit.py](experiments/native_finite_first_hit.py), [notes](experiments/native_finite_first_hit_NOTES.md) | Pinned upstream generator, independent exponential-clock verification, scalar-q NLS and a conditional full-response direct inverse |

Every code file has a corresponding results JSON. JSON files in Git use compact serialization; parsed content is retained, but byte hashes may differ from locally preserved pretty-printed outputs. Original cloud artifact hashes are retained in the router receipt.

## Strongest constructive result and its information requirement

The native experiment calls unmodified finite-volume source snapshots from unmerged PR #6835, pinned to commit 3fea71b963e5106db085c9147ad73c1cdabee550. It does not use or modify the mainline production loader.

For a known drift-sign branch, the actual generator is linear in drift magnitude and diffusion variance. Full active-state first-hit responses yield a linear inverse. Physical consistency, shared variance, the inverse-tanh domain, affine-drive rank and actual forward evaluation are checked before accepting a native parameter mapping.

The example recovers three drive coordinates and one sigma configuration coordinate with maximum error 8.88e-16 and held-out native response error 2.33e-15. It uses 648 response values. The scalar-q nonlinear-fitting comparison uses 27 values. This is not evidence of an advantage under the same information budget.

The first-hit observations do not identify writer, readout or LLM parameters. Synthetic native parameter recovery is inverse qualification, not a demonstration of additional task learning. The external-label experiment is a separately specified restricted model.

## Independent review and cloud status

- [Terminal-supervision review](terminal_bridge_review.md) checks the mathematical bridge and distinguishes proved statements, proposals and executed experiments.
- [Spatial-field review](field_generator_review.md) checks the coefficient formula, grid independence and noise/regularization limits.
- [Native observer review](experiments/native_finite_first_hit_review.md) checks generator orientation, independent verification and native mapping conditions.
- [Kaggle reproduction](CLOUD_REPRODUCTION.md): the original three scripts completed through hepta-runtime on Kaggle CPU with private visibility and network disabled. All 149 listed scientific summary values matched the stated numerical tolerance.
- The three later experiments ran locally. A subsequent hepta-runtime read request returned UNAVAILABLE before dispatch; no additional cloud execution or runtime activation is claimed.
- [Formatting gate](FORMAT_GATE.md): the attempted isolated worktree could not be created because of the operator account's disk quota. `just fmt` was therefore not executed.

## Reproduction

The first five scripts require NumPy/SciPy and can run directly with `--output`; the notes record repetition budgets and thread settings. The native experiment additionally requires Torch and the sibling `sources/PR-6835` directory in this package. It checks both upstream Git blob identities and resolved import paths before execution. Run it from the repository root using the command in its notes.

No model download, owner publication, production activation or long-running scheduled task is part of these experiments. Small CPU timings are diagnostic and do not measure total model/data acquisition, communication, evaluation or language-model training cost.

## Remaining claims not established

General prompt/answer pairs do not uniquely recover a full LLM parameter field; exact symmetries and missing observation directions remain. This does not preclude learning a useful regularized representative.

The package does not establish hidden multi-cell credit assignment from text, full-backbone learning, real-user capability transfer, whole-model cost superiority, privacy, Byzantine robustness, WAN consensus, or compatibility with the production Hepta consumer. The four-worker ring is a single-host IPC experiment with common coordinates and versioned statistics.
