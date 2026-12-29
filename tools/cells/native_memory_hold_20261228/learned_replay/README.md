# Actual learned choices through native memory

This separate stage consumes the frozen `memory_hold` experiment's archived
learned decisions and executes the qualified HIA memory kernel on every selected
event. The carried state is always the actual preceding machine-code return.
The archived prior and next states are comparison references; they never replace
an actual state input. Gate training and prediction remain in the original
Torch/NumPy experiment, outside HIA.

## Observed result

The first replay passed: 50,084 actual native calls across 12 episodes, with
zero differences against either the archived states or the independent signed
byte specification. Counts are 49,953 HOLD, 119 WRITE and 12 explicit RESET.
The choice of each profile's first four episodes at its maximum declared gap
was fixed in advance. This is a native replay subset, not a claim that all
model-side evaluation episodes ran inside HIA.

| Predeclared profile | Gap | Events per episode | Native calls | Writes |
|---|---:|---:|---:|---:|
| Fresh overwrite schedule | 8,193 | 8,258 | 33,036 | 25 |
| Fresh dense interference | 2,049 | 2,146 | 8,588 | 50 |
| Corrupted marker negative control | 2,049 | 2,114 | 8,460 | 44 |

Each row includes four RESET calls. Chunk boundaries do not cause a reset.
The corrupt-marker profile is included intact: matching the selected operation
does not make its write selection correct for the task. Numeric storage and
event selection are different claims.

The target ELF is unchanged from the preceding synthetic qualification:
`9e81caf14af12cf3666e624ea54d3f936d8f065d1e88ba8cdc6ec18c032052aa`.
The sealed learned model is
`501850f0df6a6f2a8fa16f3a296cfdd47c27bff34ed0571905397731d2e0bcd4`;
its pre-execution source freeze is
`6b7187dd24f475f949425fd8608706a8b80ec24fc7028250edd8f6ee3328d37c`.

The outer process takes 0.577077424 seconds, the replay's inner measurement
0.473699332 seconds, and child CPU time 0.55061 seconds. Peak child RSS is
14,328 KiB. These include source/hash checks, Python references and complete
journal writes; they are not standalone machine-kernel timings. The separately
recorded local ABI environment is CPython 3.12.16, Linux x86-64, little endian,
with eight-byte u64, i64 and pointers. Its metadata was collected after replay.

## Lineage and independent checks

Before entering native code, the consumer checks the frozen source identities,
model digest, training seal, evaluation-start ordering, predeclared profile set,
matching evaluation/input identity, and each raw chunk's digest and size. Every
episode begins at its declared RESET position; every archived prior equals the
actual native carry. Every output equals both the archived next state and the
independent signed-byte mathematical specification. The source metadata and
consumer code are rehashed at the end.

This consumer does not rerun the trained gate predictor. The original experiment
retains its model, input generators, evaluation reports and learned decision
chunks, and owns the independent reconstruction of those decisions. Integrity
hashes bind records; they do not authenticate a producer or grant write rights.
This replay makes no claim about native gradient training, native gate inference,
production adoption, general task correctness or an all-input machine proof.

## Reproduction and saved-byte audit

From the repository root, use a fresh output directory:

```bash
python3 -B tools/cells/native_memory_hold_20261228/learned_replay/run.py \
  --source research/cell_rsi_audit_20261228/memory_hold \
  --native research/cell_rsi_audit_20261228/native_memory_hold/public/build_attempts/native_memory_hold_stage2/build/MEMORY.so \
  --out /tmp/hepta-native-learned-memory-replay
```

The archived model-side input chunks have 40-byte `<QQQqQ>` records. The native
replay retains separate unbuffered 32-byte `<QQQq>` request and 8-byte `<Q>` return
journals for each profile. The same record index associates inputs and outputs;
the native requests can be compared directly with the four input fields of each
model-side record. Requested old state must equal the preceding actual return,
including across chunks and before an explicit next-episode RESET.

Evidence is isolated in
`research/cell_rsi_audit_20261228/native_memory_hold/learned_replay_1/public`.
Its `PUBLIC_MANIFEST.json` reconstructs 16 logical files by concatenating listed
parts and optionally decompressing gzip, then checking the public size and
SHA256. Only one process-command metadata file has local paths projected; raw
requests, returns and result bytes are unchanged. The synthetic qualification's
public manifest, file list and all original bytes remain unchanged.
