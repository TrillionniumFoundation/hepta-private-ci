# Hepta HCSN repository audit — 2026-12-07

This is the repository workstream's independently inspected source and evidence assessment. The parent workstream is separately executing the previously frozen robustness evaluation. Metrics below labelled historical come from the retained earlier reports; they are not new runs by this auditor.

## Scope and source authority

The GitHub default branch observed in this session is `494689d10dde0883f9140b9ed6c42f1c97833fac` (2026-12-03 UTC). An isolated detached worktree was provided at `/workspace/scratch/37ba4b5281ae/hepta-audit`; no existing branches or files were changed by this audit. Its full Git tree contains 11,575 tracked files, including 6,567 `.rs`, 551 `.md`, 398 `.py` and 235 `Cargo.toml` files. The top-level inventory is 10,170 codex-rs, 313 qualification, 242 docs, 189 scripts, 153 .github, 125 tools, 118 sdk, 89 apps and smaller remaining directories. This is a complete path inventory, not a claim of semantic review of every line. The provided materialization was sparse (parent measured 2,283 tracked files present). Relevant source and recorded evidence were read locally and from exact GitHub refs.

All eight pages of branches matching `hcsn` were enumerated: 796 unique names, retained in `hcsn_branch_names.json`. This covers the matching branch names, not every source file on all 796 branches, and does not cover unrelated branches. The default branch alone is inadequate for research-state assessment.

| Relevant branch | Observed exact HEAD | Role |
|---|---|---|
| research/hcsn-rollover-audit-20261206-2eed | `594175c2801328694e706738ce84b86462d2a581` | Latest directly relevant operator/robustness research, dated 2026-12-07 01:13 UTC |
| research/hcsn-continuous-network-20261205-08cd | `951e6f06b6b5a0595a3714df7767426f8e71c546` | Complete-law task network, FP32 readout experiments |
| research/hcsn-reset-identification-20261204 | `359b2a2a6b4780c0892a60f4ae981833722ba480` | Original-price/reset work, GPU identification and gradient evidence |
| research/hcsn-error-contract-20261207-5ff3 | `df92003d9adf487552b83de5584ffbc740394641` | Separate exact arithmetic/error analysis, 37 commits ahead of main at query |
| research/hcsn-closedloop-certificate-20261207-5ff3 | `fd29c60b50bd730042a8ebcd3f3a63615504ad11` | Separate native substep/trace and closed-loop numerical analysis, 58 commits ahead of main |

GitHub compare returned exactly 300 files for both last two comparisons. That capped file list is not an exhaustive diff. The current source files explicitly discussed below were fetched independently.

## 1. Three distinct numerical model families must remain distinct

### Main native Pen phase model

`codex-rs/hepta-neuron/src/hcsn_pen_phase.rs` at main has 24 deterministic cells, eight 2D coordinate steps, ten classes, 1,025 two-channel table knots and an `HCSNPD01` payload (lines 10–18). At lines 162–194 it interpolates a fixed dual-price table, forms `gain_put*put - gain_call*call`, maps this to a bounded drive, integrates a leaky voltage analytically, detects the hit, resets and integrates the remainder, and emits filtered spike history plus continuous phase. It still contains an explicit event branch (`free >= 0.5`, line 181). The source supplies a useful bound: reset-to-hit time exceeds dt=.2 because drive<=1.85, so at most one event per bounded step. This scalar implementation is not the stochastic active-density model.

The fixture report `codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1.md` retains eight selected original raw rows, not a full-model accuracy evaluation. It explicitly records scalar/ATen class-tie differences and full-set maximum logit error .009765625. Successful fixture replay therefore cannot establish accuracy equivalence on another backend.

`hepta-agentd/src/hcsn_pen_model.rs` verifies this model-family/lineage and actually calls inference; its outputs carry DENY_ALL authority (line 264), which describes operation authority, not a prediction failure. It does not turn a different HCSN model into this artifact family.

