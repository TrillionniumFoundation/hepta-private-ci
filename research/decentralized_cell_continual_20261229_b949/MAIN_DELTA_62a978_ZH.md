# 最新主分支增量复核：固定到 `62a9787`

本附录把主报告最初采用的 `036e737ce7c5ba3c811ff5eaef6444c1569acd3a` 快照推进到 **2026-12-29 20:58:25 America/New_York** 观察到的 Hepta main：[`62a978739b5d64685309c4c3f2dfed6d117d64a9`][head]。这是明确的审阅截止点，不表示此后的远端分支保持不变。此前研究分支的实现、自然文本负结果和本轮统计窗口实现仍按各自的固定身份审阅。

最新增量增加了实际原生数值求解能力、有限 readiness 网络的反馈收缩分析和 WSP 前瞻记录验证。**这些进展没有补齐真实用户轨迹持续接入、跨代表示学习、独立多用户收益与完整基础模型能力迁移。** 本轮新增的 HCSN 两组有理数边界复核和 WSP 原版 95 项控制重放，分别澄清了理论外推边界、关闭了一个具体的修复回归缺口；两者均不产生模型训练收益证据。

导航：[交付索引](README.md)、[主报告](DECENTRALIZED_CELL_TRAINING_AUDIT_ZH.md)、[连续目标与 Circuit 理论](CONTINUAL_OBJECTIVE_AND_CIRCUIT_THEORY_ZH.md)、[完整增量清单](audit/MAIN_DELTA_62a978.json)。

## 1. 快照、覆盖与计数方法

GitHub compare 报告此区间有 **36 次提交**。精确起止 Git 树的完整差异为 **806 个路径：804 个新增、2 个修改**；目标树共有 **29,073 个条目**。完整清单与独立读取的 Git 路径集合逐项一致，无缺失、额外或重复项。

| 增量所在范围 | 变更路径数 | 本次审阅对象 |
| --- | ---: | --- |
| `codex-rs/hepta-bellman-operator` | 6 | 新 cold-table 数值核、接口、探针、测试与导出变化 |
| `research/ndu_portfolio_continuation_20261229` | 755 | NDU 协议、历史修订、构建、资格运行及只读复核原件 |
| `research/hcsn_continuation_20261229_r2` | 1 | 反馈收缩理论文档 |
| `tools/hcsn` | 5 | 协议、输入 gate、有理数核验脚本和上游结果 |
| `research/wsp_checkpoint_bridge_20261229_c072` | 39 | 可达编辑、前瞻记录验证、固定权重算法执行及历史审阅材料 |
| 合计 | **806** | 完整目录差异；语义审阅聚焦下文具名源码与证据 |

本地 checkout 为浅克隆，`rev-list` 在该段只能看到 1 个可遍历提交，不能据此改写历史提交数。GitHub compare 的文件返回只有 300 条，即使 `too_large` 字段为 `null`，也不能把它当成完整变更清单。因此，提交数采用 GitHub compare，路径覆盖采用完整 Git 树差异。具体来源和状态计数见 [MAIN_DELTA_62a978.json](audit/MAIN_DELTA_62a978.json)。

这 806 个路径中**没有 `hepta-neuron` 或 `agentd` 源码改动**。清单覆盖所有路径，不代表每份生成记录都被重新执行，也不代表所有新文件都经过逐行语义证明。

## 2. NDU：新增了可执行的冷表数值核

### 2.1 实现进展及适用条件

新的 [`solve_progress_tail_table_ndu_tsv_controlled_v1`][ndu-source] 是独立原生 API。它在每次调用内建立逆函数插值表和 WAIT 尾部系数，沿用已有解析与标量数值核；没有把旧求解器静默替换掉。局部窗口不容纳输入区间或没有可用插值系数时，代码回退到已有标量求解路径。

[`progress_tail_table_numeric.rs`][ndu-numeric] 使用固定 `1/64` 网格、外向区间运算和四阶余项控制。cold setup 与后续求解进入同一工作计数器，输出保存 `cold_setup_operations`、插值次数、fallback 次数和尾部查表次数。完整解析、所有动作与选定策略均计入该接口的声明工作量。

此能力依赖明确条件：解析入口要求 `delta = 1`、值域界不超过 4、层数不超过 40；profile 继续要求 `rho > lambda`，图的节点、边和每层宽度也有上限。表的局部余项门为 `1e-10`，根部策略差距门为 `1e-8`。这些是指定有限决策模型的数值条件，不能外推成任意神经网络的误差或学习质量保证。源码输出仍为 `AuthorityPosture::DENY_ALL`。

范围说明还明确区分：裁剪前区间包围完整输入区间对应的函数值；裁剪到已知图值域后，保证对象是满足合法图条件的真实值，不能把它再解释成任意输入笛卡尔组合的完整包围。应同时阅读上游 [README][ndu-readme] 和[范围及工作计数补充][ndu-scope]。

### 2.2 上游已有运行与本轮实际执行分开记录

