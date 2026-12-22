# gix / semver 依赖维护交付（2026-12-21）

## 已完成内容

本包提供可应用到已发布 C1 提交 `f30c1bcddb5184c645f02368e242c5a51bbd174f` 的五文件补丁。工作在独立目录完成，没有修改 publisher 或其他正在验收的源树。最终依赖组合保留 C1 的 Agentd 开发依赖 `tracing-subscriber`；该行已在发布基线存在，因此不重复放进安装补丁。

- `gix` 从 0.83.0 升至 0.90.0，保留 `default-features = false`、`features = ["sha1"]`。本仓库唯一直接 gix consumer 是 `codex-rs/git-utils`。
- npm `semver` 的 override 从 `^7.7.1` 改为 `^7.8.6`，实际锁选从 7.7.2 改为 7.8.6。只改对应版本、完整性及其引用。
- 正常 Cargo 解析更新 gix 依赖族，意外的 os_pipe 降级已恢复，最终仍为 1.2.3。正常 Bazel recipe 重新生成锁文件。
- 没有改 Git 工具的实现，也没有降低现有依赖发布时间、脚本执行或权限规则。历史研究输入的 upstream uv.lock 原样保留。

补丁、前后原字和身份见 [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json) 与 [dependency-maintenance.patch](dependency-maintenance.patch)。五个路径为 `MODULE.bazel.lock`、`codex-rs/Cargo.toml`、`codex-rs/Cargo.lock`、`package.json`、`pnpm-lock.yaml`。

## 固定来源与组合边界

最初完整相关源码归档来自 `977127b4ab46f1f40ad40424b572e95c884d941f`，原归档 123,842,560 字节、SHA256 `2f8f09cf858c27a794e973d1ea15406e9f8e2236b7427b282bae48b94013948e`，见 [BASELINE.json](evidence/root/BASELINE.json)。原归档及构建 target 未塞入此小包。

由于最初选定归档没有根 Bazel 输入，本轮从实际 Git 对象恢复 68 份原始根/Bazel 工具文件，逐份记录原 blob、模式、长度和 SHA256，未重建或修改其内容。独立工作目录的 Git index 只用于基线差分；未出现的原路径标记 skip-worktree，不能据此声称存在完整 f30 源树副本。见 [BAZEL_INPUT_RESTORATION.json](evidence/takeover-v1/BAZEL_INPUT_RESTORATION.json)。

完成最初 Bazel 更新后，才把已发布 C1 的 Agentd manifest 和 Cargo.lock 对应 workspace-package 的唯一 dev edge 合入当前依赖图。Agentd manifest 与 f30 原字相同，Cargo.lock 仍保留 gix 0.90.0。随后将 239 个实际 Cargo manifest/lock、Cargo 配置、Bazel 模块配置输入逐项对照 f30；只有根 Cargo.toml/Cargo.lock 存在声明过的依赖升级差异。该核验只说明依赖输入一致，不能当作整个 C1 Rust 源码已在此副本复测。见 [最终依赖输入清单](evidence/takeover-v1/FINAL_COMBINED_DEPENDENCY_INPUTS_V1.json) 及 [C1 合并收据](evidence/takeover-v1/c1-graph-merge-v1/C1_DEPENDENCY_GRAPH_MERGE_V1.json)。

## 实际执行资格

所有本包新增 Rust 执行均在 main 的 macOS / aarch64 上，使用 Rust 1.96.0、CARGO_BUILD_JOBS=2、nice 15 和本任务独立 target。以下命令来自原收据与原日志；没有把编译成功、默认跳过或缓存命中当作功能测试通过。

| 项目 | 实际结果 | 持久 job | 可见成本 |
| --- | --- | --- | --- |
| Git 工具首次 normal gate | exit 101，0 项测试；缺 faster-hex 2.1.0 缓存 | 1a29c47c851-d253-80d4 | 失败原日志保留 |
| Git 工具完整 normal gate V2 | 40 PASS、1 个默认跳过 helper | 1a29c5745c0-d253-8210 | wall 201.088s；Nextest 6.058s |
| YAML wrapper 必要补测 | 6 PASS、0 skipped；真实编译 base64 0.23.1 | 1a29c7a67bb-d253-85e9 | wall 9.931s；Nextest 0.042s |
| scoped Git 工具 fix | exit 0，源码/锁未改 | 1a29c5ee02c-d253-82f7 | wall 80.554s |
| pnpm 离线冻结检查 | exit 0，lockfile-only、锁前后相同 | 1a29c43383a-d253-8072 | wall 0.258s |
| Bazel 正常更新 V1 | exit 0，C1 dev edge 合并前 | 1a29c5d2e4b-d253-82c5 | wall 799.876s |
| Bazel 正常更新 V2 | exit 0，239 份最终组合输入 | 1a29c6f5790-d253-84d7 | wall 1.544s |
| 最终 normal fmt / diff check | 两者 exit 0，源原字未改 | 1a29c6febe7-d253-84f0 | fmt 0.215s |

