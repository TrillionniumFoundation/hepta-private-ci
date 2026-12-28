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

## Pinned Bazel and lock regeneration

`.bazelversion` selects Bazel 9.3.0 through the existing Bazelisk setup.
Upstream [change #30693](https://github.com/bazelbuild/bazel/pull/30693)
separates inputs discovered after action execution from the map still read by
asynchronous remote output uploads. The
[9.3.0 implementation](https://github.com/bazelbuild/bazel/blob/9.3.0/src/main/java/com/google/devtools/build/lib/skyframe/ActionExecutionFunction.java)
contains this separation. A Bazel internal error is not a Rust test verdict.

The [9.3.0 release notes](https://github.com/bazelbuild/bazel/releases/tag/9.3.0)
state compatibility with 9.x releases starting at 9.0.1. Moving from 9.0.0 also
crosses the [9.0.1 CcInfo compatibility change](https://github.com/bazelbuild/bazel/releases/tag/9.0.1);
check the actual resolved rulesets instead of assuming the version pin alone
establishes compatibility.

Bazel's lock format changes from 26 in 9.0.0 to 28 in 9.3.0. Use the existing
`just bazel-lock-update` command to regenerate the complete graph, review the
actual lock diff, and run `scripts/check-module-bazel-lock.sh`. Do not edit the
format number by hand. Check a second generation for an unchanged lockfile.
The pin preserves the existing remote cache, target selection, source and merge
identity rules, and platform budgets. Lock generation does not replace the
required build, test, clippy, or dependency-policy checks.
