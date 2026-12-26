# CellEdge 后端状态保留：原生回归与修复

## 已证明的结果

`CellEdgeEncoderV1` 原先把嵌套 `SharedEncoderOwnerV1` 的全部错误变成 `SharedEncoderDriverError::Rejected`。这会丢失 `Unavailable` 和 `Indeterminate`。外层 `FrozenCellActionHeadV1` 依靠后者保留原始 attempt 并拒绝新 dispatch；丢失错误类型会破坏这一组合语义。

本次仅改变两份 Rust 文件：原样传递 `SharedEncoderError::Driver(error)`，明确枚举其余验证错误并继续映射为 `Rejected`。没有修改权限、模型更新、adoption、FinalUse 或签名协议。

两个新增回归在未修复源码上均按预期失败，随后完整 neuron 库 **424 项全部通过、0 项跳过**。这里的结论是实际 Rust owner/driver 组合的错误传播与防重复调用，不是在线训练、外部教师接入或 PoUW 有用性已成立。

## 固定源码与发布基线

- 发布父提交：`8f3ad9ed419dd9017fdf13c117a752649bfd8ead`。
- 父 tree：`52496132ecdd6d3ee7a64695f752fe2e55fe7fc1`。
- 父分支：`integration/reserved-policy-owner-20261206-f0372`；[PR #8052](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8052) 在核验时仍未合并。
- 默认 main 在同次核验中仍为 `494689d10dde0883f9140b9ed6c42f1c97833fac`。
- 独立原生目录：`/home/qian-qi/hepta-edge-status-dcd208d0bfcd/source`，原 host `desktop`。
- 安装前逐个验证 **11,434 个非 qualification 跟踪 Git blob**，包含执行位和符号链接身份，零偏差。没有声称 checkout 了 submodule，也没有把 native 整树冒充发布树。
- 最后再次核对同一 11,434 路径，只有预定两份 Rust 源不同；精确 Git blob 与 SHA-256 在 `final-source-verification.json`。
- 云端工作区随后离线。发布使用原生读取的真实最终字节，以固定父 tree 为基础构造新 Git tree；不依赖云端未提交工作区恢复。

## 行为回归

1. `edge_preserves_backend_status_and_counts_failed_work_for_both_topologies` 覆盖 Direct/ReLU 两条实际 CellEdge 路径，以及 Unavailable/Rejected/Indeterminate 三类真实底层 driver 返回值。断言精确错误类型、一个底层调用、一个失败工作记账，无虚构 upstream/输出成本。
2. `edge_indeterminacy_keeps_outer_action_head_fenced_without_redispatch` 组合实际序列化 CellHead、真实 `CellEdgeEncoderV1` 与外层 `FrozenCellActionHeadV1`。不确定首次调用保持原 attempt；相同 request 精确读回，新 request 返回 `DispatchFenced`，底层总调用数仍为 1。

初始失败日志明确展示 `Rejected != Unavailable`、`Rejected != Indeterminate`，不是编译失败或测试未触达断言。

## 验证命令与原始结果

所有命令在独立 source 的 `codex-rs` 目录执行。Rust 1.96.0，CPUQuota 200%，MemoryMax 16 GiB，nice 5，两个 Cargo 构建任务，nextest 两个测试线程，不做自动重试。

| 阶段 | 命令 | 结果 |
|---|---|---|
| 旧码回归 | `just test --locked --offline -p codex-hepta-neuron --lib -E 'test(cell_edge::tests::edge_)' --test-threads 2 --retries 0` | 2 FAIL，422 未选择；exit 100；31.384 秒命令墙钟 |
| 修复后库测试 | `just test --locked --offline -p codex-hepta-neuron --lib --test-threads 2 --retries 0` | 424 PASS，0 skipped；exit 0；101.347 秒命令墙钟；83.234 秒测试 |
| scoped lint | `just fix -p codex-hepta-neuron --locked --offline` | exit 0；无源码变化；保留 4 条既有 test lint warning |
| 最终格式化 | `just fmt --base HEAD` | exit 0；只改变测试文件的 import 顺序、空行和换行 |
| 最终源核验 | 比对全部原始非 qualification Git blob，并 `git diff --check` | 精确两文件差异；exit 0 |

依照 AGENTS，最终 fix/fmt 后不重新运行测试。受测源到最终源的全部差异保存在 `formatter-only.diff`；生产源码 SHA-256 完全相同。测试、fix 和 fmt 的原始 stdout/stderr/receipt 均保留，空 stdout 是实际零字节文件。

使用原 cache 前持有其真实 `runner.lock` 非阻塞排他锁，device/inode 为 `2050/55876396`；没有创建替代锁或杀死任何既有 Rust 作业。native runner 源码与作业 ID 在本目录。`test-after` 首次远程启动因连接中断返回不确定；保留该身份并检查原 job 目录、systemd unit、阶段目录均不存在后，才执行带同样缺失断言及 create-only 阶段目录的恢复运行。实际通过的日志只属于恢复后的单个作业，没有把 launch_unknown 当作成功。

## 文件索引

- `regression-before/`：未修复源码的原始失败与 source-before。
- `test-after/`：完整库验证与实际受测 source-before。
- `fix/`、`fmt/`：最终机械处理的真实日志；fmt/source-after 为最终源清单。
- `install-receipt.json`、`source-fix-install.json`、`final-source-verification.json`：安装、唯一源码替换、最终完整投影核验。
- `native-runner.py`：命令、资源、原锁和源快照记录逻辑。
- `AUDIT.zh-CN.md`：学习相关当前代码能力与剩余生产连接，区分发布候选、main 和本地研究草稿。

## 限制

本次运行的是 neuron lib，未重跑整个仓库、跨 host 的 daemon 服务或实际 GPU/外部模型调用。Rejected 与 Indeterminate 的语义来自现有 driver/outer-owner 合同；回归使用可控失败 driver，保留真实 owner 组合。改动不宣称为所有可能的 wrapper 证明错误语义，也不替代外层 durable journal 的冷恢复规则。
