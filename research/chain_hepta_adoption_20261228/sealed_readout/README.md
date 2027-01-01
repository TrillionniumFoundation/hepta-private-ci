# Sealed local ACT readout

This separate Linux experiment consumes the same inputs as the reassembled event bridge example. It creates two Chain TCD1 closures from the fixture directory, transfers the required TCM1 data through the real local peer and cache, admits one task at a time, and streams the selected closure from non-executable sealed descriptors. It constructs the native Hepta driver per row and checks two numerical cell outputs backed by one shared encoder view.

## Reproduce

Use Chain `660e56ddb933c9a30740599d86ea932d07dc6f5e` and this Hepta checkout. The selected library and fixture inputs are from Hepta `6f9c1d5adba582098378573a56cee66a112c15ec`. Keep this isolated crate outside both workspaces. In the following commands HEPTA and CHAIN are absolute checkout paths. Use a prepared offline Cargo cache, Rust 1.96.0 with rustfmt and Clippy, Python 3.12, a Linux kernel with non-executable sealed memfd support, enough private temporary storage, and local TCP loopback.

```sh
set -eu
umask 077
pkg=research/chain_hepta_adoption_20261228/sealed_readout
fixtures=research/hcsn_continuation_20261228/editing/native_bridge/fixtures
scratch=$(mktemp -d)
ln -s "$HEPTA" "$scratch/hepta"
ln -s "$CHAIN" "$scratch/chain"
cp -R "$HEPTA/$pkg" "$scratch/experiment"
cd "$scratch/experiment"
cargo fmt -- --check
cargo clippy --frozen -j 2 --no-deps --config 'profile.dev.debug=0' --all-targets -- -Dwarnings
cargo build --frozen -j 2 --config 'profile.dev.debug=0'
out=$(mktemp -d /dev/shm/cell-readout.XXXXXXXX)
python3 -ISB check.py target/debug/cell-readout-trial "$HEPTA/$fixtures" "$out/run"
printf '%s\n' "$out/run"
```

The recorded build used the matching isolated Hepta qualification source set with three codex-rs dependencies, a path to the Chain workspace and the included offline lock. The original full workspaces and their default CI were not tested by this command. The example is an offline fixture runner. It assumes a trusted empty working directory, uses assertions for the test contract and retains individual outputs there. Its local `publish` command builds a SQLite fixture and two descriptor files. It sends no external publication.

## Expected results

The Python checker independently reads a pinned case file, predicts input membership and output values, and compares both download orders and two new cache-only processes. Each process selects old, new and old in succession. The test uses 5 files per version including shared metadata and frames. Each cold process serves 23 connections and 13 chunks with 150,759 payload bytes and 153,994 response bytes. Those counts exclude local setup, request bytes and transport overhead. The two cache-only processes create no peer. There are 24 output rows per process and 96 across all four. Every row checks the expected Q24 vector, echo, negation and shared allocation.

The fixed 150,759-byte resident pool accounts for the deduplicated payload. It excludes file metadata, the sealed copy, allocator overhead, temporary vectors and model memory. Each task seals either 103,246 or 103,260 additional bytes. One process cumulatively seals 309,752 bytes over its three tasks. No peak RSS or VRAM bound follows from that sum.

Each prefetch has its own four-second limit. The example reports elapsed process time separately. The four-run check on tmpfs took 290,983 and 270,507 microseconds for cold forward and reverse, then 160,772 and 176,835 microseconds respectively for the corresponding reopens. These single-host observations are sensitive to disk placement and load. In a separate controlled study of the RAM reader before sealing, the loaded ext4 receiver missed six of six cold deadlines. A 30-second preparation experiment had six successful reopens. Its longer preparation times do not count towards four-second cold acceptance.

A local selection ticket is a byte-cache choice only. The two versions refer to a saved readout experiment, with fixed hidden inputs. The original model body, distributed availability, live service authority, CURRENT, FinalUse, adoption policy, independent demand and settlement are outside this test.
