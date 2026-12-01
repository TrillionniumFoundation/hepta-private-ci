# DRAFT: matched S48 rounded exact-gradient GD128

Status: SOURCE/DESIGN ONLY, NOT RUN. One endpoint and one A-only rate rule
are fixed by this draft. No original input array, gradient, model, control,
or candidate has been evaluated. Original execution requires a separately
reviewed whole-file adapter/owner and explicit authorization.

## 1. What is being compared

The existing global RAW_GD baseline already concatenates the original
32 worlds into one Bellman-value least-squares problem and performs
128 full-batch updates projected at every step into R0. It is not a
per-world training procedure. Its targets, zero-displacement initialization
and R0 path differ from FIXED48. That existing result remains intact.

This new mechanism comparison instead shares the exact old A657, INNER
RHS, S48, saved displacement p, parent q0, and strengthened targets c with
the completed anchored projection. Old multipliers choose the frozen
support only; their magnitudes do not weight this loss. All 657 rows and
the final B0 coordinate/L2 domains are common acceptance conditions.

Let A denote the selected 48 by147 row matrix in this section. The common
quadratic residual is

    phi(delta) = ||A delta - c||_2^2 / 2.

The completed analytical computation solved

    minimize ||delta-p||_2^2 /2 subject to A delta=c.

These are not literally the same constrained scalar program. If compatible,
the analytical result is the closest-to-p member of the zero-loss set of
phi. The proposed finite GD is an approximation mechanism for that same
exact affine target and its implicit closest-point solution, not a solution
claim for all657 inequalities.

No inequality, margin, support, initial point, parent, radius, learning rate
candidate, best iterate, restart or post-failure rescaling may be selected
from new or previously revealed quality results. This study does not change
Fresh5, the prior incomplete8192 study, or any prior candidate.

## 2. Exact inherited objects and strengthened target

The original saved p is a displacement, not an absolute Q vector. Matrix
entries, p and q0 arrive as authenticated finite F64 payloads interpreted
as exact dyadic rationals. The original INNER/OUTER RHS payloads are retained
unchanged. No A reconstruction, original QP, teacher/graph/hidden readout,
new lambda optimization or direct projection is allowed.

S is exactly the 48 positive indices specified by the old657 multipliers.
Use the original formula, with no new target rounding:

    B0 = sum_j abs(q0_j)/2
    R0^2 = sum_j q0_j^2 /4
    e_j = 2^-53 (abs(q0_j)+B0) + 2^-1075
    s_i = sum_j abs(A_ij)
    omega_i = sum_j abs(A_ij) e_j
    c_i = b_inner_i + omega_i + 2^-52 s_i, i in S.

The final source enclosure domain is the coordinate box, not merely a
nominal L2 radius. B0-L2 is additionally required for this matched comparator,
as for the accepted FIXED48 research candidate; R0 remains an independently
reported, unchanged gate. Merely expanding the allowed domain is not evidence
of an algorithmic advantage.

The five existing whole inputs and six payload identities are fixed in the
draft protocol. The parent model identity is the original fit53 gzip,
172562 bytes / b412cd6743563caaa57d66399c46afdd7394bfd4fe4c964a84e221b3c23ffd24.
Its Q payload is the authenticated SYSTEM/matrix parent, not a newly chosen
parent. This pure vector prototype does not decode/build/apply a full model,
so B49/non-head custody remains the original provenance and a later
checkpoint-adapter obligation, not a new model check performed here.

## 3. One step-size rule, not a search

Compute exactly Lbar=sum_ij A_ij^2=||A||_F^2. If Lbar<=0, refuse. Set
eta to the greatest finite binary64 value not exceeding 1/Lbar. The specified
implementation first RN-rounds the positive exact reciprocal, then decrements
that positive word once if it lies above the reciprocal. Refuse nonfinite,
zero, or the unchanged8192-bit RN gate; do not clip, try another eta or use
a hidden fallback. Independently verify exact eta*Lbar<=1.

Thus eta is a deterministic function of the same original A alone. The
numerical eta is unknown until the authorized old input is admitted; that
does not give the caller a free parameter. The rate value has one RN attempt
and possibly one positive-word predecessor operation. It is charged
separately from all iterate and final-head word derivations.

## 4. Ideal exact-arithmetic comparison

Since lambda_max(A^T A)<=Lbar, 0<eta<=1/Lbar is within the nonexpansive
gradient range. Exact unrounded iteration is

    delta_(t+1) = delta_t - eta A^T(A delta_t-c), delta_0=p.

Every correction belongs to range(A^T), so the null-space component of p
is unchanged. For a compatible system and the closest-to-p solution delta*,

    delta_t-delta* = (I-eta A^T A)^t (p-delta*).

All positive singular-value components contract and the relevant zero
eigenspace component is absent. The limit is therefore the anchored
projection. The already completed source-bound rank48 result is provenance,
not a new rank calculation by this method.

This theorem neither guarantees convergence in128 steps nor grants finite
constraint feasibility, a minimum norm over657 rows, or model/global/fresh
quality. Poor conditioning alone can make a fixed128 endpoint inadequate.
There is no spectral estimation, additional endpoint or adaptive stopping.

## 5. Actual numerical method, including null-space drift

