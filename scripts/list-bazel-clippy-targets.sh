#!/usr/bin/env bash

set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${repo_root}"

windows_cross_compile=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --windows-cross-compile)
      windows_cross_compile=1
      shift
      ;;
    *)
      echo "Usage: $0 [--windows-cross-compile]" >&2
      exit 1
      ;;
  esac
done

# Resolve the dynamic targets before printing anything so callers do not
# continue with a partial list if `bazel query` fails. Target discovery is
# local on all platforms.
manual_rust_test_targets="$(
  ./.github/scripts/run-bazel-query-ci.sh \
    --output=label \
    -- 'kind("rust_test rule", attr(tags, "manual", //codex-rs/... except //codex-rs/v8-poc/...))'
)"
# Native Windows query output may use CRLF. Normalize only a trailing CR
# before applying the existing anchored suffix and exact-label filters.
manual_rust_test_targets="$(printf '%s\n' "${manual_rust_test_targets}" | sed $'s/\r$//')"
if [[ "${RUNNER_OS:-}" == "Windows" && $windows_cross_compile -eq 1 ]]; then
  # Cross builds use the cross test binaries, not the native sharded helpers.
  manual_rust_test_targets="$(printf '%s\n' "${manual_rust_test_targets}" | grep -v -- '-test-bin$' || true)"
else
  # Native builds, including Windows MSVC, lint the native test binaries.
  # Query runs before platform analysis, so remove the cross-only helpers.
  manual_rust_test_targets="$(printf '%s\n' "${manual_rust_test_targets}" | grep -v -- '-windows-cross-bin$' || true)"
fi

if [[ "${RUNNER_OS:-}" == "Windows" ]]; then
  # Expanding a manual label turns Bazel's platform skip into an analysis
  # error. These qualification tests require Unix process or filesystem APIs
  # and declare Linux/macOS compatibility in hepta-agentd/BUILD.bazel.
  manual_rust_test_targets="$(
    printf '%s\n' "${manual_rust_test_targets}" |
      grep -Fxv \
        -e "//codex-rs/hepta-agentd:hepta-agentd-cognitive-product-qualification-test-bin" \
        -e "//codex-rs/hepta-agentd:hepta-agentd-grant-capacity-qualification-test-bin" || true
  )"
fi

# These owners require an explicit GNU native-tool registration; Retrieval also
# requires audit sources. General Clippy still discovers their ordinary tests.
manual_rust_test_targets="$(
  printf '%s\n' "${manual_rust_test_targets}" |
    grep -Fxv \
      -e "//codex-rs/arg0:arg0-hia-gnu-owner-tests" \
      -e "//codex-rs/hepta-memory-retrieval:hepta-memory-retrieval-hia-gnu-owner-tests-bin" || true
)"

# Explicit incompatible targets fail Bazel analysis on non-Linux hosts. Keep
# both opt-in qualification targets in Linux lint, including local Linux runs.
if [[ "${RUNNER_OS:-$(uname -s)}" != "Linux" ]]; then
  manual_rust_test_targets="$(
    printf '%s\n' "${manual_rust_test_targets}" |
      grep -Fxv \
        -e "//codex-rs/hepta-matrix-sdk:hepta-matrix-sdk-crypto-migration-qualification-test" \
        -e "//codex-rs/hepta-matrix-sdk:hepta-matrix-sdk-synapse-qualification-test" || true
  )"
fi

printf '%s\n' \
  "//codex-rs/..." \
  "-//codex-rs/v8-poc:all"

# `--config=clippy` on the `workspace_root_test` wrappers does not lint the
# underlying `rust_test` binaries. Add the internal manual `*-unit-tests-bin`
# targets explicitly so inline `#[cfg(test)]` code is linted like
# `cargo clippy --tests`.
printf '%s\n' "${manual_rust_test_targets}"
