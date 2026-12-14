# CellSplit migration admission: actual Rust regression evidence

Original local two-file candidate commit: `b86005814cf22f22b84d254f4a8640aa3c180e20`.
`commit.json` records its parent, exact changed paths and final byte identities.
Cherry-picking this commit does not include the parent's earlier Python change.

## Change and scope

The existing `CellSplitMigrationOwnerV1::migrate` in main
`e76b324a27d8fdb4a3aeddbf2794123c860c48d5` ran its general failure cleanup even
when the call failed admission. A rejected call on an already committed owner
could therefore persist a `Migrating` envelope with the predecessor writer
fence, while its in-memory phase remained `Committed`. Cold reopen then
quarantined a previously committed migration.

The fix moves the existing quarantine, phase, predecessor/candidate generation
and exact-snapshot checks before the closure whose failure handler persists a
migration failure. It changes no child callback, successful publication,
rollback, `InjectedCrash` or durability-unknown handling. It adds no dependency
or production receipt shim.

The regression uses real temporary persistent journals in all six phases:
`Committed`, `RolledBack`, `Empty`, `Prepared`, `Migrating`, and `Quarantined`.
It checks three invalid argument combinations per phase, plus exact repeated
requests in the five non-Prepared phases: 23 rejected calls. Every rejected call
must preserve the complete exposed state, phase, writer fence, journal head and
file bytes. It then checks the expected cold-reopen phase and retained state.

## Actual execution

All Rust execution used an isolated exact-main checkout on the existing
HeptaRuntime Linux host `ai395`. The local editing checkout is based on the same
main plus the earlier unrelated Python oracle commit; that Python file is not
part of the Rust test input or this two-file fix.

| Stage | Actual outcome |
|---|---|
| First normal `just test` attempt | Build stopped before tests: compiler `/tmp` disk quota exceeded; exit 101. Retained as `red.json` / `red.stderr`, not counted as a failing regression. |
| Same regression with a task-owned `TMPDIR` | Test compiled and ran. One test failed, 36 skipped; exit 100. Nextest's local policy retried the failing test. Both attempts report the Committed journal mismatch. |
| Same regression after the production fix | One test passed, 36 skipped; exit 0. All 23 rejected calls and six reopen checks completed. |
| All runtime library tests | 33 passed, 4 ignored/skipped; exit 0. |
| Existing directory-fsync EIO qualification | Four ignored tests explicitly selected, all four passed; exit 0. |
| Final `just fmt` | Exit 0. Production file unchanged; test formatting changed only. No tests rerun afterward, following `AGENTS.md`. |

There are **37 distinct passing runtime library tests** across the ordinary and
explicit fault selections; the separately executed new regression is already
one of the 33 and is not counted twice. This is not a full-workspace,
cross-platform, deployed Cell system or RSI verification.

The fault qualifier compiled the existing
`qualification/cell-split-combined-20261209/directory_fsync_fault.c` unchanged.
It causes actual directory `fsync` calls in marked test directories to return
EIO, and the Rust tests require the observation marker. The four checks cover
create/reopen, preparation, commit and directory ancestry. The ordinary suite
also includes `CrashAfterPrepare`, rollback and stale-writer cases.

## Toolchain and commands

Verified tools:

- `rustc 1.96.0 (ac68faa20 2026-05-25)`
- `cargo 1.96.0 (30a34c682 2026-05-25)`
- `rustfmt 1.9.0-stable (ac68faa20c 2026-05-25)`
- `cargo-nextest 0.9.151 (6b3f99457 2026-11-02)`
- `just 1.40.0`, SHA-256 `3fae4508b25e85bec16c2985bb76f731d35b103434c5bf264af0fa2ab07e889a`

The exact argument vectors, working directories, explicit environment additions,
exit codes and wall times are in each phase's JSON receipt. No credentials or
general environment dump were retained. The normal commands, from `codex-rs`,
were:

```bash
just test -p codex-hepta-runtime --lib rejected_migration_preserves_durable_state_in_every_phase
just test -p codex-hepta-runtime --lib --test-threads 2
```

For the existing Linux fault qualifier:

```bash
cc -shared -fPIC -O2 -Wall -Wextra -Werror directory_fsync_fault.c -o directory_fsync_fault.so
LD_PRELOAD=/absolute/task/path/directory_fsync_fault.so \
  just test --locked -p codex-hepta-runtime --lib \
  -E 'test(cell_split::tests::audit_directory_sync_error_)' \
  --run-ignored only --test-threads 1
just fmt
```

The red/green commands used Rust 1.96.0 explicitly, four Cargo build jobs,
`CARGO_INCREMENTAL=0`, and test/dev debug symbols disabled. The second red and
all later executions used their own task directory as `TMPDIR`; no other
user's files or system temporary files were deleted.

## Source and result identity

| Artifact | SHA-256 |
|---|---|
| Production source before fix | `28f300b88fa61ee0bf24f459c91c5b9912e08e8455ae6f5e90760bed744614f5` |
| Production source tested after fix and after format | `ece03ccdc087214e50b72575c7fa16b4d3de12833970af94fc89f21a7c0c497d` |
| Regression source used for red and green tests | `1dc16a6c71fa288d5d4a8899cd9ee0447b9afcc9f6fb8ece22755078c88312cc` |
| Regression source after final format | `4c32cd919ef2d893d9d52c80967faa70a91d204dd7ca809ba04b28564d8a5621` |
| Retained final compiled test binary before format | `2896b43ec23a1c5ba09941990910ca462032d39b19bc2fc6b4de12544cc6b0de` |
| Complete red log | `b04d7a958e26ae866fb0add80e9a32aa1978c768fd55079525912073331fb7a0` |
| Transferred evidence archive | `4976b8581c131e07eb03cf6ba377874481762bac531191ead8b710a30180c894` |

`evidence.zip` retains the 27 exact transferred files plus its manifest; expand
it in a separate directory to inspect the complete logs and formatted sources.
`manifest.json` records those files, including full logs, phase
receipts, patches and final formatted sources. Each byte count and digest was
checked after transfer. `format-only.diff.gz` (decompress to the original diff) separately records the formatting
delta; the production source's tested and final bytes are identical.

Runtime job identities are recorded in the manifest. The red assertion is:

> rejected migration changed the Committed owner or its durable journal

The e76 control-plane error enum does not have a `PublicationUncertain` variant.
Here `JournalDurabilityUnknown` sets the owner to `Quarantined` before mapping
to the existing callback error. This fix and the executed fault tests preserve
that actual behavior; they do not claim verification of a newer typed variant
or activation of the default Agentd Cell pipeline.
