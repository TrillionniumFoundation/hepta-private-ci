# What this local weight update does and does not replace

Take a linear mixture p = Σ_i w_i q_i of already available
forecasts. A backward differentiation of its squared loss
with respect to the mixing weights yields

    β_i = 2 (p−y)·q_i.

Holding the endpoint outputs fixed, the inner product update
in PROOF.md uses g_i = Σ_j w_j β_j − β_i. Hence

    w' = w − η (diag(w)−wwᵀ) β.

Before rounding, this is exactly a gradient step with a
positive semidefinite preconditioner. Its quadratic form at a
vector v is the variance of v_i under w. It annihilates the
constant vector, which keeps the update tangent to the simplex.
The uniform projected Euclidean gradient control uses a
different preconditioner and projects after the step. Any
accuracy difference between the two is evidence about the
update geometry and regularization for this specific readout.

The deployed integer update uses the displayed p̂ and a
conservative downward offset. Let z_i = w_i (1+ηg_i) be the
exact update at the same quantized endpoints and current
weights. The proof gives

    w'_i ≥ z_i − 9 w_i/(D Q).

Both z and w' sum to one. Total variation between them is
the sum of positive shortfalls, bounded by 9/(D Q), about
0.00001717 for D=2. This is a one-step bound with the same
inputs. It gives no order-independent final-weight bound.

The small correction is observable. With all four endpoints
equal, every exact g_i vanishes. If the masses are
(W−3,1,1,1), the conservative update reserves W−3 minus a
positive offset for the first and one each for the rest.
Uniform redistribution moves some mass off the first endpoint,
although the displayed forecast is identical. With D=2 the
offset is floor((W−3)·5/(2Q)) = 159, and the first coordinate
gets 40 of the spare units back. The resulting masses are
(W−122,41,41,40). No endpoint or feature extractor has changed.
An implementation promising exact equality to the unrounded
gradient for every integer state would fail on this example.

The observation model fixes all q_i before feedback. A backward
pass through their producers would include additional derivatives
of q_i. Neither the gradient control nor this update computes
those derivatives. Timings on this readout cannot establish
replacement of transformer training or of hidden-layer credit
assignment.