# HCSN research and implementation audit — 2026-12-27

This delivery audits the fixed repository baseline and adds independently
qualified numerical and editing extensions. The complete interpretation is in
[RESEARCH_ZH.md](RESEARCH_ZH.md), the current editing literature in
[WEIGHT_EDITING_RESEARCH_ZH.md](WEIGHT_EDITING_RESEARCH_ZH.md), and the independent
review in [INDEPENDENT_REVIEW.md](INDEPENDENT_REVIEW.md).

The original goal of a general, faster multimodal foundation model remains
open. [BLOCKERS.json](BLOCKERS.json) separates the completed conditional results
from the remaining scientific and implementation requirements. Numerical
qualifications are not dataset performance or training-speed benchmarks.

## Fixed repository scope

Baseline: `c56c787266bb3f56fc28bab0330014bd4688e9c8`, tree
`b886e6c8675ae92bbea278b66a962f06adc0c452`. The inventory contains 21,103 paths,
20,106 distinct blobs and 5,914 observed remote heads. The five selected source
and documentation suffixes contain 11,648 fully scanned files, totaling
136,850,161 bytes, with zero missing or modified baseline files. The HCSN
selection contains 580 matching files. This is a complete path/text census and
a targeted substantive HCSN review, not execution of every branch or crate.

- [INVENTORY.json](inventory/INVENTORY.json)
- [HCSN_SOURCE_INDEX.json](inventory/HCSN_SOURCE_INDEX.json)
- [TRACKED_TREE.jsonl.gz](inventory/TRACKED_TREE.jsonl.gz)
- [TEXT_SCAN.jsonl.gz](inventory/TEXT_SCAN.jsonl.gz)
- [REMOTE_HEADS.tsv.gz](inventory/REMOTE_HEADS.tsv.gz)

## New source and qualification records

| Extension | Source and theory | Final local evidence |
| --- | --- | --- |
| Preserved sequential control edits, actual free-replay admission, atomic in-process adoption | [sequential_preserved_edit_20261227](../../tools/hcsn/sequential_preserved_edit_20261227/README.md) | [9 tests](../../tools/hcsn/sequential_preserved_edit_20261227/QUALIFICATION.json) |
| Continuous and actual RK4 contraction, constrained trainable cascade, nonfinite rejection | [moving_contraction_20261227](../../tools/hcsn/moving_contraction_20261227/README.md) | [final qualification](../../tools/hcsn/moving_contraction_20261227/results/final_verified/QUALIFICATION.json), [trajectories](../../tools/hcsn/moving_contraction_20261227/results/final_verified/TRAJECTORIES.npz) |
| External fixed-head targets, exact projected loss decrease, reachable control edit | [supervised_target_edit_20261227](../../tools/hcsn/supervised_target_edit_20261227/README.md) | [12 checks](../../tools/hcsn/supervised_target_edit_20261227/QUALIFICATION_current.json) |
| Finite-horizon causal targets, state-dependent features, shared-control obstruction | [temporal_target_edit_20261227](../../tools/hcsn/temporal_target_edit_20261227/README.md) | [30 recovered-run checks](../../tools/hcsn/temporal_target_edit_20261227/QUALIFICATION_recovered.json) |
| Finite-cascade layer scaling and explicit transient amplification | [scaled_cascade_20261227](../../tools/hcsn/scaled_cascade_20261227/README.md) | [24 checks](../../tools/hcsn/scaled_cascade_20261227/results/local/QUALIFICATION.json), [trajectories](../../tools/hcsn/scaled_cascade_20261227/results/local/TRAJECTORIES.npz) |
| Fixed two-dimensional inputs, six shared control parameters and forward-sensitivity Gauss-Newton over 64 steps | [forward_tangent_edit_20261227](../../tools/hcsn/forward_tangent_edit_20261227/README.md) | [35 final checks](../../tools/hcsn/forward_tangent_edit_20261227/results/final_verified/QUALIFICATION.json), [trajectories](../../tools/hcsn/forward_tangent_edit_20261227/results/final_verified/TRAJECTORIES.npz) |
| Matched forward/reverse gradients and identical projected-gradient optimization, with all candidates counted | [forward_reverse_cost_20261227](../../tools/hcsn/forward_reverse_cost_20261227/README.md) | [20 checks](../../tools/hcsn/forward_reverse_cost_20261227/results/local/QUALIFICATION.json), [trajectories](../../tools/hcsn/forward_reverse_cost_20261227/results/local/TRAJECTORIES.npz) |
| Physically reachable external targets, exact shared-control range condition and retained channel tradeoff | [feasible_target_control_20261227](../../tools/hcsn/feasible_target_control_20261227/RESULT.md) | [24 checks](../../tools/hcsn/feasible_target_control_20261227/results/prespecified/QUALIFICATION.json), [trajectories](../../tools/hcsn/feasible_target_control_20261227/results/prespecified/TRAJECTORIES.npz) |
| Common descent in the retained subspace, actual per-channel acceptance and complete rejection costs | [pareto_shared_control_20261227](../../tools/hcsn/pareto_shared_control_20261227/RESULT.md) | [24 checks](../../tools/hcsn/pareto_shared_control_20261227/results/prespecified/QUALIFICATION.json), [independent review](../../tools/hcsn/pareto_shared_control_20261227/REVIEW.md) |
| Common positive-definite curvature metric, two actual loss gates and fully counted factorization/solves | [curvature_pareto_control_20261227](../../tools/hcsn/curvature_pareto_control_20261227/RESULT.md) | [32 checks](../../tools/hcsn/curvature_pareto_control_20261227/results/prespecified/QUALIFICATION.json), [independent review](../../tools/hcsn/curvature_pareto_control_20261227/REVIEW.md) |

