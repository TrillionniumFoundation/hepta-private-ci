# B49 固定教师的精确活动面修复：真实 F64 头通过 1,236 个支持状态

**本次得到一个实际可存储、通过原生产者验收的 B49 权重实现。** 在原 177 个已曝光 own-law 开发世界中，唯一修复后的参数体在全部 1,236 个教师正支持状态上重现 `filtered_direct_belief49` 的动作；相对父策略有 24 个支持状态的动作改变。原 147 个保护字、原编辑球、原 1,977 条验收不等式全部通过。原父头的 1,236 行完整 Q 字也先行逐字复现。

本次完成的是规范 E6 / Hepta Neuron 研究链中 49 坐标共享末层的实现闭合。输入是原保存 H48 与状态轴，执行的是原 cached Q / sigmoid AST；没有新 encoder、世界、DP 或 PMF，也没有访问 Pocket4 活跃交易模型。此前真实 QP 候选的失败记录保持原样。[原失败事件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8455623b8101e9f020da609f739656f8edd58899/research/wsp_b49_shared_head_feasibility_20261222_0b80/README.zh.md)

## 1. 结果与原失败点

| 验收项 | 本次结果 |
|---|---:|
| 固定世界 / 教师正支持状态 | 177 / 1,236 |
| 可修改参数字 / 保持原字的参数字 | 49 / 147 |
| 原不等式 / 原活动行 | 1,977 / 23 |
| 新精确活动面投影 / 参数序列化 | 1 / 1 |
| 精确生成点全部 guarded 行与原球 | 通过 |
| RN 后实际 F64 字的全部原行、原球、147 字保护 | 通过 |
| 父头完整 Q 逐字复现 | 1,236 / 1,236 |
| 候选与教师动作不符 | **0 / 1,236** |
| 候选固定 Q0–Q3 与父不符 | **0 / 1,236** |
| 候选动作相对父改变 | **24 / 1,236** |
| 新 QP / BFS / DP / PMF / encoder / 世界 | 0 |

原先唯一 QP 提案在存储字精确验收时有 10 条不等式违规，实际生产者有 1 个教师动作不符，并有 25 个动作相对父改变。本次采用另一份独立冻结的数值修复事件，保留这些原始失败。没有把原候选重新标为通过，也没有重跑 QP、改活动行、改教师、改原严格余量或扩张参数预算。[保存汇总](PUBLIC_SUMMARY.json)、[原始总 RESULT](results/real/RESULT.json)

本次候选参数体为 1,568 字节，SHA256：

`471acc6fb29e3d36f0093cf8c4bdd5bb20f3a8ee271730df63918283448f9f33`

该 SHA 绑定实际存储的 196 个 F64 字。公开仓库只发布身份，参数体保存在私有档案。[实际生产者阶段 RESULT](results/real/actual/RESULT.json)

## 2. 唯一修复规则与三层验收

原封存系统记为 `Aβ ≥ b`。父参数中心为 `β0`；原 QP 输出中的 23 个活动行索引和顺序固定为 I。原球半径平方保持 `7473634191514381335401 / 18889465931478580854784`，原严格动作所需的 `2^-40` 已包含在 b 中。最终验收没有改变 b。

仅在唯一候选生成时引入事前推导的存储舍入余量：令 `B_j=|β0_j|+1`、`e_j=2^-53 B_j+2^-1075`、`E=Σe_j`，取 `g=2E`。它来自原球小于 1 与一次最近偶数舍入的界，没有利用新评分选择大小。生成器只解一次精确系统：

```
G = A_I A_Iᵀ
G λ = b_I + g·1 − A_I β0
β_exact = β0 + A_Iᵀ λ
```

采用有界有理数 LDLᵀ。非正主元、超算术帽或任一验收失败即停止，不尝试另一活动集、求解器、ULP 搜索或第二候选。这是指定仿射活动面的最小距离投影；λ 可以有负分量，结果不自动成为原不等式 QP 或 NDU 的最优解。[数学稿](mathematics/MATHEMATICS_AND_SINGLE_CANDIDATE_ZH.md)、[精确核心](source/exact_active_repair.py)

