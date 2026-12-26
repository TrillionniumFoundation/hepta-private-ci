# Fixed initial-law root utility

`evaluate_root_entropic_controlled_v1` closes the numerical aggregation seam
between conditional fixed-eta values and one exogenous initial distribution:

\[
J_\rho=-\eta^{-1}\log\sum_x\rho_x e^{-\eta V_x},\qquad
\frac{\partial J_\rho}{\partial V_x}
=\frac{\rho_x e^{-\eta V_x}}{\sum_y\rho_y e^{-\eta V_y}}.
\]

The initial law has 1..=1024 named contexts with positive integer masses.
All contexts must be present exactly once. Unknown or missing contexts do not
trigger subset renormalization. All conditional values must declare exactly
the same positive finite eta and net-return contract (including units, horizon,
costs and terminal semantics). Source digests bind caller declarations; they do
not authenticate an observer, prove common semantics or certify data quality.

The implementation reuses the existing compensated sum and expm1/log1p
numerical conventions. Zero or subnormal positive masses, nonzero subnormal
centered exponents and normalized partition perturbations are rejected. This
avoids an extreme-small-risk case in which rounding a nonzero subnormal
exponent would return 1.0 for an equal mixture of 0 and 1.5 instead of 0.75.
Output
is a floating-point estimate with no numerical or population error bound, and
retains `AuthorityPosture::DENY_ALL`. Cancellation and the complete 3N structural
work budget precede estimation; lookup and hashing costs are outside that count.
This is not a measured MAC or latency bound, and calls do not share an implicit
running operation counter.

## Shared parameter training

For differentiable conditional values V_x(theta), use the returned tilted
context weights to combine complete conditional gradients. Do not multiply
the scalar values by differentiable tilted weights and differentiate that
weighted mean: it is a different objective. Direct autograd through logsumexp,
or a VJP with the weights held fixed at the current point, is appropriate.
This outer aggregation cannot restore a missing trajectory-probability score
term, differentiate an integer codec, or turn a surrogate score into actual
serialized quality. Eta and the initial law are fixed in this V1 derivative.

Two equally likely contexts demonstrate why mean conditional training differs.
A shared action probability p selects payoffs (4, 5) in the easy context and
(0, -0.5) in the hard context. At eta=1, the mean conditional objective prefers
p=1, while the root objective prefers p=0. At p=1/2 their derivatives have
opposite signs. Tests also compare flattened joint-law evaluation, coordinate
finite differences, nonuniform priors, translation, canonical replay, missing
coverage, profile mismatch, cancellation and numerical boundaries.

This additive API does not change existing training recipes or select a model.
The natural-generation research caller must separately freeze its intended
objective and compare matched updates under the full generation/evaluation cost.
