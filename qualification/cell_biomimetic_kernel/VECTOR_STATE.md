# Canonical vector eligibility arithmetic in HIA

This qualification extends the earlier scalar slice to **1–256 coordinates**.
It preserves `state_q24.hepta`, `qualify.py`, `README.md` and the original evidence
archive/manifest byte-for-byte. It does not change a production Cell or checkpoint.

## Exact numerical target

The source of the equations is
[`sparse.rs` at 7c2c37a](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6/codex-rs/hepta-neuron/src/sparse.rs),
SHA-256 `c6784f36825e0376d7e6a105ec47ba88de3d42fc0c757d568d245f99d408042d`.
Let `Q=2^24`, `H=8Q`, `E=4Q`. For each coordinate:

```text
raw[i] = RNE(decay * old[i] / Q) + RNE(drive[i] * activation[i] / Q)
norm = sum(abs(raw[i]))
next[i] = trunc_toward_zero(raw[i] * E / norm) if norm > E else raw[i]
```

RNE means nearest, ties to even. The two multiplications are separately rounded.
There is **no coordinate clipping before the global projection**. This is the
runtime's radial L1 rescaling, not Euclidean projection onto an L1 ball. Projection
occurs only for `norm > E`; exact equality leaves every coordinate unchanged.
The emitted projection flag counts this eligibility rescaling only, not the
complete sparse tick's temporal, activation and threshold projection events.

Admitted inputs are `decay in [0,Q]`, `drive[i] in [-H,H]`,
`activation[i] in [0,H]`, and `sum(abs(old[i])) <= E`. Individual old coordinates
are checked before absolute-value arithmetic. The prior global bound is checked
before any write. The caller supplies activation and owns prior/successor state.
The complete production `SparseConfig` admits widths 5–256 and constrains top-k;
widths 1–4 and unrestricted bounded activation vectors here qualify the isolated
arithmetic, not production configuration admission or a complete sparse tick.

The original Rust uses i128 products. On this explicit bounded domain, the Q24
products have magnitude at most `2^54`, `abs(raw[i]) <= 68Q`,
`norm <= 256*68Q < 2^39`, and the projection product is below `2^57`.
Consequently checked signed i64 arithmetic expresses the same integers here.
These bounds justify this restricted arithmetic translation; they are not a
general compiler correctness proof or permission to enlarge the domain.

## Caller-owned byte frame

All words are little-endian, with a 64-byte header and 32 bytes per coordinate.
Input fields and output fields are disjoint within one exclusive borrowed buffer.

| Offset | Meaning |
| --- | --- |
| 0 | Eight literal bytes `HVEQ24V1` |
| 8 | u64 schema version, exactly 1 |
| 16 | u64 coordinate count, 1–256 |
| 24 | u64 decay in Q24 |
| 32, 40 | Reserved u64 fields, both zero |
| 48, 56 | Output u64 raw L1 norm and eligibility projection flag (0 or 1) |
| 64 + 32i | Input signed i64 old eligibility, drive, activation; output signed i64 next eligibility |

Length must be exactly `64 + 32*n`, at most 8,256 bytes. Output placeholders are
unconstrained. The Core entry `cell_eligibility_vector` returns u32 zero on success
or one on invalid schema/numeric input, leaving the whole frame unchanged on
rejection. It scans/validates without writes, then recomputes and writes outputs.
The current borrowed-byte wrapper returns u64: high 32 bits are ABI status, low
32 bits Core status. The harness tests live exclusive buffers and adjacent
canaries, including oversized-wrapper rejection; it does not test arbitrary pointers.

## Reproduce and inspect

```bash
python -B qualification/cell_biomimetic_kernel/qualify_vector_state.py \
  --hepta-root /absolute/clean-Hepta-1f42d962 \
  --repository-root /absolute/hepta-private-ci \
  --output /absolute/new-vector-state-result
```

The driver requires clean Hepta commit `1f42d962952a9ab76ac9d09be453d074e587b7fb`
and the exact pinned Rust source. It uses the hosted direct HIA native backend;
GNU ld links the emitted machine object. Both ELF object and shared library,
all sources, compiler receipts, per-case input/output bytes and digests are kept.
Independent Python `Fraction` rounding and truncation provide the reference.
Coverage includes every width 1–256, signed ties and neighboring integers,
zero/decay controls, exact and exceeded global boundaries, maximal admitted
products, permutations, seeded vectors, 16 histories of 64 steps driven by actual
native outputs, and schema/late-coordinate/global-prior rejections without writes.
Each frame is executed twice; byte equality and the final global L1 bound are checked.

The persisted run is under `evidence/vector_state_run_01/`; verify its manifest
before extracting the research binaries. This closes a finite vector-state
arithmetic gap. Persistence, replay provenance, credit causality, live RX byte
identity, selfhost compilation, whole-owner adoption, learned benefit and RSI
remain outside this experiment. Timing and performance superiority are not claimed.
