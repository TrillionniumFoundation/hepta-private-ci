# HCSNQ001 discrete sensitivity review and body-only comparison protocol

Review date: 2026-12-21. Reviewer: independent repository-audit agent.

## Decision and scope

The reviewed `tangent.rs` computes the directional derivative of the existing
HCSNQ001 **fixed-grid, explicit-Euler, FIFO, B3-deposition model**. The complete
primal path is obtained from `Model::forward(..., TraceMode::Retain)` in
`codex-rs/hepta-neuron/src/hcsn_qvi.rs`; the review found no missing parameter or
input path in its JVP. The new `reverse.rs` was also checked as the transpose of
the logits part of that linearization. No blocking mathematical error was found.

This is a source and derivation review, not an additional execution receipt. The
author's desktop run reported 1,456 finite-difference comparisons and zero
failures. Its numerical output and timing must be retained separately. This
review does not upgrade a reported run into an independently rerun experiment.

The primal source is pinned by `PROTOCOL.json` to repository commit
`95db28a351a65fe6b274d38c3eac8ad2213c71f8`. The original inference module is not
modified by these research tools. A tangent denotes a derivative of the real
arithmetic formulas, evaluated in f64; it is not a derivative of the discontinuous
bit-pattern mapping induced by IEEE rounding.

## Derivation checked against the primal

Write the state of one cell as boundary `b`, active masses `p[j]`, remaining-age
masses `a[j]`, and cumulative top escape `e`. A dot denotes a directional
derivative. All cells read the same old boundary vector before the step.

### Initial state and cubic deposition

The learned initial boundary satisfies

\[
b_0=L+S\,\operatorname{sigmoid}(\theta_{68+c}),\qquad
\dot b_0=S\,\operatorname{sigmoid}'(\theta_{68+c})\dot\theta_{68+c}.
\]

For deposition coordinate `u=(RESET-b)/SPACING-1/2`, let `t=u-floor(u)`.
Differentiating the four cubic B3 weights uses `dt/db=-1/SPACING`. Since the
primal normalizes their floating-point sum, the implementation also includes

\[
\frac{d}{db}\frac{w_j}{W}
=\frac{w'_j W-w_j W'}{W^2},\qquad W=\sum_jw_j.
\]

The integer stencil changes at knots, but the assembled cardinal cubic is
globally C2 while its support remains within the grid. The derivative is
continuous there; differentiating a discontinuous `floor` is unnecessary.
`deposit_derivative` first invokes the original deposit function to validate the
same domain. Initial active tangents include `B'(b_0) dot_b_0`; refractory and
escape tangents begin at zero.

### Two internal observations

Let `g=RESET-b`, `h=exp(-k*g)`, `psi=h*(2-h)`, `delta=exp(-R*TAU)`, and
`A=(1-delta)/(1-delta*psi)`. Holding the stored frame masses fixed gives

\[
h_b=kh,\quad \psi_b=2kh(1-h),\quad
A_b=\frac{A\delta\psi_b}{1-\delta\psi}.
\]

The intervention value has derivative `Q/R`. Its reset continuation value has
derivative `(Q/R)*h`: the derivative of the continuation term cancels the
remaining part of the intervention derivative. Consequently, for age-bin
discount `w[j]`, the Call coefficient derivative is
`(w[j]*(Q/R)*h-Q/R)/call_scale`. The active Call coefficients have no explicit
boundary derivative because their grid coordinates are relative to the boundary.
This holds at fixed stored masses, not at fixed physical-space density.

Risk derivatives include both `A_b*psi_grid[j]` for active mass and
`w[j]*(A_b*psi+A*psi_b)` for refractory mass. `observation_tangent` then adds all
mass tangent terms. Escape has no value coefficient in the primal, so no escape
term belongs in either observation derivative.

### Drive, target, and relative drift

The implementation includes derivatives of input weights and input samples,
both signed channel gains, cell bias, self-boundary feedback, lower-layer
boundary weights, and the old normalized boundaries. For raw softplus gains,
`d softplus(theta)/d theta = sigmoid(theta)`. The Call sign is negative and the
Risk sign positive, matching the original drive.

With target `t=L+S*sigmoid(d)` and velocity `v=rho*(t-b)`,

