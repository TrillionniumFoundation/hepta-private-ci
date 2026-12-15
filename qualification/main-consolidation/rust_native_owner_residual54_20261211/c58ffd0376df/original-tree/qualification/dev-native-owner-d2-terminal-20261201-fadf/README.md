# Original D2 native qualification failures: Linux and Intel

## Actual terminal result

This evidence preserves original run 46722255971, attempt 1, at qualifier
`674d37b241e814ec241f95dc234a355da1db7fe8` and product
`66f5a6f035308c2538fd99fe583629ce8c97aaba`. Both executed jobs failed.
The earlier missing production dependency was no longer a compile blocker:
all six production binaries and complete test inventories built successfully.

| Original job        | Complete ordinary tests                              | First owner parent   | Synthetic Memory parent    | Later gates              |
| ------------------- | ---------------------------------------------------- | -------------------- | -------------------------- | ------------------------ |
| Ubuntu 142910541836 | 1227 passed, 0 failed, 18 ignored; 155.237 s         | 1 passed, 2 filtered | 0 passed, 1 failed; 1.78 s | Not reached              |
| Intel 142910541336  | 1225 passed, 0 failed, 18 ignored; 274.027 s, 3 slow | 1 passed, 2 filtered | 0 passed, 1 failed; 2.92 s | Not reached              |
| ARM 142910542022    | No runner or steps                                   | Not executed         | Not executed               | Cancelled; cause UNKNOWN |

All 31 required ordinary identities passed on each executed platform.
The complete inventories were 1245 and 1243 identities, including exactly
the frozen 18 ignored identities. The initial 13 retain their source-derived
provenance; these new inventories independently show their actual default
ignored status. Ignored identities alone are not physical execution evidence.

The first explicit parent exercised the separate-owner protocol and four
checked UID children. It did not test a Memory write. The next parent,
`dev_native_memory_real_owner_serializes_writes_and_revokes`, failed on
both platforms with the same client error:
`agentd protocol error: dev native record response did not confirm the write`.
The wrong-cut parent, composed live Worker parent, `just fix` and final
`just fmt` were not reached. Preflight format had passed before builds.

**The Memory commit outcome is UNKNOWN.** Neither archive retained owner
Current/Pending/Ack, Agentd internal diagnostics, a Memory cut or database
bytes. A failure after persistence could have committed data. The generic
message does not identify an inner stage or establish zero writes.
No old write or native test was retried during this evidence work.
Subsequent diagnostic source and executions are separate.

## Exact bytes and execution binding

Each unchanged ZIP has 590 unique files and an exact 587-file producer
manifest; both outer control logs remain inside the ZIP. All 543 declared
SOURCE_BEFORE paths equal the retained raw-source set and the selected
entries from actual nontruncated tree
`336dcdab2de3afe60c0719dc1f17dd9c637ebaed` (12749 total entries).
Every selected raw source matches its Git blob, size and producer SHA256.
All 66 source pins have matching raw bytes. This selected-source check is
not a complete dependency-byte archive.

Six production and 43 test executables were frozen after inventory.
All 49 identities remained equal after ordinary tests, the first explicit
parent and the failed second parent. Five production executables changed
between initial build and inventory; the freeze followed those changes.
The main codex binary was unchanged. Actual nextest package and executable
metadata bind the used paths.

The original issuer bytes remain inside each ZIP: 510480 bytes on Linux,
426600 on Intel. Other executable bytes are not archived; hashes and sizes
are. Canonical private temporary-root cleanup completed on both jobs.
No default long-path production behavior or malicious same-UID isolation
is inferred.

## Reproduce only saved-byte checks

The Linux and Intel sibling directories each contain ORIGINAL.zip,
SOURCE_GIT_INPUT.json, verify_saved.py, READBACK.json.gz, the full job log
in gzip, and the original artifact-only receiver and process receipts.

```sh
python3 qualification/dev-native-owner-d2-linux-terminal-20261201-fadf/verify_saved.py \
  qualification/dev-native-owner-d2-linux-terminal-20261201-fadf \
  /tmp/d2-linux-readback-new.json
```

The reader creates output exclusively, rejects duplicate JSON keys, and
checks exact bytes, full manifests, source sets, JUnit, ignored and required
identities, original command order and executable snapshots. It never
imports or executes archive code, native tests, models or owners.

The selected Git table retains the fixed commit/tree and zero-truncation
metadata; the full tree can be fetched independently by SHA. The complete
Git API response is not claimed retained. CONTAINERS.json binds every gzip
to its exact decoded bytes. Original readbacks are not reformatted.

READER_DEVELOPMENT.json.gz preserves three initial Linux reader mistakes
and actual exceptions: ignored-filter representation, required-case order
and the inventory-metadata hash. The corrected precise-schema reader
passed; the Intel adaptation passed once. Artifact-only success does not
change either original failed qualification into a pass.

## Cost and authority scope

Original command wall and waited-child CPU values remain in both readbacks
and ZIPs. Wrapper wall was 1055.759 s on Linux and 3239.447 s on Intel.
These exclude checkout/tool setup and are not a complete physical cost
meter, billable useful work or a performance comparison. This failed dev
fixture grants no external-user consent, VerifiedReplay, teacher
correctness, training authority, reward or foundation-model capability.
