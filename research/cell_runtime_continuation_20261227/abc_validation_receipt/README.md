# A/B/C runtime validation receipt

The standard scoped gate executed **457 tests: 457 passed, 0 failed, 0 timed out**.
Seven additional cases were excluded as ignored. They are listed below and are not
counted as passing. No production service or provider qualification was enabled.

## Source commits

- `9290f777c1b55c484fccc114a8ce4a20123f2aa0`: complete plasticity readiness, 218 changed lines.
- `547781d223fd01745a50150b3194d93d8c61f81f`: exact read-only historical Credit recovery, 308 changed lines.
- `cf5e5ec78ca661461b5910300bec9f6b0623e356`: same-sink Credit runtime and current-use coverage, 377 changed lines.
- Base: `a09f6a410113eea200c5d4651d1c61d8dc7e0fea`.

## Validation and complete evidence

`FINAL_RECEIPT.json` records commands, durable job IDs, exit codes, source byte
hashes and the original absolute raw-log paths. Each `.log.gz` contains the
complete original stdout or stderr byte stream, including zero-length streams.
The recorded SHA256 hashes apply to the decompressed original bytes.

The successful test command was:

```sh
TMPDIR=/private/tmp/hpr-f83 CARGO_BUILD_JOBS=4 just test -p codex-hepta-learning-ledger -p codex-hepta-agentd
```

The run used Rust 1.96, the repository local nextest profile and its original
timeouts/retry rules. The CLI required by existing process integrations was built
with `cargo build -p codex-cli --bin codex`. The sparse checkout included the
existing `docs/modules/MODULES.json` compile-time resource.

`just fix -p codex-hepta-learning-ledger -p codex-hepta-agentd`, `just fmt` and
both Git whitespace checks succeeded. Clippy's two automatic edits to the
unrelated compaction file were inspected and reverted. Tests were not rerun after
fix/format.

`standard-tests.junit.xml.gz` retains the original run UUID and the 457 executed
cases. Its `skipped=0` describes this executed-case report, not the seven cases
excluded before execution. `nextest-list.json.gz` is an actual listing using the
same graph-free workspace metadata strategy as `scripts/run-nextest.py`; listing
does not execute tests. All seven excluded cases are marked ignored in it.

## Ignored cases

| Case | Existing reason |
| --- | --- |
| `codex-hepta-agentd::cognitive_product_e2e::real_agentd_external_gpt53_spark_read_only_smoke` | Explicit external provider smoke; requires HEPTA_EXTERNAL_CODEX_AUTH_JSON. |
| `codex-hepta-agentd::cognitive_product_e2e::real_agentd_loopback_provider_read_only_smoke` | Explicit loopback provider smoke; requires HEPTA_LOCAL_PROVIDER_BASE_URL and HEPTA_LOCAL_PROVIDER_MODEL. |
| `codex-hepta-agentd::cognitive_product_e2e::real_agentd_remember_recall_correct_and_forget_revalidate_physical_sends` | Requires qualification-cognitive-write; the default local binary keeps remember/correct/forget disabled. |
| `codex-hepta-agentd::cognitive_product_e2e::two_real_agentd_app_servers_never_cross_recall` | Requires qualification-cognitive-write; cognitive writes remain disabled in the default local binary. |
| `codex-hepta-agentd::optional_module_restart::optional_module_process_entrypoint` | Subprocess entrypoint invoked with exact arguments by its parent regression; not a standalone test. |
| `codex-hepta-agentd::terminal_cell_owner::durable_owner_history_and_concurrent_training_profile` | Explicit local-host history/concurrent training measurement; not a product SLO. |
| `codex-hepta-learning-ledger::production::tests::growth::signed_product_history_curve_append_lookup_reopen_and_exact_retry` | Explicit target-host signed writer growth measurement, invoked with --ignored. |

## Source binding and limits

The receipt binds the 14 changed source byte streams to the fixed base commit.
This binding was reconstructed **after** the gate by reversing the captured,
reviewed format-only diff in a temporary Git index. It is not a claim of a
pre-recorded execution snapshot. `post-test-format-only.patch.gz` retains that
exact diff. A complete temporary `git write-tree` was unavailable in the partial
clone, so no reconstructed full Git tree is claimed.

Binding manifest SHA256:
`2f16b5bdfd2fbe09739986d20044a214739ce9caa092f911771451d51963bacc`.

The first test attempt failed at compilation because the sparse compile-time
catalog was absent. The second ran 457 tests with 440 passed, 16 failed, one timeout
and seven ignored. The failures exposed macOS temporary-path constraints and an
unbuilt CLI; the existing supervisor test also hit its 60-second limit. After
materializing the catalog, building the real CLI and using a short canonical
temporary directory, the unchanged scoped gate passed. The supervisor test
completed in 27.517 seconds. Prior failures and their durable job IDs remain in
the receipt.

The new tests cover actual owner readiness, original historical authority,
independent witness preservation, concurrent exact Credit retry, dropped replies,
expired evidence and the existing training/publication/load/current-use pipeline.
Qualification keys remain synthetic. This is not evidence that ordinary provider
ingress, independent evaluation, FinalUse adoption or a foundation model has been
completed. Shared plasticity-owner work is tracked separately and is not included
in this evidence commit.
