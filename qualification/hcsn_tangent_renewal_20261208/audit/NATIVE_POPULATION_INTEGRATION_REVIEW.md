# Minimum native integration boundary for the complete population audio model

## Finding

The repository has a real signed-model load/predict path and an older native population substep, but neither currently represents the complete model exercised by the new population audio experiment. The smallest faithful next increment is a separately versioned, bounded, read-only full-population inference model: immutable exported parameters and initial law, six 16-band feature frames as input, 120 complete density/age/boundary steps, analytic C/h readouts, and ten logits. A standalone arithmetic kernel alone does not close the daemon integration boundary.

This note is a read-only implementation audit and an integration proposal. No Rust source, model registration, deployment, real-data fit, or cloud allocation was changed. References to main below are fixed at commit `494689d10dde0883f9140b9ed6c42f1c97833fac`; the older population branch is fixed at `fd29c60b50bd730042a8ebcd3f3a63615504ad11`.

## What already exists

| Existing component | Actual semantics | Implication for the new model |
| --- | --- | --- |
| `codex-rs/hepta-neuron/src/hcsn_population.rs` at `fd29c60…`, lines 10–17, 119–173 | Fixed 26 active cells, two age bins, f32, bounded externally supplied rates, fixed dyadic reset; released mass is added after the solve | Useful bounded Thomas/escape/state-validation precedent. It has no moving-boundary law, boundary controller, dynamic reset source, encoder, C/h readout, or head. Its profile cannot identify the new model. |
| Main `codex-rs/hepta-neuron/src/hcsn_pen_phase.rs`, lines 60–105 and `predict` | `HCSNPD01`, exactly 10,664 bytes, 24 f32 cells, raw u8 pen coordinates, ten logits, zero initial state per prediction | A real immutable numerical model loader and prediction precedent. Its payload layout, precision, input type, normalization, dynamics, and initialization differ. |
| Main `codex-rs/hepta-agentd/src/hcsn_pen_model.rs`, lines 164–268 | Current signed manifest/registry, source-use lineage, pinned bytes, normalization digest, revalidation before prediction, `DENY_ALL` authority | Reusable trust and owner-binding pattern, requiring a distinct population family and its own payload checks. |
| Main `shared_terminal_runtime_protocol.rs`, lines 98–120; `shared_terminal_runtime.rs`, lines 470–488 | Actual `LoadPenPhase` / `PredictPenPhase` actor requests and prediction reply | New model request/reply variants must reach this path; an unused decoder export is insufficient. |
| Main `shared_terminal_pen_runtime.rs`, lines 22–102 | Bounded resident capacity; process-local owner-bound handles; removal before family/permission/numeric checks; restoration only on success | Preserve these state/error semantics for the new resident family. |

The older native substep explicitly states that supplied rates do not prove a nonlinear law and that it performs no fitting/adoption. Its f32 state admits a conservative real mass upper bound of two. The new Python/C arithmetic operates on a different f64 finite-volume model with the reset source inside the implicit RHS. Reusing the old profile would conflate different equations and precision contracts. [Old native source](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fd29c60b50bd730042a8ebcd3f3a63615504ad11/codex-rs/hepta-neuron/src/hcsn_population.rs).

## Exact complete-model contract to export

The implementation source is [population_audio.py](../audio_population/population_audio.py), SHA `c7a3e00f76df22bba800853a2be94a7740520a2c172dadf2ae2a125fceac2834`. Its population discretization is [finite_volume.py](../theory/population_operator/finite_volume.py), SHA `d65f515fa9f2f994d2c2305212ffbe8d6b4df367afa23e0b766bcbee78846fb1`, and [batched_finite_volume.py](../theory/population_operator/batched_finite_volume.py), SHA `b80acedd1d649a44ba74dce08a966e3c91826a3119fb8764d19a26933e32cb9a`.

### Geometry, topology, arithmetic, and temporal semantics

For the frozen experiment, the profile must pin two layers of width six, twelve populations, 32 active cells, 60 refractory bins, `d=1.755`, `dt=d/60`, six frames, 20 steps per frame, and 120 steps per example. It must pin the absorbing lower boundary, reflecting `L=1`, absolute reset `a=.9`, guard interval `(-2,.8)`, source width 1.5 cells, and cell-mass storage rather than pointwise density. Diffusion is one. The C/h readout parameters are `r=.3`, `c=1`, and the same `D,L,a,d`.

`W` is diagonal; the only nonzero block of `B` maps the first layer's six boundaries to the second layer. Each row is a receiver and each column a source. External forcing enters only the first layer. The controller reads old-time instantaneous flux and old boundaries, while the ALE solve uses midpoint geometry. Actual emitted mass is computed from the new active state. Released final-bin refractory mass enters the RHS before the solve. None of these choices can be inferred merely from a tensor shape or model nickname.

The initial native profile should retain f64 and the frozen arithmetic policy. The reviewed C implementation is compiled with `-fno-fast-math` and `-ffp-contract=off`; no f32 cast or FMA-equivalence claim follows from its parity results. A later f32, vectorized, GPU, or ring-buffer implementation needs a new explicit numerical compatibility assessment.

