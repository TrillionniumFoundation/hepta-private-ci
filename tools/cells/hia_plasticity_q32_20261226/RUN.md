# Retained HIA Q32 execution

The two scalar exports implement the existing Rust plasticity arithmetic at
`26eb2d635916be55600fdd1c47cc4d07d24e2805` with exact sequential truncation
toward zero. Read [NUMERICAL_CONTRACT.md](NUMERICAL_CONTRACT.md) for the
all-input arithmetic derivation, overflow order, and enclosing-generator
scope. This package does not change the production Rust generator.

## Observed results

The installed HeptaRuntime accepted the Core and emitted an x86-64 Linux
shared ELF directly from HIA. GNU ld linked the generated object; the build
reports no C/Rust/LLVM code generation or external assembler. The compiler
is not self-hosted. The runtime's retained encoding check passed. Its
independent native refinement check returned **unsupported** for this
signed, two-function program; its exposed profile admits one unsigned
scalar acyclic function.

| Check | Result |
|---|---:|
| Frozen cases | 463 passed |
| Frozen returned cases | 337 exact matches |
| Frozen expected traps | 126 separate children observed SIGABRT |
| Supplemental returned calls | 10,000 exact matches |
| Total compared returns | 10,337 |
| Required memfd seals read back | 15, all four bits present |
| Native mismatches / child timeouts | 0 / 0 |

The expected trap classes in the integer oracle are 115 overflows and 11
invalid bounds. SIGABRT does not distinguish these reasons at the native
ABI. All return comparisons use exact integers. The actual loaded bytes
were copied to a sealed memfd after checking their SHA-256.

The native image is `native/program.elf` (13,800 bytes), SHA-256:

```text
89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099
```

The source, canonical Core, runtime verification receipts, executed image,
workload, qualifier and observed trace are bound by the retained reports.
See [ARTIFACTS.json](evidence/ARTIFACTS.json) and
[native_qualification.json](evidence/native_qualification.json).

## Replay the executed image

On Linux x86-64, from the repository root, choose a report path that does
not already exist:

```bash
python3 tools/cells/hia_plasticity_q32_20261226/qualify_native.py \
  --image tools/cells/hia_plasticity_q32_20261226/native/program.elf \
  --expected-sha256 89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099 \
  --workload tools/cells/hia_plasticity_q32_20261226/frozen/WORKLOAD.json \
  --out /tmp/hepta-q32-native-replay.json
```

This uses only the Python standard library, libc and the retained HIA ELF.
It does not substitute a Python implementation for the called exports.
Each trap executes in its own child. CPU, memory, file and wall limits are
explicit in `qualify_native.py`; core dumps are disabled.

Rebuilding HIA requires the compiler, catalog, target, backend and lowering
profiles identified in `evidence/build_receipt.redacted.json`. Import
`kernel.hiaasm` as `hia-asm.v1`, verify `core_admission`, and emit a `shared`
artifact with the canonical lowering profile. A newer compiler produces a
new qualification target even when it accepts the same source.

## Failed attempts and scope

The original independent qualifier stopped before native execution because
this Python build omitted `fcntl.F_ADD_SEALS`. The fix uses Linux UAPI
constant values when omitted by Python, performs the actual seal syscall,
and reads the seal flags back; it never falls back to an unsealed image.
The issue and resolution are retained in `evidence/preflight_resolution.json`.

The connector's full 463-case baseline-versus-identical-image evaluation
job timed out with exit 124 and no measurements. Its request and terminal
job status are retained in `evidence/runtime_evaluation_timeout.json`.
The connector continued to report `accepted` for that terminal job. This
package does not infer an evaluation receipt or benchmark result from it.
The successful results above come from the separate exact-image qualifier.

The build receipt omits ephemeral host command paths; its original runtime
artifact reference and verified original-byte digest remain recorded.
Other retained runtime receipt bytes are unchanged. A build-time field
`native_execution_qualified=false` describes that build stage; later
execution evidence is in the separate qualification report.

This is finite native numerical qualification plus an arithmetic argument.
It establishes neither a fully verified compiler nor production candidate
adoption, training gains, speedup, or recursive self-improvement. No native
cost comparison is made: the remote baseline and candidate were identical.