The contraction field bounds use interval arithmetic, followed by exact rational
matrix inequalities. Actual binary64 trajectories and VJPs are also measured.
Strict contraction is an encoder profile and excludes autonomous limit cycles;
the earlier oscillatory profile remains unchanged.

Layer scaling removes the small coupling budget for the finite feedforward
clock. The example has factor 0.9990005 and norm-conversion condition 1.2796e10;
actual original-norm displacement grows 18,654.77-fold before declining. Rate
and conversion cost must be read together. Arbitrary feedback and absence of
large original-coordinate transients are outside this result.

The supervised two-example task reduces actual SSE from 0.0499264031 to
0.0359102547. The six-step temporal task reduces actual SSE from 0.0218984088 to
0.0005912492 while retaining the measured prior trajectory. A stale-feature
negative control looks successful under teacher forcing but increases actual
free-run SSE to 0.0240121065, and is rejected. These are fixed-head synthetic
constructions with explicit finite capacity and reachability conditions.

The fixed-dimensional 64-step extension uses six shared controls, four free
directions after retention, and 128 scalar output residuals. Eight updates reduce
actual SSE from 4.115007701 to 0.629692798 with zero measured retained drift.
Training uses 1,088 cell steps and 12,683 successful-step root evaluations.
It uses analytical forward derivatives and Gauss-Newton, without a reverse
sweep. The 35-check `final_verified` record binds the current sources; the
26-check `local` record predates interface fixes. Their actual trajectory
archives are identical. This is a stateless candidate interface and a synthetic
fixed-head learning baseline, not a speed or multimodal result.

Its channel errors move differently: margin SSE decreases from 3.84125 to
0.11299, while Risk SSE increases from 0.27376 to 0.51670. The retained
[geometry diagnostic](FIXED_TARGET_DIAGNOSTICS.json) flags all 64 target pairs
outside the declared pointwise image. An [exact-real joint-loss inequality](TARGET_GEOMETRY_BOUND.md)
has a binary64 bound evaluation of 0.08451644. The original task and results
are retained; aggregate loss reduction is not per-channel or NDU improvement.

The matched cost experiment keeps that original task and uses identical
projected-gradient/Armijo optimization on both routes. Five alternating
gradient samples give median complete-evaluation times of 50.269 ms forward
and 45.555 ms reverse. The single three-update optimization has the opposite
ordering, 1.31202 s and 1.40556 s. Both observations, all 23 candidates per
route and the 54-root-evaluation difference are retained. Twenty checks verify
matching gradients, decisions and numerical trajectories. These small shared-CPU
measurements do not establish a general training-speed advantage.

A separately prespecified follow-up constructs a physically reachable target
trajectory without hidden shared teacher weights. Its actual per-time free
replay agrees within 3.33e-16, while the original six-parameter learner reduces
total SSE from 3.935174259 to 0.293059355 and increases Risk SSE from
0.040424373 to 0.071342307. Pointwise infeasibility is therefore not necessary
for the observed channel tradeoff. The 24 checks and 15 source identities retain
both outcomes. Injective output geometry makes exact shared-control range
membership necessary and sufficient for zero output SSE in this fixed class;
the measured control-fit residual 3.48843498 is a numerical diagnostic, not an
output-loss lower bound. The diagnostic fit is never used as initialization.

Using the same saved feasible targets and original initialization, established
two-objective MGDA with actual per-channel acceptance decreases margin SSE to
3.892693340 and Risk SSE to 0.035746145. Eight updates pass both gates, but
margin improves only 0.0528%, and 61 main-training candidates include 53
rejections. The fixed wrong-derivative negative control rejects all 17 actual
candidates. The 24 checks, 22 source identities and independent review preserve
all costs and limited progress. This is derivative-based constrained common
descent, not a new gradient algorithm or a training-speed advantage.

