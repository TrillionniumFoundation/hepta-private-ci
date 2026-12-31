# Common curvature: both errors decreased, with eight accepted unit steps

The sole prespecified execution passed **32/32 procedural and numerical checks**.
The exact feasible target, original parameters, lambda .001 and eight-update
budget were retained. All five reviewed files and all 23 source/evidence identities
match the saved record. No tuning or additional scientific run followed.

Evidence: [QUALIFICATION.json](results/prespecified/QUALIFICATION.json),
[TRAJECTORIES.npz](results/prespecified/TRAJECTORIES.npz),
[PROTOCOL.json](PROTOCOL.json), and [THEORY.md](THEORY.md).

## Actual outcome

| SSE over 64 times | Before | After | Relative change |
| --- | ---: | ---: | ---: |
| margin | 3.894749886307322 | 3.442388018561509 | -11.614658% |
| Risk | 0.04042437282291203 | 0.03016678875684806 | -25.374751% |
| total | 3.935174259130234 | 3.472554807318357 | -11.756009% |

All eight updates passed both actual gates at alpha one, with eight main
candidates and no rejected main candidate. Retained actions and the independent
16-step zero-input trajectory both had exactly zero recorded drift.

**Every mixing coefficient was zero.** Since a weights the margin gradient,
this trial selected the preconditioned Risk-gradient endpoint throughout. The
margin gradient and actual margin gate were still evaluated and both objectives
decreased. This is not an empirical demonstration of varying an interior mixture
coefficient. Substantial margin and total error remain.

The maximum main scaled factorization residual was 1.2246792893e-16, and the
maximum scaled linear-solve residual was 3.2172363962e-17. The smallest main
linearized-trajectory distance to the upper clipping point was 1.2778620863.
These are ordinary binary64 diagnostics, not interval verification.

## Preserved negative controls

The identity-metric opposite-gradient case returned a=1/2 and zero combination.
The indefinite matrix failed its attempted Cholesky; the nonfinite matrix was
rejected before factorization. Those attempts are counted.

All 17 wrong-observation-derivative candidates were refused and the original
parameters were returned. At alpha one, actual margin SSE **decreased** to
3.583371538768814, but Risk SSE **increased** to 0.051950648608276424. Their total
also decreased, yet the Risk gate correctly refused the candidate. At the last
candidate, alpha 1/65536, both errors increased. The record does not claim that
every rejected candidate worsened both channels.

## Work, including failed controls

| Work | Main fitting | Complete qualification |
| --- | ---: | ---: |
| Sequence passes | 17 | 37 |
| Completed implicit steps | 1,088 | 2,272 |
| Successful-step root evaluations | 12,641 | 26,374 |
| Local Jacobians | 512 | 576 |
| Tangent column steps | 3,072 | 3,456 |
| Nullspace SVDs | 8 | 9 |
| Least-squares solves | 0 | 0 |
| Gram constructions | 8 | 9 |
| Metric requests | 8 | 12 |
| Cholesky attempts | 8 | 11 |
| Cholesky successes | 8 | 10 |
| Cholesky failures | 0 | 1 |
| Triangular solve calls | 16 | 20 |
| RHS columns across solves | 32 | 40 |
| Gradient combinations | 8 | 10 |
| Cell pullback/VJP calls | 0 | 0 |

The only failed Cholesky was the declared indefinite algebraic control, not a
main update failure. All 2,272 cell steps completed, so no failed-step root cost
is unknown in this execution. Independent counters record 33,766 phase-channel
calls, four setup cost inversions and 48 cost-excess evaluations. The numerical
API wrapper matches every Cholesky/triangular attempt, success, failure and RHS
count. There was no explicit inverse, general linear solve or extra condition
SVD/eigendecomposition. Saved targets were loaded; their generation and physical
witness replay were not repeated.

## Three preserved feasible-target methods

This comparison reads only saved records with identical targets and initial
parameters. All three accepted eight updates; their directions and acceptance
rules differ.

| Main-run quantity | Aggregate GN | Euclidean two-objective | Common-curvature two-objective |
| --- | ---: | ---: | ---: |
| Final margin SSE | 0.2217170476 | 3.8926933400 | 3.4423880186 |
| Final Risk SSE | 0.0713423069 | 0.0357461448 | 0.0301667888 |
| Final total SSE | 0.2930593545 | 3.9284394848 | 3.4725548073 |
| Candidate replays | 8 | 61 | 8 |
| Implicit steps | 1,088 | 4,480 | 1,088 |
| Root evaluations | 12,771 | 51,972 | 12,641 |

Sources: [aggregate GN](../feasible_target_control_20261227/results/prespecified/QUALIFICATION.json)
and [Euclidean common descent](../pareto_shared_control_20261227/results/prespecified/QUALIFICATION.json).

This common-curvature run improved both channels more than the Euclidean run
and used fewer candidate replays in this one fixed case. Its aggregate/margin
error remained much larger than the aggregate GN result, whose Risk worsened.
The added factorization/solve work must accompany any operation-count comparison.
This is not a controlled speed benchmark, an isolation of every causal factor,
or evidence of a general training advantage.

The method is known derivative-based preconditioned multiobjective optimization.
Zero VJP does not mean zero gradient. No global Pareto/NDU optimum, generalization,
real-task quality, spiking fidelity or large-model advantage is established.
Scientific experiments for this audit round stop here; remaining work is saved
evidence verification and release.

## Frozen evidence identities

- QUALIFICATION.json: 34040d3a7f4914a42eb37aa109f44d5ef4890f05da0d9607d15ca706e5e78236
- TRAJECTORIES.npz: 607587ad88d8bab26c9b4e15a7af7cac6c83d7734c3d283395aa1bdad2428885

This result note was written after the single execution and does not replace
or modify the prespecified files or their identities.