上游固定材料记载：V4 scoped `just test` **123 项通过**；一轮资格运行进行了 **72 次原生调用**，其中 48 个有效图、24 个预声明拒绝输入，并核对 85 个 Fraction 策略和 106 个 Decimal 策略。执行状态和源身份保存在[最终科学运行回执][ndu-receipt]。这组记录是本轮读取的上游证据，**本轮没有重新执行这些 123 项测试、72 次原生调用、旧内核或旧基线**。

上游最强正结果来自冻结的原四模态 A 图与既有声明费用：新工作量为 293,061，其中冷启动为 42,319。对旧最强开发基线，完整 setup 的差值区间约为 `[1.207166e-5, 1.213483e-5]`。同时保留的 holding 比较如下。

| 上游冻结比较对象 | 新声明工作量 | 对相应旧最强基线的完整 setup 差值区间，近似值 |
| --- | ---: | --- |
| 三模态 holding，预算 1,000,000 | 109,831 | `[-1.082268e-5, -1.076589e-5]`，负 |
| 三模态 holding，预算 1,300,000 | 31,895 | `[-3.144323e-6, -3.125218e-6]`，负 |
| 三模态 holding，预算 1,610,000 | 35,847 | `[1.601613e-5, 1.609870e-5]`，正 |
| 原四模态 A 成功图 | 293,061 | `[1.207166e-5, 1.213483e-5]`，正 |

精确判定使用上游保存的整数分子/分母；本表只作阅读显示。A 的正区间不能覆盖前两项负区间。这些比较针对同一冻结模型、旧生成轨迹和既定 tick 计价；没有新 decoder 调用、新训练、新留出样本或质量改善。声明操作计数也不等同于 CPU 指令、墙钟时间或完整服务费用。原 A 的 video 零调用、`TAIL=false` 和旧质量局限没有因此改变。[上游结果与全部负结果][ndu-readme]

## 3. HCSN：联合 readiness 收缩成立的范围更明确

### 3.1 新理论处理了什么

固定提交的 [FEEDBACK_CONTRACTION_ZH.md][hcsn-theory] 对有限二元 readiness 网络采用共同恢复/发放时钟耦合，分析完整联合 readiness 分布的加权 Hamming/Wasserstein 收缩、局部风险率编辑扰动，以及**同参数、同初始累计计数**的两过程之间的计数差期望界。这里的联合分布控制比逐细胞均值说明更强，但仍属于具名随机过程模型。

影响矩阵的列对应“被扰动的坐标”，收缩判据使用加权列和；文档方向与 [`gate.py`][hcsn-gate] 一致。若要把 HX 的具体连接算子接入该判据，应先证明实际风险率影响不超过 `sup |F'| · |A_ij|`，再把这一量或更大的已证明上界作为 `L_ij` 输入。gate 检查给定参数与界是否满足条件，不会自动从任意神经代码推导出真实影响界。

### 3.2 两组本轮执行的 Fraction 边界复核

上游结果保存 **1,859 项生成元层级有理数检查**：416 对状态各 4 项、64 对编辑状态各 3 项，加 3 项全局控制。本轮核对了固定源文件摘要，**没有执行上游 `qualify.py`**。本轮实际独立执行的是以下两组小型 `Fraction` 边界例，脚本与结果见 [boundary_check.py](audit/hcsn_feedback_boundary/boundary_check.py) 和 [READ_ONLY_REVIEW.json](audit/hcsn_feedback_boundary/READ_ONLY_REVIEW.json)。

| 本轮边界例 | 精确结果 | 对结论的约束 |
| --- | --- | --- |
| 非对称星形，误用行和 | 错误行和判据的违反量为 `2/5` | 矩阵方向不能互换；必须使用对应扰动坐标的加权列和 |
| 单细胞，风险率由 `1/2` 编辑为 `3/4`，恢复率为 1 | 平稳 readiness 距离为 `2/21`，落在 `1/6` 的扰动界内；平稳发放率差为 `2/21` | 各自平稳运行时，平均累计计数差为 `2T/21`，随时间增长 |

第二例说明：有界 readiness 扰动不能推出编辑参数后的累计计数差有统一时间上界。它不反驳文档中的同参数计数差结论，因为两者的假设不同。本轮新增的边界材料明确保留了这个区别。[边界复核说明](audit/hcsn_feedback_boundary/README_ZH.md)

这份收缩分析尚未覆盖连续膜电位、theta 或历史反馈、共同噪声下的扩展状态，也没有闭合 HIA/native 执行语义与实际质量之间的关系。不能把 readiness 稳定性直接写成训练收敛、知识整合或语义能力提高。

## 4. WSP：原 95 项控制的当前源码回归已补齐

上游 [WSP 目录][wsp-dir] 增加了固定特征下的可达编辑分析、真实 Laya 接口所需条件和前瞻记录一致性检查。其历史审阅结果依次为原版 **44/95**、首轮修复 **91/95**，以及最终剩余风险的针对性 **9/9**。这些是不同历史源版本和检查范围的记录，应按原样保留。

