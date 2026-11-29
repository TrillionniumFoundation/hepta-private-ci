# Matrix SQLite 0.19.1 compatibility candidate

The official archive and upstream license are bound by HEPTA-PATCH-PROVENANCE.json. Only the two rusqlite constraints change from 0.40.2 to exactly 0.41.0, retaining upstream limits, fallible_uint and cache features and disabled default features. This shares the patched libsqlite3-sys 0.39 line with SQLx 0.9.1. The previous 0.39.0 compatibility revision remains identified in the provenance record. At the compatibility import recorded there, all Rust implementation and SQL migration files remained byte-identical to the official crate. That immutable record describes the earlier import; the scheduling adaptation below has its own provenance.

This SDK upgrade performs real storage migrations: crypto state reaches version 19, state reaches version 16, and event cache reaches version 18 with upstream cache resets. Hepta retains the matrix-sdk-0.18 directory as its existing data identity, its human passphrase API, its own authoritative sync cursor/inbox/outbox, and its production five-second startup bound. Old SDK binaries must not reopen stores after migration; this change does not provide reverse migration or claim lossless binary rollback. Recovery requires an independently retained, consistent pre-upgrade store backup.

Native qualification must create encrypted stores and old Olm/Megolm ciphertext with the original 0.18 graph, then reopen through the candidate production API and decrypt with the existing persisted sessions. Same-version restart, matching public keys, a compilation pass, and old branch evidence are insufficient. This is a candidate until those exact-source tests and the unchanged dependency audit pass.

## Cipher scheduling adaptation

The current adaptation starts at parent `515c8c84236525c8799950551eec93cc93ee3ff0` and ports the owned cipher scheduling from `842a49e96d7e6960267913825e01d53d96aab971`. The three affected Rust preimages (utils, lib and error) match that historical repair's parent exactly. The current exact rusqlite 0.41.0 requirement, libsqlite3-sys 0.39.1, vodozemac binding, SQL migrations and existing source-import record remain intact. The two manifests add only Tokio's explicit rt feature.

Cipher computation owns its secret and retained encrypted input inside a blocking task; it does not receive a database handle. The awaiting caller alone can publish a returned export. Cancellation aborts queued work. Work already running may finish; its unclaimed result and owned secret are dropped with the existing zeroization. This does not promise interruption of a running KDF.

The unchanged 200,000-round password derivation and five-second production startup deadline remain required. Checked optimization selects the currently locked matrix-sdk-store-encryption 0.19.1 and sha2 0.11.1, with debug assertions and overflow checks enabled. The historical sha2 0.11.0 selector is not copied onto this graph.

HEPTA-CIPHER-SCHEDULING-PROVENANCE.json binds the current preimages and actual ported source. The historical native owner result is only supporting evidence: the current original restart, four cancellation/result controls, complete owner, durable transport, Clippy, actual lock generation and full platform checks must execute on the new candidate. No current native pass, migrated-store qualification, or complete security-audit pass is implied by source preparation.
