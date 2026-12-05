# HCSN audit and reset-identification research

This package records a source-pinned audit, mathematical derivations, original-price reset experiments, and independently checked CUDA evidence. Start with the [Chinese report](REPORT.zh.md), then the [latest fit53 review](LATEST_FIT53_REVIEW.md). It does not claim an entire model can be trained without BP, broad multimodal superiority, completion of every project blocker, or twenty hours of work before that time has actually elapsed.

The audit baseline is `494689d10dde0883f9140b9ed6c42f1c97833fac`. Subsequent research heads are individually pinned in [research_sources.json](reports/audit/research_sources.json). The research draft is [PR #8033](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8033).

## Evidence map

| Question | Evidence and scope |
|---|---|
| What was inspected? | `reports/audit/`: all 11,575 main-tree file paths read and hashed; focused semantic review of the relevant model, training and adoption paths |
| Does reset-mixture fitting have a convex objective? | `reset_mixture.py`, `PROTOCOL.md`, `theory/`: fixed conditional kernels and identified post-reset observation intervals; latent reset classes are not supplied |
| Do the weights improve original-price dynamics? | `hx_reset_bridge/`: three fixed synthetic seeds, event/price/renewal outcomes and independently checked discretization |
| Do benefits survive repeated events? | `hx_reset_transient/`: common initial condition, hard refractory queue, repeated resets, independent renewal convolution; original coarse-grid failures retained |
| What about combined discretization error? | `hx_reset_transient_combined/`: one predeclared additional mesh; successive-grid differences, not rigorous continuum error bounds |
| Was the optimizer measured on a GPU? | `reports/kaggle_reset_20261204/`: actual T4 device calculation and complete raw arrays, source identities and lifecycle receipts |
| Was the GPU output independently checked? | `reports/gpu_validation/`: validator frozen before outputs; 24 primary candidates pass; a slower Newton panel and incomplete raw support-control evidence remain explicit |
| Are original-price activations expressive? | `architecture/`: conditional use of classical approximation theorems, phase-alias analysis and numerical conditioning counterexamples |
| Does the feedback have a threshold mechanism? | `drift_diagnostic/`, `phase_followup/`: original fixed-input behavior, a detected candidate saddle-node, conditional rate/gradient asymptotics and retained quadrature warning |
| Does current weight programming already work? | `LATEST_FIT53_REVIEW.md`: actual finite TRAIN-domain safe Q edit, broader failure cases, hidden-credit and target limits |
| Can the selected observations determine future credit? | `fit53_observability/`: the actual 33-state reference and READ contract; 18 exact certificates, with explicit limits concerning the original encoder and reachable beliefs |
| Does the real encoder discard its own belief? | `fit53_encoder_contract/`: actual 85-input layout and exact rank-42 certificate; the 48-hidden real-arithmetic map is injective in mass+bank given all 43 public features, without certifying correct beliefs or subsequent decisions |
| What do the newest repository studies change? | `reports/audit/LATEST_BLIND_AND_QWEN_REVIEW.zh.md`: published blind256 retention failures and Qwen inference-configuration controls; reviewed evidence, not new model runs |
| Are the new stationary operators checked? | `normalized_flux/`: positive-kernel values, independent BVP sensitivities and Torch autograd; original physical residual failure remains explicit |
| Is recurrent dynamic BP correct? | `dynamic_flux_qualification/`: two cells, fixed positive active solver and hard delay queue; 18-parameter adjoint/finite-difference qualification, including feedback and initial-state derivatives |
| Can direct editing replace whole-network training? | `normalized_flux/DIRECT_EDITING_FEASIBILITY.md`: exact fixed-feature and retention conditions, inverse conditioning, and analytic counterexamples |
| Where are the recovered fullphase GPU outputs? | `reports/fullphase_runs/`: two original T4 seeds, original byte parts and whole hashes; seed65029 remains unresolved |
| Are all remote checks green? | `reports/ci_diagnosis/`: two first-head representative jobs fail on existing registry HTTP401 before compilation; later heads require their own CI status |

The fullphase source-recovery package under `reports/fullphase_replay_20261204/` is separate from reset-mixture training. Its final lifecycle and independent scientific outcome must be read from actual execution records when present; a recovered source or queued job is not a completed experiment.

## Moving-boundary and direct-kernel follow-up

- [Moving-boundary contract](normalized_flux/MOVING_BOUNDARY_CONTRACT.md), [complete reverse-chain review](normalized_flux/MOVING_EULER_ADJOINT_REVIEW.md), and [actual forty-parameter qualification](moving_boundary_qualification/REPORT.zh.md): 9/9 predeclared gates; zero training steps.
- [Indexed-cashflow exact price subfamily](normalized_flux/INDEXED_MOVING_BOUNDARY_EXACT_SUBCASE.md) and [frozen independent oracle](indexed_boundary_oracle/PROTOCOL.md).
- [FPT boundary regularity](normalized_flux/FPT_BOUNDARY_REGULARITY.md): continuous default-event probability need not be C1 at the wall.
- [Direct positive-kernel editing](normalized_flux/DIRECT_POSITIVE_KERNEL_EDITING.md) and [complete-state memory theorem](normalized_flux/MINIMAL_MEMORY_THEOREM.md), with [independent static review](normalized_flux/NEW_KERNEL_AND_MEMORY_STATIC_REVIEW.md).
- [Compression v1 failure](normalized_compression/REPORT.zh.md) is retained in full. [Constructive v2](normalized_compression_v2/PROTOCOL.md) has separate frozen sources and a declared reuse of the unchanged independent interval checker.

## Restore split original evidence

The original arrays and large raw results listed in `SPLIT_ARTIFACTS.json` exceed the repository's per-blob limit. Their exact bytes are stored in numbered parts. Run from this package directory:

```bash
python restore_artifacts.py
```

The helper verifies every part and the whole original SHA256, and refuses to replace an existing file with a different identity. This restores original evidence without changing a repository size gate or any scientific result. `SPLIT_ARTIFACTS.json` records exact original sizes and hashes.

## Reproduce in separate directories

Requirements for the CPU mathematics are Python 3, NumPy, SciPy and mpmath. The small implementation tests also need PyTorch. Actual CUDA training additionally requires a CUDA-enabled PyTorch build and an accessible GPU. The archived GPU environment and independent-review environment versions are separately reported; cross-version random-number identity is not assumed.

Some original scripts write a result beside their source. Make separate working copies before executing them. From the repository root:

```bash
HCSN_REPLAY_DIR="$(mktemp -d /tmp/hcsn-replay.XXXXXX)"
cp -R qualification/hcsn_reset_identification_20261204 "$HCSN_REPLAY_DIR/frozen"
python "$HCSN_REPLAY_DIR/frozen/restore_artifacts.py"
python -m unittest discover -s "$HCSN_REPLAY_DIR/frozen" -p test_reset_mixture.py
```

For the theoretical identities and original-price bridge, use a separate copy so that a rewritten bridge timing record cannot invalidate the frozen transient input manifest:

```bash
cp -R "$HCSN_REPLAY_DIR/frozen" "$HCSN_REPLAY_DIR/bridge"
python "$HCSN_REPLAY_DIR/bridge/theory/theory_reset_verify.py"
OPENBLAS_NUM_THREADS=1 python "$HCSN_REPLAY_DIR/bridge/hx_reset_bridge/study.py"
OPENBLAS_NUM_THREADS=1 python "$HCSN_REPLAY_DIR/bridge/hx_reset_bridge/verify.py"
```

For complete regenerative propagation, keep the restored frozen inputs unchanged and put new outputs elsewhere:

```bash
export HCSN_TRANSIENT_OUTPUT_DIR="$HCSN_REPLAY_DIR/transient_output"
OPENBLAS_NUM_THREADS=1 python "$HCSN_REPLAY_DIR/frozen/hx_reset_transient/study.py"
OPENBLAS_NUM_THREADS=1 python "$HCSN_REPLAY_DIR/frozen/hx_reset_transient/refinement.py"
OPENBLAS_NUM_THREADS=1 python "$HCSN_REPLAY_DIR/frozen/hx_reset_transient/verify.py"
export HCSN_COMBINED_OUTPUT_DIR="$HCSN_REPLAY_DIR/combined_output"
OPENBLAS_NUM_THREADS=1 python "$HCSN_REPLAY_DIR/frozen/hx_reset_transient_combined/study.py"
```

The first transient run intentionally retains its original early-count gate failure. The later refinement and independent algorithm checks have separate acceptance fields. Do not edit a gate or replace a negative result merely to make all fields true. The combined follow-up uses the originally archived reference mesh, not a newly chosen result.

For the independent CUDA artifact readback, no GPU is required and no training is invoked:

```bash
python "$HCSN_REPLAY_DIR/frozen/reports/gpu_validation/validate_cloud_artifacts.py" \
  --result "$HCSN_REPLAY_DIR/frozen/reports/kaggle_reset_20261204/artifacts/result.json" \
  --observations "$HCSN_REPLAY_DIR/frozen/reports/kaggle_reset_20261204/artifacts/observations.npz" \
  --source-dir "$HCSN_REPLAY_DIR/frozen" \
  --output "$HCSN_REPLAY_DIR/reset_readback.json"
```

Archived observations and candidates are the source of truth. Reseeding a simulator is not a replacement for missing original arrays. This package explicitly records that the first support-misspecification control did not retain its full observations and iteration trace.

## Interpretation

The first GPU comparison has six panels but only three random seeds; each method/panel has one hardware timing. It fits three mixture probabilities, two simplex degrees of freedom. Newton uses analytic derivatives and Hessians; EM iterates. A lack of autograd calls is not a claim of no derivatives, no data, a one-step solution or complete hidden-network credit assignment.

The original-price bridge, deterministic refractory delay model, actual fit53 finite CTMC and production Pen model are different model families. Their successful checks cannot be transferred to one another by renaming fields. See [reset observation clarification](RESET_OBSERVATION_ERRATA.md) and [event/target review](reports/audit/EVENT_TARGET_AND_GENERALIZATION.md) for the precise observation and output contracts.