The proposed implementation is **rounded exact-gradient GD128**. It is not
traditional F64 GEMM training, not the existing RAW_GD, and not an exact
unrounded128-step sequence.

For each of128 iterations:

1. Evaluate r=A delta-c and g=A^T r using bounded exact rational arithmetic.
   In particular, c's small original rounding protection is not converted
   to a nearby F64 target.
2. Form all147 exact updates delta_j-eta*g_j from the same old delta.
   This is full-batch/Jacobi, not an in-place coordinate method.
3. Round each update once to finite binary64 RN-even and interpret the
   resulting word as the next exact dyadic coordinate. Exact zero uses+0.
   Any overflow, bit gate or budget refusal ends this one attempt.

Let epsilon_t be the actual coordinate rounding vector. Then

    delta_t-p = a vector in range(A^T) + sum_(j<t) epsilon_j.

Consequently the null-space component need not remain exactly that of p.
The implementation records the exact sum over all coordinate absolute
rounding errors. Because ||I-eta A^T A||_2<=1, this sum also bounds the
distance from the corresponding ideal unrounded iterate:

    ||delta_t - delta_t^ideal||_2
      <= sum_(j<t) ||epsilon_j||_2
      <= sum_(j<t) ||epsilon_j||_1.

This is a rounding-error comparison, not an inequality-feasibility
certificate. It does not assert monotone actual loss. Exact residual losses
are retained for all128 pre-update states and the one final endpoint only;
they never select an earlier or better endpoint.

There are18816 newly derived iterate words and one147-word final Q
representation, in addition to the rate word. These are real new optimization
and representation work. There are128 numerical gradient vectors. The
absence of a neural forward/backward call does not make this zero optimization.

## 6. Endpoint and the common acceptance gate

Only delta128 is eligible. Compute qsharp_j=RN64(exact(q0_j)+delta128_j)
directly and dsharp_j=exact(qsharp_j)-exact(q0_j). Do not use a hardware
q0+delta addition, alter the parent, subtract an edit as restoration, or
reuse intermediate delta words as absolute Q words.

The term raw endpoint refers to delta128 before final-Q representation;
it is already the output of128 iterate-rounding steps. It is not the
unrounded rational update from iteration128.

Compute and retain every one of657 exact raw and represented slacks.
An admitted comparator requires finite final words, every represented
A_i*dsharp-b_inner_i>=0, max_j abs(dsharp_j)<=B0, and ||dsharp||_2<=B0.
All gates have zero tolerance. Report R0 separately and preserve its
failure. No claim that any intermediate delta belonged to B0 or R0 is made.

The original fixed48 result is read only as an immutable comparator identity;
its147 words must not enter the GD update or target. It is not projected or
evaluated again. A failed final gate rejects this endpoint alone, not all
gradient algorithms or all feasible points. A successful gate is still a
conditional source-envelope INNER-cell witness, not a new quality evaluation.

## 7. Scope and fair reporting

A valid report may compare the final residual, all657 acceptance, edit norms,
rounding contribution, and actually measured construction costs for the
named numerical methods. It may not call a difference traditional GD's
speed or infer a general advantage for analytical neural-network editing.
Fraction arithmetic deliberately keeps the exact shared target; its cost
is an implementation choice and is not interchangeable with optimized
float64 BLAS, autograd, or full-model training.

Historical A/lambda/p/teacher generation, old direct construction, new
target/rate preparation,128 new updates, final exact checks, ownership
and persistence are separate cost categories. Shared historical costs are
not zeroed and overlapping inclusive process costs are not double added.

No full checkpoint or neural parameter application is included in this
prototype. Any later checkpoint build/strict scoring/DP or truly independent
quality comparison needs a new reviewed scope and frozen candidates.
The revealed6592 prefix and these original32 worlds are not new
generalization evidence. The existing Fresh5 and ordinary RAW_GD retain
their original definitions.

## 8. Fixed bounded work and prefixes

Proposed original envelope: body110 CPU/135wall; unchanged9bc single-child
owner whole120 CPU/150wall; child CPU120/125,512MiB AS,24MiB scientific output,
64MiB disk reserve. This is a DRAFT fixed ceiling, not a speed prediction.
The new core limits rational primitive attempts to5,000,000 and retained
numerator/denominator lengths to16384 bits; RN remains8192 bits.

A complete original call uses4,145,705 counted rational arithmetic primitives
by the source loop census. Fraction/gcd/comparison and integer rounding work
are not included in that primitive count, but their full CPU is charged.
Transient integer expressions can exceed the retained-bit limit, bounded
by the same conservative3*16384+8 arithmetic estimate. No elapsed-resource
failure increases limits or produces another candidate.

The caller-owned audit retains complete iterate words, exact losses,
targets/rate, current residual and gradient prefixes, partially rounded
next coordinates, cumulative rounding errors and both657 slack prefixes.
A checkpoint writer should fsync each complete8-iteration block and the
currently returned failure prefix, with its own cost inside the envelope.
A hard kill can leave only the previous durable block; do not report
unobserved operations as zero or claim incomplete vectors as returned.
The original adapter source is implemented but remains DRAFT and has no
frozen input paths, execution profile or owner request. No original execution
is activated. Prefer the existing authorized Kaggle/Colab delivery; no CPU5
or ROG host is selected as the final execution location.
