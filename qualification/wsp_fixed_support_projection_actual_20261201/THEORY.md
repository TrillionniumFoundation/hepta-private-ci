# One anchored projection on the fixed old 48-row support

## Method freeze and scope

METHOD_FREEZE.json records preparation at 2026-12-01 00:59:47 UTC and was
committed as `6ac039edd7d81c787b9f3db88b6aa6fbe9f936d0` at 01:01:06 UTC,
before disclosure of the separate retained-prefix statistics. The support,
margin, rank handling, budgets and acceptance are unchanged. Original-data
solving has not run and is not yet authorized.

This is new exact optimization arithmetic: one equality projection. It is
not an iterative active-set search, a numerical QP/LP, or zero optimization.
The old nonnegative dual determines the support only. Its positive entries
do not establish the correct active set for the new INNER problem.

## Original variables and source domain

The recorded system is `A delta >= b_inner` with 657 rows and 147 columns.
The original saved vector p is a displacement from the parent q0, not an
absolute Q vector. Stored F64 coefficients are exact dyadic rationals.

The original source defines B0 = sum(abs(q0))/2 and R0_squared = sum(q0*q0)/4.
Its `row_enclosures` uses the coordinate box max(abs(d)) <= B0: the old
anchor's absolute products plus B0 times the hidden-vector L1 norm, followed
by the original gamma98/subnormal allowance and strict finite-range check.
The stored INNER RHS already includes those numeric and tie-order margins.
It is not reconstructed or replaced here.

The R0 L2 gate remains separate. A B0-coordinate witness is not automatically
a B0-L2 or R0-L2 witness and is not a quality or NDU result.

Original source: private-ci commit d5ac23486df84994db2f779a95e54da0455dc0fe,
`qualification/wsp_renewal_fixed_b_cell_20261129/policy_cell.py`, 6894 bytes,
SHA256 ff008d33b9395110abc0178096f11bd77cd723b15e1889db7a7cce2e85ba02fe.

## Fixed targets and the closest-point proof

S is exactly the 48 old positive-multiplier rows in their original order.
No violated nonsupport row is added. Define u=2^-53, eta/2=2^-1075,
tau=2^-52, e_j=u*(abs(q0_j)+B0)+eta/2, omega_i=sum(abs(A_ij)*e_j),
s_i=sum(abs(A_ij)), and c_i=b_inner_i+omega_i+tau*s_i for i in S.

The sole proposal is

\[
G=A_SA_S^T,\quad r=c-A_Sp,\quad Gy=r,\quad
h=A_S^Ty,\quad\delta=p+h.
\]

When compatible, A_S delta=c and h belongs to the row space of A_S.
Every other solution is delta+z with A_S z=0, so orthogonality gives

\[
\|\delta+z-p\|_2^2=\|\delta-p\|_2^2+\|z\|_2^2.
\]

Thus delta uniquely minimizes change from p within the selected equalities.
It is generally different from a minimum-norm delta. The old null-space
component remains. No optimum for all 657 inequalities or the model is
claimed. Q-Q rows couple the 49-coordinate blocks; three independent solves
would be a different problem. New signed equality coefficients y are not the
old nonnegative multipliers.

## Exact rank and Farkas distinctions

RREF uses [G|r|I], ascending columns and the first nonzero eligible row in
the current deterministic order. Each pivot is normalized and eliminated
from every other row. There is no floating rank tolerance.

For compatible singular G, nonpivot y coordinates are zero. Although y is
nonunique, A_S^T y is unique because ker(G)=ker(A_S^T). All selected
equalities are verified exactly after the correction.

For incompatibility, the first zero-G/nonzero-RHS reduced row supplies z.
Orient it so z^T r>0 and independently verify A_S^T z=0. This alone proves
only incompatibility of the chosen equalities. A mixed-sign z is not an
inequality Farkas certificate.

Only coordinatewise nonnegative z permits the following separate claims:

