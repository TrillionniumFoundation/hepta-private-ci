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

runner_os="${RUNNER_OS:-}"
if [[ -z "${runner_os}" ]]; then
  case "$(uname -s)" in
    Linux) runner_os=Linux ;;
    Darwin) runner_os=macOS ;;
    MINGW*|MSYS*|CYGWIN*) runner_os=Windows ;;
    *) echo "Unsupported host platform for Bazel clippy target selection" >&2; exit 1 ;;
  esac
fi
case "${runner_os}" in
  Linux|macOS|Windows) ;;
  *) echo "Unsupported RUNNER_OS: ${runner_os}" >&2; exit 1 ;;
esac
if [[ $windows_cross_compile -eq 1 && "${runner_os}" != "Windows" ]]; then
  echo "--windows-cross-compile requires a Windows runner" >&2
  exit 1
fi

configured_runner_os="${RUNNER_OS:-}"
if [[ -z "${configured_runner_os}" && $windows_cross_compile -eq 1 ]]; then
  configured_runner_os="${runner_os}"
fi

# Reuse the build wrapper's target, host/exec, cache, and credential policy.
# Configured discovery is required: loading-only query also returns helpers
# whose target_compatible_with rejects the platform used by the Clippy build.
query_wrapper_args=(--configured-query)
query_bazel_args=(--config=clippy)
case "${configured_runner_os}" in
  Windows)
    if [[ $windows_cross_compile -eq 1 ]]; then
      query_wrapper_args+=(--windows-cross-compile)
    else
      query_wrapper_args+=(--windows-msvc-host-platform)
      query_bazel_args+=(--platforms=//:windows_x86_64_msvc)
    fi
    ;;
  Linux | macOS)
    if [[ $windows_cross_compile -eq 1 ]]; then
      echo "Windows cross discovery requires RUNNER_OS=Windows." >&2
      exit 1
    fi
    ;;
  "")
    if [[ $windows_cross_compile -eq 1 ]]; then
      echo "Windows cross discovery requires RUNNER_OS=Windows." >&2
      exit 1
    fi
    # The public local recipe invokes plain bazel build --config=clippy.
    query_wrapper_args+=(--local-default-config)
    ;;
  *)
    echo "Unknown Bazel Clippy runner role: ${RUNNER_OS}" >&2
    exit 1
    ;;
esac

# Resolve the complete manual target list before printing any build patterns.
# Query failures must not turn into a partial successful lint selection.
manual_rust_test_query='kind("rust_test rule", attr(tags, "manual", //codex-rs/... except //codex-rs/v8-poc/...))'
manual_rust_test_targets="$(
  RUNNER_OS="${runner_os}" ./.github/scripts/run-bazel-query-ci.sh \
    --output=label -- "${manual_rust_test_query}"
)"
# Normalize native Windows line endings before building the candidate query.
manual_rust_test_targets="$(printf '%s\n' "${manual_rust_test_targets}" | sed $'s/\r$//; /^$/d')"
if [[ -z "${manual_rust_test_targets}" ]]; then
  echo "Unconfigured Clippy query returned no manual Rust test helpers" >&2
  exit 1
fi
# A relative query file works with native Windows and MSYS conversion disabled,
# and keeps the complete candidate set out of the Windows command-line limit.
query_file="$(mktemp .bazel-clippy-query.XXXXXXXX)"
trap 'rm -f -- "${query_file}"' EXIT
{
  printf 'config(set(\n'
  while IFS= read -r label; do
    # Bazel query words do not interpret backslash escapes. Use a quote that
    # is absent from this label so operators and spaces remain literal.
    if [[ "${label}" != *\"* ]]; then
      printf '"%s"\n' "${label}"
    elif [[ "${label}" != *\'* ]]; then
      printf "'%s'\n" "${label}"
    else
      echo "Manual Rust test helper contains both query quote characters" >&2
      exit 1
    fi
  done <<< "${manual_rust_test_targets}"
  # A reused server can retain exec or older configurations of the same label.
  printf '), target)\n'
} > "${query_file}"
manual_rust_test_records="$(
  RUNNER_OS="${configured_runner_os}" ./.github/scripts/run-bazel-ci.sh \
    "${query_wrapper_args[@]}" -- cquery \
    "${query_bazel_args[@]}" \
    --output=starlark \
    --starlark:expr='("incompatible" if "IncompatiblePlatformProvider" in providers(target) else "compatible") + "\t" + str(target.label)' \
    "--query_file=${query_file}" --
)"
rm -f -- "${query_file}"
trap - EXIT
manual_rust_test_targets="$(
  printf '%s\n' "${manual_rust_test_records}" \
    | python3 ./.github/scripts/bazel_clippy_target_records.py
)"

printf '%s\n' \
  "//codex-rs/..." \
  "-//codex-rs/v8-poc:all"

# `--config=clippy` on the `workspace_root_test` wrappers does not lint the
# underlying `rust_test` binaries. Add the internal manual `*-unit-tests-bin`
# targets explicitly so inline `#[cfg(test)]` code is linted like
# `cargo clippy --tests`.
printf '%s\n' "${manual_rust_test_targets}"
