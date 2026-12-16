# HIA native components

This directory restores 44 checked HIA component sources and their build and
compatibility tests from commit `c51d6b43e34fcad84dede68f4824ed89780e31b4` onto the
current product mainline. Subsequent domain migrations extend that initial set;
`toolchain.json` and `joint_module_roles.json` define the current inventory.
`joint_module_roles.json` records each selected source
blob, hash, entry profile and intended consumer. Existing historical source and
experiment records remain in Git history; their test results are not current
qualification results.

## Build contract

`toolchain.json` pins the exact Hepta compiler revision and the module inventory.
`codex_baseline` identifies the original Rust oracle revision, not the moving
product branch. Of the initial 44 modules, twenty-five use Core v8 and nineteen
use the v9 word memory extension. The v9 extension must remain available when updating the pin.
The supported native link target is currently Linux x86-64 GNU.

```sh
python3 hia/build.py --hepta-root /absolute/path/to/Hepta --output /absolute/path/outside/this/repository/native
```

The normal path builds three native compiler generations (B1, B2, B3), requires
identical compiler bytes, compiles every locked component, and writes namespaced
ELF objects, static archives and source-bound link records. `--seed-only` is an
explicit development mode and cannot satisfy the Cargo native link contract.

Each consumer enables `hia-native` and supplies `CODEX_HIA_NATIVE_LIB_DIR` pointing
to that exact build directory. The shared Cargo helper checks the source, compiler,
archive, target and ABI bindings before linking a captured artifact. It does not
silently use a different compiler or substitute a Rust implementation for a
failed native reply. Rust consumers retain host I/O, allocation and the remaining
product responsibilities during migration.

## Validation and migration

Use the current compiler and current consumer tests to qualify a new tree. The
Python ABI programs under `tests/` support independent native execution and
source-bound original Rust oracles. Some historical-oracle drivers additionally
need their explicitly recorded old Git objects and dependencies. They must not
be counted as current-product acceptance merely because their source is present.

Run affected Rust packages through `just test -p <package>` for both feature
selections. The full release, stateful owners, durable recovery, platform matrix,
installation and legacy retirement remain separate acceptance requirements.
Three components (`utf8_boundaries`, `uuid_matches`, `template_parser`) are
retained only for comparison; their successors own the intended product paths.

The canonical product architecture, domain ownership and development process
remain in `docs/DEVELOPMENT.md` and its existing registries.

The unified validator checks each registered consumer's complete Cargo feature
route to its native link owner. An upper consumer declares its intermediate
packages with `via`; each edge must resolve to the recorded package path and
forward `hia-native`. The final optional bridge must enable the specific module.
A transitive dependency without that feature route does not qualify a consumer.

Linux runtime tests include the existing ignored directory-fsync failure cases.
The validator builds the SHA-bound fixture retained at
`qualification/cell-split-combined-20261209/directory_fsync_fault.c`, verifies its
nine marker-scoped filesystem behaviors, and supplies it only to
`codex-hepta-runtime` test invocations. This source remains an active test input.
Other owners receive no inherited `LD_PRELOAD`; a missing or failed fixture blocks
runtime qualification while independent owner tests continue.


## Descriptor platform component

Pure HIA modules retain their one-member static archives and zero-import object
checks. `platform_components` is a separate inventory for an explicitly bounded
platform adapter. The FD profile contains exactly `adapter.o` and `policy.o`;
the adapter has one internal call to the HIA policy and supplies the read/write
syscall boundary. Both objects, that relocation, source inputs, compiler
generations and captured archive bytes are checked before linking. The ordinary
pure-module helper does not include or admit this platform profile.

The HIA policy owns exact-transfer progress, short transfers, EINTR, EOF,
backpressure, cancellation and explicit resume. The synchronous Rust bridge
keeps the original File and buffer alive, passes the descriptor through unchanged,
and returns errors without a Rust write fallback. The exec-server no-follow
consumer retains path resolution, open flags, regular-file checks, truncation,
scheduling and File ownership. A successful prefix can remain after an error.
This component provides no open, close, seek, fsync or crash recovery.

The unified gate records pure-module and platform-component counts separately,
resolves actual consumer feature routes for both, and runs the FD archive
admission and real syscall tests. The descriptor tests include independent
states, exact offsets and bytes, nonblocking pipes, terminal states, and a
statically linked process under actual kernel EINTR injection. A component build
alone does not qualify its consumer or the forty product domains.

## Cognitive revision domain

The `cognitive_revision` module owns complete draft validation and the pure
revision decision after the existing row query, decode and authorization checks.
The memory owner keeps SQLite transactions, source staging, CAS updates, commits,
leases and recovery. An inconsistent native reply is a distinct boundary error;
it cannot invoke the store-corruption recovery path or release an active owner.

Memory qualification admits its actual compiled inventory before either feature
mode executes. All 313 original test identities must remain present. It executes
every ordinary test and all seven original manual qualification parents, including
the unchanged 1,000-operation reopen and process-replay workloads. Three exact
child helpers run only through their source-bound parents and are reported
separately from passed tests. Additional ordinary tests are included automatically.
The seven parents use a 30-minute qualification watchdog in a memory-only external
nextest configuration; their original child deadlines and product latency checks
remain in force. Both modes run serially with retries disabled and retain their
actual JUnit cases, compiled selection, and bootstrap crash evidence.

## Operations claim decisions

The `operations_claim_transition` module owns five pure decisions used by the
existing `claim_operation` and `claim_next` paths: exact-claim eligibility,
owner-generation selection, attempt-limit and increment checks, full-width
counter increments, and signed lease deadlines. Each decision runs at the
original observation point. The operations owner retains SQLite transactions,
row selection and decoding, clock-frontier checks, authorization, quarantine,
signed SQL bindings, commits, and crash recovery.

The two claim paths retain their distinct generation rules. Exact claims compare
the ledger and outbox generations; next claims advance the selected outbox
generation. The host still checks the durable clock before selecting an exact
candidate, including when the requested operation is absent or the stored row is
malformed. Native evaluation must preserve these error priorities and transaction
outcomes.

The borrowed-buffer protocol uses a 64-byte request and an 80-byte reply. Reply
admission binds the schema, decision kind, all five request words, reserved
bytes, and the decision-specific status shape before the owner uses a result.
A rejected native reply is a boundary error and cannot invoke a Rust decision
fallback.

The raw ABI gate uses the source revision, tree, dependency manifest, and
`Cargo.lock` recorded by the original-claim fixture. Supply that checkout with
`hia/validate.py --operations-original-workspace /absolute/path/to/original`;
the validator verifies its identity before building the reference implementation.
The current consumer lock remains a separate input. The current operations
package and its SQLite boundary cases must also pass through `just test` in
both default and `hia-native` modes; an ABI comparison alone does not qualify
the durable store.
