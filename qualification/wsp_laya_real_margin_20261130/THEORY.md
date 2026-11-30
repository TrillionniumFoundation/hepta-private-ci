# Laya: separate effective-weight geometry from the executed factor circuit

## Evidence and scope

The exact historical HeptaTrader job source is publicly recoverable at
TrillionniumFoundation/heptatrader commit
ffec655e69c610e0c4af41c00e3565e84edeb940. Its
research/neuron_learning/laya_cell/model.py is 11087 bytes with SHA256
64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d;
resident_model.py is 4248 bytes with SHA256
5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb.
Both match the independently recovered files from the actual job. The current
checkpoint/data audit is PR7670 in hepta-private-ci.

RowLoRALinear.forward evaluates base(x) plus B(Ax), with two separate F.linear
calls for the adapter. full_effective_weight instead constructs base.weight
plus B@A. norm_report uses the latter matrix, converted to binary64 after the
binary32 matrix construction. It restricts effective matrix displacement,
not factor displacement or an exact-real computation graph.

The present module adds two exact-real capacity certificates and a manufactured
binary32 counterexample. It has not evaluated the actual Laya checkpoint, a
GPU kernel, a tokenizer, any original feature row or any fresh financial outcome.
The earlier original-data/tensor audits remain the evidence for actual weights.
This proposal is a new derived method, not a claimed reproduction of a paper.

## 1. Equal effective matrices do not imply equal factor execution

Consider a zero base, input x=(1,1), rank two, and

A = ((2^24,1),(2^24,0)), B = (1,-1).

A second factorization is A' = ((0,1),(0,0)), B' = (1,0).
Both rounded binary32 products BA and B'A' are exactly the row (0,1).

In the first circuit, the first inner dot rounds 2^24+1 to 2^24, since this is
the halfway value and ties go to the even significand. The second inner dot is
also 2^24. The outer dot is therefore zero. The second factor circuit produces
one, as does the merged effective row applied to x. Every input, intermediate
and output in this witness is finite.

The supplied test checks both two-term reduction orders and both fused and
separately rounded product/add steps. This is an explicitly specified scalar
rounding witness, not a general GPU GEMM emulator. Zero padding embeds the
rank-two algebra into a wider input and a larger row mask, but does not establish
that the actual Laya activations or its moderate factors exhibit this failure.
No current adapter is declared defective on the basis of this example.

Consequences for weight-space programming:

* An inverse that restores every A/B/base word restores the original factor
  circuit. Reconstructing only the same effective matrix is weaker.
* A proposed gauge normalization must be checked through the original factor
  path on its fixed feature bank before it is treated as function preserving.
* The real rank-one expressivity of a single final row does not prove binary32
  equivalence between a new factorization and a dense-row implementation.
* Finite factors and a small effective-matrix norm alone do not provide a
  uniform, factor-independent floating-forward error bound.

This distinction does not invalidate the previous explicitly real-arithmetic
norm/temperature analysis; it limits what one may infer from it.

## 2. An exact real-ball obstruction for a final-row repair

Fix the upstream features, final row p, a true option feature h_y and a
competing option h_j. All recorded numbers are interpreted as exact rationals.
Let a=h_y-h_j and m=p dot a. A displacement delta in the exact ball
||delta||_2^2 <= R^2 changes this margin to m+delta dot a.

To reach a prescribed margin tau, it is necessary that

tau-m <= R ||a||_2.

When tau-m>0, the strict rational inequality

(tau-m)^2 > R^2 (a dot a)

therefore certifies that this pair cannot attain tau anywhere in that ball.
No square root or approximate optimizer is required. Equality is deliberately
not classified as an exclusion. For tau=0, a strictly negative maximum margin
prevents the true option from overtaking that competitor; tie-index semantics
would require a separate boundary check.

finalRowObstruction uses R^2=r^2(p dot p) for the explicitly supplied represented
relative limit r. It does not assert that this exact-real set is identical to
the original norm_report's rounded binary64 acceptance set. Nor does it cover
other layers, altered features, the factorized floating graph, or every
production-accepted parameterization. These premises must remain attached to
the certificate.

