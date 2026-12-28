# S1 live metadata settlement and independent cold verification

This is an unexecuted implementation candidate. The 23 original modules are copied byte for byte from the published S1 source and the V4 manifest's exact Git blobs. Only the three qualification modules are new. `SOURCE_LINEAGE.json` identifies every original. `SOURCE_MANIFEST.json` pins all 26 executable Python files. `STATIC_SOURCE_REVIEW.json` records AST parsing only, with zero imported project modules and zero executed tests.

## Actual entry points

Use a new real HeptaRuntime `h` job for each entry. The executable must be the actual interpreter named in both the runtime contract and the fresh root GO. Preserve the request, owner intent, launch, child, start, runner and terminal files from each job.

The hot job's explicit argv, excluding the separately provided executable, is:

```text
-I -S -B -X pycache_prefix=/dev/null
/ABS/BUNDLE/qualification/live_cost_fixture.py
--manifest /ABS/BUNDLE/SOURCE_MANIFEST.json
--manifest-sha256 MANIFEST_SHA256
--runtime-contract /ABS/CONTRACTS/HOT_RUNTIME.json
--runtime-contract-sha256 HOT_RUNTIME_SHA256
--go /ABS/CONTRACTS/HOT_GO.json
--go-sha256 HOT_GO_SHA256
--output /ABS/OUTPUT/HOT
```

The cold job uses the same frozen source and a separately created GO/runtime contract:

```text
-I -S -B -X pycache_prefix=/dev/null
/ABS/BUNDLE/qualification/cold_cost_fixture.py
--manifest /ABS/BUNDLE/SOURCE_MANIFEST.json
--manifest-sha256 MANIFEST_SHA256
--runtime-contract /ABS/CONTRACTS/COLD_RUNTIME.json
--runtime-contract-sha256 COLD_RUNTIME_SHA256
--go /ABS/CONTRACTS/COLD_GO.json
--go-sha256 COLD_GO_SHA256
--output /ABS/OUTPUT/COLD
--hot-result /ABS/OUTPUT/HOT/RESULT.json
--hot-result-sha256 ACTUAL_HOT_RESULT_SHA256
```

Each output must not already exist; its parent must exist. The hot output remains at its original absolute paths and is never moved, rewritten, chmodded or deleted by cold validation. Cold verifies that its process identity differs from the original hot PID/start-ticks/boot tuple. No scientific job is resumed.

## Required input documents

The runtime document uses the **unchanged** `hepta.learn.har.a4-runtime-owner-contract.v3` schema, backend `hepta-runtime-linux-systemd`, actual existing `jobs_root`, and `controller_executable` FilePin. Its `runner_sha256` must equal the actual original runner file and the unchanged source constant:

```text
65564ce756f3a341def2cf34b2c0d54ef3e75960923c6002c4c56db13564ebf1
```

The runtime owner validates the original supervisor and controller, six actual job files, live systemd cgroup, exact request argv, process start identities, and both executable paths. The cgroup must impose at most one CPU and no more than 2 GiB of memory. A normal Colab process without these original files and runtime identities cannot qualify by changing this constant or inventing receipts.

Both root GO documents contain these exact fields and values, plus their actual FilePins and paths:

| Field | Value |
|---|---|
| `schema` | `hepta.cost-prefix.live-go.v1` |
| `decision` | `GO_ONCE` |
| `operation` | `LIVE_COST_METADATA_ONLY` for hot; `COLD_COST_METADATA_ONLY` for cold |
| `source_manifest` | Actual FilePin of this frozen `SOURCE_MANIFEST.json` |
| `runtime_contract` | Actual FilePin of that job's runtime contract |
| `interpreter` | Actual FilePin of that job's executable |
| `output_directory` | Exact create-only output directory supplied in argv |
| `internal_limit_ns` | `120000000000` |
| `case_roster` | `["complete","failed","missing_cost","retained_uncommitted"]` |
| `native_reader_model_calls` | `0` |
| `formal_payload_reads` | `0` |
| `automatic_retries` | `0` |
| `original_hot_result` | Cold GO only: FilePin of the actual completed hot result |

