# Known-target editing for a moving-boundary implicit phase cell

This isolated reference turns a **supplied next margin/Risk pair** into
the drive and finite boundary logit needed by a new endpoint implicit-Euler
cell. A prior-centered ridge solve edits their two affine controllers
without calling a neuron forward step or neuron VJP during the edit.

The global sufficient unique-root margin is positive for the recorded
configuration. The 16-anchor teacher reaches maximum pair error
\(2.617\times10^{-7}\), below the complete numerical budget
\(9.811\times10^{-7}\). Those budgets explicitly include actual and desired
residuals, coordinate-decoder residuals, and changed old states or features.

This is a local conditional realization result. Targets are supplied,
not inferred from labels. It is a new finite-step model, distinct from
the earlier moving-phase RK4 network; no real dataset is fitted here.

## Files and contracts

| File | Role |
|---|---|
| [THEORY.md](THEORY.md) | Uniform spatial/shape bounds, unique root, exact discrete VJP, energy, reachability, affine edit, and complete residual/drift proof |
| [implicit.py](implicit.py) | Three-state endpoint implicit-Euler step and mathematical-root pullback |
| [bounds.py](bounds.py) | Independent 80/160-digit field/residual budget, explicitly not an interval certificate |
| [edit.py](edit.py) | Strict reachable-coordinate preparation, two-column affine ridge, SVD residual, and conditional realization verification |
| [PROTOCOL.json](PROTOCOL.json) | Fixed fixtures, derivative scheme, gates, and frozen dependency identities |
| [qualify.py](qualify.py) | Deterministic synthetic qualification and forward/VJP editing sentinels |
| [QUALIFICATION.json](QUALIFICATION.json) / [QUALIFICATION.npz](QUALIFICATION.npz) | Numerical report, environment, exact source identities, and 55 saved arrays |
| [ATTEMPTS.json](ATTEMPTS.json) | Retained first-run serialization failure and the narrowly scoped correction |
| [qualify_attempt_1.py.txt](qualify_attempt_1.py.txt) / [QUALIFICATION_attempt_1.npz](QUALIFICATION_attempt_1.npz) | Original source and complete numerical array archive before the serialization correction |
| [ARTIFACT_AUDIT.json](ARTIFACT_AUDIT.json) | Read-only source/archive/array identity and identical-attempt audit |
| [MANIFEST.json](MANIFEST.json) | Deliverable file identities |

## Minimal interface

A MovingImplicit object exposes a step on old state (x,v,b) and held
control (drive,target_boundary). Its raw_control method maps a two-column
(drive,logit) array to physical targets inside the invariant boundary box.
The step stores immutable arrays and its complete operator signature.

The edit entry point receives fixed features, old states, desired
(margin,Risk) rows, prior weights, and a positive ridge strength. It first
checks the strict one-step reachable Risk interval at each supplied margin,
decodes the pair to x and b, analytically recovers the required target
logit and drive, then solves one augmented least-squares problem.
The desired next recovery state v is determined; it is not another
independent target.

The verification entry point may receive changed features or old states.
It then uses the full control residual and the state-drift terms rather
than reusing a same-state bound. It performs forward verification after
editing; those forward calls are counted separately.

## Retained evidence

| Check | Recorded result |
|---|---:|
| Uniform sufficient root margin | 0.9285607269629655 |
| Interior full state/control/observation VJP scaled error | \(4.291\times10^{-11}\) |
| Lower-contact left/right 3-point derivative error | \(1.708\times10^{-10}\) |
| Upper-contact left/right 3-point derivative error | \(5.470\times10^{-10}\) |
| Independent 90-digit state/field scaled error | \(4.355\times10^{-17}\) |
| Teacher drive/logit recovery scaled error | \(8.922\times10^{-15}\) |
| Teacher maximum margin/Risk error / bound | \(2.617\times10^{-7}\) / \(9.811\times10^{-7}\) |
| Known-teacher parameter error / bound | \(1.768\times10^{-5}\) / \(2.715\times10^{-5}\) |
| Old-state drift error / expanded bound | 0.008244826789 / 0.057171017051 |
| Violation if the original same-state bound is reused | 0.008244681343 |
| Contradictory-anchor unavoidable / observed pair error | 0.022136534586 / 0.022256399870 |
| Editing neuron steps / VJPs / cost inversions | 0 / 0 / 0 |
| Invalid calls rejected | 13 |

The raw central differences at the C1 contacts are also retained:
\(1.737\times10^{-7}\) at the lower and \(2.751\times10^{-6}\) at the
upper contact. They cross a second-derivative jump and have a different
truncation order from the smooth interior derivative check.

Qualification used 154 forward steps, 1,736 scalar-equation evaluations,
21 verification VJPs, and three synthetic weight edits. Reported
qualification CPU/wall times describe this small validation, not a training
benchmark. Real-data rows and real-data updates are both zero.

## Reproduction

From the repository root, run the following with a **fresh output basename**:

    python3 tools/hcsn/fixed_upper_moving_implicit_edit_20261222/qualify.py --output tools/hcsn/fixed_upper_moving_implicit_edit_20261222/QUALIFICATION_reproduction.json

The writer refuses existing JSON or NPZ output paths. It verifies frozen
dependencies and records the exact current qualification source. The
retained run used Python 3.14.4, NumPy 2.3.5, SciPy 1.16.3, and mpmath 1.3.0
with one BLAS thread on ROG.

The first attempt failed only when JSON serialization encountered a
NumPy Boolean after all arrays had been saved. Its archived source is
preserved. Converting the check dictionary to native Booleans was the sole
change. The two NPZ files are byte-identical, including all 55 arrays.

## Interpretation limits

Known internal targets are the prerequisite, not the output of this
algorithm. Label-derived target discovery, temporal credit assignment,
free-running task quality, multimodal capacity at practical size, and
matched training time remain separate questions. The energy theorem
provides boundedness; it does not prove contraction or oscillation for
every controller. The implicit method also shifts the discrete Hopf
condition, so continuous/RK4 thresholds cannot be copied unchanged.

All real-arithmetic results have explicit assumptions. The numerical
budget uses high precision plus reported binary64 comparison slack, not
outward interval arithmetic.
