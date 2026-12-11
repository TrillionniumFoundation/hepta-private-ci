#!/usr/bin/env bash

set -euo pipefail

bazel_lint_args=("$@")
bazel_lint_request_args=("$@")
bazel_wrapper_args=()
if [[ "${RUNNER_OS:-}" == "Windows" ]]; then
  # Older callers passed the generic local Windows platform explicitly. That
  # platform selects gnullvm for host-loaded proc macros and overrides the
  # coherent native MSVC platform below. Drop only that obsolete spelling;
  # every other explicit caller platform remains authoritative.
  sanitized_bazel_lint_args=()
  has_target_platform=0
  for arg in "${bazel_lint_args[@]}"; do
    if [[ "$arg" == "--platforms=//:local_windows" ]]; then
      continue
    fi
    if [[ "$arg" == "--platforms" || "$arg" == --platforms=* ]]; then
      has_target_platform=1
    fi
    sanitized_bazel_lint_args+=("$arg")
  done
  bazel_lint_args=("${sanitized_bazel_lint_args[@]}")
  if [[ $has_target_platform -eq 0 ]]; then
    bazel_lint_args+=("--platforms=//:windows_x86_64_msvc")
  fi

  # Some Rust top-level targets are still intentionally incompatible with the
  # local Windows exec platform. Skip those explicit targets so the native
  # lint aspect can run across the compatible crate graph instead of failing the
  # whole build after analysis.
  bazel_lint_args+=("--skip_incompatible_explicit_targets")
  # The nightly lint bootstrap resolves Windows executables. Keep their
  # execution, proc macros and target libraries on the native MSVC lane used
  # by Clippy and release builds, including when BuildBuddy caching is keyed.
  bazel_wrapper_args+=("--windows-msvc-host-platform")
fi

read_query_labels() {
  local query="$1"
  local query_stdout
  local query_stderr
  query_stdout="$(mktemp)"
  query_stderr="$(mktemp)"

  if ! ./.github/scripts/run-bazel-query-ci.sh \
    --keep_going \
    --output=label \
    -- "$query" >"$query_stdout" 2>"$query_stderr"; then
    cat "$query_stderr" >&2
    rm -f "$query_stdout" "$query_stderr"
    exit 1
  fi

  cat "$query_stdout"
  rm -f "$query_stdout" "$query_stderr"
}

final_build_targets=(//codex-rs/...)
if [[ "${RUNNER_OS:-}" == "Windows" ]]; then
  # Bazel's local Windows platform currently lacks a default test toolchain for
  # `rust_test`, so target the concrete Rust crate rules directly. The lint
  # aspect still walks their crate graph, which preserves incremental reuse for
  # non-test code while avoiding non-Rust wrapper targets such as platform_data.
  final_build_targets=()
  while IFS= read -r label; do
    # Native Windows query stdout uses CRLF. read removes LF; remove only
    # that record's single trailing CR, preserving the label itself.
    label="${label%$'\r'}"
    [[ -n "$label" ]] || continue
    final_build_targets+=("$label")
  done < <(read_query_labels 'kind("rust_library rule", //codex-rs/...) union kind("rust_binary rule", //codex-rs/...) union kind("rust_proc_macro rule", //codex-rs/...)')

  if [[ ${#final_build_targets[@]} -eq 0 ]]; then
    echo "Failed to discover Windows Bazel lint targets." >&2
    exit 1
  fi
fi

run_lint_build() {
  ./.github/scripts/run-bazel-ci.sh \
    "${bazel_wrapper_args[@]}" \
    -- \
    build \
    "${bazel_lint_args[@]}" \
    -- \
    "${final_build_targets[@]}"
}

# Only this repository's default Windows lint caller owns the native fallback.
# Explicit caller platforms, remote policies, and unknown configs stay strict.
allow_native_fallback=0
if [[ "${RUNNER_OS:-}" == "Windows" &&
      "${GITHUB_ACTIONS:-}" == "true" &&
      "${GITHUB_REPOSITORY:-}" == "TrillionniumFoundation/hepta-private-ci" &&
      -n "${BUILDBUDDY_API_KEY:-}" ]]; then
  allow_native_fallback=1
  has_lint_config=0
  # Inspect caller input before adding the native MSVC default platform.
  for arg in "${bazel_lint_request_args[@]}"; do
    case "$arg" in
      --config=argument-comment-lint) has_lint_config=1 ;;
      --platforms=//:local_windows | --keep_going | --skip_incompatible_explicit_targets | --build_metadata=*) ;;
      *) allow_native_fallback=0 ;;
    esac
  done
  if [[ $has_lint_config -eq 0 ]]; then
    allow_native_fallback=0
  fi
fi

if [[ $allow_native_fallback -eq 0 ]]; then
  run_lint_build
  exit $?
fi

bazel_lint_console_log="$(mktemp)"
trap 'rm -f "$bazel_lint_console_log"' EXIT
set +e
run_lint_build 2>&1 | tee "$bazel_lint_console_log"
lint_pipeline_status=("${PIPESTATUS[@]}")
set -e
if [[ ${lint_pipeline_status[1]} -ne 0 ]]; then
  exit "${lint_pipeline_status[1]}"
fi
bazel_lint_status="${lint_pipeline_status[0]}"

# This is a capability-negotiation failure before compilation, not a
# general exit-2 retry. Preserve mixed compiler/test failures as failures too.
if [[ $bazel_lint_status -eq 2 ]] &&
   grep -Eq 'RemoteExecutionCapabilitiesException: .*UNAVAILABLE: .*https://buildbuddy[.]io/contact' "$bazel_lint_console_log" &&
   ! grep -Eq '(^|[[:space:]])error(\[[^]]+\])?:|^(FAIL|TIMEOUT):|^ERROR: .* (Compiling|Linking|Testing|Running).*failed' "$bazel_lint_console_log"; then
  echo "::warning::BuildBuddy capabilities unavailable; running the complete Windows lint build locally once."
  # Bazel already tried its native-cache fallbacks inside the first process.
  # Only this residual capabilities failure rebuilds the same native MSVC
  # invocation once without optional cache, downloader, or reporting endpoints.
  BUILDBUDDY_API_KEY="" run_lint_build
  exit $?
fi

exit "$bazel_lint_status"
