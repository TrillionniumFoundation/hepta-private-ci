# Local Chain to Hepta functional fixture

This is an opt-in example for a disposable test checkout. The sender needs
Trillionnium-Chain commit 4951454836c9330acec7e2984802baefb2d41f34 and
the approved Hepta hcsn_pipe executable. No model content is included.
The sender uses a synthetic 20-byte environment, local declarations and
a private SQLite store. It checks full versions, derives BEP52 mappings
from the stored payload, and streams complete NPY frames through a local
pipe to a separate consumer. The executable is a trusted local component.
It receives the full unencrypted model on stdin. Use a private test host.

## Prepare inputs

Build hcsn_readback and hcsn_pipe as in the parent README. For each fixture
keep the original loose-file readback line, the derived index with independent
pins, and the immutable packed directory. A private spec.json contains an
array of objects with fields label, packed, index, width and readback. Label
is a unique test name, width is an integer byte count, and the remaining
values are absolute paths. The readback file holds exactly one output line.
Use verified inputs and keep local directories stable throughout.

From the Hepta repository root with NumPy installed, run

```sh
umask 077
d="$PWD/research/hcsn_foundation_20261227/stream_readback"
export PYTHONPATH="$PWD:$d"
python3 -B "$d/chain_fixture/inventory.py" "$WORK/spec.json" "$WORK/inputs.json"
```

The generated inventory contains local pack metadata and expected readback
values. Keep it private. The generator checks the manifest, index digest and
counts. It relies on the host to supply the authenticated reference outputs.

## Run in isolation

Work in a new test tree of the pinned Chain revision. Follow its AGENTS.md
and run the repository preflight before editing or building. Copy pipe_data.rs
and the generated inputs.json into a fresh examples directory in
trillionnium/crates/trnm-data-availability. The inventory is embedded in the
test executable. Keep both outside published artifacts. With a private absolute
CARGO_TARGET_DIR, the locked dependencies and Rust 1.96.0 available, run

```sh
bash scripts/project-preflight.sh
cargo +1.96.0 build --release --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --example pipe_data
```

Check the executable identities and run in a supervised process with a
whole-process deadline. Supply a new private empty scratch directory on
each invocation, the label matching the spec and the approved absolute
receiver and index paths. The scratch directory will contain a model copy.
The fixed research store limits are 5 GiB logical data and 8 GiB database.
Allow headroom for SQLite, compilation and the source. On Linux a sample
invocation is

```sh
ulimit -c 0
timeout 600 "$CARGO_TARGET_DIR/release/examples/pipe_data" "$PACKED" "$SCRATCH" "$LABEL" "$RECEIVER" "$INDEX"
```

Require a successful exit and the expected receipt for every configured
version. Retain test logs and remove private scratch copies after verification.
Child completion is a readback check only. No release, activation, inference,
operator independence or network availability is implied.
