# Pure feedback admission kernel: implementation scope

The new gain.py implements the conservative centered-input profile in
DERIVATION_V1.md. The general affine encoder domain helper is a domain check;
it does not install a general encoder or authorize arbitrary affine execution.

## Exact data boundary

decode reads the complete HMCELL3 header and signed i16 words, checks exact
length and format limits, then requires eight inputs and at least four real
heads for this profile. It does not call a model. The actual Rust constructor
remains mandatory for the eight predictions in PROTOCOL_V1.json.

Function stores immutable complete artifact bytes and one exact rational
coupling. Its identity includes those bytes, the fixed outer/inner profiles,
local coefficient words, supports and feature convention. It is a numerical
function identity. It is not an authority grant, runtime receipt, input-source
permission or an adopted owner version. A future owner must additionally bind
the full manifest, selected configuration, source/runtime/device/build identity
and actual materialized state-to-query provenance.

encode_state uses integer floor division and signed i16 serialization.
No floating model or forward computation substitutes for Rust.
All head/gain sums use Python integers; negative i16 extrema are widened
before their absolute values are used.

bound reads first-layer weights and selected head words from the actual
artifact. It returns G/J guards, continuous gain and two-rounding error
bounds. Its positive result is advisory. It neither calls Memory nor advances
a Cell. verify_bound binds a witness to the full numerical function and
recomputes it; a prior artifact's witness cannot be used for edited features.

uniform_drive_drift requires identical dimensions and all first-layer words,
including first-layer biases. It includes head bias words in the uniform
same-input difference. It never uses one query's measured output difference
as a global edit bound. The resulting function drift differs from fixed-point
drift by the contraction denominator in the derivation.

stage is a pure endpoint-selection helper. Rejection returns the exact prior
pending object, including an already admitted proposal. An analytically zero
uniform function bound also preserves pending and does not create a function
generation. There is no owner, generation, source adoption or publication
inside this helper; semantic model adoption is a separate decision.
Equivalent functions for which this conservative bound is positive are not
automatically recognized.

## Local readout issuance versus Cell state publication

The future finite harness uses the existing MemoryBuilder.initial path.
A successful call creates one private readout-origin object after original
Rust journal and owned-child verification. Therefore the eight-prediction
budget includes eight possible local readout-origin issuances and their
existing authority publication checks.

The protocol's zero publication scope means zero Circuit/Cell state updates,
zero artifact adoption into a Circuit owner and zero feedback generation
publication. It does not erase the readout factory's private issuance work.
No new live feedback owner is implemented or qualified by this kernel.

The outer feedback coupling does not rewrite the original Rust origin's
lambda=1 projection profile. The harness will retain that original receipt
and bind its new outer calculation separately. F03's rejected feedback
artifact still has two explicitly budgeted diagnostic readouts, without
any Cell dispatch.

## Current verification status

This source is prepared for independent review and static syntax/byte checks.
The eight protocol controls, real Rust predictions and pure numerical
checks remain unexecuted until the complete harness, recursive source
closure and exact command are separately frozen and reviewed.
The old nine-query source and result remain untouched.
