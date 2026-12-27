# Generator context-binding validation

## Delivery

The two production paths in `FINAL_VALIDATION.json` are already applied to the main working tree. The patch changes six production guard lines, adds a four-line test-module declaration, and adds six behavioral regression tests in a 168-line sibling file. No commit or push was performed by this subagent.

## Fresh results

- `red-isolated-scoped.json` and its JUnit/logs: original production behavior plus the new test module; 6 selected tests, exactly 3 expected context-mismatch failures and 3 passes. The other 80 crate tests were not selected by the explicit filter.
- `green-isolated.json` and its JUnit/logs: fixed complete crate; 86 passed, no failures/errors/skips. Actual command: `just test -p codex-hepta-plasticity --locked --retries 0`.
- `format.json`: real repository `just fmt` succeeded. Both QA files remained byte-identical. Final source bytes equal tested bytes; tests were not rerun after formatting.
- `diff-check.*.log`: `git diff --check` succeeded.

The source is pinned to main `0de78184cdf6892155b0ca6e9b15789409c3c99c`; the reviewed patch comes from `cell-system-20261226-3aaa@42a5717d4c79f04160998724c8efb3b3eb366475`.

## Scope and preserved failures

`red-normal-workspace.*` retains the standard checkout invocation that failed before tests because the unrelated crossterm Git patch was absent from the offline cache. This was an environment/dependency failure, not the expected red regression.

The successful regression used 80 byte-checked files from the actual hepta-plasticity/hepta-types crates in `isolated/`. The ten vendored official registry archives all match the production Cargo.lock checksums and versions. There are no stub implementations or altered dependency source files. The harness keeps the original workspace package settings, sha2 dependency declaration, lints, profiles, justfile, just shell adapter and nextest runner. Only unreferenced workspace members and unrelated patches are removed from the isolated manifest; production Cargo manifests and lockfile are untouched.

`red-isolated.*` retains a first harness configuration rejection caused by nextest override filters naming crates absent from the isolated workspace. `NEXTEST_SCOPE.json` records the subsequent harness-only removal of those irrelevant groups. Original default/local profiles and JUnit settings remain. No tests belonging to hepta-plasticity were disabled to obtain the green result.

This is a fresh full test of the selected crate under the recorded dependency graph, not a claim that all repository packages or platforms pass.

## Reproduction

In an ordinary dependency-complete checkout, run from `codex-rs`:

```sh
just test -p codex-hepta-plasticity --locked --retries 0
```

To demonstrate the original defect, use an isolated checkout of the pinned main, add only the test-module declaration and the new test file, and run:

```sh
just test -p codex-hepta-plasticity -E 'test(generator_v3::context_tests::)' --retries 0
```

The expected failures are the three tests beginning `empty_signals_reject_another_policy_`. Restore the six guards and run the complete crate. The stored source snapshots and `CONTEXT_BINDING_MAIN.patch` identify the exact before/after bytes. `run_stage.py` records the actual local harness command, environment selection, stdout/stderr, source identities and fresh JUnit rather than assuming execution succeeded.

Keep the official dependency cache and compiled target out of Git. Retain the small receipts, source snapshots, patch, runner, manifests, logs and JUnit as evidence if this directory is incorporated into the repository research record.
