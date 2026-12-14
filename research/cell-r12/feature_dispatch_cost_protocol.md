# 原 host queue 采样的持久恢复：接入协议设计

2026-12-13，America/New_York。基于 main b49 的 [typed feature 接线审阅](typed_feature_readback_review.md)。本文提出版本化接入协议，**未实现为生产 API、未执行新的恢复测试**。它专门解决“控制侧结果已经持久，而 Cell 原 host queue 尚未写回”的窗口，不承诺消除所有未知执行或费用。

## 1. 当前窗口

[`infer_cell_with_clock`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-neuron/src/cell_inference.rs) 先保存 admission，queue age 为 None；随后采样并立即调用 control，返回后才保存原采样。这样避免在第二次采样与 control 之间插入阻塞持久写入，却留下原测量丢失的窗口。

现有恢复先检查 queue age，缺失时返回 `UnmeasuredQueueCost`。这个保守行为应保留。把 None 改为 0 会低报真实成本；用恢复时钟差会把停机时间混入原等待；简单将写入搬到第二次采样之后、control 之前，则遗漏新增的持久等待，也需要重新检查 deadline。

## 2. 原测量随原请求进入同一个控制 journal

候选协议暂称 `DispatchContextV2`，只是设计名，不是现有 Rust 类型。受信 Cell owner 在原第二次采样后构造有界、不可变的上下文，随完整 feature 请求交给真实 control 组合根。control 在接触 driver 之前，将它与原请求、真实 reservation/assignment 一起写入同一个 `DurableInferenceControl` journal。

| 必需绑定 | 作用 |
|---|---|
| 完整 feature request 及其 digest | 身份覆盖向量、encoder/head/weights、generation 和输出契约 |
| Cell scope、operation、原 admission/snapshot/definition/frontier | 禁止另一 Cell、另一代或另一次调用移植费用 |
| 原 clock epoch、admitted_at、host_call_sample、host_queue_age | 保存测量来源、单位和时间轴 |
| 具体控制许可及 worker/asset 绑定 | 使用原 authority；上下文自身不产生 grant |
| schema、状态与容量预留 | 旧记录不被推断为含有新测量；未知调用仍占用原身份 |

设原采样为 `t_a`、`t_h`，同一 epoch 下精确满足 `q_h = t_h - t_a >= 0`，使用 checked arithmetic；`q_h` 不超过原 Cell 上限，`t_h` 仍早于原 deadline。其余字段逐项匹配原 admission。记录须来自原请求的受信控制 owner；digest 不认证调用者，也不证明其钟表诚实。

新增上下文必须有版本化语义绑定。如果改变 reservation/FinalUse 的载荷，就由原 issuer 授权新 profile；不能重用不覆盖该语义的旧授权，也不能由 adapter 自造 grant。同进程 owner 与跨机来源认证的前提分别处理。

持久 dispatch 与 driver 接触之间仍可能崩溃，因此记录只表示“可能已接触”。重启只查原请求，没有结果不允许重新执行。完整 typed receipt 仍在真实运行及输出契约验证后持久，再向消费者返回成功。部分 buffer、trap 或缺 terminal observation 不成为成功记录。

## 3. 恢复原测量后复用既有恢复入口

新增协调步骤由持锁的长期 Cell owner 执行，不能放进可能在超时后继续工作的纯 canonical worker：

1. 读取原 Cell pending；已存在相同完整测量时保留原值。
2. 对原请求只读查询 control 的原 dispatch context 与状态；不 submit、reserve、execute 或更换 generation。
3. 核验全部绑定、schema、精确时间关系与可信来源。缺失、未知、冲突或旧 schema 均不补值，保持 pending。
4. 仅用该已持久原 `q_h` 调用既有 owner 的测量记录边界；相同值幂等，不同值按冲突处理，不能覆盖历史。
5. 再调用原 `recover_cell_inference`，由它核对原 raw input 重编码、snapshot、request、deadline、typed receipt 和完整 runtime profile。

当前恢复函数只借用不可变 owner；外部先行协调可以保留该接口。若新增统一入口，应明确版本和独占写者，不暗改 V1 的 None 含义。晚到完成仍按原 deadline 决定是否弃权；保存原耗费不会恢复过期的动作权限。

现有 [Cell journal 的 `record_host_queue_age`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-neuron/src/cell_journal.rs) 会先核对原操作与请求身份，相同已知测量直接返回；新测量先持久再更新内存。这是可复用的落盘边界，仍需新协议提供可信原测量来源。

## 4. 可证明的有限恢复性质

前提是：单一 control writer；context 在 driver 前持久；成功 receipt 在返回前持久；读取来自原可信 owner；全部绑定验证；Cell 写入和 witness 继续服从旧契约。

- 控制成功记录与原 context 均可读，且 Cell 只缺最后一次 queue 写回时，可以恢复原 `q_h`，模型调用数不增加。
- 补写后再次崩溃，下一次仍读同一个原值；恢复耗时不会累加为新费用。
- 已存在的 `q_h` 不被重试修改；冲突控制记录不能被当成原请求的较便宜版本。
- 原 dispatch 或完整结果不可确认时，仍无法证明“不曾执行”，继续保持未决。

证明只依赖原值复制、精确匹配和单 writer 转换。两个 journal 没有因此成为原子事务；该性质也不是外部效果的一般恰好一次保证。

## 5. 成本范围

`q_h` 只覆盖 Cell 入口采样之后、control 调用采样之前的 host admission 等待。此前 actor 排队、传输、control 自身准入和实际计算按各自不重叠范围另记。control 新增的 journal 写入须由实际 queue/latency 契约覆盖，不能免计。

跨机单调时钟不能直接相减。保留 epoch 与测量域；无可靠关联的传输时延保持未测，不能把 `q_h + q_control` 改名为已测全路径成本。墙钟、排队、设备时长、能耗与货币费用也不是同一单位。NDU 使用预声明转换，已经扣除的部分不重复扣。

本协议仅恢复已有来源的原采样。worker 的真实 usage 若另外丢失，仍须原执行的观测与查回；上下文不能代造它。

## 6. 必要故障验收

| 位置或冲突 | 要求 |
|---|---|
| Cell admission 后、control 持久前退出 | pending 保留；缺控制记录不自动允许新计算 |
| control dispatch 持久后、driver 前退出 | 保留可能接触状态，重开只查原请求 |
| receipt 持久后、Cell queue 写回前退出 | 原 context 恢复原费用，真实调用数不增加 |
| 补写费用后再退出 | 冷重开同一值，不重复计价 |
| scope、operation、epoch、generation 或 snapshot 被替换 | 在写入测量、接受结果前拒绝 |
| 旧 schema、缺测量、控制写入未知 | 不补零、不刷新 deadline、不造成功回执 |
| late trap、部分向量或未观测终态 | 整批拒绝，不保存为 Succeeded |
| 已有 queue 与查回值冲突 | 保存冲突证据，不选择较低值覆盖 |

响应空间在调用前按实际序列化上界预留，包含 request/context/向量/receipt/编码开销，不能只算裸 i64 数组。复用原 owner 的锁、容量和 uncertain-write fencing，不能通过 sidecar 绕过。

应先让完整 typed 结果存储由真实工作器路径消费，再显式加入本上下文协议。仅建立类型或文档不关闭 P01 生产闭环、完整费用或 RSI。
