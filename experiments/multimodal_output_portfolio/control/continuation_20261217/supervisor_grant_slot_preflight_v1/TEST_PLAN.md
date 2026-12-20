# Candidate validation plan

Status: NOT RUN by this preparing agent. No Rust/project/SQLite/H/cloud/scientific execution occurred.

Apply the three paths in PATCH.diff only after matching the two old Git blobs in SOURCE_IDENTITIES.json and confirming the new test path is absent at the integration base. Keep unrelated work intact.

## Required repository gates

From codex-rs, ROOT or the original CI should run the repository commands required by AGENTS.md:

```sh
just fmt
just test -p codex-hepta-supervisor
```

Use the existing argument-comment lint and platform CI. No dependency or Bazel lockfile changes are proposed. The crate's codex_rust_crate default source glob includes the new Rust file; it uses no include_str!, include_bytes!, new compile_data, or new fixture resource.

The default test build may exercise the signed API because cfg(test) is part of its existing boundary. This does not attest that the default non-test daemon enables production authority. Any production-authority deployment remains governed by the pre-existing feature and external-verifier configuration.

## Behavioral regressions

- supervisor::tests::signed_grant::signed_upgrade_and_rollback_use_the_owned_slot
  - Valid external signatures, real admitted releases, existing fake process driver.
  - Queued receipt plus fs-backed intent/journal are mutually bound.
  - The signed upgrade reaches Committed; the later signed rollback reaches RolledBack.
  - The current slot is reinserted and the unrelated agent is unchanged.
- supervisor::tests::signed_grant::signed_grant_retains_preflight_rejections_before_intent
  - Fresh fixtures for all six retained pending/lifecycle/runtime state checks.
  - Original error categories; no new intent, journal mutation, control revision or driver action.

A passing result must come from actual Rust/CI output and be bound to the final postimage after any formatting. The static metadata receipt in this package is not a test result. The separate post-dispatch daemon error-classification gap in REVIEW_ZH.md remains open.
