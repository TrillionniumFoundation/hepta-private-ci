# Gaussian migration 48 源 / 52 测试：重导出修复的独立 R1 控制候选

## 1. 当前结论

本目录是可供 root 审阅的后继控制候选，**尚未推送、触发或执行资格门**。候选保留原 48 源、52 个精确测试身份、13 条资格命令、资源预算、原进程所有权和产物收尾规则。生产修复只是在实际 `fmt_initial` 父像的一条重导出之前增加 `#[cfg(test)]`，新增 13 字节；其他 47 个源文件保持该实际父像的字节。

原失败为 run `53306869735`、attempt `1`、job `165085002842`，控制 commit `1123f069fb3cdad4713ba4300fa17ca32bd7518b`。完整 artifact `18471100916` 为 18,261,577 字节，SHA256 `b36f3f10fcec2391dcb787b4bb5274a875de1f7720782d82bd0fd7ad73bd6d8a`。原件已完整解包、逐成员 CRC 和 SHA256 核验。`scoped_fix` 返回 101，自动修复删除了测试仍需使用的 predecessor enum 重导出，造成 E0432。原 52 项是计划选择，实际选中测试尚未开始，不能记为“52 项失败”或当作本候选结果。

本候选尚未证明 Rust 编译通过、修复经 scoped fix 后保留、52 项实际发现及通过、其他显式 feature 兼容、真实数值迁移成功、可写 Gaussian target 准入或真实 RSI 收益。旧失败和此前其他门的成功均不转移为本轮资格。

## 2. 来源与最小生产改动

完整生产基线仍是 `dcf5832b31b24b0d8463a5d5b29901f5515d0f44`，根 tree 为 `847949d1b1242a374ba4ef707adc2629b7770a42`，`codex-rs` tree 为 `ba2c908a3895ad835326007b50756eba099f0f2f`。原完整 checkout 的 58,632 个源条目、1,525,117,952 字节仍须由原 guard 在新 runner 上逐文件重新检查。

直接改动父像来自原失败归档内 `gate/fmt_initial.source-capsule.json`，SHA256 `cdf5742535f5947b49d2d2869c6926da755b7e4f3c137bb9963d2524f1b7b442`，不是失败的 scoped fix 输出。目标为 `codex-rs/hepta-neuron/src/cell_journal_gaussian_origin.rs`：

```diff
 pub(crate) use view::GaussianOriginViewV2;
+#[cfg(test)]
 pub(crate) use view::GaussianPredecessorObservationV2;
```

| 对象 | 字节 | Git blob | SHA256 |
|---|---:|---|---|
| 实际 after-fmt 父源 | 12,135 | `b1b16bfdb8b6ca8f68e06d8136f56d6ddbbd7f87` | `f21eefe39927947fd6e466fc47bef92ad575c6642933410381faab38032cc619` |
| 修复候选源 | 12,148 | `72a35420f82f5a4bbd0d59fe83a393c7ecbe95a7` | `5cccb5b4047c45165f4edf9ba4b6f003d7aab81b3063f27b7a51816e414a429b` |
| 新完整 SOURCE_CAPSULE | 685,808 | `3474a49e33fbaae2ac8a803922deff7fd45f82a4` | `794e5754679fdcb0a7fbab5eaad29839ff510b258ba4eaa9e063bfa12aca42b2` |

`CANDIDATE_MANIFEST.json` 是已审最小补丁清单的原字节副本，SHA256 `21780257ad6881b5ae0dcf8c4562af5b52cf3e0003861234392739fa284464a2`。完整使用审计和 371 字节补丁保留在相邻 `gaussian_migration_featureless48_reexport_candidate_r1`。全 48 源中该类型共有 12 处精确引用，外部使用方属于由 `#[cfg(test)]` 控制的测试模块链。没有改成语义不同的 origin enum、添加 lint 抑制或删减测试。

