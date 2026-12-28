# Frozen native scope and corrections

The native source was an independent copy of the qualified critical-lifecycle baseline. The original shared runner lock was opened without replacement and checked as device 2050 / inode 55876396. All runs used Rust 1.96.0, the existing cache, two Cargo jobs, no incremental compilation, and no development debug information.

The intended unit scope covers policy/provider agreement, private independent homes, alias/link/file-mode rejection, directory/account replacement, normal pinned-account reload, and the typed RPC admission matrix. The integration scope runs the ordinary runtime scenario and the explicit borrowed-store scenario through actual Fleet, Supervisor, Agentd, AppServer and NativeAppServerTurnDriver with a local provider fixture.

Commands used:

```text
just test --locked --offline -p codex-app-server --lib -E 'test(borrowed_provider_auth_)' --test-threads 2 --retries 0
just test --locked --offline -p codex-app-server --lib -E 'test(borrowed_provider_auth_blocks_mutation_and_token_export_but_allows_refresh_metadata)' --test-threads 2 --retries 0
just test --locked --offline -p codex-hepta-agentd --test runtime_codex_product_e2e --test-threads 2 --retries 0
just fix -p codex-app-server --locked --offline --lib
just fix -p codex-hepta-agentd --locked --offline --lib --bin codex-hepta-agentd --test runtime_codex_product_e2e
just fmt --base HEAD
```

The first command's exact failures and five successes are preserved, followed by a targeted correction for only the remaining malformed fixture. No successful provider scenario was repeated to hide a result. The request shape correction allowing Some([]) was made before successful unit/integration qualification; any nonempty environment override remains rejected.

Review found an API-key reload replacement risk in an earlier untested draft, so this first capability was narrowed to ordinary ChatGPT before qualification. Review also found that environment selection and runtime workspace roots needed explicit admission checks; these were added. The native driver's actual explicit-empty environment payload was then checked against the current source semantics and covered in the typed tests and actual integration.

Clippy's old thread timestamp shorthand changes, an old unused test import, and two existing Agentd lint edits were archived and restored. The only retained final difference from the tested candidate is removal of an unnecessary reference in the integration test call. The repository instruction not to repeat tests after fix/fmt was followed. No dependency changed in this Auth stage.

The tests' mock tokens and test-only signed inference grant establish local protocol behavior. They cannot be promoted into production account or learning authority.