### Main clock and frozen readout adapters

`hepta-neuron/src/continuous_time.rs:1–7` explicitly describes interval planning, not a numerical kernel. It defines causal left-edge held input, right-edge outputs and separates elapsed integration time from task forecast horizon and financial maturity.

`hepta-neuron/src/hcsn_shadow_readout.rs:11–18` declares seven features: expected event count, two marked counts, first-event probability, margin, occupation and continuation value. Lines 298–323 bind exact historical Python generator hashes and require `LegacyStepInitialActiveRisk`. Those Python paths (`qualification/hcsn_adaptive/batched_flow.py`, `qualification/hcsn_streaming/backend.py`) are absent from the current main tree. The main API verifies and consumes frozen feature rows rather than implementing those dynamics. `FrozenFlowRow` and comments distinguish legacy initial-active risk from full-population risk; the two are not interchangeable.

`hepta-learning-artifacts/src/hcsn_candidate.rs:103,122–133` requires 2–16 logical cells and a TaskLossBackpropagation receipt with corresponding gradient evidence. A readout-only or analytic reset-likelihood learner cannot be truthfully labelled that receipt. A new learning-rule contract must accurately record actual computation and tests while respecting existing owner/adoption responsibilities.

`multimodal_stem.rs` implements bounded Q24 affine modality projections, missing-modality masks and provenance; `shared_encoder.rs` is a shared-feature execution contract; `cell_head.rs:25–29` defines immutable affine action/value/uncertainty heads. These are useful integration seams, but their existence is not a trained multimodal foundation-model result.

### Research complete-law network

The latest directly relevant model has eight cells, 26 active mass bins plus a deterministic refractory queue. At base dt=.025 with delay .05 there are two queue bins: 224 stored state scalars and 216 independent simplex degrees. The model retains the distribution instead of replacing it by call/risk moments.

`qualification/hcsn_continuation_20261205/dynamic_network/model.py:20–40,92–119` implements killed-generator backward Euler, escape mass, reset injection, queue shift and a transposed tridiagonal reverse solve. The reverse pass includes absorption's derivative and recurrent feedback. `forward` lines 121–160 supplies ordinary task BP for input, bias, recurrent, readout and intercept parameters. This is executable code, not only a planned gradient algorithm. The audit inspected rate signs, matrix orientation, upper reflection, reset derivative and feedback chain and found no obvious local algebraic defect in these portions; it did not independently reproduce every saved historical gradient result.

There is an essential remaining identity gap: the actual eight-cell task network does **not yet propagate a learned free boundary per layer**. It freezes `reference.geometry(grid)` at model.py:54. `dynamic_flux_qualification/study.py:42–57` computes one `smooth_contract(.6,premium=.08)` price table and fixed reset mixture; the force is `x+.1*equity+.6*loss^2/(loss^2+.03^2)`. `model.py:125–128` transmits three state moments through recurrent weights. Its learned parameter list at lines 43–48 is input/bias/recurrent/readout/offset. The new endogenous-boundary differentiable operator is a separate module and is not automatically part of this network.

This task-training gap must not be confused with absence of any moving-boundary implementation: `hcsn_reset_identification_20261204/moving_boundary_qualification/` already has a two-cell, 104-node complete-state moving-log-boundary model, intercell boundary-level matrix U and the necessary -ell_dot coordinate term. Its retained 40-parameter complete adjoint checks pass (max absolute central-difference difference 2.51e-10 at predeclared epsilon1e-4). It optimizes no task: the run has zero training steps and a numerical observation/boundary tracking functional. A useful next increment is training and generalization of that full moving-boundary law on independent task labels, not another copy of its existing derivative demonstration.