验收按三个不同对象依次进行：

1. **精确生成点：** 全部 1,977 行满足 `Aβ_exact ≥ b+g`，且位于原球和声明坐标域内。
2. **实际存储字：** 唯一精确点的 49 个坐标各做一次 RN；用邻字中点与零符号规则核实际字，再从这些字检查原 `Aβ ≥ b`、原球和 147 字保护。全部通过才放行实际头。
3. **原数值生产者：** 先用原 cached AST 重现父头 1,236 行完整 Q，再对唯一候选运行同样的 1,236 次头。候选须同时满足教师动作和固定 Q0–Q3 的全部要求。

g 只控制参数存储舍入对精确仿射和的影响，没有证明 BLAS、exp、sigmoid 或求和次序的统一误差上界，第三层实际门因此始终保留。[序列化源码](source/exact_serialization.py)、[实际头源码](source/actual_producer.py)

## 3. 可以继承的质量结论

固定教师的正支持动作全部匹配后，在相同 own law、初始状态、legal mask、路径费用、终止规则与 payoff 下，可以按轨迹归纳继承原教师分布。候选在该固定实验域中不会先离开教师路径，再进入未被检查的新状态。

| 质量项 | 继承的旧结果 | 原来源 |
|---|---:|---|
| 固定 177 世界均匀混合，相对父的均值收益变化 | **约 +0.010916200** | 原七臂过滤器的定向 Q128 统计 |
| 同一混合，相对父的 CVaR95 损失变化 | **约 −0.001937969** | 原七臂过滤器的定向 Q128 统计 |
| 逐世界、所有实数损失阈值的 stop-loss | **177 / 177 不增** | 原精确全父支点检查及有限阈值推导 |

这些显示小数是旧统计的近似值。本次没有新 PMF 或新质量估计，也没有平均逐世界 CVaR 冒充混合 CVaR。相同世界混合权重下的全阈值顺序可以继承，但上述两个具体增量只对应原均匀混合。[原七臂结果，固定 2ffcf440](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2ffcf44091713cbf6e426c88d7a48e8f487b9fb6/research/wsp_old196_joint_filter_177_20261221_0b80)、[全阈值结果，固定 97c48b96](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/97c48b96c4c7e7f1475b106fcae248497fce3c96/research/wsp_filtered177_stoploss_order_20261222_0b80/README.zh.md)

结论限定于已曝光的固定 177 个开发世界及教师正支持。没有证明全部 76,984 个保存状态与教师相同，没有增加 64 / 1024 组、新行情或独立 law 的验证。没有测得生产物理成本或证明全局 NDU 正值；保存结果中的 `production_NDU` 仍为 false。

## 4. 资格、数值环境与实际成本

真实修复前先执行独立事件的极小合成工程资格：127 个断言全部通过，包括 8 次修复调用意图、5 次正常返回、3 个预定拒绝、1 次序列化和 49 次 RN。资格没有实际输入、head、QP、BFS、DP 或 PMF。`qualification.py` 由本报告代理编写，ROOT 独立审阅；不将其称为本代理完成的独立第三方复现。[资格 RESULT](results/synthetic/RESULT.json)

实际生产者沿原 ROG 数值 epoch：Python 3.14.4、NumPy 2.3.5、OpenBLAS 0.3.32 Cooperlake 单线程、FE_TONEAREST。前后完整 profile 与冻结原身份相同。运行时二进制哈希读取与科学输入读取分别计量，导入 I/O 不冒称全被哈希计数覆盖。[前后 profile](results/real/actual/NUMERIC_PROFILES.json)

| 事件 | 原 H 身份 | 实际 CPU 秒 | 实际 wall 秒 | 计时范围 |
|---|---|---:|---:|---|
| 本次合成资格 | `1a29eb70ace-d253-bb4d` | 0.145413349 | 0.307544107 | 所有资格工件 fsync 后、最终 stdout 前 |
| 本次精确修复＋实际验收 | `1a29ebdb782-d253-bbe7` | **3.049369610** | **3.099630482** | 工件 fsync 后的父＋已回收子进程 CPU；脚本 wall，最终 stdout 前 |
| 此前原 QP 提案完整事件 | `1a29e8e91f9-d253-b7bd` | 1.747821756 | 1.823519024 | 原事件单独保存，未计入本次 3.049 秒 |

