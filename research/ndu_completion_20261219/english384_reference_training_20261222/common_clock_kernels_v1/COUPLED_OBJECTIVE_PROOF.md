# Unclipped affine coupled objective: source/proof draft

Status: cache-only. No candidate import, compilation, fit, test, H, host or Git request.
The new objective is separate from the accepted old columnwise fit and its weights.
The proposed kappa is exactly 1/4, to be registered before a future fit; there is no CAL/TEST selection or sweep.

## Variables, units and fixed objective

There are N <= 320 rows, four actions and d <= 800 Q24 features. z_i = (x_i,1).
A_i is the complete legal menu; k_i=|A_i|, and every action column has positive support.
y_ia is the actual finite binary64 dyadic target in NORMALIZED utility units:
a selected unscaled teacher value divided by 64 exactly once, followed by the
explicitly recorded rational-to-binary64 conversion. Operator enclosure error
and this target conversion error are separate from fitting error.

Let theta_a contain weights and bias. The IDEAL REAL AFFINE prediction is
qbar_ia = theta_a^T z_i. It is not clipped, quantized or produced by a floating dot.
Define e_ia = qbar_ia - y_ia, bar_e_i = mean over a in A_i.
With fixed uniform weights 1/N, kappa=1/4 and the separately pinned parent ridge:

F(theta) = (1/N) sum_i [
  sum_(a in A_i) (e_ia-bar_e_i)^2 + kappa*k_i*bar_e_i^2
] + lambda sum_a ||theta_(a,nonbias)||_2^2.

The absolute mean term is a positive value anchor. Recursive V, G, teacher
backups and baseline values retain their unshifted utility semantics.
Centering here is a loss/error decomposition, not a translation of the NDU model.

Using already-clipped predictions in this formula would not justify convexity.
For example f(w)=clip(w,-1,1)^2 has f(0)=0, f(2)=1 but f(1)=1 > 1/2.

## Exact joint Hessian

On the legal coordinates of row i, let J_i=11^T/k_i,
P_i=I-J_i and B_i=P_i+kappa*J_i. Embed zeros on illegal coordinates.
B_i has eigenvalues 1 on contrasts, kappa on the legal common direction,
and zero on absent actions. Thus B_i is PSD and ||B_i||_2 <= 1.
For k_i=1 the norm is kappa.

For flattened coordinates (action a, feature-or-bias r),

H_(a,r),(b,s)
 = (2/N) sum_i B_i[a,b] z_ir z_is
   + 2 lambda 1[a=b,r=s,r is not bias].

This is a single constant joint Hessian, not four independent Hessians.
The gradient is
grad_(a,r) = (2/N) sum_(i:a legal) z_ir
              [e_ia-(1-kappa)bar_e_i]
             + 2 lambda theta_ar 1[r is not bias].

Two exact valid upper bounds are calculated by the draft code.

1. Sum of operator norms:
L_op = (2/N) sum_i ||B_i||_2 ||z_i||_2^2 + 2 lambda.
This is NOT called the Hessian trace.
The exact trace is separately
tr(H) = (2/N) sum_i (k_i-1+kappa)||z_i||_2^2 + 2 lambda*4*d.

2. Gershgorin row-sum upper bound:
s_i = sum_b |B_i[a,b]| = 1+(1-kappa)(k_i-2)/k_i
for a legal in row i; it is zero for an illegal a.
For k=1 this is kappa; for k=2,3,4 at kappa=1/4 it is 1,5/4,11/8.
Define
G_ar = (2/N) sum_(i:a legal) |z_ir| ||z_i||_1 s_i
       + 2 lambda 1[r is not bias].
Then max row G_ar >= ||H||_2. This uses triangle inequalities before cancellation,
so it is an upper bound, not a claim to have constructed dense H.
L=min(L_op,max_ar G_ar) is positive and valid; eta <= 1/L is sufficient.
The code also exposes an exact individual Hessian-entry function for small
boundary checks, without allocating the 3204 by 3204 dense matrix.

## Integer implementation identity

Features, with the appended bias, are integers Z_ir / 2^24.
Actual supplied binary64 parameters are aligned to integers W_ar / 2^p.
Their exact real affine prediction is sum_r W_ar Z_ir / 2^(p+24).