新 capsule 的 `before_files` 保留**原固定 dcf 的 26 个完整父文件**；22 个新增路径在原完整库存中不存在。48 个 after-fmt 候选不能冒充 48 个新增，也不能替换原父像。37 个可变增量路径和 11 个不可变生产上下文保持原集合。新覆盖结果共有 58,654 个源条目、1,525,256,562 字节。`STATIC_ADMISSION_R1.json` 已逐项核对这些关系，以及每个源的长度、SHA256 和 Git blob；这属于保存字节及元数据检查，实际完整 checkout 的运行时 guard 尚未执行。

## 3. 计算路线与新身份

优先云计算资格的原记录位于 commit `dee0fb766476a929f2cbbbb68a37d6a6cda545f1` 的 `rsi_acceptance_anytime_r1/REFERENCE_EXECUTION_SUMMARY.json`，Git blob `7f3720398c018e7ecf64d91bf4c771de646f1e88`：Kaggle readiness HTTP 401；Colab 以 `COLAB_RUNTIME_NOT_TASK_OWNED` 拒绝，runtime/kernel submit attempts 均为 0，没有释放外部 runtime。本次只读读取配置主机和有效权限投影，没有发现 Colab/Kaggle 别名或直接工具；这不等于对提供商重新做健康探测，也不证明旧阻断永久存在。没有新的准入事实，因此不重复申请任务。完整投影和历史来源见 `READINESS_SNAPSHOT_R1.json`。

CPU 后继采用独立 GitHub `ubuntu-24.04` 作业。原 run 已实际通过 checkout、工具及冷 Cargo fetch 准备，并运行至 scoped fix，因此相同控制的基础依赖路线有实际执行证据。新 runner 的容量、权限及下载仍须当场准入。当前本地 `/tmp` 可用空间约 3.8 GiB，低于原 60 GiB 初始门槛，故没有在本机启动资格；也没有将 HeptaRuntime 普通进程包装成虚构的 `GITHUB_*` 作业。

