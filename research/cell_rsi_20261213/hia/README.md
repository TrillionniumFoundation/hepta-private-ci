# Native HIA Q24 plasticity arithmetic

Status: `PASS_FINITE_NUMERIC_PARITY`. This research port executes a real native HIA module for the projected three-factor update used by the pinned Rust plasticity implementation. The qualification compared 2,235 valid frames and 39 invalid frames against both the original Rust numeric helpers and a separate rational-arithmetic reference.

The changed component is candidate-delta arithmetic. History aggregation, projection construction, stable group identity, digests, independent evaluation, persistence, serving adoption, and authority remain outside this kernel. No runtime dispatch or population registry is changed. This result establishes neither whole-owner equivalence nor training efficacy, acceleration, or recursive self-improvement.

## Subject and toolchain

- Rust subject: `codex-rs/hepta-neuron/src/plasticity.rs` at `e76b324a27d8fdb4a3aeddbf2794123c860c48d5`.
- Original Rust file SHA-256: `2675fd4f54a24996e68635f305cfc3ba18bcdca2aab3d183c6b21ec97bbfdb4e`.
- Executed HIA compiler SHA-256: `b1c851a0896fa6071f800e1146c3c27d0c6cf85059e9a6281b46d42908a3f59f`.
- Compiler provenance: the existing HeptaTorch stack-module compiler build, whose manifest identifies upstream Hepta `f33d8da316de8fdf27b504371f1a5310997ff548`. The profile adaptations and upstream manifest are dependencies; this experiment did not independently rebuild the compiler. See `COMPILER_PROVENANCE.json`.
- Target: Linux x86-64. HIA source is compiled to an ELF relocatable object and linked with GNU `ld` into a shared probe library. Python loads this library; it does not interpret the HIA operations.
- Rust oracle: `rustc 1.95.0 (59807616e 2026-04-14)`, optimized native library. The harness verifies the whole original source hash, then copies `mul_q24`, `round_q24`, and `scale_toward_zero` verbatim into the numeric oracle. `oracle_wrapper.rs` is a new frame adapter, not the original owner.

The source SHA-256 values used during qualification are recorded in `RESULT.json`. `generate.py` is an authoring-only emitter for `plasticity_q24.hepta`; it is not used for execution.

## Exact arithmetic and supported domain

Let `Q = 2^24`. Input eligibility `e` and modulator `m` are already projected Q24 values. For each group the kernel computes:

```text
t     = round_to_nearest_ties_even(lr * m / Q)
raw   = round_to_nearest_ties_even(t * e / Q)
delta = clamp(raw, -group_cap, group_cap)
L1    = sum(abs(delta))
if L1 > global_cap:
    delta = truncate_toward_zero(delta * global_cap / L1)
```

Both Q24 multiplications round separately. They must not be fused. Only the final global scaling truncates toward zero. The projection count is the number of changed group clamps plus one when the global projection is applied. Reported `L1` is the value before that global projection.

| Input | Accepted domain |
|---|---|
| Number of groups | 1 through 256 |
| Projected eligibility | `-4Q <= e <= 4Q` |
| Projected modulator | `-Q <= m <= Q` |
| Learning rate | `0 <= lr <= Q` |
| Group cap, global cap | `1 <= cap <= 4Q` |
| Frame size | Exactly `64 + 24 * groups` bytes |

These bounds permit exact signed 64-bit arithmetic. The first product is bounded by `Q^2 = 2^48`. Its rounded result has magnitude at most `Q`, so the second product is bounded by `4Q^2 = 2^50`. Clamped deltas have magnitude at most `4Q`; therefore `L1 <= 256 * 4Q = 2^34`. The final scaling numerator is bounded by `(4Q)^2 = 2^52`. A scaling division occurs only when its denominator exceeds the positive global cap. Absolute values cannot encounter `i64::MIN` after full prevalidation. Checked loop offsets cannot exceed 6,207. Thus the original Rust `i128` intermediate arithmetic can be represented exactly in `i64` for this explicitly restricted domain.

This is an arithmetic bound argument, not a machine-checked proof of the compiler. Finite differential execution supplements it. Inputs outside the domain are rejected before any frame write; wider future domains require a new proof and qualification.

## Frame and native calling convention