The GO itself is not generated or inferred by the qualification. Root reviews these concrete sources and supplies the fresh scoped document. No old scientific GO, old deadline, old runtime owner, or missing historical raw artifact is reused.

## Four retained scenarios

1. **complete:** real `UnitSession.host` writes a small metadata payload. Production `finish` obtains an actual snapshot, retains the original terminal and COST with file fsync/readback, and commits the real cache ticket. The full auditor and incremental report agree.
2. **failed:** the host function retains a payload then raises a deliberate metadata error. Production `finish` retains `FAILED`, exact zero numerical calls, actual cost, and the error. The session stops. Cold must preserve `FAILED`.
3. **missing_cost:** the host function creates an explicitly artificial directory at its new COST path. The production create-only COST write fails in the actual filesystem. BEGIN and original terminal remain, the cache ticket remains pending, and queries are refused. Cold must reject the missing original cost instead of treating it as an empty ledger.
4. **retained_uncommitted:** a fixture-only interruption hook runs only after the real COST has been fsynced and read back. It raises before the in-memory commit. The complete new original COST remains, the old cache remains pending, and cold reconstructs only a structural replay object from those actual retained new records. No old missing original is created.

The third and fourth scenarios use clearly labelled fixture injections; no fake time, CPU, PID, owner or COST witness is supplied. The fixture executes no Reader, native kernel, model, E release or formal payload read.

## Output and acceptance scope

Hot writes `BOOT_INTENT.json`, `BEGIN.json`, four case directories, `CASES.json`, `END_BEFORE_FINAL_SAMPLE.json`, and `RESULT.json`. Each case retains `CONFIG.json`, `BINDING.json`, `READ_BACK_ROWS.json`, original `PHASE_BEGIN.json`, `PAYLOAD.json`, `ORIGINAL_PHASE_RESULT.json`, and a COST file except for the deliberately obstructed path. Expected success inventory: 32 regular files, with no file deletion. Any additional unexpected failure writes its own failure document; retain it and the original external runtime failure.

Cold writes its own boot/begin files, `CASES.json`, and `RESULT.json`. It rereads the original pinned files, checks the actual production cold-phase validator, compares every full-auditor field, checks hot/cold prefix identities where a hot commit existed, and rejects omitted original rows. All reconstructed objects are `replay_only=True` and refuse live binding admission.

The actual entire cgroup is sampled before and after fixture work. Per-case measurement includes COST retention/readback/commit and its evidence writes; the whole-fixture sample covers source verification, all cases and evidence. Physical write bytes remain null. RSS remains a tree peak upper bound. Startup, final result write, process exit and external orchestration are **not silently zeroed**: they require the original external job receipts, and any unavailable field stays unknown. File fsync is not a claim of ancestor-directory durability after power loss.

Even after hot and cold succeed, the remaining gates are explicit: actual UNKNOWN child-PID boundary, `invocations.assemble` execution, study driver and terminal integration, scientific resume under a new owner, full formal scientific study, and adoption/RSI evidence. This slice qualifies two of the five S1 consumers (`session_runtime` and `phase_finalize`) and cost-only cold verification. It does not qualify the uncalled three consumers or the scientific claim.

## Separate membership review

V4 `generation_optimizer.py` Git blob `e65abb6823f8d9e60538a5c07e12b5870349c4fb`, SHA256 `e7279efba2bbed2e551dffa50b2b9479cfbd7b6b6d2e062c7c00c34ca8940399`, contains `record in session.records` in `_parent_from_costed_original` and `_actual_training`. For the required S1 `VerifiedCostPrefix`, Python dispatches `__contains__` to `contains_exact`, which checks `self._phases.get(record.get("phase_id")) == canonical(record)`. It does not traverse the prefix. Expected lookup is O(1) in historical row count and O(row bytes) for canonicalization/comparison. These two sites do not need an O(P²) fix and must not be mixed with the BVLS field-name defect.

Independent linear scans still occur at cold/session boundary validation and `EnvelopeBook.close`. They are not the former per-training-phase repeated full audit, and their actual overhead remains part of the full runtime budget. This fixture is not a benchmark or proof that all end-to-end work is O(P).