The final prespecified follow-up uses one common positive-definite curvature
metric and the same two actual gates. Its eight updates are accepted at alpha=1,
reducing margin SSE to 3.442388019 and Risk SSE to 0.030166789. All eight mixing
coefficients equal zero: this fixture chooses the preconditioned Risk-gradient
endpoint, with measured Margin improvement. Main candidate count falls to eight;
eight Cholesky factorizations and sixteen two-right-hand-side triangular solves
are counted explicitly. The 32 checks and 23 source identities also retain
17 rejected wrong-derivative candidates, including one whose total loss improves
but Risk loss worsens. This establishes the observed common improvements and
work counts, not a global Pareto/NDU optimum or a matched-quality speed result.

## Runtime and HIA

[README.zh.md](runtime/README.zh.md) records current HIA capability and the
actual HeptaRuntime/Colab execution. The first three extensions passed on
Colab CPU, with all 31 source bindings verified. All requested outputs were
collected and the owned runtime released. The 4.44749-second qualification
timer excludes provisioning/collection and is not a speed comparison.

- [Colab qualification.json](runtime/cloud_v2/colab/qualification.json)
- [Colab qualification_artifacts.zip](runtime/cloud_v2/colab/qualification_artifacts.zip)
- [VERIFICATION.json](runtime/cloud_v2/colab/VERIFICATION.json)
- [LIFECYCLE_PUBLIC.json](runtime/cloud_v2/LIFECYCLE_PUBLIC.json)
- [Frozen cloud source](runtime/cloud_v2/qualification_source.py)
- [Q30 byte review](runtime/Q30_RETAINED_BYTE_REVIEW.json)
- [Q30 build public projection](runtime/Q30_BUILD_PUBLIC_PROJECTION.json)
- [Q30 capture/cost projections and unresolved originals](runtime/q30_remaining/README.zh.md)

The temporal extension passed its separate [Colab v3](runtime/cloud_v3/README.md):
30 scientific checks and 21 source/scope checks, including the actual
stale-feature failure. All outputs were collected and the owned runtime
released. It used 272 cell steps, 3,208 root-equation evaluations and zero cell
VJPs; the root count differs from the local 3,211, without a speed claim.

HIA has a real integer native backend and a retained Q30 boundary kernel.
Full floating-point Call/Risk, matrix, special-function and training execution
are not established by those results. Three of five old redacted Q30 receipts
now have complete original/public field comparisons: build, capture metadata
and task cost. The format and supplemental wrappers still lack complete
originals. The original manifest and binding remain unchanged.

## Figures

![Synthetic qualification results](figures/synthetic_qualification_results.png)

The figure shows actual paired-trajectory contraction and actual supervised
SSE, with machine-readable provenance. It contains no real-data quality or
training-speed comparison. [SVG](figures/synthetic_qualification_results.svg),
[plot_results.py](figures/plot_results.py),
[source values](figures/synthetic_qualification_results_sources.json).

![Weighted contraction and original-coordinate transient growth](figures/scaled_cascade_transient.png)

The same two retained trajectories are shown in the proved weighted norm and
the original coordinates. [SVG](figures/scaled_cascade_transient.svg),
[plot_scaled_cascade.py](figures/plot_scaled_cascade.py),
[source values](figures/scaled_cascade_transient_sources.json).

![Fixed-dimensional trajectory learning](figures/fixed_dimension_trajectory_learning.png)

Actual accepted-update losses and free-running outputs against the explicit
external goals. [SVG](figures/fixed_dimension_trajectory_learning.svg),
[plot_forward_tangent.py](figures/plot_forward_tangent.py),
[source values](figures/fixed_dimension_trajectory_learning_sources.json).

![Feasible-target losses and full candidate counts](figures/feasible_channel_tradeoff.png)

The three frozen methods share targets and initialization. Separate channel
values show the tradeoff, and candidate counts include rejected attempts.
The common-metric run's Risk endpoint and additional matrix work are explicit.
[SVG](figures/feasible_channel_tradeoff.svg),
[plot_channel_tradeoff.py](figures/plot_channel_tradeoff.py),
[source values](figures/feasible_channel_tradeoff_sources.json).

## Reproduction

Use Python 3 with NumPy, SciPy and mpmath. Each qualification records the
versions and exact source hashes. Select new output names; existing retained
records must not be overwritten.