The exact minimum-norm displacement for one halfspace a dot delta >= b is zero
if b<=0, impossible if a=0 and b>0, and b*a/(a dot a) otherwise. Its squared norm
is b^2/(a dot a). minimumSingleHalfspace returns that exact rational proposal.
It does not round a parameter file or automatically admit the proposal.

## 3. A multi-constraint obstruction with an auditable dual witness

For desired margins and protected states, write A delta >= b. For any supplied
lambda>=0, all feasible deltas satisfy

lambda dot b <= (A^T lambda) dot delta <= R ||A^T lambda||_2.

Thus lambda dot b>0 together with

(lambda dot b)^2 > R^2 ||A^T lambda||_2^2

is an exact infeasibility certificate for this real-ball system. The witness
need not be an optimal dual. In particular, two individually attainable
halfspaces can be jointly impossible; a positive combination with zero normal
and positive right-hand side is a complete obstruction at every finite radius.

ballHalfspaceObstruction checks this condition with reduced arbitrary-precision
rationals. A missing certificate is reported as NO_EXCLUSION, never as
feasibility or as permission to run a model. It does not search for lambda and
does not import an optimizer. A later numerical solver may propose a witness,
but only the independent exact calculation establishes the stated obstruction.

This is useful before spending optimizer steps: it can distinguish an
insufficient edit radius or contradictory output requirements from a poor
optimizer. It cannot by itself diagnose missing state information.

## 4. Extending the bound to the actual first-four-row mask

For the ideal real scorer, let x_i be the fixed LayerNorm output,
g_i=GELU(U x_i+c), and w the final row. Let S be the four editable first-linear
output coordinates. Suppose Delta U is supported on S with Frobenius norm at
most R1, while ||Delta w||_2<=R3. The bias and all upstream layers stay fixed.

The exact GELU derivative is Phi(t)+t*phi(t). Since |t|phi(t) is at most
1/sqrt(2*pi*e)<1/4, its absolute derivative is below 5/4. One way to verify the
last strict inequality is pi>3 and e>8/3, implying 2*pi*e>16.

Write X=||x_y||+||x_j|| and D=||g_y-g_j||. The changed margin obeys

|m'-m| <= (5/4)*R1*X*(||w_S||+R3) + R3*D.

The three terms are respectively the original final row acting on the changed
features, the changed final row acting on the original feature difference, and
the cross term. The row-mask restriction is essential: the first term uses
||w_S||, not the norm of the entire final row. Ignoring the rank-two restriction
enlarges the allowed family, so a strict upper-bound exclusion remains valid
for that smaller real rank-two family.

If a shared exact ball gives R1^2+R3^2<=G^2, set
a=(5/4)*X*||w_S||, b=D, c=(5/4)*X. A further valid upper bound is
G*sqrt(a^2+b^2)+c*G^2/2, intersected with the per-layer bounds.
This is a mathematical bound only; the implementation here does not evaluate
GELU or silently promote this bound to a GPU certificate.

## 5. The next actual experiment and required boundaries

The next Laya experiment needs the pinned full base and tokenizer, original
parent/current factors, original factor modules, and the fixed historical
32 TRAIN plus 10 temporally purged diagnostic rows. The latter are not fresh
prospective outcomes and are not assumed statistically independent.

A single admitted feature capture should retain the exact LayerNorm and final
GELU inputs/outputs, raw option logits, option order, tokenization identity,
hardware/library profile and all original factor words. Cached head execution
must first reproduce the original factor path under that same profile. Parent
and historical trained-candidate outputs are references; CPU algebra does not
substitute for their actual execution.

Only then can an agent:

1. Attach exact-real radius/collision obstructions to proposed edit directions.
2. Construct one predeclared direct proposal and serialize its original factors.
3. Compare its actual scorer outputs and norm admission with matched training
   controls, accounting for common feature capture and all selection costs.
4. Verify both quality and retained-state regressions, then apply the full
   word/byte inverse when any gate fails.

Canonical-factor and dense-row training are separate ablations. Neither may be
presented as the original AdamW baseline merely because their effective initial
matrices agree. The original historical candidate also has a first-linear and
ACT/ESCALATE adapter; ACT/ESCALATE is not CALL/PUT or trade permission.

Until this feature capture and original execution exist, these results close a
mathematical verification gap only. They establish no new financial return,
no successful actual-checkpoint edit and no production adoption.
