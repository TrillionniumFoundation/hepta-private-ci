# Full event-stem native Q40 qualification — frozen v1 protocol

Frozen before the first native build or numerical measurement. Source identity:
`a09f6a410113eea200c5d4651d1c61d8dc7e0fea`; compiler identity:
`e8e4620c38ddad64a57a8fc54aed027fb85b82b7`. This is a new bounded numerical
profile, **not** the upstream F32 model or the separately qualified Q24 affine
renewal. It does not establish RSI, training or biological equivalence.

## Architecture and admitted domain

The complete same-architecture smoke preset has input 32, two layers of width
64, all 37,212 directly assigned parameters, 256 recurrent state scalars, and
seven independent four-dimensional matrix readouts. Every input projection,
RMS, drive/time/gate matrix, channel, rate, affine renewal coefficient, state
update, output matrix, residual and readout executes in HIA. Host code handles
only byte transport, source parameters and independent comparisons.

Each call admits 1–16 events, each with 32 inputs in [-1,1] and a reset bit.
Initial b/ready are in [0,1]. Parameters are the source-programmed F32 smoke
weights, converted once to Q40; loaded scalars are bounded by 8. Matrix row L1
caps are input 6, drive 2.1, time/gate 1.1, out .009 and heads 7. Bias caps are
input/out/heads 0, drive .251, time 4 and gate 2.501. Runtime checks enforce the
arithmetic domain; model identity is checked separately by the parameter digest.

This first profile rejects a layer whose quantized mean square is below 1/64.
Thus reference RMS is at least .124 after accounting for admitted numerical
error, and normalization has a conservative infinity-norm Lipschitz bound 80.
Zero/very small energy inputs are explicitly outside this first profile. This
restriction must not be reported as coverage of the full F32 input domain.
All intermediate hidden coordinates are additionally bounded by 8, normalized
coordinates by 8.001, and transcendental arguments by 64; failures are recorded.

## Arithmetic, approximations, and independence

Q=2^40. External quantization rounds to nearest, ties to even. Integer add and
subtract are checked; multiplication and division truncate toward zero, with
absolute error <1/Q. Native multiplication uses 20-bit split partial products,
never a 128-bit product. Native division generates 40 fractional bits. The
independent reference uses Python arbitrary-size direct multiplication/division.
For operands <=64Q the native split intermediates are below 2^53; no signed
64-bit overflow is permitted. No floating point or host callback is a hot path.

exp(-x), x in [0,64], reduces x/64, applies a degree-16 alternating Taylor
polynomial with Q40 rational coefficients, and squares six times. Reduction
error <q, Taylor remainder <=1/17! <.004q, coefficient error <=8.5q and Horner
truncation <=16q. Starting polynomial error <26q; six squarings on [0,1]
amplify by at most 64, with <63q added truncation. The frozen bound 2304q also
covers reduction error propagated to the original argument and endpoint clips.
All probability-valued exp outputs are clipped to [0,1].

phi(g)=(1-exp(-g))/g uses degree-16 analytic series
sum((-g)^k/(k+1)!, k=0..16), g in [-.25,.75]. The removable singularity is
handled without division; Taylor remainder and the geometric sums of coefficient
and arithmetic errors are below the conservative 128q bound. Sigmoid uses this
native exp and overflow-safe division; its local absolute error is <=2308q and
its real Lipschitz constant is 1/4.

Square root uses binary search for the largest integer z such that
trunc(z*z/Q)<=v. The reference uses isqrt((v+1)*Q-1), a different algorithm.
The normalization local error is bounded by 1024q on the admitted RMS domain:
mean square error <2q, sqrt error <12q, normalized absolute coordinate <=8.001,
denominator >=.124, plus one division truncation. b/ready and three channel
outputs are explicitly projected to [0,1]. Projection is nonexpansive and is
part of this new Q40 profile; it is not silently attributed to upstream F32.

The channel call derivative is bounded by 6, put by 3, hit by 1 on the domain.
Exp polynomial errors and channel arithmetic are bounded respectively by
200000q, 140000q and 30000q. These deliberately conservative bounds include
the largest coefficient factors (y<=18, 1+3y<=55) before clipping.

## Frozen station and final tolerances

`tools/cells/native_event_stem/profile.py:error_budget` is the executable
a-priori error recurrence. Inputs are event count and fixed mathematical bounds,
never measured outputs. Each trace station has its own absolute tolerance.
State propagation uses .98 as a conservative bound above 122/125 for the exact
two-state renewal's infinity-norm contraction. Propagated quantization errors
enter both source coefficients and state, and the next layer receives the
previous layer's bounded residual error. The seven head tolerance uses row L1
bound 7. The uniform reference domain and all row caps must be independently
checked. Any violation is a failed or out-of-domain case, never used to revise
v1 tolerance retroactively. Protocol changes require v2 with the v1 failures
retained. Exact native-vs-big-integer acceptance is bit-for-bit at every station.

For the independent real reference, original F32 weights are promoted to F64
and continuous math uses exp, expm1, sqrt and logistic directly. The upstream
F32 model is a separate measured comparison, not the reference used to inflate
the mathematical Q40 error budget.

## Qualification and costs

Include deterministic mixed inputs, nonzero initial states, resets, 1/4/16
events, full-state split-call replay, independently varied head matrices, and
invalid version/length/state/parameter/input/range cases. All comparisons cover
20 stations per layer, all hidden dimensions and all seven readouts. The
artifact loads supplied parameters: no precomputed outputs or parameter bypass.

Failures are append-only records with source, protocol and artifact digests,
input identity, station, observed error, tolerance, CPU time and wall time.
Report native-call wall/CPU separately from build, transport, independent
reference and complete harness time. All attempts, including compilation or
resource failure, remain in the run directory. Prefer real HeptaRuntime Colab
or Kaggle execution; any fallback must record the resource discovery result.
The experiment stops at necessary evidence, never pads work to a target runtime.