An adjacent Dec7 branch does add a native full-state **substep**: `codex-rs/hepta-neuron/src/hcsn_population.rs` at fd29c60, retrieved into `adjacent_native_sources/`. It performs bounded FP32 26-active+2-age Thomas/escape/reset arithmetic with supplied rates. Its header explicitly excludes feedback, nonlinear rate laws, fitting and adoption. `examples/hcsn_population_trace.rs` replays original NumPy rate frames and emits native bits. It would therefore be inaccurate either to claim no native population work exists, or to claim that this substep establishes an integrated native HCSN network.

## 2. Scientific results already present and remaining failures

The old review at 594175c preserves the original task's FP64 hidden-BP comparison: HCSN MSE .23173663 vs state-matched tanh .17783754, with HCSN update time 32.64096s vs 5.00074s. Later fixed-feature affine fitting dramatically improved HCSN on that task. These are different learning procedures and should not be conflated.

The latest original attribution experiment retained 54 complete candidates, nine arms, six initialization seeds and two common populations (512 episodes each). Its independent archival review recomputed 648 evaluation rows and 108 clock comparisons; they are not 648 independent replicates. Historical means from POSTFIT_REVIEW:

| Condition | HCSN MSE | Interpretation |
|---|---:|---|
| ID delayed query | 0.0000213435 | Strong positive fixed-feature result on the declared synthetic task |
| Amplitude x1.5 | 0.000229734 | Best aggregate among nine controlled arms |
| Changed timing | 1352.583 | Severe failure, worst aggregate among arms |
| Input noise | 1.85499 | Worse than zero predictor |
| Internal dt/2 | 279.808 | Frozen head does not transfer to this internal clock |
| Internal dt/4 | 641.006 | Frozen head does not transfer to this internal clock |

Zero prediction MSE is .3507094213 on all but amplitude (.7890961979). The independently checked timing transformation preserves latent values/query target and changes message arrivals; it is not a swapped-label bug. Noise leaves target/masks unchanged. Internal dt refinement repeats the same held input and divides dt, preserving one-second physical horizon.

All probability states were finite and nonnegative with maximum mass error around 4.53e-6. The effective raw readout coefficient norm is 3.606e4–1.462e5: stable probability mass does not bound task sensitivity. A small feature shift is amplified by w/scale. Backward Euler semigroup mismatch and queue endpoint semantics supply concrete discretization mechanisms, while the conditioning explains why modest state differences need not imply modest output differences.

The old generic `force=x` arm was almost silent, so it was an unfairly weak universal baseline for a strong architecture claim. The current nine arms add full force/map factorial, affine and quadratic shape controls. Quadratic matching improves the comparison but is not equal tuning-budget evidence against generic SNNs or Transformers.

The frozen robustness follow-up trains affine heads on six views (ID, amplitude, timing, noise, dt/2, dt/4), with 256 latent training examples and 128 validation examples. These expand to 1,536/768 encoded trajectories but are correlated views, not independent labels. Eight ordinary ridge fits minimize pooled mean squared error; selection minimizes the worst validation-condition normalized MSE. This is not an exact minimax training solver. The fresh evaluation includes two declared new populations and unseen dt/8. At audit start this follow-up had a preserved complete fit and no evaluation; parent is now executing it without refit or protocol changes.

## 3. Existing mathematical work and what it means

`theory/FINITE_FLOW_GRAD.md` at 594175c derives analytical derivatives of first-passage CDF/density, exact finite renewal count/rate with positive deterministic reset delay, and linkage through an implicit QVI boundary. The active-point kernel can be differentiated across the finite-sum activation surfaces because positive-distance first-passage functions have flat zero-time extensions. Positive delay and reset/start margins are real assumptions. An initially refractory age atom has a discontinuous release indicator; zeroing its derivative would be wrong. The module explicitly excludes pretending those population transport terms are supplied by the boundary IFT.

`theory/STATE_CLOSURE.md` proves a useful structural obstruction: keeping mass and expected call/risk is equivalent to keeping three moments, which do not determine finite-horizon first-passage probability. A four-support nullspace construction gives equal moments and unequal spike counts. Continuous call/risk/boundary messages remain possible while full active and refractory-age distributions are retained internally. A compressed state needs its own closure analysis.

