# Moving-boundary phase reference

This package connects the analytically defined fixed-H Call/Risk fields
to a new three-state deterministic phase cell. State is \((x,v,b)\);
held controls are drive u and target compatible cost K. The actual
boundary follows exact exponential relaxation toward \(\beta(K)\).
RK4 evolves x/v using the **actual boundary at every stage**.

See [THEORY.md](THEORY.md) for the model, joint C1 shape derivatives,
invariant b box, dissipative bound, inherited Hopf structure, complete
discrete reverse, and a conditional RK4 boundedness proof.

## Interfaces

[moving.py](moving.py) provides:

- MovingPhase: fixed physical parameters, cost box, relaxation, macro
  duration, and RK4 substep count.
- channels(x, b): normalized Call, Risk, spatial derivatives, actual-b
  derivatives, and the compatible actual cost \(K_H(b)\).
- observation(state): \((c,p,x-b,b)\) with its \(4\times3\) Jacobian.
- step(state, control) and pullback(trace, terminal=..., output=...):
  one exact-boundary/RK4 map and its analytic discrete VJP.
- run(initial, controls) and vjp(sequence, outputs=..., terminal=...):
  an entire prescribed-control sequence and its full reverse.

A macro step makes one target-cost inversion. Its saved RK stages use
direct actual-boundary fields; the target inverse is not repeated during
pullbacks. Arrays are immutable and traces are tied to their complete
operator configuration.

The default b interval is approximately
\([-0.8441830154,-0.2793896739]\), the image of K in [0.2,0.8].
All continuous stage boundaries and endpoints stay in it.

The meaningful oscillatory message at constant target K is the margin
x−b. Independently controlled b becomes constant on the invariant plane
even while x/v oscillate. This package exposes both quantities.

## Reproduce the deterministic qualification

From the repository root:

    /usr/bin/python3 tools/hcsn/fixed_upper_moving_phase_20261222/qualify.py --output tools/hcsn/fixed_upper_moving_phase_20261222/REPRODUCTION.json

Use a new output name to preserve the recorded evidence. The associated
NPZ carries raw derivatives, states, stage boundaries/costs, and all
refinement levels. There is no dataset fitting or parameter update.

[QUALIFICATION.json](QUALIFICATION.json) records the successful job
1a2a1199a03-d253-f5dd's deterministic experiment and binds the exact
source/environment hashes. [QUALIFICATION.npz](QUALIFICATION.npz)
contains 42 identified arrays.

| Evidence | Result |
|---|---:|
| Single-step full \(7\times5\) Jacobian FD | \(2.403\times10^{-11}\) maximum scaled error |
| Twelve-step 27-coordinate gradient FD | \(1.566\times10^{-11}\) |
| Twenty alternating cost-box endpoints | boundary recurrence error \(1.111\times10^{-16}\) |
| Fixed-control continuous Hopf spectrum | \(-2,\pm0.3i\) |
| Exact planar finite-step Jacobian check | \(7.355\times10^{-17}\) |
| State/output refinement, 1 to 32 substeps | \(2.615\times10^{-3}\) to \(5.095\times10^{-9}\) |
| Jacobian refinement, same interval and controls | \(2.887\times10^{-2}\) to \(6.951\times10^{-8}\) |

The independent continuous reference integrates the ODE plus variational
equations with DOP853. Last refinement ratios are 15.87 for values and
15.81 for gradients, consistent with fourth order on this smooth
interior path. This does not prove a global rate through C1 contacts.

Under the separate checkable linear-step condition in THEORY, the
default RK4 substep h=0.05 admits a weighted absorbing-radius bound
29.2811 for \(|u|\le2\). This is deliberately conservative, conditional
on the stated configuration, and does not assert trajectory contraction.

## Preserved failed attempt

The first qualifier failed a central-difference threshold at the upper
C1 extension join. A central formula there has first-order error because
the two second derivatives differ. Its predicted leading error
\(5.78834\times10^{-6}\) explains the observed
\(5.78829\times10^{-6}\) at probe width \(2\times10^{-6}\).

[ATTEMPTS.json](ATTEMPTS.json) and
[qualify_attempt_1.py.txt](qualify_attempt_1.py.txt) retain the failure
and original source. The correction keeps raw central data and adds
left/right second-order one-sided checks at the joins. Those checks
give maximum errors \(4.118\times10^{-11}\) and \(2.776\times10^{-10}\).
The dynamics, all physical/input/time parameters, and the FD probe width
were unchanged.

## Interpretation

This is a new deterministic phase/control model with three internal
states per cell. It has no probability-mass evolution, hard reset, or
dynamical refractory queue. Its scalar channel delay remains a field
parameter. Constant external controls preserve the two-state Hopf
structure through an exact invariant plane; instantaneous own-state
control feedback requires a new analysis.

The finite-step VJP is the derivative of the stated exact-b/RK4
algorithm. Continuous Hopf and finite-RK4 bifurcation thresholds are
not exactly equal. The fixed-boundary implicit editing theorem is a
different model and is not transplanted here.

No real-data result, multimodal claim, large-model benefit, or training
speed comparison is established by these small qualifications.
