# Actual five-parent Renewal interventions: results and mechanism audit

These are completed executions on the five original 85 -> 48 -> 4 Renewal-policy checkpoints, fits 11, 23, 37, 53 and 71. Each fit used its authenticated 32 historical GEN worlds (160 worlds total). The 196-coordinate shared readout contains 147 continuation-Q coordinates and 49 Belief coordinates. Inputs and complete graph slices were recovered byte-for-byte before execution. No fresh world, held-out sample, production model or market return was introduced.

The original reporting gate requires mean utility improvement > 1e-8 and worst-world loss <= 0.05. Q147's stronger certificate also requires all-node nonnegative old-policy advantages, the selected target and preserved path, and the original F64 sign checks. The two requirements are reported separately. GEN was used for intervention design, so these results are development evidence, not fresh validation.

## Results

All numbers are candidate minus parent utility, averaged over each parent's 32 original GEN worlds. Each JSON contains full-precision values, original result byte counts and SHA256 digests, source/protocol pins and work counters.

| Fit | R2 Q rank-one | R2 B rank-one | Safe Q147 V1 | Full analytic bank | One-node bank |
|---:|---:|---:|---:|---:|---:|
| 11 | +0.001160382 | +0.000534989 | +0.001191632 | +0.001127286 | +0.000878777 |
| 23 | -0.004695777 | +0.000037817 | +1.56e-16 | -0.001079449 | -0.000644549 |
| 37 | -0.000355736 | +0.000005816 | +0.000034889 | -0.004894380 | -0.001700610 |
| 53 | -0.002808773 | +0.000185871 | +5.72e-17 | +0.002030317 | +0.001323486 |
| 71 | -0.008530465 | +0.000024946 | +0.000158069 | +0.005654452 | +0.002202652 |
| Original GEN gate | 1/5 | 5/5 | 3/5 | 3/5 | 3/5 |

Sources: [R2](R2_GEOMETRY.json), [Q147](Q147_V1.json), [bank interventions](BANK83.json). Safe Q147 has a full exact path certificate on fits 11, 23, 37 and 71; only 11, 37 and 71 also pass the original improvement gate. Fit 53 fails actual all-graph safety. A successful solver or small norm never replaces the actual-policy checks.

## R2: the same local objective has different global effects for Q and Belief

The fixed R2 method selected one useful old-occupied state for each editable row family and compiled the minimum isolated row response into a rank-one weight displacement. It also evaluated an exactly opposite displacement control. This is a label/task-supervised analytic construction with scalar boundary searches, not a neural training run or an unconstrained GPT interpretation of raw weights.

Every Q edit had a positive ideal single-node effect, but shared weights changed other decisions. Four of five full policies lost utility. The worst-world changes were -0.001, -0.183874, -0.0125, -0.149494 and -0.278033. All five changed two or three originally occupied actions. The opposite-Q controls passed no improvement gate.

The five Belief edits changed exactly one originally occupied action, although they changed 8-26 actions across the complete graph. Each selected action was terminal. All five improved utility and had zero worst-world loss. Their original F64 whole-policy effects matched the isolated intervention effects; opposite-B controls passed no improvement gate.

There is a useful conditional explanation. If an intervention preserves every old-reachable action except one node, and the new action terminates at that node, it cannot open a previously unreachable continuation branch. Its effect is the old occupancy times the changed action's old-policy advantage. The existing five candidates are consistent with this argument. R2 itself checked performance-difference identities with ordered-F64 tolerances; a later independent Fraction check of these already sealed candidates remains separate work. This report does not upgrade the R2 numerical checks into exact certificates.

Occupied hidden matrices had numerical rank 49 for all five fits at relative SVD tolerance 1e-10. No exact hidden alias or missing dimension is inferred. First-divergence radii are numerical estimates, not outward-rounded impossibility bounds.

## Q147 V1: protect the complete policy, then preserve a beneficial path

The Q147 compiler fixes Belief, obtains exact old-policy advantages from the stored finite DAG, and excludes negative-advantage actions at every graph node, including nodes with zero old occupancy. It also preserves one positive-edge old-policy path and forces a positive-advantage target at its end. These conditions give a sufficient exact stored-graph improvement bound when the serialized candidate's actual actions satisfy them.

The minimum-norm affine problem uses bounded dual-coordinate optimization. This is zero neural backpropagation, but it is numerical optimization. A Fraction dual lower bound concerns only the recorded halfspaces. Failed convergence is not a proof that the original joint 196-coordinate family is infeasible.

The same-target unprotected ablation passes the original GEN gate on fits 11 and 37, but none of its five candidates is safe on every graph node. The protected version passes both its path certificate and original gate on 11, 37 and 71. It prevents the large losses observed in the unprotected 23 and 71 policies.

Two real blockers are preserved. Fit 23 chose advantage 4.976844745494484e-15; fit 53 chose 1.862121568052544e-15. Minimum parameter-distance ranking put these negligible targets first, even though the unchanged quality gate requires mean improvement above 1e-8. Fit 53 also exhausted 64 sweeps with maximum violation 1.0124322287715016e-6 and failed the actual all-node check. Neither is reported as a repair.

A subsequent, separately frozen one-factor study may require the preserved-path bound to exceed 32 times the original mean gate before applying the same norm ranking. It must retain V1, the original 64 sweeps, radius, margins and acceptance gate. No result from that new study is included here.