### Parameters and fixed arrays

The trainable groups contain 304 scalars: encoder weight 16×6, encoder bias 6, controller-time raw 12, baseline raw 12, self-feedback raw 12, boundary raw 6×6, head weight 12×10, and head bias 10. The current lowering is:

\[
W_{ii}=.2+.1\tanh(\theta_{W,i}),\quad
B_{6+i,j}=.3\tanh(\theta_{B,ij}),\quad
\tau_i=1+\operatorname{softplus}(\theta_{\tau,i}),\quad
b_{0,i}=\bar b_{0,i}+.3\tanh(\theta_{b,i}).
\]

A read-only export can store either these raw arrays plus the exact lowering profile and baseline center, or the derived physical coefficients with an explicitly different parameter-encoding tag and a binding to the original checkpoint. Exporting physical coefficients avoids independently reproducing the lowering's transcendental rounding. It does not by itself preserve optimizer state or enable native training resume. The choice must be declared in the codec, not guessed by the loader.

The following fixed arrays are also part of the model:

| Field | Required content and reason |
| --- | --- |
| Input normalization | Sixteen means and sixteen positive scales from the original combined calibration split. The driver uses `max(std,1e-6)`. Recomputing from a prediction request or development/test set changes the model. |
| Initial active/age/coordinate state | Exact `12×32`, `12×60`, and `12` f64 arrays: 1,116 values. `PopulationAudio.__init__` computes this law once from the initial parameters. Recomputing it from the final learned parameters changes every prediction. |
| Channel center and scale | Fixed `6×2` center and `6×2` scale computed from the initial continuum quadrature; store the exact arrays rather than silently changing quadrature/order. |
| Geometry and channel constants | The fixed grid, guard, source-width, `D,r,c,L,a,d`, temporal stride, and forcing amplitude `.6`. |
| Checkpoint and export identity | Original learned checkpoint hash, original scientific source/protocol identities, explicit export/lowering producer identity, and canonical payload digest. These are provenance bindings, not assertions of quality or adoption. |

The normalization source is [run_audio_comparison.py](../audio_population/run_audio_comparison.py), lines 218–222, SHA `24076866f5caa3c596984803ea4be563d92a3c83a0b422ad96430f741548244b`. The exact immutable initialization and readout constants are at `population_audio.py` lines 76–105.

### Input and output API

A minimal fixed-shape native API should accept exactly one finite 6×16 feature array and return ten finite logits. Specify whether the input consists of unnormalized fixed-frontend log-mel features or already normalized features; these must be distinct input types/profile tags. The public experiment uses a fixed waveform frontend followed by a learned encoder, not a learned raw-PCM frontend. A genuine raw-waveform endpoint additionally needs the precise resampling/window/filterbank/frame-extraction implementation and its own parity check; it is not supplied by the population C kernel.

The forward computation must preserve tanh encoding, first-layer forcing, full density and age state throughout all 120 steps, six frame-endpoint readouts, unnormalized mass-weighted C/h sums over layer two, averaging over frames, fixed channel normalization, and the learned head. A boundary-only message is the interlayer communication interface; it is not the complete Markov state of a population. The analytic C/h values at a moving boundary are frozen-parameter readouts and should not be labeled exact nonstationary future values.

Optional bounded diagnostics can include six boundary snapshots, total emitted mass, minimum mass, and maximum mass drift. Return the selected class with an explicit tie rule if needed. Keep the first API stateless across predictions, reusing the exported initial law. A later streaming API would require full active/age/q state plus time/frame phase and pooled readout accumulators; storing only a boundary would lose necessary information.

## Codec and safe native boundary

Use a new model family, magic/version, schema digest, runtime digest, device/precision digest, objective digest, and compatibility digest. The exact identifiers are an implementation decision still to be made. Keep the existing PenPhase family unchanged.

A bounded codec should declare canonical endianness, scalar encoding, shape/order, exact payload length, class order, parameter encoding, and sections/digests for normalization and fixed state. Validate finite values, positive scales, positive `D`/`tau`, geometric ordering, nonnegative active/age masses, and an explicit state-mass admission tolerance/bound. Reject duplicate, truncated, oversized, unknown-version, incompatible-grid, or trailing sections. Immutable exported arrays should be decoded before numerical use; serialized bytes must not be reinterpreted as potentially unaligned native doubles.

The current fused C functions take raw pointers and dimensions. Their safe use requires a wrapper with checked products/lengths, alignment, no prohibited aliasing, fixed pointer-table order, exact ABI version, valid geometry, and errors before any partial result is committed. A raw `CACHE_COUNT == 26` check is not a complete ABI version check. Internal reverse tapes also assume unchanged parameter/grid values and must not be accepted as portable authenticated model state.

For inference, bounded scratch can be reused between steps without retaining the entire BP tape; this preserves the full active/age/q state and does not claim a low-dimensional closure. The existing validation's 190,626,336-byte retained tape is a batch training measurement, not a required single-example inference allocation. No native inference-memory measurement has yet been made.

