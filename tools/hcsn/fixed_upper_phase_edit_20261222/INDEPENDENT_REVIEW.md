# Independent implicit-map and edit review

Reviewer: /root/temporal_implementation, read-only. No source changes or
independent qualification reruns were made by the reviewer.

Reviewed source identities:

- implicit.py: c0cb84240be3e8ed034b4f48db1b6a82259f648c0097b2d744f230c570051e2f
- edit.py: 58ee98d5f7e9ac9361f7637bcce89634fc343f3fa920f5e4659a7401a1a1fd50

The independent algebra review confirmed elimination of the recovery
variable, coefficients d and R, the global lower derivative bound m,
the bracketing interval, the same-old-state error estimate, and all
three pullback entries.

The reviewer also confirmed the backward-Euler quadratic energy identity.
Using \(E=(\epsilon x^2+v^2)/2\),
\(\lambda=\min(\kappa,2\epsilon\gamma)\), and
\(C=\epsilon(|u|+A+BM)^2/(2\kappa)\) gives the stated exact-root bound.
A scalar root residual requires an additional \(\epsilon z\rho\) term.
The implementation instead evaluates both physical state-equation
residuals and uses their absolute energy corrections.

Code review found the prior-centered ridge objective and SVD orthogonal
projection consistent with the formulas. Fixed physics and B preserve
the root monotonicity margin during an edit.

## Numerical caveat found and retained

The reviewer pointed out that a stored floating-point inverse drive can
have a nonzero residual at the prescribed target z. Thus a complete
numerical residual budget must include

\[
 (h|\delta u|+|\rho_{\rm actual}|+|\rho_{\rm target}|)/m,
\]

as well as actual and target recovery residuals for the second state.
The initial qualifier had already declared a 2e-12 floating-point
comparison tolerance and did not claim an outward certificate.

The original source and qualification records were preserved. The additive
residual_audit.py supplies complete_bounds and checks the saved anchors
without refitting or resolving roots. THEORY equations (16)--(17) state
the full budget. This additional audit was executed by the author, not
by the independent reviewer, and remains binary64 rather than an interval
certificate.

The reviewer explicitly distinguished direct inversion of a known
internal next-state target from discovering useful targets, and emphasized
that free-running multi-step errors require propagation of old-state
errors. These limitations are part of the final theory and negative cases.

## Additive audit source review

The same reviewer subsequently read residual_audit.py at SHA256
1451cf0aa73a5e86c63f67e24a5d6d24312a1a4f6f38510f6acb2f6598adbb91.
The actual-plus-target scalar residual terms and both recovery terms
were confirmed, including the factor h*epsilon and denominator D_h.
The explicit binary64/tolerance limitation and root/VJP sentinels match
the intended additive audit. No source modification or rerun was made
by that reviewer.