\[
\dot v=\rho\left(S\,\operatorname{sigmoid}'(d)\dot d-\dot b\right),
\qquad \dot b_{n+1}=\dot b_n+\Delta t\,\dot v_n.
\]

The moving-frame drift is `MU-v`, not `MU+v`. For diffusion `D=SIGMA^2/2` and
spacing `dy`, the interior rates satisfy

\[
q_+=D/\Delta y^2+(\mathrm{MU}-v)/(2\Delta y),\quad
q_-=D/\Delta y^2-(\mathrm{MU}-v)/(2\Delta y),
\]

so `dot_q_plus=-dot_v/(2*dy)` and `dot_q_minus=+dot_v/(2*dy)`. The tangent uses
these signs. Boundary kill rates are constant and correctly have zero direct
velocity derivative. Both the stay term and incoming transition terms use the
product rule. The interior derivative of the total outgoing rate cancels; at
an endpoint only the non-kill rate contributes.

### New-frame reset, age FIFO, events, and conservation

Reset release is `a_old[0]*B_j(b_new)`. Its derivative must be

\[
\dot a_{\mathrm{old},0}B_j(b_{\mathrm{new}})
+a_{\mathrm{old},0}B'_j(b_{\mathrm{new}})\dot b_{\mathrm{new}}.
\]

Both terms are present, and the boundary argument and tangent are from the new
frame. Using the old boundary here would change the model. Remaining age bins
shift by one; newly killed mass enters the last age bin. Event tangents are
`DT*kill*dot_p[0]`. Top loss is added to the persistent escape tangent, rather
than dropped or counted as a lower-boundary event.

Summing active, age, and escape derivatives cancels every internal transfer.
The reset term also conserves tangent mass because `sum B=1` and `sum B'=0`.
With the initial derivative above, total mass tangent is zero, up to floating
point error. `maximum_mass_tangent` checks this across the stored trajectory;
it is a useful invariant separate from final-logit agreement.

### Features, logits, and reverse pullback

The first four features average the **post-step** normalized boundaries of
cells 4 through 7; the last four are their final values. Their derivatives use
`2/SPAN` with the same time averaging. The logits include all three terms:
`W*dot_features`, `dot_W*features`, and `dot_intercept`. Thus all 166 parameter
coordinates are covered, although only the first 76 belong to the dynamics.

The inspected reverse implementation applies the transpose in the proper
order: it first pulls new-frame reset into the new-boundary cotangent, then into
velocity and old boundary, then into the old-frame observations and drive.
Average-feature cotangents enter each step; final-feature cotangents enter
once. Initial deposition is pulled back before the initial sigmoid. The input
gradient is available at every time and feature coordinate. This review does
not substitute for `verify_reverse.rs`'s transpose and independent primal-FD
checks.

## What the verification establishes

`verify.rs` compares the analytic JVP against central differences of the
**unchanged original primal**, rather than a reimplemented primal. It checks
four model instances, 166 parameter basis directions, 15 input basis directions
(five features at times 0, 40, and 79), and one joint direction, at two step
sizes. This is `4*(166+15+1)*2 = 1456` comparisons. Each comparison contains
426 final-state, feature, logit, and event scalars, for 620,256 scalar checks.
It also requires retained and omitted traces to produce identical flattened
primal outputs, probes B3 knots, and rejects invalid tangent inputs.

The check is not an exhaustive Jacobian over all input coordinates, all
parameters, all trajectory lengths, or the entire admissible domain. Its scaled
metric divides by `1+abs(analytic)+abs(fd)`, so very small components are checked
mainly in absolute error. Per-step mass derivatives are checked, but every
intermediate state derivative is not independently compared by this program.
These are evidence limits, not a demonstrated defect in the reviewed formulas.

The public `Linearization` fields are mutable by a caller. Correct reuse assumes
its model, inputs, fields, initial state, and trace remain the pair produced by
`new`. Do not edit these fields or reuse a trace after changing weights or data.
The current implementation retains the whole primal trace even for JVP, so it
does not yet demonstrate a constant-in-time-memory training implementation.

## Mathematical claims separate from this discrete verification

Correct differentiation at this fixed `DT`, grid, queue, and finite horizon
does not prove convergence to the moving-boundary continuous-time PDE, error
bounds uniform in learned parameters, commuting derivative and mesh limits,
or long-horizon gradient conditioning. An existing conditional full-feedback
continuum-gradient argument is retained at commit `c3a090dc05ece8a6c821cd9fc39fd489ec33d38b`;
its prerequisites and the current native model's correspondence are discussed
in [CONTINUUM_AND_TRAINABILITY.md](CONTINUUM_AND_TRAINABILITY.md). This source
review does not independently re-prove that argument or its prerequisites.
The current model's physics constants are
fixed; the 166 directions do not differentiate `MU`, `SIGMA`, `R`, `TAU`, grid
spacing, or the integer queue length.

The historical R19 action-value `max` model is a different operator. At a tie
of unequal branch gradients it has no single classical derivative. Its
registered derivative gate remains failed; differentiability of this sigmoid
boundary-flow model does not close that old gate. Changing the max, using a
selected subgradient, or smoothing the choice would define a new contract and
must retain the old result. The isolated R19 replay results are recorded in
`../REPLAY_RESULTS_20261221.json`.

## Pre-execution suggestions for the body-only comparison

The numbered suggestions below preceded the executed protocol. The actual
run is governed by `PROTOCOL_TRAINING.json` v2: batch size 32, original fit data,
25 updates and the common registered gates. The batch-size-64 suggestion below
was not executed. Outcomes and retained observations are in
[TRAINING_REPORT.md](TRAINING_REPORT.md).

This protocol tests whether the implemented derivative tools improve a
controlled optimization task. It does not test large-model generalization or
claim that analytic JVP is weight editing. JVP is forward differentiation;
finite differences use objective evaluations to estimate derivatives.

1. **Freeze the starting point and readout.** Start every arm from
   `fixtures/hcsn_qvi/trained_raw.hcsnq` (relative to `codex-rs/hepta-neuron`),
   model SHA-256 `143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299`.
   Body indices are `[0,76)`; readout and intercept `[76,166)` stay bitwise fixed
   through every update. Do not use the anchored checkpoint to initialize an
   arm or quietly refit the head after body training.
2. **Freeze data roles before optimization.** Prefer the original registered
   training partition for updates. The supplied 1,495 examples have already
   been used for development and reported model comparisons. If only these
   bytes are available, call the entire exercise a development optimization
   probe. A deterministic internal update/monitor split does not turn either
   part into a fresh independent test. Record indices and data hashes before
   running. Keep the same 8 input frames, repeated 10 times, and the original
   labels and normalization in every arm.
3. **Use one shared low-dimensional hypothesis class.** For a minimal run set
   `K=4`, `theta_body=theta_raw_body+B*z`, and `z=0` initially. One data-independent
   orthonormal basis is `B[i,j]=sqrt(2/76)*cos(pi*(i+0.5)*(j+1)/76)` for
   `i=0..75`, `j=0..3`. Freeze the stored f64 basis bytes before looking at
   results. All body groups can then move, but all arms explore the same four
   dimensions. A later `K=8` or full-76 run is a separately declared comparison.
4. **Use one loss and update rule.** Minimize mean ten-class softmax cross
   entropy on the same registered batches. Use stable log-sum-exp. A concrete
   first probe is 25 SGD updates, batch size 64, learning rate `0.01`, no
   momentum, no clipping, no weight decay, and a fixed cyclic batch order.
   Apply the exact same finite-value rejection rule to all arms. Store the
   initial and per-update loss, gradient norm, model hash, and final logits.
   Any alternative hyperparameters must be declared once for all arms.
5. **Compare three gradient constructions.** Reverse BP computes the body
   gradient once and returns `B^T*g`. JVP evaluates the K basis directions and
   contracts each logits tangent with the same cross-entropy cotangent.
   Central FD evaluates the same minibatch loss at `z +/- 1e-5*e[j]`. For
   reverse and JVP, the baseline primal trajectory may be reused within one
   sample and one update only. FD receives no analytical derivative or cached
   trajectory from a different parameter value. Check that the first reverse
   and JVP projected gradients agree before comparing training speed; a
   disagreement is a correctness failure, not an optimizer result.
6. **Measure complete cost and common accuracy targets.** For each arm include
   model construction, all forward trajectories, trace storage, derivative
   construction, optimizer updates, and the same scheduled monitoring in its
   training wall clock. Report CPU time and peak memory separately. Also report
   data preparation, compilation, environment startup, transfer, and final
   evaluation time, and their end-to-end sum. Do not count only the JVP kernel
   while charging BP for its forward pass. Use the same device, f64 precision,
   thread policy, and ordered repetitions; GPU timing requires synchronization.
   Report fixed-update loss and wall time together, then time to a common loss
   only when every method reaches it. Repeat timing at least three times if a
   speedup claim is to be made.

A full-76 reverse-BP arm can be useful as an additional capacity reference, but
it searches a different hypothesis class from a K-dimensional JVP/FD arm.
For the shared subspace, exact reverse and exact JVP supply the same gradient
up to roundoff; a quality difference should first trigger a correctness or
conditioning investigation. For scalar loss, reverse computes the complete
gradient in one reverse sweep, whereas K separate JVPs require K tangent
sweeps. An advantage from JVP cannot be assumed from the operator's closed form.
No outcome on this eight-cell development task closes multimodal scaling,
independent-test generalization, or Transformer/SNN efficiency comparisons.
