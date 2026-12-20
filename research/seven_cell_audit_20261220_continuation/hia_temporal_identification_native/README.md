# HIA wide least-squares identification

This source slice implements a real native candidate rule for a bounded,
known-drive, fully observed two-dimensional damped rotation. HIA validates the
frame, accumulates 128-bit signed sufficient statistics, and performs exact
clipped nearest-integer coefficient selection. Python only emits static source,
packs original observations, invokes the library, and checks independent
expected output after the native call.

The publication does not itself claim a successful build or run. Those require
separate retained receipts from the commands below. See [CONTRACT.md](CONTRACT.md)
for the ABI, every width bound, zero-write rules and the limited meaning of the
algebraic candidate.

## Reviewable stages

1. `emitter_ops.py` and `limb_emitter.py`: explicit byte codecs and bounded limb
   algorithms. No floating point, wide division, or host-side estimation.
2. `generate_source.py`, `CONTRACT.md`, and mechanically generated
   `temporal_identification_q8.hepta`: full-frame validation and one native fold.
3. `source_capsule.py`, `build.py`, and `native_runtime.py`: externally pinned
   source closure, the real B3 compiler, native shared library, raw ABI journals.
4. `verify_native.py`, `protocol.json`, and this README: fixed 38-call
   qualification against the independently published physical-unit oracle.

Each authored logic file is under 500 lines. The longer generated Core file is
mechanical output from the first two stages and must equal a fresh rendering
byte for byte. No existing frozen implementation is modified.

## Source and execution gates

Root independently verifies publication, then supplies an external manifest
with `publication_commit` and exactly the eleven names in
`source_capsule.SOURCES`. Each `files[name]` has `sha256` and `bytes` fields.
The script checks its manifest's externally supplied SHA256; a syntactically
valid commit field alone is not a network publication proof.

The separate seven-source `../hia_temporal_identification` reference capsule
has its own external manifest and publication pin. Both capsules are copied
byte for byte into each qualification output. Helper modules execute from
verified source bytes, without reading pyc files. The compiler import uses a
fresh unused pycache namespace and disables bytecode writes.

Build after publication and authorization, using a fresh output directory:

```bash
python3 -B build.py \
  --manifest /absolute/native-SOURCE_MANIFEST.json --source-pin NATIVE_PIN \
  --compiler-root /absolute/hepta-compiler \
  --bootstrap /absolute/B3.image.bin \
  --emitter /absolute/pinned_diagonal_generate_source.py \
  --output /absolute/new-build-v1
```

The compiler must be clean at commit
`ef784f65c50bcc3c72ffffbb715caadcf0f96b44`; B3 SHA256 must be
`8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a`.
The emitter SHA256 is
`1cab72dd0314e202b3c242a1d53ece9263fe5247e5073494154a3bee0aa1c189`.
The original emitter lives in
`research/seven_cell_audit_20261219/hia_diagonal_state/generate_source.py`.
`--emitter` can be omitted when this source retains its original repo layout.

After root pins a successful `BUILD_RESULT.json`, execute the fixed native
qualification in another fresh output directory:

```bash
python3 -B verify_native.py \
  --manifest /absolute/native-SOURCE_MANIFEST.json --source-pin NATIVE_PIN \
  --reference-root /absolute/hia_temporal_identification \
  --reference-manifest /absolute/reference-SOURCE_MANIFEST.json \
  --reference-pin REFERENCE_PIN \
  --build /absolute/new-build-v1 --build-result-pin BUILD_RESULT_PIN \
  --output /absolute/new-native-check-v1
```

The checker retains complete before/after input, output and workspace bytes,
raw adjacent canaries, call status, native elapsed time, independent expected
80-byte outputs, source snapshots and failure records. A failed attempt is
preserved; any corrective source version needs a new publication and pin.

## What this closes and what remains

Successful qualification would close the specific absence of a real native
wide-statistics implementation for this constrained candidate rule. It would
establish exact arithmetic and ABI behavior on the published fixed fixtures.
It would not establish quality improvement, an accepting owner gate, general
PRED parameter training, hidden-state identification, automatic differentiation,
cell differentiation benefits, or RSI. Ordinary owner qualification and fresh
predictive evaluation remain separate work.