正常命令是：

```text
just test -p codex-git-utils --locked --offline --test-threads 2
just test -p codex-utils-yaml --lib --locked --offline --test-threads 2
just fix -p codex-git-utils --locked --offline
just bazel-lock-update
just fmt --base 977127b4ab46f1f40ad40424b572e95c884d941f
```

Git 工具唯一默认跳过项是 `git_process::tests::git_wrapper_process_fixture`，声明为由超时父测试启动的子进程 helper；不要改报 41 PASS 或 0 skipped。YAML 补测由最终审阅发现默认 serialize feature 的具体依赖重连风险后增加，只执行一次该现有库目标，没有重跑 Git 工具。它在组合锁 `99ffafb3…` 上完成，前后 630 个固定文件原字不变。

pnpm 使用锁定的 10.34.5 工具；原正常更新检查了其完整性与 packageManager 固定值相符。冻结检查使用 `install --lockfile-only --frozen-lockfile --offline --ignore-scripts`，资格是锁文件一致性，不是全部 JS 应用的运行测试。fmt 明确输出没有适用格式化的已改文件；本轮没有声称格式化器改写了 TOML/JSON/YAML 锁。

每条测试的完整名字、最后记录和原摘要见 [QUALIFICATION_LEDGER.json](QUALIFICATION_LEDGER.json)。原日志与命令收据位于 [evidence](evidence/)。这些时长是各条命令的观测值，部分阶段重叠、缓存不同，不能相加当成端到端速度比较。Bazel 的 Python child CPU 只覆盖客户端，不能当作长驻 Bazel server 的总成本。

## 13 条同版本包依赖重连

Cargo 正常重解析还改变了以下同版本包的依赖边。原/new 版本都满足实际 manifest 的宽范围；这里没有声称 gix 升级在数学上只能选择这些版本，也没有手改锁文件伪装成只换一个 crate。

| 同版本包 | 声明中的 windows-sys 范围 | 锁引用从 → 到 |
| --- | --- | --- |
| arboard 3.6.1 | >=0.52.0, <0.61.0 | 0.59.0 → 0.60.2 |
| dirs-sys 0.5.0 | >=0.59.0 | 0.59.0 → 0.61.2 |
| errno 0.3.14 | >=0.52, <0.62 | 0.59.0 → 0.61.2 |
| fd-lock 4.0.4 | >=0.52.0, <0.60.0 | 0.59.0 → 0.52.0 |
| is-terminal 0.4.17 | >=0.52, <0.62 | 0.59.0 → 0.61.2 |
| nu-ansi-term 0.50.3 | >=0.59, <=0.61，依赖别名 windows | 0.59.0 → 0.61.2 |
| quinn-udp 0.5.16 | >=0.52, <=0.61 | 0.59.0 → 0.61.2 |
| rustix 0.38.44 | >=0.52, <=0.59 | 0.59.0 → 0.52.0 |
| rustix 1.1.6 | >=0.52, <0.62 | 0.59.0 → 0.61.2 |
| rustls-platform-verifier 0.7.0 | >=0.52.0, <0.62.0 | 0.59.0 → 0.61.2 |
| tempfile 3.27.0 | >=0.52, <0.62 | 0.59.0 → 0.61.2 |
| winapi-util 0.1.11 | >=0.48.0, <=0.61.* | 0.48.0 → 0.61.2 |

这些都是实际 manifest 的 `cfg(windows)` 依赖；本包未运行原生 Windows 门禁，也不能把 Mac 的 PASS 当成 Windows 验证。范围文字中的省略 patch 位按 Cargo 的版本要求解释，表格不是自行定义的比较器。全部原 manifest 路径、SHA256、原节内容与锁差分见 [SAME_VERSION_EDGE_MANIFEST_REVIEW_V2.json](evidence/takeover-v1/SAME_VERSION_EDGE_MANIFEST_REVIEW_V2.json)。

第 13 条是 vendored `serde-saphyr 2.0.0` 的 `base64 0.21.7 → 0.23.1`。实际 `codex-rs/third_party/serde-saphyr-2.0.0/Cargo.toml` SHA256 为 `62648065b3e58b5e6bb7783220300f409c1a2ed03ebb81eff1ea1359d7380e9d`，声明 `>=0.21, <0.24`、optional。默认 `serialize` feature 通过 `dep:base64` 启用它，因此不能称为未激活的死依赖。

