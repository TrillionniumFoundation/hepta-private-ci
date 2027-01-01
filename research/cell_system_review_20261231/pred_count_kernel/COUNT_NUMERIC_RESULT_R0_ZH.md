# Core v9 观察计数核：冻结数值摘要面板 R0 实测

## 本次结论

固定 `count_step_v1.hia` 已通过一次原 HeptaRuntime 数值评估：**24 个冻结案例，每个原角色完整执行；合计 48 次 CoreVM 参考计算、48 次原生调用，外层退出码 0。** 其中 8 个正例的三个缓冲区摘要逐一等于独立组合公式给出的期望字节；16 个拒绝例的三个缓冲区全部保留原摘要，包括预先为 1 的输出 commit marker。

本次验证的是声明 export、三个独立 borrowed-buffer 根和这个固定面板的完整缓冲区摘要。原 `hia_evaluate` 返回摘要与退出后的快照摘要，没有在此路径返回全部输出字节。因此，这不是完整帧逐字节回读、业务 owner 当前性、全部 T64 观察历史、Beta 积分或 RSI 资格。[公开结果](COUNT_NUMERIC_RESULT_R0.json)与[冻结协议](COUNT_NUMERIC_PROTOCOL_R0.json)分别保存实际事实和执行前约束；协议的待执行历史状态未被改写为结果。

## 原输入和编译身份

| 对象 | 大小 | SHA-256 |
|---|---:|---|
| Core v9 源 | 22,122 B | `b3da15970b67cb2f9ca1ef05503cfc59a2e2fb9768e0c1bd39a5a92f9a9c83a4` |
| 官方 canonical Core | 55,568 B | `bcd4d1fddae6153427e2e1a615d929a1faa089f091f714f376c8247234c38974` |
| x86_64 little-endian ELF shared image | 38,720 B | `7871056c5f0d6e5b8fac35232dd7e160582c04daa6348b47328d16473c9deb20` |
| 24 案 workload | 6,416,656 B | `33b32bb80268ec284f67749303d0590146f18f3563986b61eacefa81c47e9610` |
| 期望输出帧拼接包 | 1,600,511 B | `68511ba539bc87d5cdfe834730fcc70f85c62973636be18e262b4b5f8e4374da` |

安装固定为 Hepta `4959d90065628ef211531e7272e74d4f980d11b3`；新源属于 `hepta.hia.program.v9`，export 为 `pred_count_step_v1`。编译器 6,341 个源文件和运行依赖清单的 1,072 个项目均按冻结清单前后核对，其中后者包含 1,025 个存在文件和 47 个应不存在的缓存路径。它不是对全部操作系统代码的完整形式证明。

此前 compile-only R1 的 context 只有 120 秒额度，原 artifact/proof 引用绑定该 context。本次建立独立新 context，明确计入一次显式发射和一次 encoding 复发射，**共 2 次编译发射**，并要求新的 Core 与 ELF 逐字节身份等于原 R1。没有调整旧 context 的创建时间，没有把旧编译成功当成本次数值成功。

输入 materializer 只解码原独立 oracle 胶囊、复制正例期望字节并做明确拒绝突变；它没有重写候选的动态递推来制造期望。独立参考使用游程组合闭式与常量/交替前缀变换，固定源码为 `1daead962623885c5a1eb5903707aed85a69acd1`，完整原 24 缓冲区胶囊为 `d972c188c74cc288bfe1d770a0b722b567918fcd`。本轮保留它们的原资格，没有重新抽样或重跑参考来选择结果。

## 实际调用范围

| 操作 | 本轮实际 |
|---|---:|
| 新 context / 正式候选解析 | 1 / 1 |
| 编译发射（含 encoding 复发射） | 2 |
| 原 `hia_evaluate` 请求 | 1 |
| Reference 子进程 / cases | 2 / 48 |
| Native 子进程 / measured calls | 2 / 48 |
| Warmup / repetition | 0 / 1 |
| Adopt / owned native / owner 构造 | 0 / 0 / 0 |
| 模型查询、随机轨迹、权重编辑 | 0 |

