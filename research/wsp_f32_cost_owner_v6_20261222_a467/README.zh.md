# 持久整事务成本 owner v6

本目录是隔离研究实现，在固定 v4 全对象原字事务之外增加持久成本 owner；没有更改 v4、线上路由、模型参数或原数值合同。r2 实际 durable job 为 `1a29d3534fc-d253-95d0`，退出 0。r1 原源码、结果与数据库全部保留。

## 机制与边界

`cost_owner.py` 绑定规范 JSON 成本合同、完整父 head、父 artifact、原代码 lease、请求摘要与启动时间。完整写集的前向和逆向页数、函数调用数、每页 CPU cap 先合计准入。每页 500 ms 原生墙钟对应原 runner 的 1 s 子进程 CPU hard cap；缺失返回时不退还保守 cap。

同一 SQLite owner 持久化事务、页调用意图、质量操作键及预算。调用前先记账；原进程消失后，新进程看见 running/unknown 与未结清保留，拒绝新 key 重置额度。原父对象持续有效，部分页不会成为活动参数。已完成相同键重放先查缓存，不回调质量验证器、不重复 native、不增记成本。

`bounded_backend.py` 保留原 worker 的 lease、profile、signature、buffer admission 与 native 绑定，只收窄原 runner timeout；不是线上 MCP 权限替代入口。Linux 主线程以 SIGPROF/SIGALRM 限制阶段 CPU/墙钟。原事务 boot ID + CLOCK_MONOTONIC deadline 持久保存，进程重启不重置。原 runner 仍负责子进程组清理与确认终末；原 5 s 清理窗口预先保留。

r1 看门狗最终清理记账观测超过 150 ms。r2 新合同明确预留 10 ms 宿主清理 CPU，工作信号预算扣除该量，并增加实际观察不超过 150 ms 的断言。它没有证明操作系统调度误差恒为零，也不是跨环境硬实时保证或整个研究活动的全局预算。

## 原始实测

| 指标 | r1 | r2 |
|---|---:|---:|
| 已返回报告中的 native 函数调用 | 12,297 | 12,297 |
| native 子进程报告 | 25 | 25 |
| 驱动全程墙钟秒 | 9.965524 | 10.083165 |
| 宿主 CPU 秒 | 1.189256 | 1.200809 |
| 子进程 user + system CPU 秒 | 1.956695 | 1.969556 |
| 150 ms 看门狗实际累计 CPU | 151.864706 ms | 141.198133 ms |
| 相对额度观察过量 | 1.864706 ms | 0 |

两轮均执行完整 6,142 字合成前向和逆向：12,284 次标量函数调用、12 个子进程。实际 Pocket 父矩阵 3,070 字恢复通过 6 次 buffer 原生调用完成，整份 2,359,296 B 父对象逐字恢复。输入是固定原父 norm anchor，0 模型前向、0 训练、0 新质量采纳。字节事务不证明任意 nested-factor 与 merged-effective 推理等价。

拒绝和恢复覆盖完整计划页数/调用数/CPU/墙钟不足的零派发、bool 冒充整数拒绝、失配质量 receipt 同键重放与改参冲突、变更合同重开拒绝、前向及逆向第二页失败、真实 CPU burn/墙钟超时、冷进程原截止时间、真实 `os._exit(77)` 意图后退出、原 lease 释放拒绝。

`native_invocations_with_unknown_call_count=0` 只统计已返回 backend 报告。失败、进程死亡和权限拒绝的 ledger intent 另外保存，未得到的测量为 null；不能解释成所有尝试均已知或零历史成本。未知不自动回放、不伪造成功回滚。

## 可复查证据

固定 Compiler `329f2fa161091262ae6f24bff91256a66047e4f5`；worker `dbc6ba2d8e0723f5cc6e5a827bf875dde17688988125a778d56afbc7c761e08e`；backend `3169c6de033d124fd2fbdbe3f7d0db82ac223a8e886483001636dbe16c0b828e`；catalog `28673df88e8a1af7403b68c200f6c39df3f63bc9b3b491e349db07326395be2f`。

- `SOURCE_MANIFEST.json` 为 r2 实际执行前源码 pin。
- `RESULT.json` 与 `INVOCATIONS.private.json` 是 r2 原始结果与 backend 报告。
- `prior_r1/` 保留旧实现与 150 ms 过量原结果，不回填。
- `H_RECEIPTS.private.json` 保留两个原 durable job 的启动及终末观察。
- `ARCHIVE_MANIFEST.json` 列出两轮 78 个源码、SQLite、成本账本和子进程文件，解压合计 3,455,310 B。
- 私仓 `hepta-private-ci/research/wsp_f32_cost_owner_v6_20261222_a467/evidence.private.zip` 为 683,293 B，SHA256 `8fe33e3f7d134c4bff39ba27dfd116e9610a5eac880f2842b64811514726ab65`。

ROG 原目录：`/home/qian-qi/wsp-hia-integration-20261222-a467/f32-cost-owner-v6-r2/`。新资格必须使用新隔离 owner，不能清空旧 unknown 状态后重放。

## Native 与宿主职责

| 职责 | 实际执行方 |
|---|---|
| 每页 F32 非有限检查、旧字 CAS、写入 | 固定 HIA v9 编译后的 native 函数 |
| 标量 old/new word 对照 | 固定 HIA 标量函数 |
| 全写集拆页、页数/预算规划、完整 SHA | Python 宿主 |
| 原子 owner、质量键、lease 关联、SQLite 意图 | Python 宿主 |
| 原生隔离、CPU/内存/进程组限制 | 原 HIA runner + OS |
| 阶段 CPU/墙钟、持久累计合同 | 新宿主 owner |
| 模型质量、真实 NDU 评估、候选生成 | 本目录没有执行 |

本版本闭合的是隔离 owner 的持久整事务预算机制。默认服务仍为 catalog `61325...` 标量 ABI。当前源码 `6b6800...` 的配对 worker/Runtime 与历史 owner 观察路由需独立资格；有界原生候选筛选/值控制另行实施，不能把这里的宿主规划称为全部 HIA 自举。
