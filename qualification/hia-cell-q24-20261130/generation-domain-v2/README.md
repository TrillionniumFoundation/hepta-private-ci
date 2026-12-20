# Generation domain correction

This follow-up fixes one research input-domain defect: the original compiler accepted generation zero, whereas [the pinned Rust `Generation::new`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b738c187016371a60165fdf82ca2a57112f5082a/codex-rs/hepta-types/src/identity.rs) rejects it. The corrected compiler differs from the historical source in one line: generation is in `1..=u64::MAX`.

## Actual result

The fixed eight-case roster passed in a new bounded process on ai395, job `1a22eba0931-4d5a-20b`, exit 0, complete durable output, no stderr. Program wall time was 0.021460785996168852 seconds; self CPU from process start was 0.043089999999999996 seconds. These differently scoped timing measures are not a performance comparison.

- Generation zero with its canonical digest recomputed: historical compiler accepts, corrected compiler refuses.
- Generation one and u64 maximum: accepted, with the same outputs as the old compiler on those valid inputs; these boundary artifacts were not executed natively.
- Negative, above-u64 and boolean generations: refused before digest encoding.
- Both generation-7 fixture programs and bindings: exactly identical to the published originals. All 48 primary and three cancellation archived observations were rechecked with exact cardinality, termination and value checks.

The historical 51/7/11 native execution remains at commit `96cdb647b89693ccee12a19131db91d91d88ebdb`; its files and manifest are unchanged. This follow-up makes **zero fresh native calls** and executes no Rust crate or training. A future Rust/HIA cross-runtime test must be reported separately.

## Reproduce

Use Python 3.11+ without `-O` in a fresh output directory. Copy this directory's three source inputs (`compile_cell_head_hia.py`, `check_generation_domain.py`, `PROTOCOL.json`) into that directory, and run:

```sh
python3 -B check_generation_domain.py --original /absolute/path/to/original/hia-cell-q24-20261130
```

The original input path must contain the nine exact files pinned by the protocol. Outputs use exclusive creation so old reports cannot silently stand in for a fresh run. The corrected compiler is the entry point for further experiments; the parent directory's compiler is retained only to reproduce the historical execution and the negative regression.
