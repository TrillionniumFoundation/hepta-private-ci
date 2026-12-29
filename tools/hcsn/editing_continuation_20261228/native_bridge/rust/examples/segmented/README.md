# Signed Q24 readout across complete native members

This example accepts a separately pinned numeric experiment with one, two, three, four or five complete members. Each member is a valid V1 event frame and a 4-row ACT projection. The existing frame, projection, driver, owner, scope and cache limits remain in force. The parent width belongs only to this experiment. No V1 frame or projection exceeds 1,024 columns.

From the native bridge Rust crate, run the following commands with the existing lockfile and an already populated Cargo cache.

```sh
rustfmt --edition 2024 --check examples/segmented/main.rs
cargo test --offline --locked --release --example segmented
cargo clippy --no-deps --offline --locked --release --example segmented -- -Dwarnings
cargo build --offline --locked --release --example segmented
python3 -ISB examples/segmented/demo.py "${CARGO_TARGET_DIR:-target}/release/examples/segmented"
```

The Python standard library demo uses signed half steps and exact integer references. All six cases are deterministic. The example returns digests and aggregate counters. It writes no checkpoint, cache or service state.

## Input contract

An already admitted caller provides the expected SHA-256 of the plan as the sole argument. Standard input contains length-prefixed packets in order. The length is an unsigned 32-bit little-endian byte count. One JSON plan of at most 16,384 bytes is followed by the original frame and projection bytes for each ordered member. End of input follows the last projection. See `demo.py` for the complete generated fixture.

The research plan fixes 1,024, 2,048 or 2,560 columns, a span of 512 or 1,024, seven events, the complete first context, and every offset, width, frame digest and projection digest. Only the last member may be shorter. Each member has the same logical context except width. Every input bit must match. The first member carries the ACT bias. Later members use positive zero. The plan pins the expected whole-row dot products (signed 128-bit little-endian) and rounded outputs (signed 64-bit little-endian), plus an FP32 comparison target represented as unsigned 32-bit words. These arrays use event-major then ACT-channel order.

For each event and member the original driver creates a single projection and the original owner shares it between two numeric views. An intermediate projection must itself pass the existing bounds even when a hypothetical later cancellation could bring a combined value into range. Each final numerical output must remain within ±8 and its absolute error against the supplied FP32 target must be at most 0.0002. All identities in this example are fixed, isolated qualification identities. The plan provides no admission, verification of a trained model, or authority to publish. There is no production multi-member API here.

## Exact low-bit recovery

Let Q = 2^24. For a signed integer dot product N, native output y and member bias b, the kernel supplies y = RNE(N/Q) + b, where RNE rounds to nearest with ties to even. A rounded output alone loses information. Even N mod Q cannot distinguish +Q/2 from −Q/2 when y = b.

Keep r = N mod (2Q) in [0, 2Q). Write N = 2Qk + r using Euclidean division. Translating by 2k preserves parity, so RNE(N/Q) = 2k + RNE(r/Q) for either sign. This gives a unique integer

```
N = Q * (y - b - RNE(r/Q)) + r
```

At r = Q/2 the correction is +Q/2. At r = 3Q/2 it is −Q/2. After adding the recovered raw dot products, round once and add the first bias once. The original native projection still runs its own rounding on each member.

Each Q24 operand has magnitude at most 2^27. Products fit in signed i64, and each partial sum of 1,024 masked terms is less than 2^35. The magnitude of an unsplit 2,560-column dot product is at most 2,560 × 2^54 < 2^66. The lifted sums and rounding use signed i128.

The example recomputes the low bits from the admitted member weights and hidden words. It performs one extra modular product per coordinate per channel and one additional in-memory decode per member. The counters separate native calls, extra work and final checks. They do not measure physical storage traffic. A single 1,024-wide member needs no correction for output alone. This example also verifies its exact raw sum to exercise the same arithmetic.

## Optional reuse within one admitted member

The default command still creates the original driver from the complete artifacts for each row. Two optional modes use the same input stream and plan pin.

```sh
python3 -ISB examples/segmented/demo.py "${CARGO_TARGET_DIR:-target}/release/examples/segmented" --prepared
python3 -ISB examples/segmented/demo.py "${CARGO_TARGET_DIR:-target}/release/examples/segmented" --compare
```

Pass the mode as the second argument to the Rust example, after the expected plan digest. The prepared path verifies each complete frame and projection once, converts its dense data once, and retains an immutable projection until that member is consumed. All request identities, row checks, generation bindings, expiry checks, projection calls, owner views and cache budgets remain per event. Each driver gets a new single-entry cache with the same 4,096-byte limit. There is no cache transfer or admission across sessions, restart or owner changes. The original constructor is unchanged.

The extra low-bit products still run on every row because the original kernel exports rounded values only. They read the same quantized weights and hidden values as the native projection. The additional decode and conversion counters are zero for this step. Preparation has its own time counter and must be included in the cost. The retained Q24 arrays include all seven hidden rows, the input features, the weight matrix and the biases for one member. They consume extra working memory outside the native snapshot cache.

The comparison mode creates both drivers per row, runs both original owner paths and checks the complete request, projection binding, immutable snapshot and features for equality. Its call and view counts include both drivers. The comparison mode is for equivalence testing and is excluded from performance comparisons.
