# Claimed Circuit activation recovery

## Defect and bounded repair

At source base `976a066054d7ced46319d8a3d60373b250a46859`, `claim_next_circuit_activation_v2` selects only ready activations. If a process crashes after claiming its only activation and its lease expires, that entry returns `None` and does not persist its tentative lease replacement. The original claimed operation cannot complete with the expired fence. Resetting it to ready would risk repeating an already performed computation or effect.

`claim_circuit_reconciliation_v2` acquires an expired run lease for the exact already-claimed activation and input. A takeover requires a strictly newer generation, a nondecreasing owner epoch, a valid Fleet lease, and a nondecreasing clock. A matching live fence only reads the existing lease and does not extend it. The activation ID, input, state, original claim time, completion and activation counter stay unchanged. This API returns no fresh dispatch permission and performs no model or effect call. The host must read the original owner's result; an unknown result remains pending. The existing completion operation still enforces its current fence and lease.

The change adds no migration, retry timer or reset-to-ready path. It does not solve a missing external receipt, authenticate an arbitrary supplied completion, or establish whole-disk rollback resistance.

## Actual native verification

The exact five changed Rust files were tested on `desktop`, using Rust 1.96.0 and the repository's own `just test` wrapper:

```text
just test -p codex-hepta-automation --offline --test-threads 2
Summary [100.844s] 122 tests run: 122 passed, 0 skipped
```

The command took 134.996859 seconds, including remaining compilation. Build concurrency was two, incremental compilation was disabled, and debug symbols were disabled. The source manifest contains 10,479 actual inputs and is identical before and after the command. The full receipt and original output are in `passed/`; `passed/source-manifest.json.gz` contains the complete source manifest.

Two new real SQLite regressions cover cold reopening of an expired claim, unchanged retained activation/input, stale-fence refusal, completion with the retained original result, and the refusal matrix for ready/missing/changed-input operations, expired or live foreign fences, lower owner epochs, clock rollback, expired Fleet references, zero TTL and overflow. Existing migration, effect outbox, provider uncertainty and replay tests also ran.

The first command did **not** execute tests: after 432.968340 seconds of first-time dependency compilation, it failed because the sparse checkout lacked the tracked compile input `docs/modules/MODULES.json`. `git sparse-checkout add docs/modules` restored the exact base files; the canonical catalog was verified byte-for-byte against the base Git object. The failed receipt and complete original logs are retained in `first/`. No test, assertion or source gate was removed to obtain the passing run.

After the passing run, `just fix -p codex-hepta-automation --offline` completed in 197.371469 seconds and `just fmt --base 976a066054d7ced46319d8a3d60373b250a46859` in 2.710793 seconds. Both exited zero and changed none of the five tested source hashes. Tests were not rerun after fix/fmt, following AGENTS.md. `finish/receipt.json` and `finish/final.patch.gz` bind the final source.

## Recovery boundary

This is the lease/readback component of a larger Observe/Decide integration. It is not a worker receipt store, a new inference route, a useful-work reward proof, a learning benchmark, or evidence of foundation-model capability. The independent computation ledger and Agentd consumer must preserve the original execution identity and prohibit redispatch of pending work.

The candidate base predates main's terminal-completion acknowledgement replay repair and its physical-worker unknown-outcome fence. A final integration must merge and retain those main changes; replacing main with this branch's tree would be incorrect.

## Original process identities

| Step | Durable job |
|---|---|
| First compile attempt | `1a236cf3db5-e37d-bb` |
| Exact tracked catalog restoration | `1a236d7675b-e37d-fe` |
| Passing full package | `1a236d8a58d-e37d-109` |
| Scoped fix and format | `1a236dc8a8d-e37d-132` |

The original transfer archive was 530,999 bytes with SHA256 `49e59128df0c7b6d542610c6aff77ba4b08cfcc2f2eee4bf19e3831b69c88dcb`. Every transfer chunk was version-pinned and SHA256 checked before the archive and final source identities were independently checked locally.
