# HCSN local frame readback

Use the repository HCSN writer, NumPy, Nextest and stable immutable regular files.
Require a single local writer under trusted directories. From the repository root

```sh
export PYTHONPATH="$PWD"
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$PWD/codex-rs/target}"
export HCSN_READBACK="$CARGO_TARGET_DIR/release/examples/hcsn_readback"
d=research/hcsn_foundation_20261227/stream_readback
(cd codex-rs && just test -p codex-hepta-learning-artifacts --locked --test-threads 1)
(cd codex-rs && cargo build -p codex-hepta-learning-artifacts --locked --release --example hcsn_readback)
python3 -B "$d/test_roundtrip.py" -v
```

Choose an absent DEST and fresh WORK directory. Obtain MANIFEST_PIN, INDEX_PIN,
MAX_BYTES and WIDTH from a separately approved inventory. MAX_BYTES covers all
NPY files including headers. WIDTH is a power of two from 16 KiB to 4 MiB.
A trusted producer can generate the index digest with export_index.py. Checking
a local digest against itself gives no independent provenance.

```sh
python3 -B "$d/export_index.py" "$SOURCE" "$MANIFEST_PIN" "$WORK/index.bin"
"$HCSN_READBACK" "$SOURCE" "$WORK/index.bin" "$MANIFEST_PIN" "$INDEX_PIN" "$MAX_BYTES"
python3 -B "$d/pack_checkpoint.py" "$SOURCE" "$DEST" "$MANIFEST_PIN" "$WIDTH" > "$WORK/recipe.json"
python3 - "$WORK/recipe.json" > "$WORK/layout.txt" <<'PY'
import json, sys
with open(sys.argv[1]) as file:
    for row in json.load(file)["lengths"]:
        print(*row)
PY
"$HCSN_READBACK" "$DEST" "$WORK/index.bin" "$MANIFEST_PIN" "$INDEX_PIN" "$MAX_BYTES" "$WORK/layout.txt"
```

Compare both stdout lines. Fields are the two pins, SHA-256 of concatenated
payloads in manifest order excluding headers, tensor count, frame count, owner
count, NPY bytes, parameter scalars, buffer scalars and both nonzero counts.
The local index and layout stay outside the model directory. Recreate the layout
from the pinned manifest and width using plan in pack_checkpoint.py. Rust uses
the layout to locate ranges and separately verifies every original frame.
Legacy readers that expect loose NPY files require the original directory.

## Scope

The binary projection starts with hepta.hcsn.frame-index.v2 followed by NUL.
The exporter defines the field order. Integers are unsigned big endian.
Assignment labels and metadata stay in the original document. The caller
supplies both trusted pins. Rust does not derive one from the other. Use ASCII
names, u32 owners, rank 1 to 16, positive dimensions and little-endian float32
with exactly 128-byte NPY v1 headers. Index and manifest each have a 32 MiB cap.
The reader holds inventory metadata, one frame reader and a 32 KiB data buffer.

The planner minimizes pieces then files over contiguous cuts in each owner run
by retaining an optimal prefix for every last cut. It limits a pack to 64 MiB,
a run to 4096 frames, the model to 256 files and 4096 pieces including the
manifest. Reserve extra space for the environment before planning a release.
The single-writer packer uses private staging and rename on one filesystem.
It gives no power-loss durability guarantee. Revalidate at load time. This
research tool does not grant selection, publication, activation, PFT V1
compatibility, network availability, training or model-quality qualification.

## Delimited transfer

The hcsn_pipe example accepts a local producer that writes exactly one
concatenation of NPY files in manifest order and closes the stream. Omit the
manifest, layout, index and environment from the payload. Supply the previously
validated metadata separately. The reader obtains frame lengths from the index,
checks each frame with the same verifier and additionally requires final EOF.

```sh
(cd codex-rs && cargo build -p codex-hepta-learning-artifacts --locked --release --example hcsn_pipe)
cat "$DEST"/pack_????????.bin | "$CARGO_TARGET_DIR/release/examples/hcsn_pipe" "$WORK/index.bin" "$MANIFEST_PIN" "$INDEX_PIN" "$MAX_BYTES"
```

This example assumes a verified directory and ascending zero-padded filename
order. In an application, use a private bounded stream, enforce deadlines and
check both process exits and the complete readback receipt. Neither completion
of a write nor an EOF by itself confirms the consumer's verdict.

## Partial reads

Import PackedSnapshot from snapshot.py in this directory. Run the tests
with `PYTHONPATH=. python3 -B "$d/test_snapshot.py" -v` from the repository root.
Pass the model directory, trusted manifest digest, approved piece width
and SHA-256 of the local layout text (one row per pack, unsigned decimal
lengths separated by one ASCII space and terminated by LF). The caller
keeps the input namespace stable. Hold one snapshot for the whole request.

```python
view = PackedSnapshot(directory, manifest_digest, width, layout_digest)
values, receipt = view.read_slice(tensor_name, first_scalar, scalar_count)
```

A snapshot requires the original inventory but only opens packs touched
by the requested interval. Each touched frame is checked in full and
each output array owns its memory. The byte counts are logical requests,
excluding metadata and filesystem overhead. No cache is assumed. No check
of the other frames or availability in the future follows from one successful
read. Reusing the same snapshot across threads requires immutable storage.
Separate snapshots in a test do not provide a production rollout mechanism.

## Optional small-window index

Use this only when the host can independently supply an approved catalog pin
tied to the original inventory and packed layout. The trusted producer calls
export_windows on a complete PackedSnapshot. This reads and verifies every NPY
frame once. The resulting binary catalog begins with an identifier followed
by the raw 32-byte manifest and layout digests. The body lists SHA-256 digests
of contiguous 16 KiB windows within each frame's float32 payload in manifest
order. Exclude the 128-byte NPY headers, restart at every frame, and leave
the last window short. The size is 93 plus 32 times the number of windows.
Catalog size is bounded at 32 MiB. Budget this file separately from any transfer
plan. Its bytes do not replace the full original manifest or the BEP52 mapping.

```python
from window_index import WindowSnapshot
view = WindowSnapshot(directory, manifest_digest, width, layout_digest,
                      catalog_bytes, approved_catalog_digest)
values, receipt = view.read_slice(tensor_name, first_scalar, scalar_count)
```

The indexed reader hashes each intersecting window before returning values.
This checks the requested interval against the approved catalog only. It
does not attest to the header, the rest of the stored frame or any other
location. Use the full verifier for original inventory acceptance. A self-made
index and its local digest are appropriate for functional comparison only.
An actual network with larger transfer pieces can require more bytes.

Run all local examples with the previously built HCSN_READBACK and
`python3 -B -m unittest discover -s "$d" -v` from the repository root.
