# Matrix SQLite 0.20.1 retained local integration

The starting source is the published matrix-sdk-sqlite 0.20.1 crate, SHA-256
2e32264bbf75d12a27f0011356c4704ee20d532d49723ccd0ff0d5cb64c667e8.
The release already uses rusqlite 0.41.1. The workspace libsqlite3-sys 0.39.1 pin
and SQLx patch remain unchanged.

The previously reviewed local store_cipher.rs is retained byte for byte.
Store initialization acquires the existing four-worker permit before spawning
blocking key derivation. The worker owns the permit through completion.
Database reads and publication remain in the async owner; cancellation cannot
publish a new cipher from the blocking worker. Original passphrase and
high-entropy key paths, zeroization and tests retain their prior behavior.
This integration adds the async delegating method, private module and two
existing task/permit error variants to the published source.

BUILD.bazel and the Apache-2.0 LICENSE are retained from the previous vendor.
The migration glob includes the published 0.20.1 SQL migrations. No runtime
data path, default features, fixture assertion or timeout is changed here.
This preparation does not claim build, test or migration success.
