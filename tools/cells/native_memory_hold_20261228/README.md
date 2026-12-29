# Native two-slot memory with exact hold

This isolated research export implements the memory-hold experiment's frozen
hard-gate storage contract in actual HIA-generated x86-64 machine code. Its four
arguments are the old packed state, selected operation, address and signed Q12
payload. Python does not compute or substitute the new state.

The learned predictor and its threshold remain outside this kernel. Qualification
uses synthetic operations only; the separate `memory_hold` experiment must
supply real decisions from its sealed trained gate. The integer kernel itself
cannot attest training provenance, event authenticity, session ownership or a
right to write. No ordinary production memory path is changed.

## Frozen interface

```c
uint64_t hmem_step_q12(uint64_t state, uint64_t op,
                      uint64_t address, int64_t payload_q12);
```

Each payload is an integer from -4096 through 4096 inclusive, representing that
integer divided by 4096 exactly. State bits 0..15 and 16..31 are signed 16-bit
payloads; bits 32 and 33 are validity bits. Higher bits must be zero. An invalid
slot must contain zero. Operations are:

| Operation | Required arguments | Result |
|---|---|---|
| 0 HOLD | address=0, payload=0 | Identical incoming state word |
| 1 WRITE | address=0 or 1; payload in range | Replace selected slot; set its validity; retain other slot |
| 2 RESET | address=0, payload=0 | Zero state, both slots invalid |

All operations validate the incoming state first, including RESET. Invalid
inputs return `UINT64_MAX`, which cannot be a legal state. The pure scalar
program has no external state write and no partial update. It performs no
numeric rounding. `CONTRACT.json` fixes the exact domain and host obligations;
`THEORY.md` and its postqualification `PROOF_ADDENDUM.md` establish the integer
state properties and correct one byte-count wording error.

## Actual build and qualification

Both build attempts use the unchanged clean compiler commit
`321daf28ef230a532f0f382469a9f6fc4f4fa249`, implementation digest
`929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe`.
The first build was rejected before native execution because `int.cast` lacked
its mandatory mode attribute (0.215080617 seconds outer wall time). Its source,
rejected Core and complete stderr remain in the public evidence. Adding the
explicit checked mode produced the second build successfully in 0.315107462
seconds outer wall time. No compiler source was modified.

The qualified `MEMORY.so` is 13,720 bytes, SHA256
`9e81caf14af12cf3666e624ea54d3f936d8f065d1e88ba8cdc6ec18c032052aa`.
The first qualification attempt passed with 352,724 actual entry returns,
352,724 retained request/return pairs and zero mismatch against an independent
signed-byte state specification.

| Qualification phase | Actual native calls |
|---|---:|
| Both slot positions, both validity values, every 16-bit stored code | 262,144 |
| Every legal Q12 write payload, both addresses, four old states | 65,544 |
| Invalid and boundary ABI argument combinations | 6,840 |
| Seeded sequence using actual returned state as the next input | 10,000 |
| Write both boundary values, execute 8,193 actual HOLD calls, then RESET | 8,196 |

Of these calls, 100,176 return valid states and 252,548 return the rejection
sentinel. Nine additional host type/range rejections enter no native code.
The full qualification process takes 5.800105375 seconds outer wall time and
5.707315 child CPU seconds; its inner measurement is 5.336916451 seconds.
Peak child resident memory is 24,064 KiB. These timings include Python checking,
file writes and evidence hashing; they are not an isolated kernel benchmark.

## Calling the artifact and replaying qualification

Load `runtime.py` by its exact path using a distinct importlib module name.
Create `NativeMemory(elf_path, journal_dir=new_directory)` and call
`memory.step(state, op, address, payload_q12)` with four Python `int` values.
The method raises on the native rejection sentinel; `memory(...)` exposes the
raw sentinel for invalid-input testing. Feed every actual returned state into
the next call. `close()` closes journals and returns the three call counts.
Without `journal_dir` the wrapper keeps counts but writes no call records.

The constructor binds the ELF digest before loading it. Gate inference,
thresholding, conversion from exact Q12 source coordinates, event metadata and
readout remain the caller's responsibility. They are not hidden computations
inside this adapter. A native state result is not admission authority.

From the repository root on Linux x86-64:

```bash
python3 -B tools/cells/native_memory_hold_20261228/run.py \
  --native research/cell_rsi_audit_20261228/native_memory_hold/public/build_attempts/native_memory_hold_stage2/build/MEMORY.so \
  --out /tmp/hepta-native-memory-hold-replay
```

Use a fresh output directory. The runner checks artifact/generator/contract
identity, freezes sources, limits CPU/wall/memory/file use and retains partial
journals and errors. A newly built target needs its own qualification.

## Evidence layout and limits

`public/PUBLIC_MANIFEST.json` identifies every original logical file and public
piece. Concatenate a file's parts in their listed order, optionally gunzip if
`encoding` is `gzip`, then verify the public size and SHA256. Every piece is at
most 400,000 bytes. The unchanged native-phi packer is identified by source hash.
Five process/build metadata files have account/work-directory paths projected;
all native input/output bytes, Core, ELF and qualification results are unchanged.
The original private archives, transfer metadata and raw local build/qualification
directories are excluded from publication.

`qualification_1/qualification/native/REQUESTS.bin` uses little-endian `<QQQq>`
records (32 bytes). The matching `RETURNS.bin` uses `<Q>` records (8 bytes), in
the same order. They contain every actual native entry and return in this run.
Requests are written before entry and results afterward using unbuffered OS
writes, with no per-call filesystem sync. The report gives phase offsets and
counts; these are saved-byte replay inputs, not reexecution instructions.

The elementary integer proof and tested machine execution have distinct scopes.
Existing generic unsigned machine-refinement profiles do not establish an
all-input machine proof for this signed-input program. This stage demonstrates
no gate learning, neuroscience replication, continuous-time neural training,
ordinary framework integration or RSI capability.
