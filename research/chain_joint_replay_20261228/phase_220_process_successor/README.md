# LEARN-220 · 持久来源失效与新进程消费

**结论 [已验证]。** 本轮补齐了受控混合 Cell 在进程退出后的实际后继使用、来源失效和替代来源恢复。每轮由同一 Rust 单测顺序启动 11 次独立的系统进程。新进程只从测试目录中的完整表配方、提案、各自的日志和见证恢复。任务驱动来自固定测试夹具，沿用原先的两个记录式控制端口。所有权根、学习权、用户撤回许可、外部采用和质量收益仍不在证据内。

**关键区别。** 生产者的来源变化只约束自己的所有者。已接受后继的另一份日志仍能见证此前提交的数值检查点。本轮在两份日志中分别显式执行来源重置，验证第二次重启后，消费方的两个受测分区均拒绝携带旧来源的新任务。原操作仍可按原请求完整回放。原生接口没有给出跨所有者自动传播、同时提交、全局停用或外部许可的证明。

## 输入与运行

| 对象 | 值 |
|---|---|
| 联合树父本 | `6020fe84ee6d449de3507cdec130cfc91ba94a25` |
| 正式受测暂存树 | `abc54a9628cbfa09dc3b7b8e484907cdf3e083ad` |
| 增量补丁 | `process.patch`，14,758 字节，SHA-256 `97c3e0a2c372f4f5644e9136ea5779042a4836ca429d03dbca77a145abba5423` |
| 相对私仓 `caa24109` 仅叠加 216 的对照树 | `0b0e0161a5ee46665c97ff815ad3bea5cce6be98` |
| 该对照再叠加 220 的投影 | `6323b859a98083795847f15ebdde12be49c16751`，只重建 Git 树 |
| 运行工具 | Rust 1.96.0，just 1.58.0，Cargo 离线锁定，构建与 nextest 均限制 2 并发 |
| 宽选择器 | 8 项通过、325 项未选。含原 7 项对照和 1 项新增。原 mixed 全部五个 Sparse 输出回归有 1 个慢标记，最终通过 |
| 精确复跑 | 同一树、同一新增选择器 1 项通过、332 项未选。重复执行不增加样本量 |

仅向 `codex-rs/hepta-neuron/src/cell_mixed_successor_tests.rs` 末尾增加测试子模块声明，新增 `cell_mixed_process_tests.rs`。复用 216 的 `observe`、`receive`、`table_for` 和 `Ports`。两个文件的对象号在 `target.json`。本轮所有外层和子命令退出码均为 0。仓库 `just fmt` 同时格式化了独立副本中的 4 个与本轮无关的旧 bridge 文件，逐件核对原对象后将这 4 个恢复，最终差异严格限于两份测试文件。两文件 rustfmt 通过，stable 提示 imports_granularity 只在 nightly 生效。普通含依赖 Clippy 及本包 `--no-deps -D warnings` 通过，既有 infer-core 的 len_without_is_empty 和未使用 imbl 补丁警告保留。未扩大为全依赖严格通过。本轮未运行训练、模型推理基准或真实服务。

按照 216 的依赖版本在独立目录复制只读源与依赖缓存，未复刻旧 target，私有新 target 结束时 87 MiB。执行前后均采集剩余空间，采样不能证明每个瞬间的剩余空间。结束后只释放了新隔离副本中临时重复的 registry/git 缓存。旧工作树、原始数据、旧缓存与旧进程均未改动。

## 11 个进程的验收边界

| 顺序 | 子阶段 | 由原生断言约束的行为 |
|---|---|---|
| 1 | `source` | run1 两个分区首次提交。Temporal Memory 在 10 微秒，Sparse Plasticity 在 40 微秒。按同一日志头和共享锚读出间隔 30 的提案并落盘 |
| 2 | `admit` | 用源端当前见证逐字节复算，确认等于固定归档配方，才允许创建 run2。新运行从空检查点开始，Memory 时间常数 30，记录两次 Memory 与一次 Sparse |
| 3 | `consume` | 关闭前进程后新开日志，先零调用回放，再发起新 Memory 操作。编码器实际读出 `[0,2Q]`，新决策与当前见证完整相等，独立保存检查点摘要 |
| 4 | `fence-source` | run1 的两个分区分别重置来源，写入者代次 2 |
| 5 | `fence-consumer` | 原 run1 提案已不能取得当前见证，run2 原登记仍可读。对 run2 两个分区另行显式重置，清除数值状态 |
| 6 | `denied` | 冷开后原操作按历史回放；不能用该查询读取当前状态。两个旧来源的新请求各得 `StaleSource`，新调用计数为 0，整个夹具目录在子进程前后按文件名和字节比较完全相同 |
| 7 | `rotate-source` | 仅 run1 明确切到替代来源，写入者代次 3 |
| 8 | `new-source` | 新进程确认代次 3 与初始空状态，新观测为 200 和 290 微秒，得到间隔 90 的新提案 |
| 9 | `readmit` | 只接受新来源逐字节复算的提案，旧提案不匹配；单独创建 run3 并首次执行 |
| 10 | `reconsume` | 新进程在 run3 消费，编码器读出 `[0,3Q]` |
| 11 | `replay` | 再冷开后，run2 旧来源继续受阻，run3 新记录仍可见证。两路原操作回放零新增调用，所有持久文件逐字节不变 |

