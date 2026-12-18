# OwnedContinuation 与独立账本的静态复核

审阅者：law_derivatives。审阅对象为提交 `33cb8f52fd01b068b03cf56f36c9aecabaa7eda9` 下的完整 5 文件；从 GitHub 提交目录取回身份，并逐文件核对本地 Git blob 与字节数。没有导入这些模块，没有运行 Torch、模型、科学 runner 或独立 audit。

## 源身份

| 文件 | Git blob |
|---|---|
| continuation.py | 0d2e5e92bbc23d0973a9a970fce629a969538e90 |
| run_continuation.py | 469439992c255a54bdd5b5d4f82a8943cbdab34f |
| audit.py | 9d1ebe95d464814156318555f36911e6d42709b3 |
| PROTOCOL.json | 18662c6b081090ca33de479139b3068270c8c3fb |
| DESIGN_ZH.md | 0f582ae06e2a8c313adab8d639762c65b48f02cb |

同时阅读了既有 owner.py、adapter.py、TerminalAction、PrefixCursor 与冻结 equal-NFE admission 的相关完整实现，以核对新接口的实际调用语义。

## 结论

在注册的单进程、单 decoder、串行 cooperative 操作范围内，没有发现阻止这一个预定路径执行的实质源码或账本缺陷。该结论是静态机制检查；新执行的数组一致性、真实调用数与完整账本仍须由一次冻结执行及独立读者验证。

## 逐项核对

1. **恢复没有重分配预算。** 新路径从 k0 开始仅 register_path 一次，cap=16、reserve=2、inherited=0。新 k1 文件恢复为另一 PrefixCursor；序列化的 owner.Checkpoint 仅能 attach 当前 live owner，并检查 binding、完整 state 身份和 revision。恢复不会复制 counters；原 cursor 文件的 total_budget=50 与 remaining_nfe 仅保持旧文件兼容，真正调用仍经过共享 owner 与 decoder gate。

2. **状态推进与 revision 顺序匹配。** allowance 为 2、12、2，成功 start/close revision 分别为 1/2、3/4、5/6。continuation 在原 advance_to 后检查实际 state、两组进入/完成计数和 k，然后才 commit；owner 事务闭合后才取 checkpoint。给 result 保存的 stage 字典在随后拒绝试验中不会被覆盖，因为 wrapper 为新尝试分配新的 receipt 字典。失败不退款，既有 owner 封闭失败路径的语义保持。

3. **六项拒绝发生在新 decoder work 前。** k0 alias、已消费 k1 wrapper 和旧 checkpoint 在 owner 的当前 revision 检查处被拒绝。k7 的继续一步 allowance=2 加 reserve=2 大于余额2，在 begin 检查处拒绝。终端关闭后的 alias 与同 path 再注册也均拒绝。runner 对每种拒绝检查前后 owner receipt、meter calls、completion 和 MAC 完全相同。

4. **16 项旧 trace 是正确参照。** 原 master-grid 的前7次 Euler 推进需要 k0 至 k6 的14个 CFG 分支；新的 FINISH 在接受的 k7 状态上计算同一个 k7 场，因此其两个 decoder 输入、时间和 context 正好对应完整旧 grid 的第15/16项 trace。FINISH 之后的步长不同不会改变这两次场的输入。独立 audit 比较的确是这16项场调用，终点另比对注册的旧 k7-FINISH 摘要，未把完整25步端点当作同一输出。

5. **整数 MAC 单位正确。** 37个 Linear 中有35个公共层，每层16次 batch调用；2个 context_proj 仅 conditional 分支、每层8次。故 Linear 层调用为35×16+2×8=576。每次 batch 为8行，audit 用层维度直接重算 rows×in×out，并独立核对 conditional 的4,429,185,024与 unconditional 的4,353,687,552，合计8,782,872,576 MAC；sample NFE 为16×8=128。这里没有把 batch NFE 当 sample NFE，也没有漏掉 CFG 无条件分支。

6. **独立读者保持隔离。** audit 不导入 owner、adapter、continuation 或 Torch；读取固定旧引用的完整 SHA、实际 NPZ 与 JSON，独立重构 binding/state 身份和整数费用。新检查点数组与原数组逐字节相同，metadata 与原 metadata 比较；保存时新 NPZ 文件的封装摘要只与自身收据比较，不错误要求 ZIP 外壳跨执行一致。12个组数与设计相符。

7. **观测和范围准确。** 路径固定为 continue1、continue6、FINISH；旧 state/endpoint 摘要用于事先固定的一致性验证，没有用于选择动作或宣称质量改进。没有目标图像质量评估、新噪声、encoder、训练或内容泛化主张。独立费用接线通过也只说明受约束动作能执行，不等于已经学出 NDU policy 或同时最优分配多路输出。

## 留待实际执行的事实

源检查不能替代真实输出证据。必须保留一次运行的 entered/completed、三个 route、六项拒绝、所有分阶段和检查点文件、完整原始 stdout/stderr，以及科学退出后独立 audit 的通过或失败结果；失败后不自动修改源或重跑。这些要求已在协议中明确。