Targets are binary64 dyadics. Align all affine errors to one common power 2^E,
giving integer errors u_ia. No F64 dot or saturation is involved in this evaluation.
If kappa=nk/dk, the row loss has numerator

(12/k_i) [dk*k_i*sum_a u_ia^2 - (dk-nk)*(sum_a u_ia)^2]

with common denominator 12*dk*2^(2E). Division by N gives the data loss.
LCM(1,2,3,4)=12, so the integer factor is exact for every legal menu.
Ridge is evaluated exactly on the supplied nonbias parameters and added once.

The same alignment gives the exact joint gradient and Hessian-entry formulas.
The draft keeps a separate constraint verifier for disjoint L1/L2 blocks and a
bias box. Blocks must partition every nonbias coordinate. Parent radii and ridge
are not guessed; a future adapter must bind the original complete profile.

## Projection and actual rounded-candidate acceptance

For the ideal Euclidean projection theta+ = Pi_C(theta-eta*grad F(theta)) on
the convex product set, the variational inequality and L-smoothness imply

F(theta+) <= F(theta) - (1/eta-L/2)||theta+-theta||_2^2.

At eta <= 1/L this is nonincreasing, with coefficient at least 1/(2 eta).
The old separate L_j values do not establish this joint step.

Actual inward F64 rounding/projection is not asserted to equal ideal Pi_C.
The new verifier checks the ACTUAL proposed dyadic parameters:
- all original L1, L2 and bias constraints exactly;
- the one declared joint step bound;
- the entire coupled exact F(proposed) <= F(previous);
- all four columns commit together, or all four previous columns are retained.

These checks certify feasibility/nonincrease only. The verifier does not assert
that an arbitrary proposal was generated by a particular gradient implementation.
A future frozen proposal routine must provide that source/receipt linkage.
No rate of convergence is claimed from mere rounded nonincrease. A fixed
200-update implementation would keep its entire failure/rejection prefix.

## Error chain to deployment and regret

Keep distinct records for:
true continuous Q* enclosure -> chosen rational teacher target -> binary64 y
-> ideal unclipped affine prediction -> typed head/control export and readout
-> original clip/scale/Q32 conversion -> unique-max-else-Abstain selection.

The exact order inside the original scorer must be kept; the source draft here
does not implement or assert it. In original utility units, affine errors and
target conversion errors require the factor 64.

Define errors using the ACTUAL clipped Q32 table:
e_act(a) = Q32(a)/2^32 - Q*(a), on the same complete legal menu.
Then s_act=max e_act-min e_act <= 2 max |e_act|,
alpha_act=max_a Qact(a)-Qact(selected), and true local regret
r <= s_act+alpha_act.

Tie-abstain can have positive alpha when the top tie excludes Abstain.
Clipping can change an offset's effect on ties; it is not legitimate to subtract
an arbitrary offset before clip and call the execution unchanged.
For the target box, clipping is nonexpansive in each absolute error, but this
does not justify treating the actual error RANGE as invariant under a shift.
If clipping is inactive under a verified bound, its contribution is zero;
otherwise save its actual contribution and the actual selector gap.

A mean-square training loss alone does not prove a uniform unseen-state bound.
Finite fit-state envelopes and proper recursive positive transport remain
necessary. CAL/TEST have already been exposed and do not become new IID data.

## Hand-derived independent small boundary fixture

N=1, d=1, x=1, all four actions legal, lambda=0, kappa=1/4:
B=I-(3/16)11^T, z=(1,1).
H=2 B tensor (zz^T).
L_op=4; Gershgorin upper=11/2; exact trace=13; selected eta_max=1/4.
Each same-action Hessian entry is 13/8 and each different-action entry is -3/8.

With target zero, initial weights zero and all biases c=1/32,
F_before=c^2=1/1024. The exact joint gradient in every weight and bias is 1/64.
At eta=1/4, weights become -1/256, biases 7/256.
Every affine prediction becomes 3/128 and F_after=9/16384.
This is an analytic expected fixture, not a test execution or new scientific result.

## Scope

The code is an exact mathematical reference and a candidate acceptance checker.
It contains no fit loop, no model calls, no clipping and no I/O.
It has not been compiled or executed. Step/projection/physical work timing and
the complete future runner remain unqualified. The accepted old source/weights
and all old negative results are unchanged.