`weight_edit/MATRIX_GATE_FINDINGS.md` reports exact full column rank 25 for all 54 frozen 128x25 dyadic FP32 designs, checked by two finite-field eliminations. Preserving every stored training output exactly then permits only a zero affine-head update. Approximate retention, additional features/gates, restricted keys or hidden-dynamics edits remain possible, but no nontrivial exact-nullspace edit exists for those complete key sets. Nearly null numerical singular vectors are not exact nullspace directions.

This branch also contains `birth_death_compiler/` and `weightcode_replication/`, plus boundary JVP/VJP and finite-renewal tests. New work should extend these objects instead of re-labelling their existence as a new derivation.

The latest committed result files supersede the older pending-execution sentence in EXECUTION_RECOVERY. They were actually read and source hashes independently rechecked in this audit. `finite_flow_gradient_results.json` reports all ten gates passing, primitive scaled derivative error 7.40e-10, composed VJP error at most 3.12e-10, adjoint identity error below 8e-16 and FP32 output/derivative error below 2.8e-8. `finite_renewal_results.json` reports all nine gates passing, full-state composition count error 2.51e-13 and 100,000-path exact first-passage Monte Carlo checks for three drift regimes plus a mixed initial law. `operator_results.json` reports all available gates passing but explicitly says the optional Torch dependency was absent; no Torch gradcheck result exists there. `results.json` includes 288 boundary/QVI settings and an explicit counterexample to assuming a delay queue has no extra tick. These are retained CPU qualification records, not newly executed measurements by this workstream and not a proof for every coupled network.

## 4. Exact recovery completed by this workstream

The frozen robustness source and inputs were restored under `/workspace/scratch/37ba4b5281ae/hcsn_snapshot/qualification/` with original directory structure. All 17 entries of the original SOURCE_SEAL were fetched in base64 and SHA256 checked exactly. The candidate archive is 63,991 bytes, SHA256 `f366f4afbdd3c780a3c094b75e916a4aaa5f20a6dc8fe709246882552d367906`. FIT, QUALIFICATION, SOURCE_SEAL, CANDIDATES_SEAL, RECOVERY_RECEIPT, training/validation NPZ and original attribution candidates were restored. The 11,281,842-byte fit_arrays NPZ exceeded connector transport; parent recovered it directly from the pinned raw URL and verified its original checksum. This recovery did not create new fit candidates.

`run_robustness.py:148–163` checks all original evidence hashes, all source hashes, Python 3.12.16 / NumPy 2.3.5 / SciPy 1.17.0 and all four thread settings equal to one before exclusive evaluation-start creation. The verifier independently checks source/evidence hashes, candidate completeness, hidden identity, all ridge/validation computations, predictions and clock differences. It does not replay the hidden encoder, so an additional independently coded selected trajectory check answers a different question.

## 5. HeptaRuntime resource route

The successful committed historical Kaggle route is on `rog`, `/home/qian-qi/.local/bin/hepta-compute`, with provider kaggle/account qiqian/source under `/home/qian-qi/HeptaRuntimeTasks`, accelerator T4 and explicit timeout/artifact names. Historical task `hcsn-reset-mixture-20261204-v1` completed and retained GPU outputs; the report distinguishes roughly 18 minutes of queue/lifecycle from 16.975 seconds of program wall time. The original .npz artifacts and receipts are under reset-identification `reports/kaggle_reset_20261204`.

A later historical third-seed task had unresolved provider submission effects after max-two-session capacity and a 403 inspect. That fact is not permission to duplicate the job, rotate accounts or ignore provider state. Old EXECUTION_RECOVERY describes rog as unreachable at its then-observed time. Parent's **current** fresh observation says rog is healthy and the real Kaggle router now reports ready accounts and substantial quota; that supersedes the historical connectivity limitation for new work. Parent separately reports Colab allocation-unknown blockers. This auditor did not submit or cancel any cloud job.

