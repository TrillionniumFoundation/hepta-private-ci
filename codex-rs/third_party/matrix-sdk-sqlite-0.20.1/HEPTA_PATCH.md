# Matrix SQLite 0.20.1: retained bounded cipher initialization

This directory uses the exact published 0.20.1 archive whose SHA-256 is recorded in
HEPTA-PATCH-PROVENANCE.json and the existing workspace Cargo.lock. All upstream
source, migrations, tests, features and dependencies remain, apart from the
three explicitly listed source edits and one exact original helper module.

The original 814 SQLite 0.19.1 store_cipher.rs is retained byte-for-byte. A process
wide semaphore admits at most four workers. Capacity waiting is cancellable.
A spawned blocking task owns its permit and input until computation ends, even
when its async caller is cancelled. It has no connection, callback or publisher.
The async owner first reads the cipher, awaits the result, and alone issues the
optional export write. Cancellation before the result is received cannot
publish from the worker. A database write already issued through the existing
connection API retains that API's existing cancellation semantics.

The passphrase, key and both high-entropy migration variants preserve the current
0.20.1 branch operations, error values, zeroizing data and production library
calls. No key derivation parameters, cipher formats, rounds or algorithms change.
The current Secret, RuntimeConfig, Synchronous default, connection pragmas,
SQL migrations and all existing test code remain unchanged. The two additional
OpenStoreError variants distinguish permit and worker-join errors, as in 814.

The current normalized Cargo.toml is unchanged: rusqlite 0.41.1 matches the
workspace SQLx libsqlite3-sys 0.39.1 path. The old 0.19.1 manifest compatibility
override is not revived. The upstream standalone Cargo.lock and archive VCS
metadata are recorded but omitted here; root Cargo/Bazel generators must resolve
the actual workspace locks. No generator or native test ran while composing this
source. The existing project Matrix migration, wrong-passphrase, cancellation,
store-close/reopen and original five-second startup cases remain required.
