# Frozen read-only K20 reduced-curvature diagnostic

Status: pre-execution plan and code review. This protocol does not authorize a
new optimizer, extra alternating cycles, finite differences, re-solving A/C,
candidate formation, new teacher/encoder steps or any future/cohort access.
Its mathematical definition is VARIABLE_PROJECTION_PROOF.zh-CN.md (ba32e7d).
All formulas and interpretations below apply identically to H and ordinary.

## Fixed endpoints and inputs

Use exactly the eight original K20 final checkpoints, in original RESULTS order:
streams930823/930827 × models860201/860203 × hcsn/ordinary_linear. No step or
configuration may be chosen using family risk, gradient size or spectrum.
The old K20 arrays are immutable; no new u* or original objective fit is formed.

CURVATURE_ENDPOINTS.json binds every original final INTENT/RECORD/ARRAYS,
manifest, complete original array roster and the two TRAIN native-state arrays.
It was extracted from sealed JSON metadata without decoding numeric arrays.
SHA256: f7c98da2540f4f6e915116b51e13743e355f8ab293886500910ffbcdfef165cc.

Additional immutable pins:

- K20 RESULTS: 0d027f61e0c35b689407b3b872d184e09b52b0a621117b6264b93581d7393f3c.
- K20 original stdout (complete cost including summary I/O): 9f8ae5843ecf2558f3eee43f6ee31d3736a62620b278a00047f06bce478d36e4.
- Complete K20 archive: e5dca12ad0fdf18389158522cd307da38532babfdd8d4df2dc9d898a6effb46b.
- TRAIN manifest: 95588bed00dcd3b54ec8bb4a9832e85a068cc4e7a22c76bc3093023d51d1c37e.
- TRAIN.npz: bca551c7120d597075e275279c1df00952f4f5d926d3ed46bce189fd53d9318a.

Read the complete original final B/A/C, fixed c/d/q/u, coefficient products,
data residual E (512×4), mesh residual Em (256×4), penalty parameters and saved
original gradients for checks. Read only the sixteen original TRAIN native
state arrays; never decode any target_10 or other target/future array.
The original q/u are read for provenance, not re-estimated or used to choose
curvature. Count every decoded array/byte, source hash and label-derived
residual operation. n512/m256 remain correlated algebraic row counts, not
independent sample N. Full prefix/episode and original event arrays are unchanged.

Before any numeric diagnostic, verify all eight checkpoint manifests, original
array shape/dtype/raw SHA and input file SHA. Check original UNKNOWN output
directory observability_train_v1 is still absent. If present, stop to preserve
the unresolved dual-execution boundary; never merge it silently.

## Same frozen geometry and exact matrices

Use original FP64 scales, lambda1e-4, mesh10, NumPy operation ordering where
already specified by block_math. Construct geometry without a dummy target.
No candidate prediction, family-risk scoring or trial objective evaluation is
made. Same-point residual norms for the bounds are charged diagnostic work;
their equivalence to a same-point objective norm is not hidden as zero work.
Matrix design/projection/derivative arithmetic is real work and fully charged.

At each fixed endpoint construct a (994×26), G=a⊗I4 (3976×104),
F=dr/db (3976×84), original augmented r (3976), and the complete residual
mixed term M (84×104), including separate data/mesh/ridge terms. Compare
2Fᵀr and 2Gᵀr to original stored GB and stacked GA/GC; compare coefficient
products, saved penalty and original orthogonality. Use only the same endpoint.

Factor a=Qa Ra by thin QR. One batched diagnostic linear-system solve
(Ra⊗I4)ᵀ DMᵀ=Mᵀ has 104 rows and 84 RHS. It is not a predictive fit and
does not compute new A/C, but its solve, residual-derived RHS and timing count.
Do not invert normal equations, use a pseudoinverse, change rank or retry with
a different regularizer/precision. Keep every returned factor/solve result.

Compute all three 84×84 matrices from the proof:

- Joint-GN Schur: 2 FperpᵀFperp.
- Full reduced-residual GN: JointGN + 2 DM DMᵀ.
- True reduced Hessian: JointGN − 2(CFᵀDMᵀ + DM CF + DM DMᵀ).

Cross-check true H against the independent QR Schur expression
2FᵀF − 2(CFᵀ+DM)(CF+DMᵀ), and reduced GN against 2JrᵀJr.
Keep both unmodified computations and their errors. No eigenvalue clipping,
PSD replacement, damping, Newton step, line search or weight update is allowed.

## Fixed horizontal chart and spectra

One complete QR of the original 28×3 B provides Qperp (28×25); each complement
column gets a deterministic sign with its first maximum-magnitude entry
nonnegative. This only fixes coordinates. Check BᵀQperp and QperpᵀQperp.
T=Qperp⊗I3 maps the 75-dimensional fixed affine chart to ambient coordinates.
Compute each Hh=TᵀHT at this endpoint, retain pre-symmetrization errors,
then use (Hh+Hhᵀ)/2 for its symmetric eigendecomposition.