这里 `Q=2^24`。首次和替代任务均由上一状态 4Q、当前驱动 0 和固定间隔 30 得到对应的 2Q、3Q，原生第三次请求实际读到这些值。两份候选都是同一代 1 基座的**代 2 同级后继**。写入者代次 3 和名称 run3 不代表模型升级到第 3 代。

## 正式接纳边界

* **[已实现]** `cell_population.rs` 第 68、130、202、215 行分别承担完整表打开、逐次执行、当前见证和显式来源重置。`cell_owner.rs` 第 225 至 268 行检查无待执行推理、来源非零及写入者代次递增。每次重置仅改变对应分区。`cell_journal.rs` 第 161 至 180 行先持久化重置记录，`cell_journal_codec.rs` 第 200 行负责恢复该记录。
* **[已验证]** `cell.rs` 第 165 至 169 行先按语义匹配已提交操作，同一请求直接返回原决策。新操作经第 82 至 84 行检查来源。当前见证还须通过 `cell_journal_export.rs` 第 57 至 100 行的在位检查。这解释了同一份历史回执可被再读、但旧来源无法触发新工作的区别。子进程通过当前测试二进制和完整测试名启动。父进程等待子进程正常退出，并核对测试确实运行一项后才输出阶段标记。证据按调用数计，不声称 11 个互不复用的 PID。
* **[理论可行]** 须由真实宿主把既有权威来源变更映射到每个已使用该来源的消费者，并分别保留完成证据。该映射及身份、时序、部分完成处理未由当前测试实现。
* **[未解决 / 纯概念]** `cell_update.rs` 的通用提案仍使用默认 Sparse。正式的训练、授权重授、后继发布、自动跨所有者失效传播及切换期间的多方一致性没有通过本例验证。这里不生成任何外部批准、信用、签名或采用证明。没有修改运行时的权能。

## 复核

目录内仅需 Python 标准库。自包含重建两条 Git 路径、两份测试文件、命令与摘要、原始 8 个名字和每轮 11 个子阶段。nextest 的成功详情会重复输出名字，只用 Summary 之前的运行记录作分母。压缩输入只含前一版测试模块和目录、来源清单。日志投影移除了绝对路径、运行 ID 及无关诊断源码，保留原日志摘要和字节数供原机反查。离线核对无法从投影还原已脱敏行，也不构成外部独立签收。

```bash
sha256sum -c SHA256SUMS
python3 -IBO verify.py | cmp - verified.json
python3 -IBO tests.py
```

原生复跑需准备独立、可写的联合父本和预备好的离线依赖，指定 `PATCH` 为本包补丁绝对路径、`PRIVATE` 为私有工作目录。不得在已封存工作树套用。

```bash
set -eu
test "$(git write-tree)" = 6020fe84ee6d449de3507cdec130cfc91ba94a25
git apply --check "$PATCH"
git apply --index "$PATCH"
test "$(git write-tree)" = abc54a9628cbfa09dc3b7b8e484907cdf3e083ad
export CARGO_HOME="$PRIVATE/cargo" CARGO_TARGET_DIR="$PRIVATE/artifacts"
export CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=2 NEXTEST_TEST_THREADS=2
export CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export RUSTUP_TOOLCHAIN=1.96.0 GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL=file
cd codex-rs
just test --locked --retries 0 -p codex-hepta-neuron --lib --success-output final -E 'test(/^cell_journal::tests::temporal::mixed::/) | test(=cell_journal::tests::temporal::typed_trace_cold_reopen_replays_without_model_and_next_encoder_consumes_state) | test(=cell::tests::updates_are_next_generation_bounded_candidates_and_do_not_mutate_live_state)'
just test --locked --retries 0 -p codex-hepta-neuron --lib --success-output final -E 'test(=cell_journal::tests::temporal::mixed::successor::process::fresh_process_uses_the_accepted_trace_then_fences_and_replaces_the_source)'
just clippy --locked -p codex-hepta-neuron --no-deps -- -D warnings
just clippy --locked -p codex-hepta-neuron
```