新的 workflow 候选只放在本 research 目录，尚未写入 `.github/workflows`。root 审阅后可在同一新 commit 中发布目录及内容完全相同的 workflow 副本，并一次推送到任务研究分支。GitHub 官方说明 push 可按 branch 和 paths 联合过滤；此方案不依赖默认分支上的手动 dispatch。参见 [workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#onpushbranchestagsbranches-ignoretags-ignore) 与 [push event](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#push)。

| 绑定 | 新值 |
|---|---|
| branch | `research/cell-system-audit-20270102-47e68e3d` |
| workflow 目标路径 | `.github/workflows/gaussian-migration-featureless48-reexport-gate-r1.yml` |
| 控制目录 | `research/cell_system_review_20261231/gaussian_migration_featureless48_reexport_github_r1` |
| 唯一提交标记 | `[GAUSSIAN-MIGRATION48-REEXPORT-R1-ONCE]` |
| qualification key | `47e68e3d-gaussian-migration-featureless48-reexport-github-r1` |
| 事件、attempt | 真实 `push`，固定上述 branch，`github.run_attempt == 1` |
| 资源、bootstrap、unit、artifact 前缀 | `gaussian-migration-featureless48-reexport-r1` |

没有 workflow_dispatch 或定时入口。`EXPECTED_CONTROL_SHA` 取实际 `github.sha`；控制 checkout HEAD 必须相等，发布 workflow 和包内副本必须 `cmp` 相同，payload 必须符合 delivery manifest。root 须在推送前核对实际待发布 tree 和生成的 commit；`EXPECTED_CONTROL_SHA == github.sha` 自身不是“已独立审阅”的证明。attempt 1 拒绝平台 rerun；唯一标记和一次推送由本任务 owner 管理，这不是跨所有未来提交的全局防重放账本，后续提交不得复用该标记重开同一资格。

完整控制文本差异见 `CONTROL_DELTA_R1.patch`。`source_guard.py` 与 `qualify_ci.py` 和原控制逐字相同；`prepare_ci.py` 只替换资源目录前缀，`launch_ci.py` 只替换 systemd unit 前缀。其余变化限于新 workflow 身份、路径、来源说明、capsule digest 和 delivery pins。原 main R0 workflow、capsule、key 和 results 均未改。

## 4. 实际执行命令与依赖

**以下描述已准备控制将执行的命令，不是本轮执行日志。** 固定版本 [AGENTS.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf5832b31b24b0d8463a5d5b29901f5515d0f44/AGENTS.md) 要求 scoped fix / fmt 在测试之前，并使用 `just test`。其原文件 SHA256 为 `c3f80e8386eb170b00af1e21de40d770c4941e464915687e728e2d14a7e79480`；本地读取副本与固定库存一致。固定根 `justfile` 的 Git blob 为 `619dd8663edee70e2511edbaddcee80ebd811145`，SHA256 为 `8f0566b32f7c54bbc1bc6ce9ed777da277e33d9031ae6a5f4ef2f35db99162ed`。

workflow 分别 checkout 精确控制 commit 至 `control`、完整 dcf 生产基线至 `source`，先运行固定 `hepta_runner_disk.py --phase prepare`，再执行：

```bash
python3 -B "control/$CAPSULE_REL/prepare_ci.py" "$GITHUB_WORKSPACE/source"
```

这创建全新私有资源根，检查完整父像、源、容量和 delivery pins。工具准备沿用原 action commit 和版本：Rust `1.96.0`，组件 `clippy,rustfmt,rust-src`；just `1.58.0`；nextest `0.9.143`；DotSlash `0.5.9` 下载包 SHA256 `ba6b6908c69db8264efdb8ee32f4906284ea3b77247c611339b5f60160cc5691`。Linux 包保留原 `build-essential binutils pkg-config libssl-dev libcap-dev clang libclang-dev cmake protobuf-compiler`。实际工具路径、字节和 SHA 在 launch 前冻结，之后复核。

`CARGO_HOME`、target、临时目录和 DotSlash cache 全属新作业，不复用原失败目录。冷依赖准备只执行一次 `cargo fetch --locked`，保留完整 stdout/stderr 和 lock SHA；资格期间设置 `CARGO_NET_OFFLINE=true`。固定 lock SHA256 为 `4eb8cbb2839eca79d043e7d7b283115122a491fb25f1d13fbff915a2ff9b3b39`。最后 workflow 运行原监督入口：

```bash
python3 -B "control/$CAPSULE_REL/launch_ci.py"
```

以下 13 个 label 的 argv 与 timeout 已和原 `PROTOCOL.json` 做对象等式检查，均不变。全部由 qualifier 顺序执行，工作目录为新 `source/codex-rs`；不应脱离监督器逐条手工运行。

| 顺序 / label | 命令；FILTER52 精确原值见下文 | 上限秒 |
|---|---|---:|
| 1 rustc_version | `rustc -vV` | 60 |
| 2 cargo_version | `cargo --version` | 60 |
| 3 just_version | `just --version` | 60 |
| 4 nextest_version | `cargo nextest --version` | 60 |
| 5 fmt_initial | `just fmt` | 600 |
| 6 metadata | `cargo metadata --format-version 1 --locked --offline --filter-platform x86_64-unknown-linux-gnu` | 300 |
| 7 scoped_fix | `just fix -p codex-hepta-neuron --locked --offline --no-default-features` | 2400 |
| 8 fmt_final | `just fmt` | 600 |
| 9 fmt_check | `just fmt --check` | 600 |
| 10 scoped_clippy | `just clippy -p codex-hepta-neuron --locked --offline --no-default-features` | 2400 |
| 11 build_library | `cargo build -p codex-hepta-neuron --locked --offline --no-default-features --lib --message-format json` | 1200 |
| 12 list_selected | `cargo nextest list --message-format json --cargo-metadata @EVIDENCE@/metadata.stdout -p codex-hepta-neuron --locked --offline --no-default-features --lib -E FILTER52` | 1200 |
| 13 selected_tests | `just test -p codex-hepta-neuron --locked --offline --no-default-features --lib --retries 0 --test-threads 2 --success-output immediate -E FILTER52` | 300 |

`FILTER52` 只是表内显示名；实际 argv 最后一项完整保存在 `PROTOCOL.json` 的两个对应 command 数组中，两处完全相同，没有占位符。`@EVIDENCE@` 是原 qualifier 的唯一替换项，绑定为本 run 的 `evidence/gate` 绝对路径。`EXPECTED_TESTS.json` 保留原 25 retained + 27 structural 测试身份，SHA256 `e3078b114472b78423859930424b31373f8e01e9b081081b7831173627437e13`。

原 nextest 配置 `codex-rs/.config/nextest.toml` 的 Git blob 为 `96ebcbadd2172c31acd047ed8c2b092ffb4c8b79`；默认 retry 为 1，所以不能删除本门明确的 `--retries 0`。本门还要求实际 JUnit 无 rerun/flaky/error/failure/selected-skip，保留所有选择外过滤/ignored 身份，不能误写成“全库没有 skipped”。

## 5. 原资源、owner 和结束条件

| 条件 | 保留值 |
|---|---|
| 初始磁盘 | source 所在盘和资源盘均至少 60 GiB 可用 |
| 主机内存 | 至少 14 GiB 实际总内存；作业 MemoryMax 12 GiB，swap 0 |
| CPU | 两个实际 affinity CPU，CPUQuota 200%，Cargo jobs 2，test threads 2 |
| 可变资源 | target 最多 45 GiB；Cargo home 最多 6 GiB；运行剩余磁盘至少 8 GiB |
| 资格时间 | qualifier 总 deadline 7185 秒；systemd RuntimeMaxSec 7200；外层 wait 7240 |
| 上层 CI | job timeout 240 分钟；资格 step 122 分钟；各准备步骤上限不变 |
| 原始记录 | 每个原始流最多 32 MiB；总 evidence 最多 512 MiB |
| ELF 与归档 | 单测试产品最多 2 GiB；完整产品 ZIP 最多 256 MiB |
| 重试 | 自动资格重试 0、selected tests retries 0、CARGO_NET_RETRY 0 |

命令拥有原直接子进程身份、session/PGID 和 unreaped leader；观察空组后才 reap。异常保留原 stdout/stderr、intent、child identity、receipt、cleanup、CALLS、完整 partial source diff 和 capsule。外层保留原 `sudo -n systemd-run` 的独立 unit、`KillMode=control-group`、`OOMPolicy=stop`、`TasksMax=4096`，要求终态正确且 cgroup 实际为空。原命令 receipt 的 `descendant_escape_isolation_qualified=false` 保持，不把原组观察扩大为任意逃逸后代的证明。

通过须同时满足 13 命令成功、实际 nextest 中原 52 项各出现一次且非 ignored、52 PASS / JUnit / summary 一致、原测试 ELF 执行前完整封存且执行后不变、完整最终 source/tool 身份不变、`RESULT.status=passed`、无 FAILURE/CUSTODY_FAILURE、外层成功且 cgroup 关闭、最终完整 artifact 上传成功。提交一个结果 JSON、看到部分 PASS 或上传旧归档均不满足这一合取。fmt/fix 的所有真实变化仍需在提升生产前单独做语义审阅。

## 6. 静态核验与尚待执行项

本轮只执行了新编写的元数据装配/校验程序、Python AST 解析和 YAML 解析，没有 import 或运行四个资格控制入口，没有启动 Rust、HIA、科学程序、GitHub workflow 或云任务。已核原 26 父像、22 新路径、11 不变上下文、48 候选身份、完整库存容量、13 argv/timeout、52 filters、资源对象等式和控制差异。新文件的真实长度、Git blob 与 SHA256 列于 `DELIVERY_MANIFEST.json`。

真实执行还需证明新 runner 完整准入、测试重导出经 fix 后存活、无其他编译错误、普通无 feature library 产物正确、真实 52 项发现与通过、原 ELF 和完整终态收尾。若一步失败，应保存新失败原件并从首因继续；没有自动第二次运行，也不覆盖原 key 的历史结论。