## 6. Research decisions supported by the audit

1. Complete the already sealed robustness evaluation and its independent artifact review first. Preserve every condition and distinguish seen nuisance generalization from new internal-mesh transfer.
2. Treat learned/free-boundary intercell propagation as a concrete new model integration, because current task network transmits fixed-geometry moments. Wire endogenous-boundary derivatives, density transport and refractory-age state consistently before claiming that objective is implemented.
3. Establish task-output sensitivity bounds alongside probability invariants; a conserved distribution is insufficient for a huge affine head. Compare regularized heads and moment-compression approximations with their declared tradeoffs.
4. Preserve the native phase, frozen-seven-feature, full-law research and native population-substep identities. Their checkpoints and training receipts are different.
5. Direct readout fitting is useful BP-free learning for a fixed representation. Exact old-key preservation is rank constrained. Hidden operator edits need a declared semantic feasible set and measured retention; readout speed alone is not end-to-end learning speed.
6. A large multimodal or Transformer superiority claim needs matched data/model/update budgets and trained competitive baselines. Current evidence establishes finite mechanisms and specific tasks rather than that claim.

## Pinned source links

- [Latest directly relevant HCSN research](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/594175c2801328694e706738ce84b86462d2a581/qualification/hcsn_rollover_audit_20261206)
- [Historical full attribution audit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/594175c2801328694e706738ce84b86462d2a581/qualification/hcsn_rollover_audit_20261206/POSTFIT_REVIEW.md)
- [Current model and reverse pass](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/594175c2801328694e706738ce84b86462d2a581/qualification/hcsn_continuation_20261205/dynamic_network/model.py)
- [Fixed geometry construction](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/594175c2801328694e706738ce84b86462d2a581/qualification/hcsn_reset_identification_20261204/dynamic_flux_qualification/study.py)
- [Finite boundary-flow derivatives](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/594175c2801328694e706738ce84b86462d2a581/qualification/hcsn_rollover_audit_20261206/theory/FINITE_FLOW_GRAD.md)
- [Exact state-closure obstruction](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/594175c2801328694e706738ce84b86462d2a581/qualification/hcsn_rollover_audit_20261206/theory/STATE_CLOSURE.md)
- [Exact readout-rank gate](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/594175c2801328694e706738ce84b86462d2a581/qualification/hcsn_rollover_audit_20261206/weight_edit/MATRIX_GATE_FINDINGS.md)
- [Main native phase inference](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs)
- [Adjacent native population substep](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fd29c60b50bd730042a8ebcd3f3a63615504ad11/codex-rs/hepta-neuron/src/hcsn_population.rs)
- [Successful historical Kaggle route](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/594175c2801328694e706738ce84b86462d2a581/qualification/hcsn_reset_identification_20261204/reports/kaggle_reset_20261204/EXECUTION_REPORT.md)

## 7. New executable increment prepared in this session

The new `/workspace/scratch/37ba4b5281ae/moving_boundary_task` package implements a four-cell full-law task network with 116 stored state scalars and 161 trainable parameters. It is an increment beyond the already committed zero-training two-cell moving-boundary qualification: the new CLI qualifies all gradients, trains all hidden/controller parameters on the delayed-query task with three fresh initialization/training pairs, seals candidates, then creates new held-out populations. Its matched control has the same full active/age/controller state and parameters, but uses its auxiliary state as fixed-wall current control rather than a physical moving wall. The two are distinct declared physical models; the omitted-wall-velocity derivative is used only as a wrong-gradient numerical negative control.

