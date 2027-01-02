# current120：独立 GitHub Ubuntu 4+1 冻结候选 R1

这是一个**尚未派发**的修订 R1 CI 候选。原远端只读准备的 UNKNOWN 事实保持不变；本包不读取或重启该任务，不复用其缓存、二进制或执行身份，也不复跑旧 2395 项。

## R0 原失败与本版唯一运行修订

原 attempt 1 已终态失败，证据 ZIP 为 8,352,838 B / SHA256 `b4e0db72211bbb86560dc20f728dbc68f8e6bfa67df0c0116f455e1dbf7e9615`。源码/容量准备、固定工具安装、V8 配对和 locked Cargo fetch 成功；gate 内只有 rustc/cargo 两条版本命令成功，`just_version` 在 Popen 时 ENOENT。HIA 编译、Cargo 构建、五项 Rust 测试均为 0，原失败不改写。

完整安装日志证实：固定 taiki action 对这两个精确版本走 cargo-binstall，实际将 just 与 cargo-nextest 安装至本轮独立 `CARGO_HOME/bin`。原 `QUALIFICATION_ENVIRONMENT.json` 与 `OUTER_INTENT.json` 的 PATH 均没有这个目录。固定 action 的 fallback 分支只有在找不到 cargo 时补默认 Cargo bin；本次已有 cargo，因此未补独立安装目录。这是交付的 PATH 不完整，不能称为已经证实的 systemd 丢失环境。

R1 只在 `launch_ci.py` 将现有独立 `CARGO_HOME/bin` 放到原 PATH 前面；同时在真正派发前解析 just、cargo-nextest、cargo、rustc 的实际绝对路径，并读取普通可执行文件的完整 SHA256/长度，保存 `TOOL_PATH_BINDINGS.json`。两个新安装工具须确实来自同一独立 Cargo bin。原 `/usr/bin/env -i` 将这份完整 PATH 交给同一个 systemd 路径；Cargo 子命令也由该 PATH 找到 cargo-nextest。gate 仍执行原四条精确版本命令，实际版本不符仍拒绝。

`SOURCE_CAPSULE.json`、`source_guard.py`、`prepare_ci.py`、整个 `qualify_ci.py` 均逐字不变，包括 14 个原监督/验收函数、五项测试、全部 Cargo/HIA 命令、超时、RAM/CPU/空间与接受条件。活动工作流仅将 capsule 路径切到独立 `current120_github_r1`。R0 目录和原失败证据保留。

本地只有 8 项 PATH 机械回归实际通过：旧 PATH 缺两个工具、补齐后全部四项字节绑定、真实 env-i 启动带标签的 fixture just、fixture cargo 子进程寻找同一个 fixture nextest、安装目录优先，以及缺失/不可执行工具拒绝。这些是明确的临时脚本夹具，不是实际工具版本、systemd、HIA 或 Rust 资格。R1 workflow 尚未派发，root 审阅后决定新 commit 的首次运行；本子代理未移 ref 或重试旧 run。

固定安装源码：<https://github.com/taiki-e/install-action/blob/44c6d64aa62cd779e873306675c7a58e86d6d532/main.sh>。原 fallback 的完整内容与实际安装日志另保管；`R0_TO_R1.patch` 给出逐项差异。

## 固定源码与交付位置

原仓库：`TrillionniumFoundation/hepta-private-ci`。生产基底固定为 `da321d218b4bb5444322873aa05080b9a8cb50c5`，`codex-rs` 树为 `bc6bfdf1f5be91ebd688dc77a025228402d74afb`。完整检出包含根 `.cargo/config.toml`、`docs/modules/MODULES.json`、原 scripts、HIA 源和双锁，不复用过去漏根输入的投影。

`SOURCE_CAPSULE.json` 含全部 120 份最终源码、每件完整文本、SHA256、Git blob、mode、size，以及固定基底的逐件父像身份。它是此前已全量读回的公开 manifest `1483966e3085be9e8dfceb83b3dffb23a4866d37` 的完整内容交付。其余 20 份 current140 文件已逐字存在于该基底，不能重复覆盖为旧版本。原实际 current140 R3 源包 SHA256 为 `6fcdb4f1803e6f08060bbb9690b39260ebb442bf940c35e8d0e5c43108df448c`。