All frame words use little-endian encoding. Header offsets 0, 8, 16, 24, 32, and 40 contain unsigned 64-bit version `1`, group count, learning rate, group cap, global cap, and reserved `0`. Offsets 48 and 56 are output slots for projection count and pre-scaling L1. Each 24-byte row contains signed 64-bit eligibility, modulator, and output delta. The first row starts at byte 64. Initial output-slot contents are ignored.

The supported export is `plasticity_step`. Its native ABI is a two-pointer slot ABI, **not** `(buffer_pointer, byte_length) -> integer`:

```c
void plasticity_step(uint64_t *argument_slots, uint64_t *result_slots);
// argument_slots[0] = valid exclusive buffer address
// argument_slots[1] = byte length
// result_slots[0]   = 0 on success, 1 on rejected frame
```

The caller supplies valid, separate argument/result arrays and valid writable buffer memory. Pointer ownership is an ABI precondition. On success, only the declared output slots change. On a rejected numerical/frame input, every byte remains unchanged. This harness tests byte-frame validation; it is not a general memory-safety or hostile-pointer test.

## Coverage and measured outcome

| Coverage category | Cases |
|---|---:|
| Scalar edges, signs, rounding | 847 |
| Seeded batches of 1, 2, 7, 64, 256 groups | 1,250 |
| Batch extremes and cap combinations | 135 |
| Explicit nonfused, tie, signed-rescale controls | 3 |
| Invalid length, header, domain values | 39 |

Every valid output frame matched the original Rust helper oracle and independent Python `Fraction` reference byte for byte. Every invalid frame returned `1` unchanged in both native implementations. The explicit semantic controls distinguish two successive rounded products from one fused product (`0` versus `1`), signed ties-even from truncation (`[0, 2, 0, -2]` versus `[0, 1, 0, -1]`), and signed global truncation from floor (`[0, 0]` versus `[-1, 0]`). These are discrimination controls, not a claim that separately compiled mutant kernels were executed.

The observed mean time per call below averages two 256-call blocks per implementation, in HIA/Rust/Rust/HIA order. Both use the same slot ABI and Python `ctypes` loop. Timings exclude build and byte-buffer creation, but include Rust wrapper allocation. Host contention was uncontrolled and no confidence intervals are claimed.

| Groups per call | HIA, microseconds | Rust, microseconds | HIA / Rust |
|---:|---:|---:|---:|
| 1 | 4.443 | 0.908 | 4.89 |
| 7 | 10.687 | 1.074 | 9.95 |
| 64 | 84.178 | 3.162 | 26.62 |
| 256 | 414.593 | 11.342 | 36.55 |

HIA was slower in this probe. This port is a reproducible semantic baseline, not a basis for switching production dispatch. The next performance investigation should isolate byte serialization, native helper calls, and arithmetic before proposing a dispatch change.

## Reproduce

Supply the exact compiler artifact above, a native Rust compiler, and the pinned Rust source. The output directory must not exist. No network, GPU, Python extension, or third-party Python package is required for the run.

```sh
python qualify.py \
  --compiler /absolute/path/to/stack-module-compiler \
  --rustc /absolute/path/to/rustc \
  --rust-subject /absolute/path/to/pinned/plasticity.rs \
  --output /absolute/path/to/new-result-directory
```

The harness compiles and runs both native implementations, emits the complete case corpus, preserves command stdout/stderr, and records build and source identities. Missing tools or hash mismatch fail the run. Compiler and probe binaries are intentionally not committed. The original Rust source can be obtained from the subject commit in this repository.

`corpus/MANIFEST.json` lists ordered parts of the captured gzip corpus, each at most 500,000 bytes. Concatenate parts in manifest order to reconstruct `CASES.jsonl.gz`, then verify its recorded SHA-256 before decompression. The uncompressed JSONL hash is also bound in `RESULT.json`; all 2,274 input/output records are retained. Local compiled artifacts are reconstructible from the recorded sources and tools.

## Development observations and remaining integration work

The first draft used an unsupported boolean-to-integer cast; the actual compiler rejected it. Replacing it with an explicit branch made the source compile. An early disposable process used the wrong C ABI and exited with signal 11; the corrected slot adapter is the one used in both retained passing qualifications. Neither failed attempt is counted as qualification evidence.

Before integration, a producer must preserve the original sorted group mapping and supply projected values from a validated history/modulator path. A typed candidate adapter must then keep digest construction, independent evaluator identity, owner/generation checks, and promotion outside the arithmetic module. Whole-owner equivalence, target-host restart/crash behavior, policy/task efficacy, and serving adoption remain separate open evidence requirements.
