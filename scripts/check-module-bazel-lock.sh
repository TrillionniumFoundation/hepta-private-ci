#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# Fetch, integrity, configuration and interruption failures are not evidence of
# lockfile drift. Keep Bazel's own diagnostics and exact status; do not retry or
# rewrite MODULE.bazel.lock when its validation could not complete.
resolver_dir="${repo_root}/.github/scripts"
resolver="${resolver_dir}/run_bazel_with_buildbuddy.py"
# Bash 3.2 can rewrite a failed exec status. Identify an absent resolver
# only when its parent is searchable; retain other errors and direct exec.
if [[ -d "${resolver_dir}" && -x "${resolver_dir}" && ! -e "${resolver}" && ! -L "${resolver}" ]]; then
  printf 'Dependency resolver not found: %s\n' "${resolver}" >&2
  exit 127
fi
exec "${resolver}" mod deps --lockfile_mode=error