Root 可将本目录的公开交付文件置于：

`research/cell_system_review_20261231/current120_github_r1/`

并将同字节 `current120-frozen-gate-20270101.yml` 同时置于 `.github/workflows/`。工作流会核两份 YAML 逐字相同；触发 capsule 使用 `github.sha`，生产检出始终使用固定 da321。没有任何 ref 操作由本子代理执行。

`source_guard.py` 在任何源码写入前核完整 Git 基底和全部 120 个父像；全部候选先验证完，再写入这个新检出。新文件原先必须不存在。所有未列 tracked 路径、符号链接目标字节和 mode 保留；后继逐项重新核实全部受控源。完整检出会比原 17444 工程投影多含只读研究文件，实际完整文件数由此处清单报告，不把较大的检出数量伪称原 17444。

## 精确执行范围

| 目标 | 精确原测试 |
|---|---|
| Neuron lib | `cell_journal::tests::phase_pair::mixed::phase_pair_mixed_six_kernel_dispatch_rejects_all_30_cross_kind_checkpoints` |
| Neuron lib | `cell_journal::tests::phase_pair::mixed::recovery::phase_pair_mixed_single_partition_retained_wire_is_typed_compatible_both_directions` |
| Neuron lib | `cell_journal::tests::phase_pair::exact_clone::recovery::phase_pair_clone_cold_restore_rejects_wrong_bindings_and_witness_without_writes` |
| Neuron lib | `phase_pair_gate_value::tests::phase_pair_gate_rejects_stale_config_clock_and_altered_advice` |
| Agentd 完整 `native_retrieval_physical_continuation` target | `original_retrieval_ack_reaches_one_real_turn_and_cold_history_cannot_send_again` |

没有改动上述断言或运行时源码。先执行完整实际 listing：Neuron 只允许恰好四个匹配且非 ignored 的用例，其他 ignored/filter-mismatch 单独完整记账；physical target 必须恰好一个用例且无过滤或 ignored。后续用原 `just test`、`--retries 0`、`--test-threads 2` 执行。接受同时需要真实 exit 0、完整 JUnit 身份/计数、无 failure/error/skipped/retry 元素及原 nextest 日志 PASS/summary 对账。慢用例注记和零 skipped 的原合法打印形式保留。

`just clippy` 仍按原 justfile 包含 `--tests`，范围为 Agentd 与 Neuron；不改为只 lint lib，不加入 allow，不做 fix，不把旧资格当本次检查。`just fmt --check` 使用原格式入口。

## 原生依赖和 Cargo 包选择

采用固定 Rust 1.96.0、just 1.58.0、nextest 0.9.143、DotSlash 0.5.9。Hepta 编译器仓库是已核的公共仓库，固定 `dc7c2d68440cc030426054e19665b6f20a85290a`。运行原 `hia/build.py --hepta-root ... --output ...` 的默认完整 native-selfhost 路线，要求 B1/B2/B3 真正产生固定 bootstrap SHA `515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a`、192 原模块、原 Gaussian allocator profile 和原 Cargo link 验证。没有用 seed-only、另一 compiler、伪造 link receipt 或旧安装目录。

此前真实 Cargo 选择错误来自只选 CLI 却指定另外两包的 feature。本次精确使用：

```text
cargo build --locked --offline
  -p codex-cli -p codex-hepta-infer-worker-host -p codex-hepta-neuron
  --lib --bin codex
  --features codex-hepta-infer-worker-host/gaussian-pairwise-worker,codex-hepta-neuron/hia-native
  --message-format json
```

构建记录必须实际包含 WorkerHost 的 `gaussian-pairwise-worker`、Neuron 的 `hia-native` 和同源 `codex` 的 production artifact。这条命令没有声称新构建 worker binary。五个选定用例的 physical fixture 实际通过 `HEPTA_COGNITIVE_TEST_CODEX_EXE` 启动同源 Codex；它不调用外部 Gaussian worker。两个原 feature 都保留；Neuron 自身 list/test 使用其原直接 feature `hia-native,gaussian-pairwise-native`。

