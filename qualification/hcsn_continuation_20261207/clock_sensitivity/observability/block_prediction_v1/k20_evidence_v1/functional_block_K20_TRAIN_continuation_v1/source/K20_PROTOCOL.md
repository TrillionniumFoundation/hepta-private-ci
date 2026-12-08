# Fixed K3 to K20 TRAIN-only continuation

This is a new, separately identified experiment authorized after the sealed
joint-gradient diagnostic (60ca58d). The old K3 job remains metadata FAILED;
its complete numerical arrays and its read-only recovery are immutable.
No rerun of an old solve, new future/teacher/cohort, grid, seed selection,
retention/adoption or D/E claim is authorized by this protocol.

## Inputs and exact starting point

Keep all8 configurations: streams930823/930827, model860201/860203,
hcsn/ordinary_linear, paired dt0.025/0.0125. n512/m256 are algebraic row counts,
not independent sample N. Complete original 104-event history is unchanged.

Pinned TRAIN manifest:
95588bed00dcd3b54ec8bb4a9832e85a068cc4e7a22c76bc3093023d51d1c37e.
Pinned original K3 parameter/residual NPZ:
3a84c35e67d0441bed3a209701056c4dee833c8462db5de70809fb06f1c569d9.
Pinned K3 recovered metadata:
c743d06679b9032f60f3ca519997b5170ae494d0351f5b10a0a5ba129b5da585.
Pinned final-gradient result:
5ce5513b95b55eab288cf294ae7f3e17ffb9f6961e681f71d9e71da4938ba893.

Start each model from its exact original final B/A/C and c28/d226/q4/u4.
Recompute its original TRAIN predictions/residuals/J once and compare to
the saved complete final arrays. Preserve every original reference metric
(initial supervised refit/full provisional/old CV) from the pinned recovery;
do not refit, renormalize or reselect these references.

## Fixed numerical program and acceptance

Continue exactly17 new B -> QR -> A cycles, ending at total K20. The previous
final A is already solved: do not repeat it at the beginning. Cycle numbers4..20;
original K3 contains initial A plus3 B/A cycles. No outcome-based early success
stop or choice of best intermediate family; only the existing numeric failure
stops a configuration. Keep stopped members in all results, with their last
accepted state and actual work. No restart, rank extension or alternate solve.

The objective, rows, FP64 NumPy lstsq(rcond=None), lambda1e-4, mesh10 and
per-population L_p=diag(d_p/c), L_s=diag(d_s) stay exactly as in PROTOCOL.md and
BLOCK_OBJECTIVE_PROOF. A jointly solves26 coefficients per4 outputs; B jointly
solves84 basis+8 slow coefficients. No independent factor penalties.

Keep every solver spectrum, rank/rcond, augmented residual/stationarity and
timing; preserve raw numerical returns even when later validation refuses them.
Numeric rank below width, nonfinite result, rank/QR failure stops that member.
Every finite increasing proposal is saved and rejected without retry. Require
computed pre-QR and post-QR J<=current J for B acceptance, and computed
proposal J<=current J for A. Same existing numerical identity/QR tolerances;
they are checks, not a formal floating-point proof of the algebraic theorem.

Caps:272 new solves (136A+136B),136 rank-SVD and136 QR. Add the original56
solves/24 rank-SVD/24QR for cumulative328/160/160 if every new block completes.
There is no new lambda/rank/step-count grid. Both backends use this complete
same program, with identical maximum shape/count/labels, not presumed equal
wall time. Every failed or rejected attempt also counts.

## Durable step journal before advancing

Use a new create-only run directory and per-configuration step directory.
Persist an attempt intent before entering a numerical solve. After each step:
first encode its complete metadata to JSON in memory; then fsync metadata,
complete parameter/solver/residual/QR arrays and a SHA/size manifest; sync the
directory and freshly read/hash the files before entering the next step.
Do not replace a prior step. Chain each step to the prior durable checkpoint.

JSON converts NumPy scalar primitives explicitly. Nonfinite diagnostic values
must be represented as explicitly marked exact FP64 bits in failure metadata,
never silently zeroed or interpreted as an accepted finite model. Capture raw
solver/QR returns before validation without changing their numerical operations.
Record copy/encoding/hash/readback/write costs separately. Per-step numeric
timing is retained before proceeding; final runtime includes its own journal
overhead. A crash during a started step leaves its durable intent and any partial
bytes, with unobserved execution/cost UNKNOWN; no automatic replay.

## Predeclared final diagnostics

Report every cycle's before/proposed/accepted J, data/mesh/ridge, original-unit
per-output/per-family risk and both dt views. Preserve ratios to K3, original
initial refit, full and old CV, including any family regression. No TRAIN
metric is a future pass and no best-family stopping rule is introduced.

Compute one analytic final gradient per configuration, using the frozen
GRADIENT_PROTOCOL formulas/units; save all data/mesh/ridge and total arrays.
Report final GA/GB/GC and horizontal GB with gauge identity. Where final A
was accepted, compare GA/GC to2*that saved solver stationarity; otherwise label
the exact available comparison point and do not compare different states.
Include final and per-step rank/spectra/rcond and explicit lack of global
optimality/representation necessity/generalization guarantee.

All solver RHS exposures, original residual reconstructions, forward/risk
checks, shared-basis products, rank-SVD/QR, state decode, final gradients,
failed proposals and persistence/sidecar costs remain charged. Carry forward
the216 earlier supervised fits/48 basis SVD and full earlier CV/PCA/search
ledger as distinct stages, plus original56 and recovery/gradient diagnostics;
do not reset the budget at K3. Original missing per-arm timings remain MISSING.
Parameters stay188 stored coefficients with GL(3) gauge redundancy, not188
strict statistical degrees of freedom. Full reference904 and fixed-basis104.

Priority cloud attempts remain the original Colab UNKNOWN/Kaggle403; do not
resubmit or replace their identities. This bounded CPU job uses the authorized
ROG runtime fallback. Authority UNANCHORED, utility/adoption HOLD, retention
NOT_ASSESSED, old clock5 observed+1UNKNOWN, original TRAIN launch cost UNKNOWN.