原服务把同一个 Core 和同一个 ELF 放在 baseline/candidate 两个角色中。两个角色必须完整结束，但它们不是独立编译器或独立实现。数值正确性的额外对照来自独立期望帧，而非仅由两个相同实现互相同意得出。

## 8 个正例和精确计步

| 正例 | 当前 cursor | 追加观察 | 每个角色实际 CoreVM steps |
|---|---:|---:|---:|
| genesis_append_0 | 0 | 0 | 537,744 |
| genesis_append_1 | 0 | 1 | 537,744 |
| zero_t1_append_0 | 1 | 0 | 538,106 |
| zero_t1_append_1 | 1 | 1 | 538,106 |
| zero_t63_append_0 | 63 | 0 | 1,280,618 |
| zero_t63_append_1 | 63 | 1 | 1,280,618 |
| alternating_t63_append_0 | 63 | 0 | 1,280,618 |
| alternating_t63_append_1 | 63 | 1 | 1,280,618 |

这些数值与执行前的源级预测逐项相等。原 runtime 对每个调用入口、每条 op、每个 terminator 分别计一 tick；固定 9 函数、65 blocks、423 ops 与官方 canonical Core 对照一致。两次完整 dense count 校验各为 267,569 ticks，外层排除 seed/transition 后为 537,690 ticks。因此：

$$
C(0)=537690+54=537744,
$$

$$
C(t)=537690+184t^2+200t+32,\qquad 1\le t\le63.
$$

原每例 10,000,000-step hard gate 保持不变；封套还检查较紧的 1,290,000 静态保护值。本面板最大实际值为 1,280,618。详细 block 次数、调用成本和拒绝分支界在[计步证明](COUNT_STATIC_STEP_PROOF_ZH.md)与[机器可读计数](COUNT_STATIC_STEP_BOUND.json)中。

t0 首观察只写两个 seed，不进行 hazard 分叉。T64 的每符号质量为 $2^{63}$，两个符号合计 $2^{64}$；源按两个 plane 分别核预算，不把总量放进一个 u64。冻结长帧中存在超过 $2^{53}$ 的计数，期望始终用整数与原 u64 little-endian 字节表示。本门没有把计数转成 F64 近似来比较。

完整 64 次更新轨迹的静态 ticks 合计 50,520,726，与 349,440 次 dense 两路累加及另 2 次 seed 写入不同。该完整轨迹本轮未执行；8 个正例也不是全部 $2^{64}$ 种观察历史的穷举。

## 16 个拒绝例

| 拒绝输入 | 返回码 | 每角色实际 steps |
|---|---:|---:|
| current 长度短一字节 | 10 | 15 |
| observation 长度短一字节 | 10 | 15 |
| next-output 长度短一字节 | 10 | 15 |
| current magic 错误 | 10 | 515 |
| current commit marker 为 0 | 10 | 515 |
| current 已为真实 T64，再请求更新 | 11 | 557 |
| observation 的 current cursor 不符 | 11 | 557 |
| observation symbol 为 2 | 11 | 557 |
| next cursor 不符 | 11 | 595 |
| current 保留头字节非零 | 11 | 620 |
| 活动 history 槽含非法符号 | 11 | 1,228 |
| 未使用 history 槽非零 | 11 | 1,247 |
| 非活动 count 槽非零 | 11 | 4,576 |
| 单槽为 $2^{63}+1$，超过 plane 预算 | 11 | 2,518 |
| plane 质量不足 | 11 | 136,223 |
| observation 保留字节非零 | 10 | 515 |

所有拒绝例在正式 begin-write 前返回，实际输出初始 marker 已为 1。验证要求整个输出摘要保持原值，不能只看“marker 仍然是 1”；两只读输入也必须完全不变。每个角色的全部 24 个返回码、3 个缓冲区类型/长度/摘要、原生退出后快照以及参考 external-root ledger 均逐项核对。

