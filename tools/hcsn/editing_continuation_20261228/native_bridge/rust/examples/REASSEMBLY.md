# From two ACT archives to the shared Rust encoder

This example runs a local, two-provider fixture. It exercises existing checkpoint rows, page and member reads, full-matrix identity, and the original numeric driver. It never changes the serving configuration. It needs Python 3.12+ with NumPy and the pinned Rust workspace or its corresponding frozen build capsule.

## Inputs

Use the Hepta checkout containing this example and a local checkout of Trillionnium-Chain at `1277268cb89bce8293c1bc1b8507b3fc53e6b42e`. The Hepta fixtures are unchanged from `6f9c1d5adba582098378573a56cee66a112c15ec`. The example checks seven Chain module digests, two head-edit NPZ files and the case index. Use a new output directory. With the working directory at the Hepta root and `CHAIN` set to the other checkout, run the following commands.

```sh
set -eu
bridge=tools/hcsn/editing_continuation_20261228/native_bridge/rust
edits=research/hcsn_continuation_20261228/editing
pin=3224d37b9ef94dabdcc7b0d9ca8827947038382ad471ba00f31208db53a17f71
tmp=$(mktemp -d)
python3 -IB "$bridge/examples/reassemble.py" "$CHAIN/scripts/cell_transition" "$edits" "$tmp/received"
cargo run --manifest-path "$bridge/Cargo.toml" --locked --example reassembled -- "$edits/native_bridge/fixtures" "$pin" > "$tmp/reference.json"
cargo run --manifest-path "$bridge/Cargo.toml" --locked --example reassembled -- "$tmp/received" "$pin" > "$tmp/received.json"
cmp "$tmp/reference.json" "$tmp/received.json"
```

Use a dependency cache matching the frozen lock. The recorded run used an isolated copy of the 173 source inputs from the final qualification and the new Rust example. Build output in the original development environment used Rust 1.96.0 in the dev profile. Keep the original result manifest unchanged. The extra example is outside its recorded input list.

## Expected values

The first turn installs the new row, the second restores the old one and the last reads the new version from cache. Both ACT arrays include four bias values, one per row. Each turn checks the complete reassembled matrix and the materialized JSON projection against the corresponding original. Traffic includes both directions of the member protocol, fetched pages and the initial root, excluding host control and file I/O.

| Fixture | First turn (B) | Restore (B) | Warm read (B) |
| --- | ---: | ---: | ---: |
| Tiny, width 64 | 1041 | 945 | 0 |
| Saved 0.1B, width 1024 | 5257 | 5161 | 0 |

The Rust example processes four saved hidden vectors for each of two versions in each fixture. It constructs the original owner and two numeric cell heads, checks shared allocation, the Q24 vector, its echo and its negation, and writes 16 rows. A fresh owner is constructed per row. Both fixture inputs and metadata remain local. The example does not run the upstream model, evaluate learned cell behavior, retain a live owner across upgrades or demonstrate network availability.
