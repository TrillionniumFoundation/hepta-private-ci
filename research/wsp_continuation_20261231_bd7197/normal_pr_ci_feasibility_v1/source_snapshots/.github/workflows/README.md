# Workflow Strategy

The workflows in this directory are split so that pull requests get fast, review-friendly signal while `main` still gets the full cross-platform verification pass.

## Pull Requests

- `blocking-ci.yml` selects scope at the exact pull request head. Its scoped
  Hepta native tests also run at that source head, so their result does not
  establish that a merge with a later `main` has been tested.
- Full-repository Bazel and Cargo checks use GitHub's synthetic merge checkout.
  Deep Hepta qualifications that require both source and merge identities
  construct a separate merge candidate with `hepta-synthetic-merge`.
- `bazel.yml` is the main pre-merge verification path for Rust code.
  It runs Bazel `test` and Bazel `clippy` on the supported Bazel targets,
  including the generated Rust test binaries needed to lint inline `#[cfg(test)]`
  code.
- `rust-ci.yml` keeps the Cargo-native PR checks intentionally small:
  - Cargo workspace manifest validation
  - `cargo fmt --check`
  - `cargo shear`
  - Rust benchmark smoke tests
  - `tools/argument-comment-lint` package tests when the lint or its workflow wiring changes

Canonical branch policy rejects concrete references matching deprecated branch
patterns, including commands that would recreate an old integration branch.
Completed one-time consolidation workflows are not retained as live automation.

## Post-Merge On `main`

- `bazel.yml` also runs on pushes to `main`.
  This re-verifies the merged Bazel path and helps keep the BuildBuddy caches warm.
- `rust-ci-full.yml` is the full Cargo-native verification workflow.
  It keeps the heavier checks off the PR path while still validating them after merge:
  - the full Cargo `clippy` matrix
  - the full Cargo `nextest` matrix via per-platform archive-backed shards
  - Windows ARM64 nextest archives cross-compiled on Windows x64, then replayed on native Windows ARM64 shards
  - release-profile Cargo builds
  - cross-platform `argument-comment-lint`
  - Linux remote-env tests

## Rule Of Thumb

- If a build/test/clippy check can be expressed in Bazel, prefer putting the PR-time version in `bazel.yml`.
- Keep `rust-ci.yml` fast enough that it usually does not dominate PR latency.
- Reserve `rust-ci-full.yml` for heavyweight Cargo-native coverage that Bazel does not replace yet.