## Bank83: prior-method correction and new controls

**The complete analytic posterior bypass is an existing method.** At original source commit [def96748960a30eaf917bd43a368cfddddfd547f](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/def96748960a30eaf917bd43a368cfddddfd547f), `semantic/planning.py::WorldPolicy.feature` retained `bank[7]`, and `scores(structural="P")` used it for the two terminal scores. `run_value_study.py::oracle_diagnostics` also included B_ORACLE on these original GEN inputs.

The prior [RESULT_SUMMARY.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/evidence/RESULT_SUMMARY.json) already reports equal-parent utilities KEEP=0.237746652729, B_ORACLE=0.238314298020, Q_ORACLE=0.328957839060 and BOTH_ORACLE=0.332382079937. It already shows that B-only substitution hurts fits 23 and 37. The full-bank arm here reproduces that earlier intervention; its mean gain is not a newly discovered capability or a weight edit. This attribution addendum leaves the pre-execution protocol and all original results unchanged.

The new controls rebuild the original 85-coordinate representation, verify the hidden-state replay, swap the terminal signs while preserving their magnitudes, and intervene at one deterministically selected old-occupied node. The single-node selection used the largest absolute predicted effect, including harms, rather than choosing only a positive result. All four arms were sealed before intervention evaluation.

All 160 hidden replays were bit-identical. The computed bank posterior differed from graph posterior by at most 3.33e-16. The original Belief mean-squared errors ranged from 0.000574 to 0.000862; the bypass reduced them to roundoff. Nevertheless, the complete bank arm lowered utility on fits 23 and 37. Their mean reward improved by 0.002222 and 0.006564, while expenses increased by 0.003301 and 0.011459. Their terminal-to-continuation performance-difference contributions summed to -0.125738 and -0.170649 over the 32 worlds.

The sign-swapped arm preserved continuation/STOP actions, occupancy and fees bit-for-bit in all 160 worlds. Its reward identity residual was at most 4.44e-16. It failed every quality gate and lost about 0.71-0.82 mean utility. This confirms terminal orientation matters without confusing it with the separate decision of whether to continue.

All five single-node interventions passed the exact stored-DAG identity, including the two harmful ones. Thus reducing posterior error alone is insufficient: Q and terminal scores jointly define a stopping policy. The full-policy PDI decomposition and the single-node harms identify a decision-boundary problem in this own-law model.

The posterior is calculated from the model's own stored law, confusion process and current history. It is not a hidden future label, external truth or market forecast. The original terminal rewards are +1/-1 and there is no added submission fee. STOP geometry alone therefore does not establish an objective defect. SUBMIT_0/1 are not financial Call/Put channels.

## Work and evidence boundaries

| Completed execution | CPU seconds | Original F64 policy DPs | Head calls / rows | Hidden calls / rows | Additional exact work |
|---|---:|---:|---:|---:|---|
| R2 geometry and rank-one probes | 1.846207239 | 810 | 810 / 361880 | 0 / 0 | 25 exact radius checks; PDI was F64 |
| Q147 V1 and unprotected control | 9.576139801 | 480 | 480 / 217122 | 0 / 0 | 800 exact DPs, 320 occupancy passes, 160 maximum-path passes |
| Bank reconstruction and controls | 7.601245748 | 485 | 160 / 72374 | 160 / 72374 | 15 exact DPs, 10 occupancy passes |

Q147's stored `independent_exact_policy_DPs=640` counts postcheck DPs only. There were also 160 old-policy planning DPs, for 800 total. The 160 maximum-path passes are not occupancy passes. Its 2,554,474 coordinate visits, 169 sweeps and all other planning work are included in measured CPU. R2 additionally used 189,952 scalar bisections, 898 row constructions and five SVDs. Bank reconstruction attempted and completed 236,654 checked matrix calls. The JSON files retain full counter breakdowns.

These are bounded CPU experiments with cached features where specified, not training speed comparisons. All three executions used zero neural BP, zero new worlds and zero production promotions. Raw private models, graphs, scores, actions and serialized candidates remain outside public Git. This directory contains reserialized public aggregates bound to the original private result digests; the aggregate digests are not substituted for the original-byte digests.

The exact checker preserves stored edge weights as dyadic Fractions and does not silently normalize outgoing sums. Its proof applies to a finite nonnegative weighted DAG. Original F64 utility gates remain independent. Neither a mathematical certificate nor GEN gain establishes external generalization, financial profit, full NDU optimality, or closure of financial First-Passage/Reset and Call/Put defects.

## Sources and independent checks

- R2 source and frozen protocol: [PR7387](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7387), exact executed commit and original result digest in R2_GEOMETRY.json.
- Q147 source and frozen driver: [PR7390](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7390). Independent static review covered core 97c23dfd09136a2f8a839c3769d54a5b350d2678 and driver 296464611de1ae4062bbd7f9c9b0df3b78030a2d. This review did not replace the real executions reported here.
- Bank protocol [PR7394](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7394) and executable [PR7398](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7398). The existing-method correction above supersedes any reading of the new experiment as a novel full-bank bypass.
- Every experiment binds original protocol SHA256 `adca7eed0c7dc63a5d884fc44f8e8431d7dae56eb44d0566d522eb8dae405d10`; the five models and graph/H slices came from that fixed source inventory.
