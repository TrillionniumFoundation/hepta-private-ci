# Independent pre-execution review: scalar global cost phase

This review reads the protocol, 60-case roster, candidate, independent
80-digit oracle and qualifier in `hx_global_cost_phase`. No candidate,
oracle or reused model was imported or evaluated. The reviewed source is
ready for manifest freeze and a first execution under its fixed protocol;
this is not a numerical pass.

## Scope and input identity

The independent input is `ell=log(K/Kmax)`, with the physical shape fixed.
The candidate must retain ell rather than recover it from its displayed
float64 K. Using `-Kmax*expm1(ell)` preserves the active phase distance even
when the displayed cost rounds to Kmax. This defines a different numerical
contract from accepting an already rounded raw K; it cannot undo information
lost by such an external conversion.

The three dyadic shape choices have exactly the registered pairs
`(gamma,eta)=(.5,2),(1,1.5),(2,1.5)`. They satisfy
`r=D gamma eta` and `delta=D(eta-1)(gamma+1)`, with D=.03125.
The constructor retains the conservative recovery/cash-domain admission
checks. Its physical observation is independently fixed at the binary value
`x=a+.1`; since every positive-cost finite optimum has c<a, every admitted
initial state is active. No immediate-stopping atom is silently omitted.

The numerical range, active distance floor, time limits and three fixed
shapes remain a finite implementation scope. They do not establish uniform
floating accuracy for the whole exact-real positive-cost theorem.

## Stable equations and derivatives

The negative-branch cost-distance identity correctly eliminates the
exploding negative homogeneous mode. Its logarithm is monotone in c and is
solved against log Delta, avoiding the false acceptance that a tiny raw
distance could produce under an absolute root-residual tolerance.

`Q/exp(c)` is computed from its finite coefficient expression. The positive
branch retains the frozen full HX price/cash primitive and its ODE/implicit
derivatives, with the [0,a] bracket justified by K(0)=K0 and K(a)<0. This is
not literal AD through all floating pricing branches. The declared matched
root allowance accepts c=0 only within its stated finite residual tolerance,
records that status and retains all actual errors.

All five output derivatives are computed from their own logarithmic
magnitudes. In particular, the code does not multiply an already underflowed
N or N^3 by a large c_ell. Such multiplication could incorrectly erase a
representable derivative. The value-excess derivative uses the stationary
envelope identity `-(K N)`. The boundary derivative uses Q/exp(c), avoiding a
vanishing boundary times an exploding inverse-threshold derivative.

The finite-time firing derivative retains the full `(n+1)` factor from both
the initial threshold gap and every reset gap. Its sign agrees with
`-c_ell h_z`, since c_ell<0. Signed logarithmic summation is used separately
for density and derivative, and finite log magnitudes remain available when
binary64 values naturally underflow. A zero-elapsed generation is omitted
consistently from both candidate and reference.

## Phase semantics

At ell=0, the raw physical boundary has unequal one-sided derivatives and
its ordinary derivative is explicitly undefined. The raw risk derivative
is likewise undefined for gamma=.5 and gamma=1, with unbounded and finite
nonzero left traces, respectively. For gamma=2 the raw risk is C1 there.
The squared boundary, value excess, cubic risk and fixed-time firing flow
have zero phase derivatives. The code returns an absent threshold on the
inactive phase instead of substituting a large negative number.

These are different readout semantics. The cubic risk is not the original
count, and the squared boundary is not the original boundary. No common
smooth-pasting claim is assigned to all channels.

## Independent oracle and gate logic

The oracle independently reconstructs the original financial problem from
exact binary64 parameters using its full HX closed-resolvent implementation.
It keeps its own Kmax and the identical input ell. Its negative-branch
identity is algebraically equivalent but separately arranged and evaluated
at 80 digits. It solves a logarithmic residual for the tiny-distance branch;
it does not materialize K first and subtract it from Kmax.

For each active point, independently solved ell plus/minus perturbations
with the fixed relative step produce every output and firing derivative.
The same references and perturbations are saved. At the phase the oracle
uses the proven traces and differentiability classification instead of
misusing a two-sided finite difference of raw nondifferentiable outputs.

Value/derivative gates are supplemented by explicit log-magnitude and
representability gates. A reference at least 16 minimum subnormals must
produce a finite nonzero value of the correct sign. A reference below half
a minimum subnormal must produce zero with a retained finite log magnitude
and underflow flag. The narrow intervening rounding band is distinguished.
This prevents the larger relative gate floors from hiding premature
underflow in a derivative which should remain representable.

Semantic checks independently determine the required phase statuses. A
candidate's self-reported undefined derivative cannot excuse a finite point
or a differentiable phase channel from its ordinary derivative gate.
Configuration failures, per-case exceptions, partial results, root attempts
and aggregate failures are preserved; a short or failed roster cannot pass.

## Pre-execution corrections and negative controls

The flow negative control uses the predeclared matched center and ell=-2
for each shape. Before any model execution, the originally proposed -.5
was replaced by the matched center to exercise later renewal generations
near c=0 instead of risking an entirely unobservable Gaussian tail. The
60-case main roster and all numerical error gates remain unchanged. All six
control discrepancies are retained, with the declared eligibility floor.

The naive raw-cost subtraction control must lose the distance at ell=-1e-18
while the stable distance remains positive. The raw-boundary and raw-risk
phase controls must disagree with an incorrect ordinary zero-derivative
classification.

Review also identified that counting allocation slots would reject exactly
256 positive-elapsed generations and that a finite huge time could overflow
the ratio before a domain refusal. Before freezing, the helper was corrected
to reject nonfinite/clearly excessive ratios and count exactly the same
positive-elapsed terms as the firing loop. The endpoint count is checked,
and a finite huge-time refusal was added explicitly. The final declared
refusal count is 13; the 60 main numerical cases and their gates are retained.

## Remaining architectural limits

A successful run would qualify a scalar global-phase cost interface and
its first-order ell derivatives. It would not extend the earlier local
Torch graph across the phase, nor qualify physical-parameter gradients,
episode-internal varying costs, a coupled population trajectory or training
performance. Smoothing an output also does not automatically make an
arbitrary raw-risk internal feedback contractive at the phase; that requires
the separately specified smooth-channel feedback construction.

## Final reviewed source identities

| Source | SHA-256 |
|---|---|
| PROTOCOL.md | 8db78bde9339de145feb2bdb52e6a199247ebb42f5feba49a7b8018272eb9428 |
| cases.json | 90650ae54a1c2960ed2f5729884c1432b163c3513490c557f7020157387b2d9c |
| model.py | e73cd79a99601ec5880db56ac28dd18fc16163e0851267118998f0029bac48ae |
| oracle.py | ae6a4e11bb25218187eecb2fe168101a79b78327e7f8e30eacd61db395840b59 |
| qualify.py | c09f527790b2f095b71e760ec53b63ec28ea4f222f74e58ad7f63de48e62e47d |
| README.md | d55b3f44d7c9eb77d4df8853bc9523b3cd89855f75ac3d0d5b83b5ae994a703a |
| __init__.py | ba6804b59cf49accf59d5c7284342d272ad8854d01a7cea109f23aceb7893706 |

These identities and all recursively reused mathematical sources must be
pinned before the first numerical execution. The first result must remain
create-only whether it passes or fails.
