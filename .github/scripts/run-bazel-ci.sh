#!/usr/bin/env bash

set -euo pipefail

print_failed_bazel_test_logs=0
print_failed_bazel_action_summary=0
remote_download_toplevel=0
windows_msvc_host_platform=0
windows_cross_compile=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --print-failed-test-logs)
      print_failed_bazel_test_logs=1
      shift
      ;;
    --print-failed-action-summary)
      print_failed_bazel_action_summary=1
      shift
      ;;
    --remote-download-toplevel)
      remote_download_toplevel=1
      shift
      ;;
    --windows-msvc-host-platform)
      windows_msvc_host_platform=1
      shift
      ;;
    --windows-cross-compile)
      windows_cross_compile=1
      shift
      ;;
    --)
      shift
      break
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

if [[ $# -eq 0 ]]; then
  echo "Usage: $0 [--print-failed-test-logs] [--print-failed-action-summary] [--remote-download-toplevel] [--windows-msvc-host-platform] [--windows-cross-compile] -- <bazel args> -- <targets>" >&2
  exit 1
fi

bazel_startup_args=()
if [[ -n "${BAZEL_OUTPUT_USER_ROOT:-}" ]]; then
  bazel_startup_args+=("--output_user_root=${BAZEL_OUTPUT_USER_ROOT}")
fi

run_bazel() (
  # CI tests can select a different platform's configuration on this host.
  # Use the native transport for an MSYS shell regardless of that selection.
  if [[ "${RUNNER_OS:-}" == "Windows" || "${OSTYPE:-}" == msys* ]]; then
    # Bash writes its full array without spawning a native process with that
    # array. A large target roster can exceed Windows' native argv limit before
    # Python or Bazel starts; only the transport path crosses this boundary.
    local argument_file
    argument_file="$(mktemp)"
    trap 'rm -f "$argument_file"' EXIT
    printf '%s\0' "$@" > "$argument_file"
    local native_argument_file="$argument_file"
    if command -v cygpath >/dev/null 2>&1; then
      native_argument_file="$(cygpath -w "$argument_file")"
    fi
    MSYS2_ARG_CONV_EXCL='*' "$(dirname "${BASH_SOURCE[0]}")/run_bazel_with_buildbuddy.py" \
      --wrapper-args-file "$native_argument_file"
    return
  fi

  "$(dirname "${BASH_SOURCE[0]}")/run_bazel_with_buildbuddy.py" "$@"
)

run_bazel_with_startup_args() {
  if (( ${#bazel_startup_args[@]} > 0 )); then
    run_bazel "${bazel_startup_args[@]}" "$@"
    return
  fi

  run_bazel "$@"
}

ci_config=ci-linux
case "${RUNNER_OS:-}" in
  macOS)
    ci_config=ci-macos
    ;;
  Windows)
    if [[ $windows_cross_compile -eq 1 ]]; then
      ci_config=ci-windows-cross
    else
      ci_config=ci-windows
    fi
    ;;
esac

if [[ "${GITHUB_REPOSITORY:-}" == TrillionniumFoundation/hepta-private-ci &&
      ( "${RUNNER_OS:-}" == "Linux" || "${RUNNER_OS:-}" == "macOS" ) ]]; then
  # The pinned RBE images cannot be pulled by this repository. Preserve the
  # target and test policies, using BuildBuddy for cache and reporting only.
  ci_config="${ci_config}-native"
fi

print_bazel_test_log_tails() {
  local console_log="$1"
  local testlogs_dir

  # The original attempt collector also observes FLAKY retries after a
  # successful Bazel result. Use its unchanged parser so no target-name or
  # status policy is duplicated here, and avoid an info query for empty scope.
  local observed_attempts=""
  if [[ -n "${CODEX_BAZEL_EXECUTION_LOG_COMPACT_DIR:-}" && "${bazel_args[0]}" == "test" ]]; then
    if ! observed_attempts="$(
      collector_script="$(dirname "${BASH_SOURCE[0]}")/collect_bazel_test_logs.py"
      collector_console="$console_log"
      if [[ "${RUNNER_OS:-}" == "Windows" ]] && command -v cygpath >/dev/null 2>&1; then
        collector_script="$(cygpath -w "$collector_script")" || exit 1
        collector_console="$(cygpath -w "$collector_console")" || exit 1
      fi
      MSYS2_ARG_CONV_EXCL='*' python3 - "$collector_script" "$collector_console" <<'PY'
from pathlib import Path
import runpy
import sys

parse_console = runpy.run_path(sys.argv[1])["parse_console"]
events, reported = parse_console(Path(sys.argv[2]).read_text(errors="replace"))
print("observed" if events or reported else "")
PY
    )"; then
      echo "::warning::Attempt-log selection failed; preserving Bazel exit status." >&2
      # Still let the original collector record its partial evidence/errors.
      observed_attempts="probe-error"
    fi
  fi

  local retained_targets=""
  if [[ -n "${CODEX_BAZEL_EXECUTION_LOG_COMPACT_DIR:-}" && "${bazel_args[0]}" == "test" ]]; then
    if ! retained_targets="$(
      collector_script="$(dirname "${BASH_SOURCE[0]}")/collect_bazel_failed_test_logs.py"
      collector_console="$console_log"
      if [[ "${RUNNER_OS:-}" == "Windows" ]] && command -v cygpath >/dev/null 2>&1; then
        collector_script="$(cygpath -w "$collector_script")" || exit 1
        collector_console="$(cygpath -w "$collector_console")" || exit 1
      fi
      MSYS2_ARG_CONV_EXCL='*' python3 "$collector_script" \
        --retention-console "$collector_console" --list-retention-targets
    )"; then
      echo "::warning::Selected-target-log selection failed; preserving Bazel exit status." >&2
    fi
  fi

  local failed_targets=()
  while IFS= read -r target; do
    failed_targets+=("$target")
  done < <(
    sed -nE 's#^(FAIL|TIMEOUT): (//[^[:space:]]+).*#\2#p;
        s#^ERROR: .* Testing (//[^[:space:]]+) failed:.*#\1#p;
        s#^[[:space:]]*(//[^[:space:]]+)[[:space:]]+(\(cached\)[[:space:]]+)?(FAILED|TIMEOUT)([[:space:]].*)?$#\1#p' "$console_log" | sort -u
  )

  if [[ ${#failed_targets[@]} -eq 0 && -z "$retained_targets" && -z "$observed_attempts" ]]; then
    echo "No failed Bazel test targets were found in console output."
    return
  fi

  local -a bazel_info_args=(info)
  # The shared Python wrapper resolves authenticated and keyless configs.
  # Use it identically for the build and for locating that build's test logs.
  bazel_info_args+=("--config=${ci_config}")

  # Only pass flags that affect Bazel's output-root selection or repository
  # lookup. Test/build-only flags such as execution logs or remote download
  # mode can make `bazel info` fail, which would hide the real test log path.
  local -a bazel_log_lookup_args=("${bazel_args[@]}")
  if (( ${#post_config_bazel_args[@]} > 0 )); then
    bazel_log_lookup_args+=("${post_config_bazel_args[@]}")
  fi
  local copy_next=0
  for arg in "${bazel_log_lookup_args[@]}"; do
    if [[ $copy_next -eq 1 ]]; then
      bazel_info_args+=("$arg")
      copy_next=0
      continue
    fi
    case "$arg" in
      --host_platform | --platforms | --repo_contents_cache | --repository_cache)
        bazel_info_args+=("$arg")
        copy_next=1
        ;;
      --host_platform=* | --platforms=* | --repo_contents_cache=* | --repository_cache=*)
        bazel_info_args+=("$arg")
        ;;
    esac
  done

  testlogs_dir="$(run_bazel_with_startup_args \
    --noexperimental_remote_repo_contents_cache \
    "${bazel_info_args[@]}" \
    bazel-testlogs 2>/dev/null || echo bazel-testlogs)"

  # Preserve source log/XML retry evidence as well as the current complete
  # failed-shard and selected-target archives below. Diagnostic errors never
  # replace the original Bazel result or declare a missing attempt successful.
  if [[ -n "$observed_attempts" ]]; then
    if ! (
      collector_script="$(dirname "${BASH_SOURCE[0]}")/collect_bazel_test_logs.py"
      collector_console="$console_log"
      collector_testlogs="$testlogs_dir"
      collector_output="$CODEX_BAZEL_EXECUTION_LOG_COMPACT_DIR"
      if [[ "${RUNNER_OS:-}" == "Windows" ]] && command -v cygpath >/dev/null 2>&1; then
        collector_script="$(cygpath -w "$collector_script")" || exit 1
        collector_console="$(cygpath -w "$collector_console")" || exit 1
        collector_testlogs="$(cygpath -w "$collector_testlogs")" || exit 1
        collector_output="$(cygpath -w "$collector_output")" || exit 1
      fi
      MSYS2_ARG_CONV_EXCL='*' python3 "$collector_script" \
        --console-log "$collector_console" \
        --testlogs-root "$collector_testlogs" \
        --output-root "$collector_output" \
        --bazel-exit-code "${bazel_pipeline_status[0]}"
    ); then
      echo "::warning::Bazel attempt evidence is incomplete; inspect collector stderr and any manifest." >&2
    fi
  fi

  if (( ${#failed_targets[@]} > 0 )); then
    for target in "${failed_targets[@]}"; do
      local rel_path="${target#//}"
      rel_path="${rel_path/://}"
      rel_path="${rel_path#/}"
      local test_log="${testlogs_dir}/${rel_path}/test.log"
      local reported_test_log
      reported_test_log="$(awk -v target="$target" '
        {
          path_line = $0
          gsub(/\\/, "/", path_line)
        }
        ($1 == "FAIL:" || $1 == "TIMEOUT:") && $2 == target &&
          match(path_line, / [(]see .*\/test[.]log[)]/) {
            print substr($0, RSTART + 6, RLENGTH - 7)
            exit
        }
        summary && path_line ~ /^[[:space:]]+[^[:space:]].*\/test[.]log[[:space:]]*$/ {
          sub(/^[[:space:]]+/, "")
          sub(/[[:space:]]+$/, "")
          print
          exit
        }
        { summary = $1 == target && ($2 == "FAILED" || $2 == "TIMEOUT" ||
                      ($2 == "(cached)" && ($3 == "FAILED" || $3 == "TIMEOUT"))) }
      ' "$console_log")"
      reported_test_log="${reported_test_log//\\//}"
      case "$reported_test_log" in
        *"/../"* | *"/./"*) ;;
        *"/$rel_path/test.log" | *"/$rel_path/"*"/test.log") test_log="$reported_test_log" ;;
      esac

      echo "::group::Bazel test log tail for ${target}"
      if [[ -f "$test_log" ]]; then
        tail -n 200 "$test_log"
        if [[ -n "${CODEX_BAZEL_EXECUTION_LOG_COMPACT_DIR:-}" ]]; then
          # Retain the full diagnostic in the existing execution-log artifact.
          # Job-log downloads can fail independently of the failed test itself.
          case "/${rel_path}/" in
            *"/../"* | *"/./"* | *"//"* | *\\*)
              echo "Cannot retain a test log with an invalid target path: ${target}" >&2
              ;;
            *)
              local retained_log_dir="${CODEX_BAZEL_EXECUTION_LOG_COMPACT_DIR}/failed-test-logs/${rel_path}"
              if mkdir -p "$retained_log_dir" && cp "$test_log" "${retained_log_dir}/test.log"; then
                echo "Retained full test log for ${target} in the execution-log artifact."
              else
                echo "Could not retain the test log for ${target}; preserving the Bazel failure." >&2
              fi
              ;;
          esac
        fi
      else
        echo "Missing test log: $test_log"
      fi
      echo "::endgroup::"
    done
  fi

  # Preserve complete existing shard/attempt logs in the already-uploaded
  # compact-log directory. Collection must never replace Bazel's exit status.
  if [[ -n "${CODEX_BAZEL_EXECUTION_LOG_COMPACT_DIR:-}" && ${#failed_targets[@]} -gt 0 ]]; then
    if ! (
      collector_script="$(dirname "${BASH_SOURCE[0]}")/collect_bazel_failed_test_logs.py"
      collector_testlogs="$testlogs_dir"
      collector_output="$CODEX_BAZEL_EXECUTION_LOG_COMPACT_DIR"
      if [[ "${RUNNER_OS:-}" == "Windows" ]] && command -v cygpath >/dev/null 2>&1; then
        collector_script="$(cygpath -w "$collector_script")" || exit 1
        collector_testlogs="$(cygpath -w "$collector_testlogs")" || exit 1
        collector_output="$(cygpath -w "$collector_output")" || exit 1
      fi
      printf '%s\n' "${failed_targets[@]}" \
        | MSYS2_ARG_CONV_EXCL='*' python3 "$collector_script" \
          --testlogs-dir "$collector_testlogs" --output-dir "$collector_output"
    ); then
      echo "::warning::Failed-test-log collection was incomplete; preserving Bazel exit status." >&2
    fi
  fi
  # The same original invocation may pass while its acceptance evidence is
  # missing. Retain only console-reported allowlisted targets, without rerunning.
  if [[ -n "$retained_targets" ]]; then
    if ! (
      collector_script="$(dirname "${BASH_SOURCE[0]}")/collect_bazel_failed_test_logs.py"
      collector_testlogs="$testlogs_dir"
      collector_output="$CODEX_BAZEL_EXECUTION_LOG_COMPACT_DIR"
      collector_console="$console_log"
      collector_arguments="$(mktemp)"
      trap 'rm -f "$collector_arguments"' EXIT
      printf '%s\0' "${bazel_run_args[@]}" -- "${bazel_targets[@]}" > "$collector_arguments"
      collector_native_arguments="$collector_arguments"
      if [[ "${RUNNER_OS:-}" == "Windows" ]] && command -v cygpath >/dev/null 2>&1; then
        collector_script="$(cygpath -w "$collector_script")" || exit 1
        collector_testlogs="$(cygpath -w "$collector_testlogs")" || exit 1
        collector_output="$(cygpath -w "$collector_output")" || exit 1
        collector_console="$(cygpath -w "$collector_console")" || exit 1
        collector_native_arguments="$(cygpath -w "$collector_arguments")" || exit 1
      fi
      MSYS2_ARG_CONV_EXCL='*' python3 "$collector_script" \
        --testlogs-dir "$collector_testlogs" --output-dir "$collector_output" \
        --retention-console "$collector_console" --invocation-args-file "$collector_native_arguments"
    ); then
      echo "::warning::Selected-target-log collection was incomplete; preserving Bazel exit status." >&2
    fi
  fi
}

print_bazel_action_failure_summary() {
  local console_log="$1"
  local escaped_summary
  local summary

  summary="$(
    awk '
      function clean(line) {
        gsub(sprintf("%c", 27) "\\[[0-9;]*m", "", line)
        sub(/^.*\t[^\t]*\t[0-9TZ:._-]+ /, "", line)
        return line
      }

      function is_diagnostic(line) {
        return line ~ /^(error(\[[^]]+\])?:|warning:|note:|help:)/ ||
          line ~ /^[[:space:]]+-->/ ||
          line ~ /^[[:space:]]*[0-9]+[[:space:]]+\|/ ||
          line ~ /^[[:space:]]*\|/ ||
          line ~ /^[[:space:]]+= (note|help):/ ||
          line ~ /^[[:space:]]*\^[[:space:]^~-]*$/ ||
          line ~ /^For more information/ ||
          line ~ /^error: aborting/ ||
          line ~ /^[[:space:]]+(rust-lld:|lld-link:|ld\.lld:|>>>|clang:|collect2:)/
      }

      {
        line = clean($0)
      }

      line ~ /^ERROR: .* failed:/ {
        if (printed) {
          print ""
        }
        print line
        in_failure = 1
        seen_diagnostic = 0
        printed = 1
        next
      }

      in_failure && is_diagnostic(line) {
        print line
        seen_diagnostic = 1
        next
      }

      in_failure && seen_diagnostic && line == "" {
        print ""
        next
      }

      in_failure && seen_diagnostic {
        in_failure = 0
        seen_diagnostic = 0
        next
      }
    ' "$console_log"
  )"

  if [[ -z "$summary" ]]; then
    summary="$(grep -E '^ERROR: |^FAILED: ' "$console_log" | tail -n 50 || true)"
  fi

  if [[ -z "$summary" ]]; then
    echo "No Bazel action failures were found in the captured console output."
    return
  fi

  if [[ "${GITHUB_ACTIONS:-}" == "true" ]]; then
    escaped_summary="$(
      printf '%s' "$summary" \
        | awk 'BEGIN { ORS = "" } {
            gsub(/%/, "%25")
            gsub(/\r/, "%0D")
            print sep $0
            sep = "%0A"
          }'
    )"
    echo "::error title=Bazel failed action diagnostics::${escaped_summary}"
  fi

  echo
  echo "Bazel failed action diagnostics:"
  echo "--------------------------------"
  printf '%s\n' "$summary"
  echo "--------------------------------"
}

bazel_args=()
bazel_targets=()
found_target_separator=0
for arg in "$@"; do
  if [[ "$arg" == "--" && $found_target_separator -eq 0 ]]; then
    found_target_separator=1
    continue
  fi

  if [[ $found_target_separator -eq 0 ]]; then
    bazel_args+=("$arg")
  else
    bazel_targets+=("$arg")
  fi
done

if [[ ${#bazel_args[@]} -eq 0 || ${#bazel_targets[@]} -eq 0 ]]; then
  echo "Expected Bazel args and targets separated by --" >&2
  exit 1
fi

post_config_bazel_args=()
linux_target_platform="${CODEX_BAZEL_LINUX_TARGET_PLATFORM:-}"
if [[ -n "$linux_target_platform" ]]; then
  if [[ "${RUNNER_OS:-}" != "Linux" || "$linux_target_platform" != "@rules_rs//rs/platforms:x86_64-unknown-linux-musl" ]]; then
    echo "CODEX_BAZEL_LINUX_TARGET_PLATFORM requires a Linux runner and the supported x86_64 musl platform." >&2
    exit 1
  fi
  for arg in "${bazel_args[@]}"; do
    case "$arg" in
      --platforms | --platforms=*)
        echo "Do not combine CODEX_BAZEL_LINUX_TARGET_PLATFORM with --platforms." >&2
        exit 1
        ;;
    esac
  done
  # ci-linux selects the GNU RBE target. Override only the target after that
  # config; keep the GNU host/exec platform for compiler tools and proc macros.
  # The keyless Python fallback also preserves this explicit platform.
  post_config_bazel_args+=(
    "--platforms=${linux_target_platform}"
    "--extra_toolchains=//:linux_musl_tests_on_gnu_host_toolchain"
  )
fi

if [[ "${RUNNER_OS:-}" == "Windows" && $windows_msvc_host_platform -eq 1 ]]; then
  has_host_platform_override=0
  for arg in "${bazel_args[@]}"; do
    if [[ "$arg" == --host_platform || "$arg" == --host_platform=* ]]; then
      has_host_platform_override=1
      break
    fi
  done

  if [[ $has_host_platform_override -eq 0 ]]; then
    # Use the MSVC Windows platform for jobs that need helper binaries like
    # Rust test wrappers and V8 generators to resolve a compatible toolchain.
    # Callers that need a different Windows target platform should pass an
    # explicit `--platforms=...` flag.
    post_config_bazel_args+=("--host_platform=//:local_windows_msvc")
  fi
fi

if [[ $remote_download_toplevel -eq 1 ]]; then
  # Override the CI config's remote_download_minimal setting when callers need
  # the built artifact to exist on disk after the command completes.
  post_config_bazel_args+=(--remote_download_toplevel)
fi

if [[ "${RUNNER_OS:-}" == "Windows" && $windows_cross_compile -eq 1 && -n "${BUILDBUDDY_API_KEY:-}" ]]; then
  # `--enable_platform_specific_config` expands `common:windows` on Windows
  # hosts after ordinary rc configs, which can override `ci-windows-cross`'s
  # RBE host platform. Repeat the host platform on the command line so V8 and
  # other genrules execute on Linux RBE workers instead of Git Bash locally.
  #
  # Bazel also derives the default genrule shell from the client host. Without
  # an explicit shell executable, remote Linux actions can be asked to run
  # `C:\Program Files\Git\usr\bin\bash.exe`.
  post_config_bazel_args+=(--host_platform=//:rbe --shell_executable=/bin/bash)
fi

if [[ "${RUNNER_OS:-}" == "Windows" && $windows_cross_compile -eq 1 && -z "${BUILDBUDDY_API_KEY:-}" ]]; then
  # The Windows cross-compile config depends on authenticated remote
  # execution. When credentials are unavailable, keep the local build shape
  # and its lower concurrency cap.
  post_config_bazel_args+=(--jobs=8)
fi

# Bazel's default 800 remote jobs can exhaust native threads on a hosted Mac
# during release-build cache lookups as well as before a full test run.
default_jobs=""
if [[ "$ci_config" == *-native ]]; then
  default_jobs=HOST_CPUS
elif [[ "$ci_config" == "ci-macos" && -n "${BUILDBUDDY_API_KEY:-}" &&
      "${bazel_args[0]}" == "build" ]]; then
  default_jobs=128
fi
if [[ -n "$default_jobs" ]]; then
  has_jobs_override=0
  for arg in "${bazel_args[@]}"; do
    case "$arg" in
      --jobs|--jobs=*|-j|-j[0-9]*)
        has_jobs_override=1
        break
        ;;
    esac
  done
  if [[ $has_jobs_override -eq 0 ]]; then
    post_config_bazel_args+=("--jobs=$default_jobs")
  fi
fi

# Keep the source test scheduler bound after remote configs. Private native
# builds retain HOST_CPUS and explicit --jobs values; release builds retain
# their existing cache-lookup budget. A workflow may explicitly select its
# measured local test concurrency without changing any target or deadline.
if [[ "${RUNNER_OS:-}" == "macOS" && "${bazel_args[0]}" == "test" ]]; then
  if [[ "$ci_config" != *-native ]]; then
    post_config_bazel_args+=(--jobs=30)
  fi
  has_local_test_jobs_override=0
  for arg in "${bazel_args[@]}"; do
    case "$arg" in
      --local_test_jobs|--local_test_jobs=*)
        has_local_test_jobs_override=1
        break
        ;;
    esac
  done
  if [[ $has_local_test_jobs_override -eq 0 ]]; then
    post_config_bazel_args+=(--local_test_jobs=1)
  fi
fi

if [[ "$ci_config" == *-native && -n "${BAZEL_NATIVE_DISK_CACHE:-}" ]]; then
  has_disk_cache_override=0
  for arg in "${bazel_args[@]}"; do
    case "$arg" in
      --disk_cache|--disk_cache=*)
        has_disk_cache_override=1
        break
        ;;
    esac
  done
  if [[ $has_disk_cache_override -eq 0 ]]; then
    # The CI config disables disk caching for remote workers. Override that
    # setting only for the restored private native cache, after --config.
    post_config_bazel_args+=("--disk_cache=${BAZEL_NATIVE_DISK_CACHE}")
  fi
fi

if [[ -n "${BAZEL_REPO_CONTENTS_CACHE:-}" ]]; then
  # Windows self-hosted runners can run multiple Bazel jobs concurrently. Give
  # each job its own repo contents cache so they do not fight over the shared
  # path configured in `ci-windows`.
  post_config_bazel_args+=("--repo_contents_cache=${BAZEL_REPO_CONTENTS_CACHE}")
fi

if [[ -n "${BAZEL_REPOSITORY_CACHE:-}" ]]; then
  post_config_bazel_args+=("--repository_cache=${BAZEL_REPOSITORY_CACHE}")
fi

if [[ -n "${CODEX_BAZEL_EXECUTION_LOG_COMPACT_DIR:-}" ]]; then
  post_config_bazel_args+=(
    "--execution_log_compact_file=${CODEX_BAZEL_EXECUTION_LOG_COMPACT_DIR}/execution-log-${bazel_args[0]}-${GITHUB_JOB:-local}-$$.zst"
  )
fi

if [[ "${RUNNER_OS:-}" == "Windows" ]]; then
  pass_windows_build_env=1
  if [[ $windows_cross_compile -eq 1 && -n "${BUILDBUDDY_API_KEY:-}" ]]; then
    # Remote build actions execute on Linux RBE workers. Passing the Windows
    # runner's build environment there makes Bazel genrules try to execute
    # C:\Program Files\Git\usr\bin\bash.exe on Linux.
    pass_windows_build_env=0
  fi

  if [[ $pass_windows_build_env -eq 1 ]]; then
    windows_action_env_vars=(
      INCLUDE
      LIB
      LIBPATH
      UCRTVersion
      UniversalCRTSdkDir
      VCINSTALLDIR
      VCToolsInstallDir
      WindowsLibPath
      WindowsSdkBinPath
      WindowsSdkDir
      WindowsSDKLibVersion
      WindowsSDKVersion
    )
    required_windows_action_env_vars=(
      INCLUDE
      LIB
      LIBPATH
      UniversalCRTSdkDir
      VCToolsInstallDir
      WindowsSdkDir
    )
    missing_windows_action_env_vars=()

    for env_var in "${required_windows_action_env_vars[@]}"; do
      if [[ -z "${!env_var:-}" ]]; then
        missing_windows_action_env_vars+=("${env_var}")
      fi
    done
    if (( ${#missing_windows_action_env_vars[@]} > 0 )); then
      printf 'Missing required native Windows toolchain environment: %s\n' \
        "${missing_windows_action_env_vars[*]}" >&2
      exit 1
    fi

    for env_var in "${windows_action_env_vars[@]}"; do
      if [[ -n "${!env_var:-}" ]]; then
        post_config_bazel_args+=("--action_env=${env_var}" "--host_action_env=${env_var}")
      fi
    done
  fi

  if [[ -z "${CODEX_BAZEL_WINDOWS_PATH:-}" ]]; then
    echo "CODEX_BAZEL_WINDOWS_PATH must be set for Windows Bazel CI." >&2
    exit 1
  fi

  if [[ $pass_windows_build_env -eq 1 ]]; then
    post_config_bazel_args+=(
      "--action_env=PATH=${CODEX_BAZEL_WINDOWS_PATH}"
      "--host_action_env=PATH=${CODEX_BAZEL_WINDOWS_PATH}"
    )
  elif [[ $windows_cross_compile -eq 1 ]]; then
    # Remote build actions run on Linux RBE workers. Give their shell snippets
    # a Linux PATH while preserving CODEX_BAZEL_WINDOWS_PATH below for local
    # Windows test execution.
    post_config_bazel_args+=(
      "--action_env=PATH=/usr/bin:/bin"
      "--host_action_env=PATH=/usr/bin:/bin"
    )
  fi
  post_config_bazel_args+=("--test_env=PATH=${CODEX_BAZEL_WINDOWS_PATH}")
fi

bazel_console_log="$(mktemp)"
trap 'rm -f "$bazel_console_log"' EXIT

bazel_run_args=(
  "${bazel_args[@]}"
)
if [[ "$ci_config" == *-native && -n "${BUILDBUDDY_API_KEY:-}" ]]; then
  echo "Using native Bazel execution with BuildBuddy caching."
elif [[ -n "${BUILDBUDDY_API_KEY:-}" ]]; then
  echo "BuildBuddy API key is available; using remote Bazel configuration."
else
  echo "BuildBuddy API key is not available; using local Bazel configuration."
fi
# Preserve cross intent until the shared wrapper can choose a coherent local
# GNU LLVM fallback. Do not replace it with an MSVC host in this shell layer.
bazel_run_args+=("--config=${ci_config}")
if (( ${#post_config_bazel_args[@]} > 0 )); then
  bazel_run_args+=("${post_config_bazel_args[@]}")
fi
set +e
# Work around Bazel 9 remote repo contents cache / overlay materialization
# failures seen in CI (for example "is not a symlink" or permission errors
# while materializing external repos such as rules_perl). This only disables
# the startup-level repo contents cache; keyed runs still use BuildBuddy.
run_bazel_with_startup_args \
  --noexperimental_remote_repo_contents_cache \
  "${bazel_run_args[@]}" \
  -- \
  "${bazel_targets[@]}" \
  2>&1 | tee "$bazel_console_log"
bazel_pipeline_status=("${PIPESTATUS[@]}")
bazel_status=${bazel_pipeline_status[0]}
bazel_console_status=${bazel_pipeline_status[1]}
set -e

# The Bazel result is primary. A failed capture must not turn a successful
# command into complete evidence, or replace an already failed Bazel result.
if [[ $bazel_status -eq 0 && $bazel_console_status -ne 0 ]]; then
  bazel_status=$bazel_console_status
fi

if [[ $bazel_status -ne 0 && $print_failed_bazel_action_summary -eq 1 ]]; then
  set +e
  (set -e; print_bazel_action_failure_summary "$bazel_console_log")
  bazel_diagnostic_status=$?
  set -e
  if [[ $bazel_diagnostic_status -ne 0 ]]; then
    echo "Bazel action diagnostics failed; preserving exit $bazel_status." >&2
  fi
fi
if [[ $print_failed_bazel_test_logs -eq 1 ]] && {
  [[ $bazel_status -ne 0 ]] ||
    [[ -n "${CODEX_BAZEL_EXECUTION_LOG_COMPACT_DIR:-}" && "${bazel_args[0]}" == "test" ]]
}; then
  set +e
  (set -e; print_bazel_test_log_tails "$bazel_console_log")
  bazel_diagnostic_status=$?
  set -e
  if [[ $bazel_diagnostic_status -ne 0 ]]; then
    echo "Bazel test diagnostics failed; preserving exit $bazel_status." >&2
  fi
fi
exit "$bazel_status"