```bash
PYTHONDONTWRITEBYTECODE=1 python3 tools/hcsn/sequential_preserved_edit_20261227/qualify.py --output /tmp/hcsn-sequential-new.json
PYTHONDONTWRITEBYTECODE=1 python3 tools/hcsn/moving_contraction_20261227/qualify.py --out /tmp/hcsn-contraction-new
PYTHONDONTWRITEBYTECODE=1 python3 tools/hcsn/supervised_target_edit_20261227/qualify.py --output /tmp/hcsn-supervised-new.json
PYTHONDONTWRITEBYTECODE=1 python3 tools/hcsn/temporal_target_edit_20261227/qualify.py --output /tmp/hcsn-temporal-new.json
PYTHONDONTWRITEBYTECODE=1 python3 tools/hcsn/scaled_cascade_20261227/qualify.py --out /tmp/hcsn-scaled-cascade-new
PYTHONDONTWRITEBYTECODE=1 python3 tools/hcsn/forward_tangent_edit_20261227/qualify.py --out /tmp/hcsn-forward-tangent-new
PYTHONDONTWRITEBYTECODE=1 python3 tools/hcsn/forward_reverse_cost_20261227/compare.py --out /tmp/hcsn-forward-reverse-new
PYTHONDONTWRITEBYTECODE=1 python3 tools/hcsn/feasible_target_control_20261227/run.py --out /tmp/hcsn-feasible-target-new
PYTHONDONTWRITEBYTECODE=1 python3 tools/hcsn/pareto_shared_control_20261227/qualify.py --out /tmp/hcsn-pareto-new
PYTHONDONTWRITEBYTECODE=1 python3 tools/hcsn/curvature_pareto_control_20261227/qualify.py --out /tmp/hcsn-curvature-new
python3 research/hcsn_audit_20261227/validate_delivery.py --output /tmp/hcsn-delivery-new.json
```

Temporary output locations above are for a fresh local reproduction; publish
reviewed deliverables in the existing Git project. Full Rust CI has not passed
in this delivery. No Rust source was changed. Earlier workflows for commit
`e969d9655df25be1336bd429690f9956bb079117` ended cancelled; a missing local Rust
toolchain and sparse-checkout limitations are recorded in the research report.

## Published stages and recovery

| Commit | Stage |
| --- | --- |
| `22fd9717eef154bfc46d85686684940e79a01b40` | Preserved sequential editor |
| `205c840453a2d3dbd5b761b70e67f546ad4e8181` | Contraction theory, implementation and nonfinite fix |
| `c7763af26d06af9fa6d07eff4c0cb4f5a37b9384` | Supervised external targets |
| `e969d9655df25be1336bd429690f9956bb079117` | Local numerical records |
| `19ba9b3d5f821446ffc70206491add40b6951afe` | Preserved complete inventory and figures |
| `26069b90269ef3b66584c8d26677295daeb7a0b2` | Runtime, cloud artifacts and recovery evidence |
| `0629f1bed38265c4c9adeb2f5a62d3af7efe4b1e` | Causal temporal edits and fresh 30-check record |
| `f1a1d13153f9e098272121e17fb6fd447cd8ecd1` | Layer-scaled finite-cascade theory and implementation |
| `dbad620551ce4ffa2432780499af56ac64806816` | Scaled-cascade qualification and actual transient trajectories |
| `1dc642a0fa2ed57099c962476e4bbdd75de66ce9` | Research report, editing literature, review and remaining exits |
| `cdfe51492d0b68191685aba8306f327b0b4ff1ee` | Transient figure, source/link verification and Q30 public build note |
| `ab2f56475546fe5e75a064d99ba41400b0f9a024` | Independent temporal Colab execution, collection and release |
| `198f5d3ca2b9990d30324ad6f08abc34cf37ce7d` | Complete capture/cost original-byte projections and unresolved wrapper evidence |
| `4e636d94938096d9e3571ebcd03cf7c4a807c165` | Fixed-dimensional forward sensitivities and shared-control Gauss-Newton |
| `67eb35aecc0f6878160b84f378fb83bc7749bbf7` | Original fixed-dimensional training records and final 35 checks |
| `369d8da58bc97708a870e6cde91664215c93a795` | Matched differentiation costs, target-geometry obstruction and joint-loss bound |
| `bf0c17bac93e3cabe991dc5b399316f579554117` | Integrated fixed-dimensional results, honest channel plots and seven-group delivery checks |
| `9c85655f93dc465e3d43d9d441bf73a2a71721d2` | Physically reachable targets, shared-control theorem, single-run tradeoff and independent review |
| `2f810e42325f3f62a1a154f1bf48e18c3c60be58` | Actual two-channel common descent, failed-candidate costs and independent review |
| `be02ff2c7531e4d6d78022974bfcceecf5b89b91` | Common-curvature updates, exact candidate outcomes and independent saved-data reviews |

The concurrent WSP commit `c1024d731ec166ea1ba421d9ef15415785da47c6` is retained
in main's ancestry. Updates use expected-head checks without force pushing.
After transient executor storage was lost, already published sources and
persistent cloud artifacts were recovered. Temporal core and theory recovered
their original exact bytes; a new execution generated the explicitly named
`QUALIFICATION_recovered.json`. Missing older local receipts were not recreated.
