# 真实 terminal learner 的 attempt 结算缺口与最小接线
固定研究源：f2db14d04e31a842105cc7ae7454cdf804333b4f。本文是源码审计与候选接口边界；没有候选执行、编译、AST、模型或 H 调用。

## 已实读关键来源
| 路径，均位于 codex-rs | 固定 blob | 本次范围 |
|---|---|---|
| hepta-agentd/src/shared_terminal_runtime.rs | 281c583dd161cfbf7095e28031f7919566ab8c4a | 全文 497 行 |
| hepta-agentd/src/shared_terminal_runtime_protocol.rs | 459c73e894fcfbb69bd4473b69b3f08b48e29a28 | 全文 319 行 |
| hepta-agentd/src/shared_terminal_runtime_observed.rs | 3e7977bd4cbdce48af9600244c389f56d6c69e04 | 全文 101 行 |
| hepta-agentd/src/shared_terminal_observed_training.rs | 484c4fe1b06fd34309e9f282fc3f1dc405b51a9b | 全文 115 行 |
| hepta-agentd/src/shared_terminal_process_memory.rs | 5664d0030a9f47f1bd6424c69b3d90e691a8f31c | 全文 282 行 |
| hepta-agentd/src/shared_terminal_table_update.rs | a46f78852887b25d87818d503565e0b428d5ec46 | 全文 276 行 |
| hepta-agentd/src/shared_terminal_table_update_runtime.rs | e40d3a6207a8fd19b74274b36c0a9834a017ba16 | 全文 260 行 |
| hepta-agentd/src/shared_terminal_source_binding.rs | 3ba1e4ceaf696293b124931baeb001e7accae34e | 全文 287 行 |
| hepta-bellman-operator/src/owner_terminal_observed.rs | 51b42dca2ca29c70a583771f74d7c093d2e61302 | 全文 165 行 |
| hepta-bellman-operator/src/work_control.rs | e5d070ea8162e98353961aa133636c5d965bbfdc | 全文 122 行 |
| hepta-neuron/src/witness.rs | e9e4e7301a7a244c54afc681befd8796b23e496b | 全文 269 行 |
| hepta-learning-ledger/src/durable.rs | 5341095ea62c2738bec3ddacdf7974daa8698a53 | 全文 423 行 |
| hepta-agentd/src/intuition_policy.rs | 1cb7ac1d96134ea35f5fda4aaaab702f40376461 | 61–160，实际共享 writer 锁 |
| hepta-neuron/src/cell_journal.rs | 2807a61ca0345820f3ff1f3a43f1812129d2d4e7 | 1–180，已有 inference journal 与恢复 |

实际签名 native fixture / runtime training 主测试 / table-update helper 已读，分别 49fae80e42ff7692fe9260c3bce604f9fc194de8、f71eb65b93faf8efeea1f85c0d9fcfdbab2829df、8ec2a40075aa33f01d9d97c14922fcf984d38d1a。
已有 18 件 ledger 专题审计 a9a8ce66961513432a173647f66084cfbdde0c6d 与来源账 084f3ed6602910928e902e8c751d46ae52834ae1 已读；本表未声称全文重复所有历史源。

## 现有行为已经成立的部分
真实 LedgerWriter 由生产 intuition sink 的同一个 Mutex 持有；with_writer 不把 guard 跨 async Memory I/O 传出。runtime 单一 &mut self 串行处理已准入队列。
TrainTerminalTableV2 从真实 resident/base/current registry 出发，核 canonical full-mean scope、下一 generation；真实 Evaluator freeze、Generator source relation、controlled fit、再次 freeze/current base/source 校验都已接线，不能称没有 owner→fit。
fit_observed_v3 在真实 sample/cell 完成之后累计，捕获原 Result 和部分完成计数，记录 Instant 区间；普通失败不会被成功构件覆盖。WorkControl 保留原 deadline / monotonic cancel / max_operations；多次 checkpoint 不是累计扣费账。
Process V2 保留有界 /proc/self/status 原字、PID、VmHWM/VmRSS、前后两窗口及独立 memory refusal。它是 Linux 报告的全进程高水位，包含过去与并发工作；不是 fit-exclusive working set，旧 peak_working_bytes=None 必须保持。
原 inference 的 durable admission / queue age / readback，及真实 publication ACK/retry 都存在。它们没有记录这次训练 attempt 的失败成本；不应删除、重用其事件标签或把它们当作训练结算。

## 准确缺口
当前训练请求没有 durable attempt ID，cloneable model handle 只是 process-local owner/slot；不能拿 publication operation_id 顶替。
成功或普通失败的 fit/work/process observation 只在返回结构中。runtime 最后 admission 检查可能把成功候选拒绝，再发送 oneshot；消费者取消或进程死亡均可能丢失这份训练事实。
只在 train_terminal_table_update_v2 内落 final 会漏外层 admission 变化。durable final 的接线点应位于 runtime.run 的最后 admission 检查之后、response.send 之前。
None、未返回、panic/强杀和持久写不确定不等于零花费。已知 fit 未进入只能说明该 fit 未执行，不能说明预检查 / owner I/O / 内存观测 / 结算 I/O 零成本。

## 最小版本候选约束
新增 opt-in owner 文件句柄与单独版本化 TrainTerminalTableSettledV1 / 同 attempt 只读查询；原 V2 入口、签名、source grants、writer 锁和 publication 权限不变。
start 必须先 fsync + 独立 witness 确认，再进入原真实 V2 代码；final 必须保存最后拒绝之后的原错误与已观测 prefix。写 final 失败时，活回复同时保留原 attempt 与存储错误，成功候选不得继续作为已结算成功返回。
新文件用途只为训练事实；使用既有 FileAnchorWitnessStore 的独立 scope/单调 anchor 原语，不把 cost 编造为 CreditBatch 或 publication。
恢复只读原 attempt；start 没有 final 保持 unknown，不自动重训、补零或退款。未见某 ID 只有在完整且可信的历史前缀下才可称未开始；尾部不完整 / 写不确定时不能推出未执行。
start 前应预留 final 的字节和 witness 槽；当前 witness 单次严格递增且最大 4,096 条，不能假设 CAS 可对同 anchor 重试。恢复不自动推进 witness / 截尾 / 生成训练结果。
初次创建与恢复必须显式区分；历史缺文件不得当新 bootstrap。host 提供同 agent/workspace 的原独占文件和独立 witness，hash / 文件句柄本身不构成新的 owner 授权。
结算只覆盖真实 terminal mean-table 学习；不会因此闭合 SparseConfig、全局 NDU improvement、完整预算累计收费或 working-set memory。生产候选源码与正常 fixture 回归将在同一隔离补丁中给出，尚未执行。
