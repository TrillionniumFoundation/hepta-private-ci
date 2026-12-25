# Fixed-boundary two-state phase network

This directory defines and qualifies a differentiable **finite-step reference
network**, without fitting real data. It builds on the analytic Call/Risk channel
shapes in `../fixed_upper_phase_20261222/phase.py`. The temporal flow is computed
with RK4. It is not a closed-form solution of the financial model or the earlier
probability-renewal neuron.

## State and fixed physics

Each cell carries two real state coordinates, `(x, v)`:

- `dx/dt = u - damping*x - restoring*c(x) - B*p(x) - v`
- `dv/dt = epsilon*(x - gamma*v)`

The borrowed channel fields are extended by their endpoint constants outside
`[b,H]`. Their first derivatives match zero at the endpoints, so this extension
is globally C1 and generally not C2. This permits first-order differentiation
through an RK4 stage at a contact. It does not confer fourth-order convergence
at a nonsmooth higher derivative.

All physical fields, the lower boundary `b`, upper boundary `H`, and regenerative
weight `B` are fixed. Only the layer affine matrices `U_l` and vectors `bias_l`
are trainable. There is no probability mass, reset, age queue, or refractoriness
in this model.

## Exact discrete semantics

For macro times `t=0,...,T-1`, visit layers in ascending order. The first layer
uses the supplied `inputs[t]`. Each higher layer receives the **current**
lower-layer endpoint margin `x_lower[t+1]-b_lower`.

Form `drive = U_l @ message + bias_l` once. Hold this drive constant while
advancing that layer through `substeps` classical RK4 steps, each of duration
`dt/substeps`. All cells of the layer advance independently under that drive.

This is a specified sample-and-hold system. It is not a simultaneous coupled
continuous ODE. Refining RK4 substeps retains the same macro sample times, layer
ordering, and held-input semantics. Because `b` is fixed, the message is a
boundary margin, not an adaptive free boundary.

## API

`PhaseNetwork(widths=(3,3), input_dim=2, dt=.1, substeps=2)` defaults to two
layers with three cells each. Explicit per-layer `cells` and fixed
`risk_weights` are supported.

`run(inputs, parameters, initial)` expects:

- `inputs`: a finite array of shape `(T,input_dim)`.
- `parameters`: exactly `U_0,bias_0,...`, with shapes from
  `parameter_shapes()`.
- `initial`: one finite array of shape `(width,2)` per layer.

The immutable trace contains all layer states (including the initial state),
margins, channel values and slopes, held messages and drives, and all RK4 stage
states, values and analytic state derivatives. `trace.margin` and
`trace.channels` expose the top layer; `trace.final_state` can initialize the
next streaming chunk. Empty chunks are supported as the identity map.

`pullback(trace, margin=..., channels=..., terminal=...)` accepts cotangents for
top-layer margins, top-layer Call/Risk outputs, and all layer final states.
It returns `Adjoint(parameters, inputs, initial, work)`.

All input, parameter and stage arrays use independent byte-backed snapshots.
External mutation does not alter a recorded forward pass or its derivative,
and the snapshots cannot be made writable using NumPy's write flag.
The trace records the complete physical and integration configuration.
A pullback with a different configuration rejects that trace; another network
with the identical configuration may consume it.

## Reverse calculation

At a saved stage the state Jacobian is

$$
J(x)=\begin{pmatrix}
-\kappa-Ac'(x)-Bp'(x) & -1 \\
\epsilon & -\epsilon\gamma
\end{pmatrix}.
$$

Here `kappa=damping` and `A=restoring`.

Its drive derivative is `(1,0)`. The reverse pass traverses each RK4 stage in
reverse order and accumulates the drive cotangent from all four stages and all
substeps. It then uses `dU += outer(drive_bar,message)`,
`dbias += drive_bar`, and `message_bar = U.T @ drive_bar`.

Time and layer order are both reversed. A higher-layer message cotangent enters
the lower layer's same-step endpoint `x` before that lower layer is reversed.
This is the full derivative of the discrete execution, including within-step
layer transmission.

For streaming, pull back the later chunk first. Feed its `initial` cotangents
as the earlier chunk's `terminal` seed, and add their affine parameter
gradients. This retains the complete recurrent derivative.

## Qualification and limits

Run `python -B qualify_network.py --output fresh_report.json`. The output must
not already exist. The committed `QUALIFICATION.json` records source hashes,
the complete specimen, every finite-difference coordinate, and all checks.

The default qualification covers 21 affine parameters, eight input coordinates,
and 12 initial coordinates: 41 central differences in total. Its loss uses only
top-layer margins, channels and final state; nonzero lower-layer gradients
therefore test the actual inter-layer path. It also checks a 2+2 streaming split,
empty chunks, both C1 contacts, six incompatible configurations, immutable
snapshots, and RK4 substep convergence against independent DOP853 integration.

The convergence experiment is an interior trajectory of this exact
sample-and-hold system. Continuous dissipativity does not imply that arbitrary
RK4 steps are stable. No task accuracy, training speed, multimodal scaling,
Transformer comparison, or replacement of backpropagation is established here.