There are two reasonable implementation routes. A Rust f64 port can follow the existing crate structure and avoid a new C build dependency, with full trajectory/feature/logit parity against the frozen reference. A source-built C kernel can be linked through a narrow safe Rust wrapper, with explicit Cargo/Bazel source closure and the same parity checks. Loading an arbitrary model-supplied shared library should not be part of the immutable numeric model format.

## Actual daemon extension points

The main path to extend is concrete:

1. Add a private numeric module with a narrow exported load/predict/error API in `hepta-neuron`; add a new immutable model type and canonical codec.
2. Add a population-specific artifact wrapper beside `hepta-agentd/src/hcsn_pen_model.rs`. Retain owner/current registry, signed V2 manifest, pinned candidate bytes, exact source-use lineage, expiry/withdrawal, and normalization binding. Replace only the family-specific constants and numeric call for the new family.
3. Add population `Load`/`Predict` request variants and a typed prediction reply in `shared_terminal_runtime_protocol.rs`, then wire the actual actor match in `shared_terminal_runtime.rs` and a new resident model variant.
4. Add a small population runtime module parallel to `shared_terminal_pen_runtime.rs`, preserving bounded capacity, cancellation/admission checks, owner-bound handles, removal before validation, and restoration only after success.

The current PenPhase loader hardcodes 10,664 bytes and hashes bytes `[8..24]` as four f32 normalization values. The new 32-value f64 normalization section needs its own explicit digest rule. Broadening or bypassing those old checks would weaken an unrelated model interface. Main's current `DENY_ALL` prediction authority should remain explicit; inference parity does not authorize model adoption or action execution. [Main artifact adapter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/hcsn_pen_model.rs), [main runtime requests](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/shared_terminal_runtime_protocol.rs), [main resident lifecycle](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/shared_terminal_pen_runtime.rs).

## Existing build and validation locations

`codex-rs/hepta-neuron/Cargo.toml` defines package `codex-hepta-neuron` and library `codex_hepta_neuron`; it currently has no C build dependency. `codex-rs/hepta-neuron/BUILD.bazel` declares the crate and both existing PenPhase fixtures as integration compile data. `codex-rs/hepta-agentd/BUILD.bazel` declares the same fixture dependency for its unit/integration compilation. New compile-time fixture/source access must be added to the corresponding Bazel closure as well as Cargo. Rust dependency changes require the repository's Bazel lock update procedure.

Existing tests that provide the relevant pattern are:

| File | Coverage to preserve and adapt |
| --- | --- |
| `hepta-neuron/tests/hcsn_pen_phase.rs` | Frozen actual input/output parity, independent analytic case, malformed identity/layout/domain, finite arithmetic failure |
| `hepta-agentd/src/hcsn_pen_runtime_tests.rs` | Signed cold load, real numeric prediction, source revocation, queue/resident limits, current registry corruption |
| `hepta-agentd/src/hcsn_pen_runtime_rejection_tests.rs` | Wrong family/source/normalization, nonfinite payload, finite arithmetic overflow with handle destruction, withdrawal, manifest expiry |
| Old branch `hepta-neuron/src/hcsn_population_tests.rs` | Bounded scalar population substep and trace pattern; it does not verify the new model |

The repository's required Rust test entry point is `just test`, not direct `cargo test`. Once the relevant tools and new code exist, scoped existing checks from the repository root are:

```sh
just test -p codex-hepta-neuron --test hcsn_pen_phase
just test -p codex-hepta-agentd -E 'test(hcsn_pen_runtime)'
```

The generated existing Bazel targets follow `defs.bzl`: `//codex-rs/hepta-neuron:hepta-neuron-hcsn_pen_phase-test` and `//codex-rs/hepta-agentd:hepta-agentd-unit-tests`. They are existing comparison/test paths, not newly implemented population targets. A new model's scoped numerical and lifecycle tests should be run through the same machinery, with `just fmt` and scoped `just fix` as required by `AGENTS.md`.

In this review process, `cc` and `gcc` were present in PATH; `cargo`, `rustc`, `just`, `bazel`, and `clang` were not. No Rust/Bazel build or test was run for this note, and no tools were installed. This observation is local to the current review environment, not a claim that HeptaRuntime or the repository's CI lacks a Rust toolchain.

## Smallest reviewable implementation sequence and remaining gates

First, export one fixed checkpoint plus its exact normalization/initial-law/channel constants into a bounded new codec, implement the full native forward, and verify per-frame boundaries, full final active/age/q state, C/h features, emissions, and logits against the existing reference on fixed finite inputs. Include malformed payload/domain and finite-overflow rejection. This is the smallest coherent numeric delivery; head-only or externally supplied-rate parity would leave the central model untested.

Second, connect that numeric family to the actual signed artifact and resident Load/Predict path. Verify a cold load from real pinned files, live permission/registry revalidation, wrong-family and normalization rejection, capacity/cancellation, and handle destruction after failure. This is the smallest coherent daemon delivery. It requires no new real-data fit and should not be conflated with training-quality evidence.

The fused forward/VJP review closes a numerical implementation increment. Native full-model export, full-forward parity under a declared codec, and actual daemon registration/prediction remain separate gates until implemented and executed. A public research branch or a successful synthetic C benchmark alone does not satisfy them.
