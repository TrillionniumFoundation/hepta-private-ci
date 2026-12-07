# Euler half predictor, cubic full propagation

`half_euler64` is a separately gated candidate. It changes only the predictor
degree from T2 to P while retaining full T3 propagation, paired rates,
symmetric full release, physical delay, tables and recurrent parameters.
Both NumPy and same-operation native implementations are available; their
equality must be checked on the complete cached feature set before reusing
heads. The native ordinary control keeps the same compiler opportunity.

## Why the half predictor does not require a second-degree factor

For smooth F(y)=A(y)y, a consistent Euler half step gives

    y_half = y + h F(y)/2 + O(h^2),
    A(y_half) = A(y) + h DA(y)[F(y)]/2 + O(h^2).

Expanding the frozen-midpoint full propagation yields

    exp(h A(y_half)) y
      = y + h F(y) + h^2 (A(y)^2 y + DA(y)[F(y)] y)/2 + O(h^3),

which matches the second-order Taylor expansion of the smooth ODE. Replacing
the exponential by full T3 changes only terms of order h^4 at fixed drive.
Thus a half-state error of order h^2 is sufficient for the **conditionally
second-order full method**; a higher-order half predictor is unnecessary for
formal order. This argument does not bound the task-relevant error constant
or justify success with large recurrent sensitivity.

The half step remains: quarter of the oldest age-bin release, positive Euler
propagation over h/2, then the other quarter. The full step still brackets
full T3 with half release on each side. The half-release consistency argument
requires oldest-bin mass O(h), arising from bounded release flux in a common
continuous limit. Aligned smooth intervals are assumed. Arbitrary Dirac
spikes, unaligned input events or nonsmooth discrete-age histories are not
covered by this global-order argument. Those cases retain finite-step
positivity and mass claims, while convergence requires separate evidence.

## Admission, work, and rejection rules

For the full feedback range the same analytic Lambda is used. Half predictor
count is ceil(h Lambda/2), full count ceil(h Lambda), with the existing
rounding margin. Every actual rate and transition diagonal is checked; no
clipping is introduced. Euler P is nonnegative and mass preserving whenever
delta Lambda<=1. Work per step is now `n_half + 3 n_full`: HCSN uses 4 at
h=.025 and quadratic-force arms use 14. Tanh remains the corresponding
exponential midpoint control, with two nonlinear proposals per step.

The same all-arm training/validation data and 32 candidate heads are used.
Every task view must meet the original retention threshold; none may be
offset by gains in other views. Actual internal-mesh refinement, independent
head selection, and paired measured cost against the original and equally
optimized ordinary controls are required. Existing failed candidates and
the reserved confirmation populations remain unchanged.
