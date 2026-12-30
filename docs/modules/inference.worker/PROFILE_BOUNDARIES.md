# inference.worker profile boundaries

This module has three public capability classes. They are intentionally not interchangeable.

| Profile | Public state | Default product surface | Execution-evidence ceiling |
|---|---|---:|---|
| `HostedAppServerWorker` | production-candidate source | yes | May supply repository composition evidence after exact final-use authorization and terminal observation; it is not deployment, real-provider or release approval. |
| `LocalModelWorker` | experimental / non-production | no; requires `experimental-local-model` | Source includes signed grants, aggregate resource control and durable recovery; this profile still cannot supply product execution evidence without the separately required target-hardware qualification. |
| `LegacyReceiptBoundary` | validation-only | yes | Validates an already-observed request/lease/reservation tuple. It never proves that a provider, model, weight set or device ran. |

`codex_hepta_infer_worker_host::profiles` is the source-level closed-world declaration. `CURRENT_STATUS.json` is a tracked template; the qualification workflow generates an exact-candidate status receipt bound to the tested commit, tree and source blobs. A tracked template must never be cited as a passing run.

## Product caller rule

The three-profile declaration governs the public worker profiles above. The current public `model_worker` module is a separate resource-accounted owner used by the real shared encoder path; its presence is not a fake-driver exception or promotion of `LocalModelWorker`. The numerical `memory_cell_driver` remains restricted to tests or the explicit `legacy-local-model-boundary` feature. Product callers must retain the current grant, device lease, generation, quota and final-use checks. They must not translate a fake driver result or a legacy validation receipt into provider-execution evidence. Test and qualification harnesses may enable the experimental feature only when their evidence is explicitly labelled non-production.

## Promotion rule

Changing any profile maturity requires all of the following in one candidate:

1. source and contract changes;
2. closed-world profile and implementation-map updates;
3. exact-head and deterministic merge-candidate receipts on Linux and macOS;
4. target-host evidence for every claimed physical resource or provider boundary;
5. independent acceptance outside the component that generated the evidence.

Until those gates exist, source presence and unit tests do not promote a profile.

## Recovery and history boundaries

The current recovery CLI verifies the four-authority historical execution bundle and a fresh signed terminal receipt or a fresh two-person, revision-bound retirement approval. It persists the complete signed inputs through `RecoveryEvidenceStore` before submitting the original actor command. Archive failure blocks that submission; an accepted command's timeout remains uncertain and never licenses another provider effect. An exact fresh retry may observe the same committed record, without a second journal event or resource release.

Current history keeps complete records and immutable identity. Compaction does not restore the old terminal-pruning/Bloom-index policy. Retired temporary patch carriers and branch-specific automatic commit/push workflows remain absent.