Do not calculate or interpret ambient84 eigenvalues as saddle evidence.
Instead check all nine fixed Eij gauge identities H[BEij]=−GB Eijᵀ,
and keep the original nonzero GA/GC and BᵀGB values. Approximate elimination
can contaminate this identity; report its error alongside the propagation
bound below, rather than assuming exact zero. No moving-chart differences
or per-endpoint frame subtraction are performed.

Retain all 75 eigenvalues and vectors of each of the three horizontal matrices,
the original horizontal gradient, and its 75 components in each eigenbasis.
Report all configurations, not a selected curvature direction or best arm.
A positive spectrum at a nonstationary point is not a convergence proof;
a negative spectrum is not an executed descent step or a future gain.

## Numerical checks and uncertainty fixed before execution

Use FP64 epsilon. Same-point stored-array/gradient checks use the existing
2e-10×(1+reference Linf) gate. Orthogonality uses 4e-12 Linf.
For matrix identity/symmetry checks use relative Frobenius error
||A−B||F/max(1,||A||F,||B||F) <=2e-9. The triangular-system backward residual
uses ||RᵀDᵀ−Mᵀ||F/(||R||F||D||F+||M||F) <=2e-12.
QR reconstruction and eigendecomposition reconstruction use <=2e-11 relative
Frobenius error. All raw errors remain visible, including failed checks.

Compute the 26 singular values of Ra once for its observed condition number;
compare with the original final-A spectrum and unchanged default rank cutoff
max(994,26)×eps×smax. Require finite positive values and rank26 for subsequent
interpretation. Original returned numerical rank is not an exact rank theorem.
There is no new model selection driven by this spectrum.

For reporting raw numerical eigenvalue signs, freeze
tau_round=1000×eps×994×max(1,max_three ||Hh||F).
Counts are negative below −tau_round, unresolved within ±tau_round, positive
above tau_round. This is an engineering reporting scale, not interval error
certification. Positive-spectrum condition ratios are reported only when its
minimum is above this scale; otherwise mark indefinite/singular/unresolved.

Separately report e=Gᵀr, eps_u=||e||2/smin² and the proof's conservative eps_H,
using Frobenius bounds for F and FᵀG+M, plus eps_gradient from
2(||F||F eps_r + eps_F ||r||2 + eps_F eps_r), eps_r=smax eps_u.
Use tau_round+eps_H to show sensitivity of true-H sign classifications to
imperfect linear elimination. The computed smin/e/bounds themselves lack
interval certification. A wide bound requires an explicit unresolved statement;
never silently replace it with the narrower raw sign threshold or call it proof.
For the gauge identity show actual residual and its predicted eps_H/gradient
scale, without demanding a misleading exact-zero assertion at approximate u.

Invalid source, nonfinite result, deficient rank or numerical-check failure is
retained as that member's failure; save partial returned arrays/cost and continue
the fixed roster where safe. No retry, alternate eigensolver, rank truncation or
new precision search. A process-level unobserved attempt remains UNKNOWN.

## Exact work caps, persistence and cumulative cost

For eight completed endpoints the planned diagnostic caps are:

| Operation | Maximum new calls | Fixed shape |
| --- | ---: | --- |
| Thin QR of a | 8 | 994×26 |
| Complete QR of B | 8 | 28×3 |
| SVD of Ra, values only | 8 | 26×26 |
| Batched diagnostic linear solve | 8 | 104×104, 84 RHS |
| Symmetric eigendecomposition | 24 | 75×75 |
| Gauge direction checks | 72 | nine fixed Eij per member |
| Predictive fits / parameter updates / teacher / encoder / future | 0 | none |

All matrix products/contractions must record actual dimensions and scalar
multiply counts; residual-derived operations and bytes are separately identified.
Include every source hash/decode, raw copy, failed decomposition, norm/check,
JSON/NPZ encoding, fsync/readback and outer wall time/RSS. Do not sum nested
timers as disjoint work. H and ordinary have the identical program/shapes/caps,
with actual separate costs, not an assumption of equal wall time.

Use a new create-only ROG run identity, original single-thread BLAS environment,
and bounded CPU fallback; old Colab UNKNOWN/Kaggle403 are not re-submitted.
Create an intent before each endpoint. Capture returned factor/solve/eigen
arrays before validation. JSON-encode and persist a complete member record,
primary matrix arrays and manifest with source pins; fsync and fresh-read/hash
before moving to the next member. Preserve partial exceptions and no replay.
The source is frozen before any numeric run, and launch requires review of
this plan plus implementation. No run has been made by creating this file.

Keep the complete K20 archive and cumulative original328 block solves,
160 rank-SVD/QR each, all upstream basis/CV/oracle and failed/recovery costs.
The fourteen-stage observed branch ledger is not whole-project cost.
Original TRAIN execution cost UNKNOWN, K3 missing timings MISSING,
clock5 observed+1UNKNOWN, UNANCHORED/HOLD/NOT_ASSESSED remain unchanged.
