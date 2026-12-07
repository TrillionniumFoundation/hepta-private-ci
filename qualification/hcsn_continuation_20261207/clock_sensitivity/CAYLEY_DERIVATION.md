# Cost-directed second candidate: admitted positive Cayley steps

The first symmetric midpoint candidate improved task validation and internal
clock error, but its HCSN encoder took 3.32 times the double-step reference in
the full local development replicate. That is a failed cost gate, not a
positive combined qualification. Its original source, protocol and all data
remain unchanged. The second candidate replaces the expensive Poisson
mixture with a positive Crank–Nicolson (Cayley) approximation; it does not relax
the task, clock or cost thresholds, and no confirmation data have been used.

## A global positivity condition, including feedback

Feedback has the exact form `u=30*tanh(raw/30)`, hence every finite drive lies
in [-30,30], regardless of the recurrent state. For the ideal Bernoulli rate
function, `B(z)+B(-z) <= 2+abs(z)`: for z>=0, B(z)<=1 and B(-z)=B(z)+z;
the negative case follows by symmetry. Therefore all active-state exit rates
are bounded by

\[
\Lambda={D\over dx^2}\left(2+\max_{i,u\in[-30,30]}|Pe_i(u)|\right).
\]

Each Pe is affine in u, so its absolute maximum occurs at an endpoint. The
frozen force table, diffusion, top and spacing determine Lambda before a
trajectory is run. The reflected upper boundary removes one upward rate and
cannot increase the bound. No task label or sampled trajectory sets this
bound. It applies to every feedback state with finite drive.

Choose an integer n satisfying `h*Lambda/(2*n) < 1`, allowing a conservative
FP64 rounding margin. Each explicit half-step and each Cayley right-hand side
then has nonnegative diagonal `1-h*exit_rate/(2*n)`. The implementation also
checks every actual drive's rates and every actual diagonal. A violation
raises an error; no clipping, changed force, suppressed event or rate cap is
used. The analytic inequality is for ideal rates. Small-argument series and
floating-point evaluation remain numerical perturbations; the explicit
runtime checks guard the actual coefficients used in every update.

## Positive active/event update

For the full active/event generator A and delta=h/n, a Cayley factor is

\[
S_\delta=(I-\delta A/2)^{-1}(I+\delta A/2).
\]

The numerator is nonnegative under the admitted condition. The resolvent is
nonnegative and column stochastic, so their product is positive and column
stochastic. For a killed active matrix, the event mass is
`delta/2 * (down[0]*p[0] + down[0]*v[0])`; retaining both terms is necessary
for mass conservation. Repeating n factors costs n tridiagonal solves and
preserves second-order consistency. n is derived for every arm and mesh,
never assumed to be one or capped at two.

The midpoint drive predictor only needs O(h^2) accuracy at the half time.
It uses n positive explicit Euler substeps over h/2 and releases half the
oldest age-bin mass at the predictor endpoint. The full update retains the
symmetric half-before/half-after release. This preserves the physical delay;
it does not wrap a fixed internal clock in a packet adapter.

The tanh comparison retains the previous exponential-midpoint formula. Its
deterministic time coefficients are cached instead of recomputed each step;
tests require bitwise equality to that previous formula.

## Accuracy and cost obligations

For admitted fixed n, `S_delta=2*(I-delta*A/2)^(-1)-I`. The resolvent identity
gives a drive Lipschitz bound at most `delta*L_A`; n-factor composition gives
`h*L_A`. The previous midpoint feedback gain argument therefore applies to
the ideal method. Its local active-law error is O(h^3), with constants
depending on the finite generator. This is time-discretization error, not a
Poisson-tail tolerance, and the output explicitly reports that distinction.

Global second-order behavior still requires the regularity and event-alignment
assumptions in `MIDPOINT_DERIVATION.md`. All original arms receive the same
method and FP64 profile. Diagnostic results must include n, actual RHS
applications, actual tridiagonal solves, state-domain checks and wall time.
The prior candidate's validation, cost failure and weak-discrimination
problem remain visible. A new versioned protocol is required before task
confirmation; development success alone does not admit this candidate.
