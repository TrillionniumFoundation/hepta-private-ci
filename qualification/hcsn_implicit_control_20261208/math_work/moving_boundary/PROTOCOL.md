# Moving Brownian threshold: pre-execution qualification protocol

Use only the new Brownian generator `mu d_x + sigma^2/2 d_xx`, a prescribed
C1 wall, fixed physical reset, and strictly positive deterministic delay.
The moving-coordinate drift must be `mu-b_dot`. The positive finite-volume
method uses one common active/age generator, an explicit positivity CFL,
and a separate right-truncation escape ledger. It never clips negative mass.

Execute three spatial refinements, dx=0.1, 0.05, 0.025, with time tied to
the age-cell grid and a sufficient CFL. Compare constant and linear moving
walls before the first release against exact absorbing Brownian cell masses
and hit CDF. For the constant wall, run several reset cycles and compare
event count and refractory mass against an independent exact first-hit
renewal series. Require the fine-grid errors to be less than coarse-grid
errors, not artificial machine precision for a first-order scheme.

Run a periodic moving wall with a uniformly positive reset gap, and another
smooth wall that crosses the fixed reset position. Explicitly count releases
that cause an immediate new event followed by another full positive delay.
Require nonnegative cell masses, total active+age+escape mass error below
1e-11, and escaped probability below 1e-10. For a linear moving wall retain
the negative control that omits b_dot; compare it to the correct analytic law.

Pair frozen C/R fields with the same generator and check their exact moment
balance equations with the numerical law. Report refinement defects, rather
than treating instantaneous frozen fields as future-feedback values. This
experiment does not solve a globally optimal coupled-network control problem.

## Follow-up after the retained initial run

`RESULTS_INITIAL.json` retains the first three-grid experiment. Its right
escape probability was 7.94e-10, above the declared 1e-10 gate. The crossed-wall
Call weak-moment defect at dx=0.025 was 5.12e-4, slightly above the coarse-grid
4.75e-4 because of a nonmonotone cancellation (the intermediate defect was
1.54e-3). These are numerical qualification failures, not a change to the
continuum identity. Enlarge the domain from 8 to 12 and add dx=0.0125, retaining
all previous grid spacings and unchanged gates. This resolves actual remaining
truncation/convergence risks. The refined result is written separately.
