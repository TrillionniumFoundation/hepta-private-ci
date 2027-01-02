# Historical bounded Core compile-cache producer

Source commit: 5449c700023295a45e8d04dbecdbe911d8df0a70
Source branch: test/hepta-normal-core-cache-20261103

The original workflow is preserved byte for byte outside GitHub's active workflow directory. Its sole original parent 32401b2aff9b3cd976ccb10d928595c3b9d3568d is already reachable from integration base c82644c7f94f63512cb3123c2a3565181d7e90e5.

GNU and musl use the immutable original source, complete Git/tree/lock bindings, a private Bazel output base and a maximum 48-minute build phase inside the original 60-minute job.

Only a complete original build BEP, target/configuration, successful exit and ELF identity can qualify a build. This producer never runs the native Core tests.

The isolated server must stop before ac/cas regular files are packed. File identity is checked before and after reads; byte/count/disk/time bounds, full member rehash and gzip-trailer validation protect the data handoff.

Partial compile data and uploaded bytes remain separate from build or native test success.

This consolidation retains the complete original history and inactive source. The authored checks and pinned historical artifacts are not current execution evidence. MANIFEST.json records the original Git and byte identities and the completed source review.
