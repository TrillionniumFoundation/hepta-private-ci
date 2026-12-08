# Execution and evidence contract

Use a fresh interpreter with the sealed source root as its import root and run module `experiments.multimodal_output_portfolio.joint_hepta_20261029.temporal_fitting_run_v1`. Every command supplies `--source-manifest`, `--source-sha256`, `--inputs`, `--protocol` and `--output`. The new manifest is `TEMPORAL_SOURCE_MANIFEST.json`; the inherited `SOURCE_MANIFEST.json` remains byte-exact. Preserve JSON file bytes and large integer seeds during transport.

| Mode | Additional inputs | Terminal artifact |
|---|---|---|
| qualification-tests | None | TESTS.json |
| qualification-ancestor | --ancestor-index 0..3 | ANCESTOR.json |
| qualification-collect | --collection and its --collection-sha256 | QUALIFIED.json |
| train | qualification/pin, run-index, start-update, stop-update | CHUNK.json |
| registry | qualification/pin, complete training collection/pin | REGISTRY.json |
| evaluate | qualification/pin, registry/pin, model-index, horizon 1 or 3, source-block 0..3 | COHORT.json |
| collect | qualification/pin, registry/pin, complete evaluation collection/pin | RESULTS.json and ANALYSIS.json |

All modes use a new output directory, except `registry`, whose output argument is a new JSON file path in an existing directory. `protocol_sha256` is the canonical plan payload; `protocol_file_sha256` is the actual formatted file's byte hash.

Qualification collection schema is `hepta.temporal-proper-kernel-study.v1.qualification-collection`, containing source/canonical-protocol pins, `tests:{directory,result_sha256}`, and four `ancestors:{ancestor,directory,result_sha256}` in original ancestor order. All five complete pinned trees must pass before qualification is issued. Components and actual ancestor cohorts have separate execution denominators.

Training uses half-open update ranges of at most 24. At start 0, the original ancestor is downloaded and file/tensor verified. Optional `--ancestor-root` reuses a private copy with the same checks. At positive start, `--predecessor`, `--predecessor-sha256` and `--resume-checkpoint` must identify the exact previous completed CHUNK and its final checkpoint. Scientific state and bindings are checked before the next whole update. A failed or partial prefix is not a normal continuation point.

The training collection schema is `hepta.temporal-proper-kernel-study.v1.training-collection`, with source, canonical protocol, protocol-file and qualification pins, and `runs` in plan order. Each run is `{run_id,chunks:[{directory,chunk_sha256},...]}`, with exact contiguous order. Registry collection reads all checkpoint bytes with weights_only, validates all 24 complete chains and eight H1 prefix comparisons, and fixes 28 endpoints. It instantiates no model or optimizer.

Evaluation uses all 28 registered models, both horizons and four source blocks. Optional `--model-checkpoint` transports a byte-identical private copy of the registry checkpoint; it cannot substitute another state. Each complete cohort retains actual media, readbacks, targets, per-particle arrays and transition receipts.

The evaluation collection schema is `hepta.temporal-proper-kernel-study.v1.evaluation-collection`, with all source/protocol/qualification/registry pins and 224 `cohorts` in model, horizon (1,3), block order. Each is `{model_id,horizon,source_block,directory,result_sha256}`. Full inventory and actual media verification precede statistics. `ROWS.json` has both a formatted-file byte hash and a canonical row-list hash. No neural request, autograd or optimizer work occurs during collection/analysis.

The runtime must enforce the 600-second cap and 240 MiB/32-artifact retention limits. Source compression or transport partitioning can change without changing source content. Checkpoint handoff and pure evaluation shards preserve the complete scientific population. The unique canonical job must be reconciled on transport uncertainty; scientific work is not automatically repeated.
