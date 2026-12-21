"""Run the original owner only after its complete declared source audit."""

_TOOLCHAIN = Label("//hia:native_producer_toolchain_type")

def _logical(file):
    return file.short_path.removeprefix("../")

def _quote(value):
    return "'" + value.replace("'", "'\\''") + "'"

def _owner_runner_impl(ctx):
    tools = ctx.toolchains[_TOOLCHAIN]
    binary = ctx.executable.test_bin
    script = ctx.file._script
    manifest = ctx.file.manifest
    source_files = ctx.attr.sources[DefaultInfo].files
    if any([file.is_directory for file in source_files.to_list()]):
        fail("Owner audit sources must enumerate files, not opaque directories")
    launcher = ctx.actions.declare_file(ctx.label.name)
    content = """#!/usr/bin/env bash
set -euo pipefail
resolve() {
  local key="$1" root candidate
  for root in "${RUNFILES_DIR:-}" "${TEST_SRCDIR:-}"; do
    [[ -n "$root" ]] || continue
    for candidate in "$root/$key" "$root/${TEST_WORKSPACE:-}/$key"; do
      if [[ -e "$candidate" ]]; then printf '%s\\n' "$candidate"; return 0; fi
    done
  done
  if [[ -n "${RUNFILES_MANIFEST_FILE:-}" ]]; then
    local found
    found="$(awk -v key="$key" '$1 == key { $1 = ""; sub(/^ /, ""); print; exit }' "$RUNFILES_MANIFEST_FILE")"
    if [[ -z "$found" ]]; then
      found="$(awk -v key="${TEST_WORKSPACE:-}/$key" '$1 == key { $1 = ""; sub(/^ /, ""); print; exit }' "$RUNFILES_MANIFEST_FILE")"
    fi
    if [[ -n "$found" && -e "$found" ]]; then printf '%s\\n' "$found"; return 0; fi
  fi
  echo "missing declared owner runfile: $key" >&2
  return 1
}
exec "$(resolve __PYTHON__)" "$(resolve __SCRIPT__)" run --manifest "$(resolve __MANIFEST__)" --binary "$(resolve __BINARY__)" -- "$@"
"""
    for key, file in {"__PYTHON__": tools.executables["python"], "__SCRIPT__": script, "__MANIFEST__": manifest, "__BINARY__": binary}.items():
        content = content.replace(key, _quote(_logical(file)))
    ctx.actions.write(launcher, content, is_executable = True)
    runfiles = ctx.runfiles(
        files = [binary, script, manifest],
        transitive_files = depset(transitive = [tools.inputs, source_files]),
    ).merge(ctx.attr.test_bin[DefaultInfo].default_runfiles)
    return [DefaultInfo(executable = launcher, files = depset([launcher]), runfiles = runfiles)]

hia_owner_source_runner = rule(
    implementation = _owner_runner_impl,
    executable = True,
    toolchains = [_TOOLCHAIN],
    attrs = {
        "test_bin": attr.label(cfg = "target", executable = True, mandatory = True),
        "manifest": attr.label(allow_single_file = True, mandatory = True),
        "sources": attr.label(mandatory = True),
        "_script": attr.label(default = "//hia:bazel_owner_source.py", allow_single_file = True),
    },
)

