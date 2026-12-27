# d4ea41d2 V8 CI 原件诊断与 release smoke 适配

本审阅仅读取当前 GitHub run 51465870199 的八份完整日志和固定源码，未重跑 workflow、Cargo、Bazel 或 native。事件 head 为 d4ea41d2a699c53ae3bae08c78a309ea083b944b；实际 checkout 为 merge 78edf4feace9af27a22b56a4b46760ae7f90d2c7，父为 8ff72549f6972c29fa4466e1b77be918ad353b83 与 d4ea41d2，tree 均为 7edc15c6397386f3b57264165611a2ed5cee6fbd。

## 原八项终态

八个实际 job ID 与 check ID 相同，均在 Build Bazel V8 release pair 步骤失败。完整原日志为 JOB_<ID>.FULL.log，逐文件身份及确切错误行在 SIGNATURE_COMPARISON_V1.json。它们均在 v8+ 的 http_archive download_and_extract / main repository mapping 触发 RemoteExecutionCapabilitiesException、gRPC UNAVAILABLE 和 exit 37；没有进入 V8 编译或 Cargo smoke。八项均明确选择 buildbuddy-generic-rbe，并有不同真实 Invocation ID。不能由此单独判定服务故障、租户/key 归属或权限配置哪项是根因；本审阅未读取任何 key。

.github/scripts/run_bazel_with_buildbuddy.py 的当前原码明确让 ci-v8 使用 RBE；私有仓不满足 OpenAI upstream tenant 条件，选 generic 是现行策略。当前 .bazelrc 的 generic-rbe 将 downloader/cache/executor 指到 remote.buildbuddy.io。未发现能据这些日志证明的仓内地址拼错。改为其他租户、删除凭据、改 local/fallback 或跳过矩阵都超出本诊断，不能作为通过修复。

## 独立发现：默认 sandbox 后的 release smoke 特征不匹配

当前 codex-rs/v8-poc/Cargo.toml blob 8652913c458ec864ef65e6232cc6e35f65ab9aca 已有 default=["sandbox"]；sandbox 转发 v8/v8_enable_sandbox。原相等断言位于 src/lib.rs blob 093ccd5eb21118b6b5f477c8ffedc234007eaad0 的 sandbox_feature_matches_linked_v8。

.github/workflows/v8-canary.yml blob f6d15a951696607b4a7b03b8dc9e58c74334e2f4（head 与实际 merge 完全相同），第 318 行仍为 cargo_args=(test -p codex-v8-poc)。release/SANDBOX=false 先以 v8-release-compat 构建非 sandbox 库，随后此命令保留新的默认 sandbox，因而是一个尚被前述 fetch 失败遮挡的独立配置不匹配。它不是八个 exit37 的已观测原因。

最小候选是在这个专门测试发布 variant 的 cargo_args 加 --no-default-features，保留现有 SANDBOX=true 时追加 --features sandbox 的分支。这样 release 明确不启用该 feature，ptrcomp-sandbox 明确启用；普通 Cargo 默认 sandbox 和生产库、相等断言均不改。此建议本身尚未执行。

| 矩阵 target | release 调用 | ptrcomp-sandbox 调用 | 原 smoke 策略 |
|---|---|---|---|
| x86_64-unknown-linux-gnu | test -p codex-v8-poc --no-default-features | 同前 + --features sandbox | 匹配 x86_64 host 才实际执行 |
| aarch64-unknown-linux-gnu | 同上 release | 同上 sandbox | 匹配 aarch64 host 才实际执行 |
| x86_64-apple-darwin | 同上 release | 同上 sandbox | 匹配 x86_64 host 才实际执行 |
| aarch64-apple-darwin | 同上 release | 同上 sandbox | 匹配 arm64 host 才实际执行 |
| x86_64-unknown-linux-musl | 同上构造规则 | 同上构造规则 | 原 case 会跳过 non-native Cargo smoke；不改变此现行策略 |
| aarch64-unknown-linux-musl | 同上构造规则 | 同上构造规则 | 同前 |

单独 Windows source 两个 target 只构建 sandbox variant，原命令 cargo +1.96.0 test -p codex-v8-poc --target "${TARGET}" --features sandbox --no-run 已显式开启，未发现此 default 改动导致的相反特征。

## 完整原 Smoke 步骤（未修改）

```yaml
      - name: Smoke test staged artifact with Cargo
        env:
          SANDBOX: ${{ matrix.sandbox }}
          TARGET: ${{ matrix.target }}
        shell: bash
        run: |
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

          cargo_args=(test -p codex-v8-poc)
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
```

SOURCE_SNAPSHOTS_V1.json 含上述 workflow、helper、bazelrc、setup action、poc Cargo 及断言的完整固定文本和 Git blob。这里的 source-only 预测不替代未来实际各 variant 验证。