唯一直接主库 wrapper 是 `codex-rs/utils/yaml`，真实调用者是 `external-agent-migration`、`core-plugins`、`skills` 与 `ext/skills`。wrapper 当前提供 `from_str`、`from_slice`、`validate`、`scalar_mapping`；vendor 的解码使用自有 `de/base64.rs`，外部 base64 库由序列化实现调用。必要的 6 项现有 wrapper 测试在新依赖上通过，覆盖现存标签、锚点、键、畸形/重复值、标量与 typed/UTF-8 入口。这不是 vendor 所有序列化路径、所有下游集成或全仓测试通过。见 [consumer 来源与定位](evidence/takeover-v1/SERDE_SAPHYR_CONSUMER_SCOPE_V1.json)。

## Bazel 锁与实际范围

最终 `MODULE.bazel.lock` 是正常 `bazel mod deps --lockfile_mode=update` 的产物。V1 与在 C1 最终依赖输入上重跑的 V2 输出恰好相同，SHA256 `3f2d35b1903f1a03e7b86ccc8262fe09703afc0a08daf353f6e8695079dd4dc3`。不能据“相同”省略 V2 的真实执行；其 START、输入清单、终态均保留。

相对 f30 的 Bazel JSON 语义差分全部落在 `facts/@@rules_rs+//rs:extensions.bzl%crate` 下，47 个新版本事实、59 个旧版本事实退出，对应正常 Cargo 新/旧版本集合。没有修改 MODULE.bazel 的仓库设置。C1 dev edge 连接的是已有 crate，因此本轮观察到不增加新的第三方 crate facts；它仍已在实际 manifest/Cargo.lock 中确认并随 V2 recipe 使用。[语义差分](evidence/takeover-v1/BAZEL_LOCK_SEMANTIC_DIFF_V1.json) 保留完整路径与原值身份。

原有 platforms / rules_cc 解析版本提示、libgit2-sys / libssh2-sys annotation 提示，以及 Cargo 的 unused imbl、package-ID metadata 警告原样留在日志。没有通过关闭检查让 gate 通过。Bazel 更新成功不等于运行了 Bazel 全目标 build/test。

## 失败与剩余范围

- 初次在线 Cargo update 的上游交接记录为内部 480s 超时；保留原 stdout/stderr，未把它算成功。本接管未得到其独立 durable job ID，也未重新运行该更新。
- locked fetch 的权威终态为 exit 1、外层 `timed_out=false`、`cancelled=false`；原 Python traceback 表明子命令内部 420s TimeoutExpired。所需 crate 实际已下载，随后离线 Git 工具完整 gate 成功。没有把这次 fetch 误写成成功或再次盲启动。
- 静态 manifest 提取第一版没有识别 nu-ansi-term 的依赖别名而退出 1；第二版读取真实 `package = "windows-sys"` 后完成 13 项核对。它不是 Rust 功能门禁失败；原诊断收据单独保存。
- 原 GitHub 告警快照共 33 条，其中 31 条指向历史研究 `upstream_lock/uv.lock`。本包保留历史原件，没有改历史输入来消除告警。两条现用依赖的已保存公告分别给出 gix 0.90.0、semver 7.8.6 为首个修复版本，相关快照原字保留。gix 公告机器范围含 0.83.0，不能只引用较窄的正文引入描述而忽略该版本。
- 未更新或查询远端告警最终状态，本包不能宣称 GitHub 已关闭告警。原生 Windows、Linux 依赖门禁，以及全仓应用回归没有由本包新增。发布由 root 独立审核和执行。

原始告警快照位于 [saved-alerts.json](evidence/saved-alerts.json)，SHA256 `9adca4b2b7699806a8af02cd5569e62d26994e09fb0e359ccc736a013b6fa7dc`。本包不把旧研究锁文件中的 31 条历史记录算成新代码的 31 次独立执行失败。

## 复核与应用

[APPLY_CHECK.json](APPLY_CHECK.json) 记录在单独空目录落入五个 f30 原字、`git apply --check`、实际 apply 后与五个 after 原字逐项相同。这个过程没有修改 publisher 或被测树，也没有再运行功能测试。

将补丁应用到实际发布树前，先核对 [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json) 中的 before blob/SHA 和当前对应五个文件；保留已发布 C1 的完整源与 dev edge。补丁不附带 Cargo cache、构建产物或凭据。包内每个文件由 [PACKAGE_MANIFEST.json](PACKAGE_MANIFEST.json) 绑定；外层交付收据另给 tar 和 manifest SHA。