- z^T c>0 excludes the strengthened margin inequalities.
- z^T b_inner,S>0 excludes the original recorded INNER inequalities.
- z^T b_outer,S>0 excludes the recorded OUTER inequalities, with only the
  original source/enclosure-domain implication for actual model heads.

INNER is a sufficient cell, so its infeasibility is not general real-model
infeasibility. A failed projection or absent certificate proves neither
global infeasibility nor feasibility.

## Direct final-Q rounding and complete acceptance

Compute qsharp_j=RN64(exact(q0_j)+delta_j) once for each coordinate, then
dsharp_j=exact(qsharp_j)-exact(q0_j). Do not first round delta to binary64;
that is a different double-rounding operation. An exact final zero uses +0.
The qualified integer nearest-even primitive and its 8192-bit input gate
remain unchanged. Nonfinite output or bit refusal does not trigger a retry.

If abs(delta_j)<=B0 and abs(q0_j)+B0<=MAX_FINITE, finite RN64 gives
abs(dsharp_j-delta_j)<=e_j. These conditions and the stronger sufficient
coordinate condition abs(delta_j)<=B0-e_j are diagnostics. If applicable,
the selected represented slacks are at least tau*s_i, but the omitted rows
need not hold.

Acceptance requires every final word finite, all 657 represented slacks
A_i*dsharp-b_inner_i >= 0 exactly, and max(abs(dsharp)) <= B0. There is no
tolerance. All raw rational-delta slacks are also retained. Raw/represented
norms, maximum coordinates, original-R0 L2, B0 L2 and B0 coordinate gates
are separate fields. A negative omitted row rejects this one proposal;
there is no support update, margin sweep, rescaling or alternative solve.

Even acceptance is only a conditional recorded-cell witness under the old
fixed-B, H, terminal, numerical and tie-order premises. This kernel builds
no checkpoint, applies no weights, runs no forward or DP, and grants no
quality or production authority.

## Bounded work and honest prefixes

Original shape is exactly 657 x 147 with the frozen 48-row support. Smaller
shapes are for public controls only. A future original adapter must bind all
whole files, payloads and row identities before calling `original_project`.

The core evaluates at most 2,000,000 rational add/subtract/multiply/divide
operations and retains at most 16,384 bits per numerator/denominator. A
subsequent refused attempt is separately counted without evaluation. Larger
unreduced integer temporaries have a separately stated conservative ceiling
of 3*16384+8 bits per primitive. Fraction gcd/comparisons and RN64 integer
work are not claimed to equal this primitive count; the owner charges their
complete CPU/wall costs.

Original dimensions entail 1176 length-147 Gram dots, at most 48 pivot
stages, one correction, 147 direct represented words and two 657-row slack
passes. Frozen future limits are body110 CPU/135wall seconds, childCPU120/125,
512MiB science address space, 24MiB scientific output and the unchanged
single-child owner whole120CPU/150wall. These limits are not installed by
the pure kernel and do not authorize an original execution.

Caller-owned audit data preserves completed Gram/target/residual entries,
pivot progress, available correction/vector entries and completed slacks.
The temporary partly reduced matrix is explicitly not retained. Exceptions
mark FAILED_PREFIX; progress counters never turn a failed call into a
successful result. Resource and representation refusals are not infeasibility.

## Four manufactured controls

1. Full-rank anchoring preserves a null-space component and binds frozen
   constants, unlike direct minimum norm.
2. Compatible singular, mixed-sign inconsistency, margin-only, original
   INNER and original OUTER Farkas cases exercise the actual helper chain.
3. Direct final-Q RN differs from double rounding; raw feasibility can fail
   after representation, and the unchanged RN bit gate still refuses.
4. An omitted row rejects a completed proposal; a bounded failure retains
   its prefix without another proposal.

These controls use only public manufactured numbers. They are implementation
evidence, not original model or fresh quality experiments.