本轮确认原 95 项探针与历史两份回执使用相同案例身份及 typed expectations，最终被测源码也与上游 9/9 绑定的版本相同。在独立目录中原样重放完整 95 集合后，结果为 **95/95 符合预期、0 项失败**，约 **0.112 秒**；运行前后冻结输入摘要一致。这是本轮真实执行的离线控制回归，不是沿用上游历史计数。

可核查材料：[重放说明](audit/wsp_original95_regression/README_ZH.md)、[执行前计划](audit/wsp_original95_regression/PRE_EXECUTION_PLAN.json)、[执行回执](audit/wsp_original95_regression/outputs/EXECUTION_RECEIPT.json)、[逐项结果](audit/wsp_original95_regression/outputs/full95.current.results.json)、[材料清单](audit/wsp_original95_regression/ARTIFACT_MANIFEST.json)。通过数量包含按预期拒绝的负控；它不是 95 次成功模型推理。实际新行情记录仍为 **0**，本轮没有运行作者模型或训练，没有新增市场收益或模型质量证据。

另一个容易混淆的上游结果是 [LoopedWSP 固定 NPZ 与 NumPy runner 重放][looped-wsp]：maze 为 9/9、Hanoi 为 10/10；清零共享 block 的负控分别为 1/9 和 0/10。该结果支持小型固定权重算法执行。maze 不是原 Maze-Hard 集合，清零负控不是训练基线，也没有重新由 LLM 生成权重。这组作者权重重放不是本轮执行，不能当作真实 Laya checkpoint 新编辑、模型能力迁移或 BP 替代的证据。

## 5. 对原目标及本轮交付的影响

| 目标或缺口 | 增量之后可以确认的进展 | 仍未由本增量解决的部分 |
| --- | --- | --- |
| 以原生算子降低决策求解开销 | 有界 NDU 图新增 cold-table 求解、计费建表和 fallback；部分冻结声明费用比较改善 | 真实模型质量、完整服务成本、独立留出集及跨任务普遍优势 |
| Cell 间反馈与 Circuit 稳定性 | 有限 readiness 联合分布的加权收缩和编辑扰动边界更清楚 | 实际网络影响界、连续与历史状态、路由学习、共同表示与语义收益 |
| 以局部权重编辑支持学习 | WSP 的可达编辑条件与记录控制加强；原 95 项当前源码回归缺口关闭 | 在线真实轨迹、可学习 encoder、真实 checkpoint 编辑及持续多代收益 |
| 长期来源退出和窗口更新 | 本轮另行交付固定学习合同下的原生统计窗口，并保存真实测试记录 | 已学 prior/encoder 中的历史影响、跨代重锚、真正遗忘与奖励信息去重 |
| 多用户自发形成新基础模型 | 保留了构造局部模块与分析受限 Circuit 的可用材料 | 独立参与者证据、可扩展信用分配、公开成本核算、稳定能力组合与全面质量评估 |

本轮统计窗口的 **396 项原生测试**与这里的上游 NDU **123 项测试**属于不同代码和不同运行，不相加宣传成一次系统验证；最终字节、测试后机械整理及剩余旧 warning 的范围见 [原生验证说明](validation/README.md)。同样，上游 HCSN 的 1,859 项检查、本轮 2 组有理数边界例、上游 WSP 的历史结果和本轮 95 项离线控制，各自保留身份和适用范围。

因此，最新主分支确实缩短了数值实现、模型边界分析和离线记录控制方面的距离。主报告关于局部凸直接解、表示学习限制、独立真实用户持续学习和完整基础模型迁移的判断仍成立；本附录不把新清单规模、理论界或控制通过数当作原目标已全部实现。

[head]: https://github.com/TrillionniumFoundation/hepta-private-ci/commit/62a978739b5d64685309c4c3f2dfed6d117d64a9
[ndu-source]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/codex-rs/hepta-bellman-operator/src/progress_tail_table_ndu.rs
[ndu-numeric]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/codex-rs/hepta-bellman-operator/src/progress_tail_table_numeric.rs
[ndu-readme]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/research/ndu_portfolio_continuation_20261229/rust_moment_ndu/progress_tail_cold_table_v1/README_ZH.md
[ndu-scope]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/research/ndu_portfolio_continuation_20261229/rust_moment_ndu/progress_tail_cold_table_v1/qualification/SCOPE_AND_COUNTER_ADDENDUM_V1_ZH.md
[ndu-receipt]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/research/ndu_portfolio_continuation_20261229/rust_moment_ndu/progress_tail_cold_table_v1/actual/FINAL_SCIENCE_RECEIPT.json
[hcsn-theory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/research/hcsn_continuation_20261229_r2/FEEDBACK_CONTRACTION_ZH.md
[hcsn-gate]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/tools/hcsn/feedback_contraction_20261229_r2/gate.py
[wsp-dir]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/62a978739b5d64685309c4c3f2dfed6d117d64a9/research/wsp_checkpoint_bridge_20261229_c072
[looped-wsp]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/research/wsp_checkpoint_bridge_20261229_c072/loopedwsp_reproduction/README.md
