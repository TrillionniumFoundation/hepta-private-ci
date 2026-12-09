# A single contrast cannot learn a second ranking direction

## Scope and original computation

This is an algebraic consequence of the already frozen four-loss DEV experiment, not an additional fit, a rerun of an unknown cloud job, or an observed GPU result. The examined original file is `/tmp/hepta-17a-calibration-pair-mechanism-review-20261209-v3/experiment.py`. In its raw/unit branches, `contrast(pair_x[1], pair_x[0], unit)` supplies one vector, target 1, `with_bias=False`, zero initial weights, positive scalar step size, and isotropic L2 penalty lambda=.01. The step size is `min(.25, 1/L)`, so eta*lambda <= .0025 < 1. The code evaluates fresh pair contrasts with the same raw/unit convention. The cloud submission's actual completion remains UNKNOWN independently of this theorem.

## Theorem under real arithmetic

Let d be a fixed nonzero training contrast and let

L(w) = log(1 + exp(-w^T d)) + (lambda/2) ||w||_2^2.

Starting at w_0=0, full gradient descent satisfies w_t = a_t d for every t, where

a_0 = 0,

a_{t+1} = (1-eta*lambda) a_t + eta / (1 + exp(a_t ||d||_2^2)).

For eta>0 and 0<=eta*lambda<=1, every a_t for t>=1 is strictly positive. Consequently, for every nonzero evaluation contrast e,

sign(w_t^T e) = sign(d^T e).

The proof is direct induction: the gradient is -d/(1+exp(w^T d)) + lambda*w. The update therefore remains in span{d}; its scalar coefficient stays positive because the second term of the recurrence is strictly positive and the first is nonnegative. No observed labels outside this one pair enter that conclusion.

For normalized contrast z=d/||d|| and normalized evaluation e/||e||, the trained vector is b_t z with b_t>0. Therefore

sign(b_t z^T (e/||e||)) = sign(d^T e),

which is exactly the raw-contrast ordering for every e. If e is zero, the current implementation rejects before evaluation rather than assigning a fabricated preference. If d^T e=0, both mathematical logits are zero.

## What the four-method experiment can and cannot identify

The raw and unit single-pair methods can change margin magnitude, sigmoid confidence, optimization time scaling, and the regularization objective expressed in the original coordinate system. They cannot create a new direction for ranking candidates under these assumptions. Even if their conditional Brier differs markedly on a known pair, that does not show that one has acquired a broader representation or better task ordering. A fixed threshold on confidence could change an abstention decision, but that is a different decision rule and needs its own predeclared risk/cost evaluation.

The comparison with selected BCE and pair BCE remains meaningful: those optimize different targets and, when biases and multiple original feature vectors enter, have different available update spans. This theorem does not assert their outcome, identify a winner, or replace the actual fit and cost records.

The conditional target is still left-error given exactly one wrong candidate. It is not P(left is wrong) when both candidates may be correct or both may fail. Isotropic L2 and zero initialization are substantive assumptions; a learned preconditioner, nonzero inherited state, anisotropic penalty, or additional contrast directions changes the proof and must be charged and evaluated as a distinct method.

## Minimal generalization to several real pairs

For m actual contrasts d_1,...,d_m, a summed logistic contrast objective with isotropic L2 and zero initialization keeps all iterates in span{d_1,...,d_m}. Its learnable linear subspace has dimension at most rank(D) <= m. More optimization steps cannot manufacture absent feedback directions. Merely duplicating or swapping one pair does not increase rank or independent task evidence.

This provides a concrete next mechanism requirement: collect genuinely distinct task-group contrasts with externally observed outcomes, maintain their actual support and full collection costs, and measure the rank and transfer geometry separately from classification accuracy. All comparison arms must have access to the same outcomes and information budget. Additional diverse directions are not by themselves a proof of useful transfer; old-task retention, calibration and total net benefit still require independent evaluation.

## Floating-point limitation

The proof is exact in real arithmetic. The actual Python F64 loop, F32 input reconstruction, sequential sums and normalization introduce rounding. It does not establish bit-identical raw/unit signs near a zero dot product. A future actual mismatch must first be checked against complete original coefficients, exact F32 words and an explicit rounding/error bound. It cannot automatically be advertised as evidence of a different learned mechanism. No fit or numerical replay was executed to write this note.

## Biological interpretation boundary

The recent signed local-error hypothesis motivates a credit signal, but the credit signal's observed directions and scope still bound what the current readout can learn. A more biological name for the same one-dimensional update does not change this rank constraint. Distinct feedback, state-dependent representations or a genuinely different update operator must produce independently measured behavioral improvements before claiming an advantage.
