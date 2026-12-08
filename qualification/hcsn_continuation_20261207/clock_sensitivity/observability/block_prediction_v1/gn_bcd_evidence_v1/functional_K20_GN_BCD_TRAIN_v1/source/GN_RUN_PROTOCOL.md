# Unique fixed K20 GN/BCD TRAIN comparison, v1

Status: SOURCE FROZEN FOR REVIEW. No numerical execution authorized by this file.
The root review must identify this exact source packet before the unique launch.
The complete mathematical/acceptance/cost design is `GN_BCD_FROZEN_DESIGN.zh-CN.md`.

## Identity and immutable dependencies

- New owned run directory: `v2/functional_K20_GN_BCD_TRAIN_v1` beneath the
  original ROG audit root. Source and results directories are create-only.
- Same original eight K20 final checkpoints, with no new initial A/C fit.
- Same two TRAIN targets, each 64×4×4 FP64; two distinct seed digests,
  2048 original scalar positions total, not independent statistical samples.
- Whole original TRAIN NPZ SHA256:
  `bca551c7120d597075e275279c1df00952f4f5d926d3ed46bce189fd53d9318a`.
- K20 RESULTS SHA256:
  `0d027f61e0c35b689407b3b872d184e09b52b0a621117b6264b93581d7393f3c`.
- Existing complete K20/curvature manifests, all array descriptors and source
  identities remain fixed by `GN_INPUTS.json` and its seven metadata pins.
- Every selected original curvature carrier still requires all 43 original
  array names and complete NPZ/member SHA, even though only three are decoded.
- `GN_RUN_SOURCE_PINS.json` binds the complete flat execution source packet.
  Its exact SHA is supplied by the unique outer launch; it is not caller
  authority or a permission to use research archives in production.

## Exact finite algorithm

For each fixed seed/model/H-or-ordinary endpoint, independent copies of the same
K20 state enter GN then BCD. GN uses only the original cached full reduced-GN
matrix, gradient and Qperp. There is one Cholesky, explicit triangular
substitution, fixed mu=1e-4, radius cap1, and at most six alpha values
`1,1/2,1/4,1/8,1/16,1/32`. Every normal rejection retains its full fit.

Every GN trial starts from the original K20 point, performs the original
same-function QR transport and a real A/C fit, then checks BOTH strict decrease
of actual full J and the frozen Armijo condition. Cached gradient descent is
not asserted to prove exact reduced-objective descent. Numerical/source/rank
failure stops that GN member without changing the algorithm or damping.

BCD directly calls the pinned original `continue_k20.one_step` for exactly
three B/QR/A cycles, retaining the original finite/rank/J gates. No family
metric changes the starting state, search, acceptance, or reporting roster.

Hard total caps: 96 predictive fits (72 A,24 B), 72 rank-SVD and72 QR,
8 Cholesky,16 explicit triangular substitutions,8 Kronecker products,
48 GN trials,176 complete objective evaluations,16 new final gradients.
Input decode cap274:232 final K20 arrays,16 original native TRAIN arrays,
2 original target arrays and24 paid curvature arrays. No future or teacher.

## State and evidence

Each direction/trial/block gets a create-only INTENT before numerical work.
Complete raw return arrays, measured residuals, rank/spectrum, objective and
cost are encoded, fsynced and freshly read back before parameter state advances.
At most128 step checkpoints (8 initial,8 direction,48 trial,48 BCD,16 final).
Failure preserves active intent/return/raw arrays and all prior checkpoints;
an unknown launch/terminal result is not automatically repeated.

The original unknown TRAIN directory must remain absent before and after the
run. If its old output appears, stop rather than combine both executions.
Source and original input file bytes are checked again after the fixed roster.

## Environment and resources

Original Python3.14.4 and NumPy2.3.5; OPENBLAS/OMP/MKL threads all1.
Use the same ROG CPU fallback, bounded2GiB memory, with no GPU/encoder calls.
Existing heptaruntime Colab allocation UNKNOWN and Kaggle403 remain unmodified;
do not resubmit them or change accounts. The small TRAIN matrix computation
does not justify reopening those uncertain allocations.

## Accounting and limits

Keep physical new cost once, per-method/point raw cost, cached incremental
Pareto, and conditional-inclusive cost. New and historical GN-specific cache
cost is charged only to GN, fixed1/8; shared preparation/QR-bound research is
fixed1/16. Original per-point costs are also reported. Component timers overlap;
do not sum nested timers or treat equal fit counts as equal compute.

The original K20 and all upstream fits/searches/partial failures remain in the
named ledger. Historical UNKNOWN/MISSING and unmeasured transport or archive
tails are not replaced by zero. Conditioned observations do not establish
whole-system net utility, future generalization, retention, D/E or RSI.
Authority remains UNANCHORED, adoption HOLD and retention NOT_ASSESSED.