原教师构造、过滤分布、全阈值检查、B49 预检、来源恢复与运输归档也有各自成本；本表不将它们合并为零，不把脚本快照称为整个 H 生命周期或端到端研究成本。

真实冻结 CPU soft 分区为控制器 5 秒、repair 30 秒、actual 15 秒；hard 分区之和 53 秒，外层 90 秒、H 105 秒。子 AS 768 MiB，H 请求 960 MiB、单核 nice15，总输出帽 24 MiB。精确核心记录 438,805 次有界算术方法调用，最大值位数 7,413、预操作位数 14,826；方法调用数不是全部 CPU 指令或全部 Fraction 比较。[完整协议](protocols/REAL_PROTOCOL_FROZEN.json)

原 H 终态 succeeded / exit0，stdout 435 字节、stderr 0 字节，完整持久且无截断。真实输出 40 件、848,210 字节已按原 SHA 回收；ROOT 另核全部输出、阶段 seal、源和 profile 链，以及保存动作与固定 Q 字。[原 H](execution/real/H_ORIGINAL_TERMINAL.json)、[完整回收](review/FULL_READBACK.json)、[ROOT 读回](review/ROOT_FULL_OUTPUT_READBACK.json)

## 5. 原件与公开边界

真实协议 SHA256：`e705cb69e6d533553f6e7660191da489002fe43186b0e58de44e1d9771467c88`。

真实总 RESULT 17,745 字节，SHA256：`cbb629e515c1dabff54ec5b0189ab9c04fe0ffe5a0334d2fb6833c01964c579e`。

本目录公开 20 件最终运行源、两件准备源、冻结协议、审阅、原 H 回执与日志、聚合结果和私包身份。数学与成本草稿保留当时“未执行”的原文；后续冻结协议与实际终态补足其状态，不回改历史稿。

完整私包 `Hepta_B49_Exact_Active_Repair_and_Actual_Qualification_20261222_0b80.private.zip` 为 1,282,930 字节，SHA256 `95eb5804e0b9a287db48bb4e545f8ea02cdb14e63d3a38108c371b9d153b5bc1`。303 个逻辑文件、210 个去重对象、211 个 ZIP 成员已完整 CRC 与原字核验，已以 create-only 方式持久保存于本地和 ROG。40 件本次科学输出全部嵌入；五件原 compact 输入以固定外部路径 / SHA 索引绑定。[PRIVATE_ARCHIVE_INDEX.json](PRIVATE_ARCHIVE_INDEX.json)

H48、Q、196 字参数体、逐状态记录、完整精确点及序列化参数详情不公开。Library 已知配额限制保持，没有重试上传或删除用户旧文件。

另做的 [保存汇总审阅](review/SAVED_AGGREGATE_REVIEW.json) 只核公开 flags、计数、源 pins 和原 H 日志：0 目标模块导入、0 私有数组或参数体读取、0 科学重算。审阅脚本最初误假定冻结状态字面值，已保留失败与文字修正；科学协议和结果未改。[出版阶段修正记录](review/STATUS_LITERAL_CORRECTION.json)

事后另附 [条件最优性的纯数学审阅](review/POST_RESULT_OPTIMALITY_STATIC_REVIEW_ZH.md)：若原精确乘子满足非负性，则结合已验全行可行性，可进一步判定强化连续问题的最小改动最优性及原问题的差距界。该附录不是新的模型或求解器运行，不能把连续点的条件结论直接扩张成 F64 程序或 NDU 最优。

这次把“安全过滤教师已存在”推进到“一个固定 49 坐标 F64 参数体在声明域内实现该教师”。它是原球、原数据和原生产者下的具体存在结果；对更广泛输入、生产成本和其它候选族仍保留原有边界。