The moving arm has a saturating controller velocity, explicit scaled log-boundary state, real off-diagonal boundary-level transmission, and the mandatory relative-coordinate velocity correction. Geometry remains a frozen finance-informed local stationary table, not a new solution of a coupled moving-boundary financial HJB. The model retains the finite-volume/refractory discretization and its extra-tick renewal bias, which is stated in the protocol and measured through clock views. Initial active and reset distributions are fixed in relative coordinates and move physically with the boundary.

The first complete local numerical qualification passed all 322 coordinate derivative checks, a second parameter-seed joint direction, dense forward/transpose solves, all parameter-block nonzero gradients, mass, nonnegativity, physical-coordinate identity, actual boundary motion and intercell level transmission. Maximum individual derivative error was `9.8061e-11`; mass error at most `1.3323e-15`; omitted-wall-velocity gradient discrepancy was `0.0030626`. This establishes the finite pilot's numerical backward pass, not task accuracy. The independent theory agent separately read and checked its adjoint paths. The development attempts and a prediction-free population-generator semantics check are disclosed in `DEVELOPMENT.md`; final untouched evaluation seeds were changed before any fit and the final source seal is requalified.

The fixed protocol calls for 80 full-batch Adam steps per arm/seed, fixed train-only normalization, a separately selected strong eight-ridge frozen-head comparator, all nine checkpoints and all 80 pre-update training predictions, and two unseen populations with six correlated evaluation views. The joint predictor may select step zero, which must be reported as hidden training attempted but not used. A complete run has 144 inference rows, three independent initialization/training pairs, and two common test populations. No model win is a qualification gate. No task training or held-out model inference had been executed by this child at this handoff. Parent will run the sealed experiment on the available Kaggle route. CPU float64 NumPy arithmetic is explicit; this pilot provides no GPU-speed claim.

## 8. Complete-tree and source-reference coverage ledger

The follow-up read-only audit is in `/workspace/scratch/37ba4b5281ae/audit_coverage/COVERAGE_AND_BLOCKERS.zh.md`, backed by complete JSON inventories. Research base594175c has 12,651 tracked paths; compared byte identities against main494689d's11,575, it adds exactly1,076 paths and changes/deletes zero existing paths. All additions are in three qualification families (488 continuation,484 reset-identification,104 rollover audit). The new scientific work was therefore not integrated into any existing main Rust runtime source at that research base.

All111 Python modules in the HCSN-named qualification families were catalogued with AST entrypoints/imports (76 explicit CLI entrypoints, no syntax parse failures). This catalog is not represented as111 full semantic audits. The complete scientific source/result inventory includes1,087 paths, of which1,076 new research paths are materialized and11 inherited native-reader/repair paths are visible in the full tree and separately available from main.

All12 historical Python producer paths named by the native shadow-readout fixture are absent from both trees. The Rust loader compares historical hash strings rather than opening these paths, so this is provenance/reconstruction and new-model integration closure, not a runtime file-open bug. The exact new full-law model does not satisfy the old seven-feature/legacy-risk contract automatically.

Across427 scientific manifest file-hash references:241 match their resolved paths,67 have exact archived copies elsewhere,2 match archived split results,99 differ only by the terminal LF documented in SOURCE_BYTE_ALIGNMENT, and18 are three repeated references to six upstream fullphase preparation paths absent from the pinned tree. Failed precision source copies were found as `.py.txt` and verified; they are not missing. The frozen fullphase launchers and fixture data remain available for exact execution without rebuilding those historical preparations. The17-file continued robustness bundle was independently restored exactly, not admitted through a newline waiver.

The expanded capability matrix expressly retains **actual full-network GPU evidence**: historical 24-cell phase/conjugate CircleNet classifiers, mostly2,194 parameters, eight arms,128 BP updates, original T4 seeds65003/65017, each with5,680 independent recovery checks. These are distinct from the newer full active-density+age moving-boundary network and from the two-degree-of-freedom reset-mixture CUDA optimization. Saying there is no GPU whole-network training anywhere in the repository would be false; saying the new complete-law moving-boundary network already has that GPU implementation would also be false.