快照 profile 为三个输入分配不同 backing roots；内容相等不会构成别名。本轮没有表达或资格化任意调用者指针、重叠区域、直接内部 helper 调用或并发修改输入。短长度案例能够进入声明 export 并得到拒绝；大于原 foreign-buffer 上限的输入仍由上游 ABI 合同约束，不伪称已在该面板中执行。

## 原终态、成本和保管

原外层状态为 succeeded，退出码 0，日志完整、持久化和终态发布均确认，自动重试为 false。接受条件同时要求原 RESULT、CLOSED、无 FAILURE 和 outer0；任一单独成功字段都不够。原 service 与 journal 都已明确关闭，全部参考 ledger 的 live resource 计数为零。

RESULT 写入前测得 21.984425959 秒；运行系统的创建记录到终态记录为 23.352 秒。这两个口径均不是单独 kernel 性能基准。两次 reference 批次分别为 7.455830207 秒、7.622263643 秒；两次 native 批次分别为 0.134228587 秒、0.138770314 秒，合计 0.272998901 秒，低于本 context 原累计 5 秒 native 预算。

父进程 CPU 为 user 5.238504 秒、system 0.927275 秒；已回收子进程 CPU 为 user 15.450158 秒、system 0.140424 秒。原 cost ledger 只对其记录前缀负责，明确保留 external_costs_complete=false、full_search_cost_complete=false、net_optimization_benefit_proved=false。这里不把两种执行路径的墙钟差异宣称为净优化收益或整项研究总成本。

原服务关闭后产生的 ZIP 为 **1,527,763 B**，SHA-256 `67b36a5c707e001018b488418e2041752019f0c4d635be92e8e7a102e0df87ef`，含 91 成员、90 项成员摘要。另一份只读收集脚本从这个原包读取完整 measurement 和原输入，做 **1,114 项条件核对**；原件前后字节与目录未变。该脚本没有导入 HIA，也没有重跑 VM、native 或编译器。[只读复核结果](COUNT_NUMERIC_READONLY_RESULT_R0.json)保留每例原返回、计步及期望摘要。

完整私密包为 **4,098,577 B**，SHA-256 `9641062739ab62a8ecf7d1553b72b11cc07f4aa07e9110c305814e06fe6c93cb`，140 成员、139 项摘要，CRC 和全部成员字节再次读回相同。原 host、job、context、SQLite、完整请求和日志留在私密保管中；本报告没有声称 Library 上传已完成，也不将私密原包写入公共仓库。

## 后续资格边界

下一份独立封套需要通过原 bounded owned API，逐例取回全部实际帧字节，并把原 artifact/generation/lease、终态和每个 buffer 的原元数据与内容配对。它必须另计新 context、必要再准入、编译、adopt、lease 及原生调用；不能复用过期引用或把本门摘要资格当成全帧回读。

即便该后续门通过，这个 owner 仍只是 HIA 代码执行与缓冲区寿命管理。当前业务观察归属、同一个 PRED/Agentd 版本的连续历史、任务收益和学习授权还需要它们各自的原 owner 合同。计数层也没有完成连续先验积分、后验归一或学习策略的数值资格。

## 固定原件索引

- 原 HIA 源：`52dc8f809d41212661585834121233205d527056`。
- 执行封套公开协议：`ba5026c98b2e9be20274236a5e68159fb902695e`。
- 原数值 runner：`57fb6ce5f218eee895011739b6cab49ba2d19077`。
- 原 24 案 panel：`159fe0ec47f3e4645352932d9a8b0c222fd35280`。
- 正例字节来源与拒绝物化脚本：`dc4652b1a70a3eb566a9804a775a18caffcc7e89`。
- 本次公开实际结果：`8255ad060857ebb2290940b373c6c02c488e5ee5`。
- 只读收集与复核源码：`1e9cf92be1077a5385acf9e66f92bd3808f7b4c9`。
- 只读原 measurement 复核结果：`29f9fbe08a696c563754a78b132d9c6a0610d58c`。