在线准备只做固定工具、原 checksum V8 resolver、原 Buildifier dotfile 和一次 `cargo fetch --locked`，以后 Cargo 全部 offline。metadata 保持 `--all-features --filter-platform x86_64-unknown-linux-gnu`，没有改为 `--no-deps`。这次 fetch 保守覆盖锁内 manifest 需求，不能把原 Linux 五目标门宣传为全平台执行。

## 新 CI 资源配置与成本边界

这是显式新配置，**不是旧远端 24 GiB 配额的延续**：GitHub 默认 `ubuntu-24.04`，新 gate cgroup 12 GiB RAM、swap 0、2 CPU quota，同时实际 affinity 取两个可用 CPU。Rust debug info=0、incremental=0；原 debug assertions/overflow checks 不变。完整原监督器的 held leader、WNOWAIT、两次完整 /proc 组观察、先组关闭再 reap 保留；此外 systemd 的 control-group 在外层关停所有本 service 后代。

| 项目 | 冻结边界 |
|---|---|
| 真正 gate | 原 7200 秒 service RuntimeMax，内部 7185 秒触发；外层等待 7240 秒 |
| 整个冷 CI job | 240 分钟，包含检出、工具与下载、gate、证据上传；不是宣称每个阶段都会用满 |
| Cargo fetch | 1800 秒触发，15 秒终止尾段；没有自动测试重试 |
| target / Cargo home / native | 各 45 / 6 / 4 GiB 容量观察上限 |
| 冷准备空闲 / 运行剩余 | 至少 60 GiB / 至少 8 GiB；低于即拒绝，不删旧 target 或换 feature |
| 原始证据 | 512 MiB 上限；逐命令 stdout/stderr 各 32 MiB |
| 工具链下载 | 尚无这份 CI 的实际网络字节测量，明确为 null；安装后体积和超时分别控制，不把旧缓存大小充作冷下载量 |

GitHub 官方公布普通 Linux runner 为 16 GiB RAM、14 GiB SSD；这些名义值不能证明本门一定有 60 GiB 空闲。仓库原 `.github/scripts/hepta_runner_disk.py` 只对 GitHub hosted Linux 的三个明确未用 SDK 根执行既有受保护清理，然后本门重新实测容量。若仍不够，必须保留原失败并由 root 选择具有真实容量的新 runner 配置；不得删 source/cache 证明或降低验收来求通过。12 GiB 是对普通 runner 的新显式 CPU/RAM profile，实际是否足够仍待首次运行。

原官方资源页：<https://docs.github.com/en/actions/reference/runners/github-hosted-runners>。若需要更大规格，原说明：<https://docs.github.com/en/actions/reference/runners/larger-runners>。本包不假定组织已开通任何付费标签。

## 证据与结论层级

上传包含完整源清单、实际命令与原 stdout/stderr、所有 listing、两份完整 JUnit、原 HIA build report/native 文件身份、Cargo artifact feature/source 绑定、三件实际产品的全 SHA256 与 metadata、原进程组观察、systemd 原终态和 capacity 记录。这个首版 CI 没有上传大型完整 ELF 字节，不能声称已保管其可下载二进制；完整内容 hash 和产品/源码关联仍在。

只有 GitHub job 最终 success、systemd 原 Result=success/ExecMainStatus=0、driver RESULT=passed、FAILURE/CUSTODY_FAILURE 缺失、原子组关闭与证据上传成功同时成立才接受。若 RESULT 后超时，原 FAILURE 和外层退出仍可否决。任何未运行/解析/容量/构建/上传失败须保留自己的层级，不拼接成旧 2395 或最新主线全绿。

本版完成代码构造、AST/YAML/JSON 解析、全 120 字节/hash/Git blob 检查、原监督/验收函数逐字对比，以及上述 8 项机械回归。R1 workflow dispatch、Rust/Cargo/HIA 执行次数均为 0；R0 的实际失败另保留。最终启用由 root 审阅完整候选后创建独立 commit；本包没有移动任何 ref。
