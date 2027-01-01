# Pre-execution protocol amendment

Neither inverse-force v1 nor its associated reverse-SGD baseline had been
executed when this amendment was made. No training or development outcome
was observed to select the new target.

The complete unexecuted v1 protocol and its 140-line solver source are
preserved in `preexec_v1/PROTOCOL.json` and `preexec_v1/force_solver.py`.
`preexec_v1/SNAPSHOT.json` records their identities and unexecuted status.

## Why v1 was amended

The original proposal built a centered positive correct-class margin
residual. A purely analytic counterexample showed that applying the
fixed-head ridge projection to that residual need not decrease cross
entropy, even if the requested feature displacement is exactly realized.
Positive semidefiniteness of the projection is insufficient to fix the
sign of its inner product with a different CE-gradient direction.
`METHOD.md` retains this reasoning.

## The only algorithmic change in v2

The residual is now

\[
r=e_y-\operatorname{softmax}(\ell),\qquad
d=(WW^T+\lambda_f I)^{-1}Wr.
\]

The computed residual's row mean is removed only for floating point
centering. This uses the known analytic output CE error. It does not use
body backpropagation or body JVPs, and it must not be described as a
completely derivative-free algorithm.

For \(A=WW^T\), the fixed-head feature loss satisfies
\(\nabla_f^2 L\preceq A/2\). In exact arithmetic, for any
\(0<\alpha\le1\),

\[
L(f+\alpha d)-L(f)
\le-\alpha\left[(1-\alpha/4)d^TAd+\lambda_f\|d\|^2\right]\le0.
\]

Here \(\alpha\) includes the whole-vector cap factor and the registered
trajectory scale. If the solve has residual
\(e=(A+\lambda_f I)d-Wr\), its bound receives the correction
\(+\alpha e^Td\). The implementation records the fixed-head target CE,
the bound, the residual correction, and per-example diagnostics for every
registered scale. These floating point diagnostics are not interval
certificates.

This is a feature-target guarantee. Regression need not make the
autonomous neural body reproduce that target. The original free-rollout
fit-panel CE/correct-count acceptance rule is retained.

## What is unchanged

The original fit/development split and hashes, raw checkpoint, 32 mutable
upper coefficients, all 134 frozen raw parameters, \(\lambda_f=1\),
whole-vector cap 0.02, four target scales, trajectory templates, forced-law
feasibility checks, standardized \(\lambda_{drive}=1\) ridge and fixed raw
anchor, positive-gain constraints, active-set KKT solver, three-round
limit, fit-only selection and final development evaluation are unchanged.
The fixed 24-by-32 reverse-SGD reference is also unchanged.

The baseline embeds `PROTOCOL.json` at compilation. It must therefore be
recompiled after this amendment so that its `EXECUTED_PROTOCOL.json`
records v2.
