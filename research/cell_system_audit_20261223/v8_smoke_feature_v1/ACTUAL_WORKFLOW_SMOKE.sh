set -euo pipefail

host_arch="$(uname -m)"
case "${TARGET}:${host_arch}" in
  x86_64-apple-darwin:x86_64|aarch64-apple-darwin:arm64|x86_64-unknown-linux-gnu:x86_64|aarch64-unknown-linux-gnu:aarch64)
    ;;
  *)
    echo "Skipping non-native Cargo smoke for ${TARGET} on ${host_arch}."
    exit 0
    ;;
esac

archive="$(find "dist/${TARGET}" -maxdepth 1 -type f -name 'librusty_v8_*.a.gz' -print -quit)"
binding="$(find "dist/${TARGET}" -maxdepth 1 -type f -name 'src_binding_*.rs' -print -quit)"
if [[ -z "${archive}" || -z "${binding}" ]]; then
  echo "Missing staged archive or binding for ${TARGET}." >&2
  exit 1
fi

cargo_args=(test -p codex-v8-poc --no-default-features)
if [[ "${SANDBOX}" == "true" ]]; then
  cargo_args+=(--features sandbox)
fi

(
  cd codex-rs
  # Use the workspace compiler even inside a registry crate's source tree.
  workspace_toolchain="$(rustup show active-toolchain)"
  RUSTUP_TOOLCHAIN="${workspace_toolchain%% *}" \
  CARGO_TARGET_DIR="${RUNNER_TEMP}/rusty-v8-cargo-smoke-${TARGET}-${SANDBOX}" \
  RUSTY_V8_ARCHIVE="${GITHUB_WORKSPACE}/${archive}" \
  RUSTY_V8_SRC_BINDING_PATH="${GITHUB_WORKSPACE}/${binding}" \
  "${CARGO_1_95}" "${cargo_args[@]}"
)
