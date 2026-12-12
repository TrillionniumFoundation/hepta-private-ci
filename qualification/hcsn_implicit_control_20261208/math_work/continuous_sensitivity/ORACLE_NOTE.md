# Executed continuous moment-derivative check

`first_window_oracle.py` specified four constant-velocity fixtures and three
finite-difference steps before it was executed. It integrates the actual
finite-corridor killed Gaussian image kernel and lower-hit density, with
the same Brownian/QVI constants and corridor as the current model. It uses
no finite space/time law grid, no Torch, and no task data.

The tested direction is **only** \(w(t)=1\), with fixed initial boundary.
It checks the first-window moment derivative underlying the theorem; it is
not an independently trained coupled-network derivative experiment. The
general deterministic \(L^2\) direction and coupled feedback derivative
are proved in README.md, not inferred from these four fixtures.

For a constant relative drift \(\beta=\mu-v\), the path score reduces
independently to

\[
 -\frac{y-z_0-\beta H}{\sigma^2}
 \quad\text{on active terminal state }Y_H=y,
\qquad
 \frac{z_0+\beta s}{\sigma^2}
 \quad\text{on a lower hit at time }s.
\]

The field's current-boundary derivative is multiplied by \(H\).
Combining these two terms and comparing to direct velocity finite
differences of the integrated moments gives:

| Check | Observed result |
|---|---:|
| Constant-wall-velocity fixtures | 4 |
| C/R finite-difference comparisons | 24 |
| Maximum probability conservation error | 2.22045e-16 |
| Maximum derivative error at step 1e-5 | 4.20676e-12 |
| Lower-hit probability range | 5.63635e-5 to 0.00360190 |

The cases therefore include actual nonzero refractory mass. On these
fixtures, omitting the law response loses a Call derivative term as large
as approximately 0.01695; omitting the direct-boundary term loses a risk
derivative term as large as approximately 0.14692. Both are material.

The image series retains image indices -2 through 2. On the checked
domain, omitted image distances are at least \(4L\), while
\(\sigma=.25\) and \(H<.1\); their Gaussian tails remain far below
floating precision after the bounded drift tilt. Quadrature tolerances and
all case-level results are retained in `ORACLE_RESULTS.json`.

The same file records conservative **algebraic** operator certificates:

| Gain bounds C/R | Link spectral-norm bound | First-window H | Q2 bound |
|---|---:|---:|---:|
| log(2) / log(2) | 2 | .05 | .391038 |
| 2 / 2 | 4 | .0125 | .364286 |
| 10 / 10 | 20 | .00078125 | .360710 |

These are illustrative finite coefficient domains, not recovered trained
weights or a recommendation to change the model clock. The first row
gives an inverse bound of approximately 1.64214 for its declared domain.
