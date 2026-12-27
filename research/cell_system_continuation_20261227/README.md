# 七类细胞、HIA 与 NDU：持续研究和实现

日期：2026-12-27，America/New_York。本目录承接 [初始审计与总体设计](../cell_system_audit_20261226/README.md)。当前验收范围及开放项见 [BLOCKERS.json](BLOCKERS.json)，原计划与后续实验的对应见 [实验编号映射](EXPERIMENT_CROSSWALK.zh-CN.md)。

**Hepta 具备建设持久、可分化 cell system 的工程基础。固定数值核、部分生产接缝和模型内信用推导已有新证据；完整七职责生产执行、独立净收益及多代 RSI 仍在推进。**

## 已推送结果

| 工作 | 实际结果 | 来源 |
|---|---|---|
| 有序多 head 执行 | runtime tuple、预算、FinalUse、双 WAL 和恢复；184 项测试通过 | [实现](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9fb449a1759fb908a86ac178ee921e80976a2d50)、[验证](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b8b53b027548497d8736aeacba10cce273dcd081) |
| NDU prefix → neuron publication → canonical 接续 | 真 worker、双 WAL、journal/witness 与原后续阶段；四库完整 870/870，独立评价缺失仍按原规则拒绝 | [交付](canonical_neuron_continuation/DELIVERY.zh-CN.md) |
| worker → neuron owner | 实际双 WAL 读回、live owner token、原截止与 journal/witness publication；原三库 762 通过/1 失败，负控修正后定向 5/5 | [源码与原始验证](neuron_owner_bridge/DELIVERY.zh-CN.md) |
| Objective 材料交接 | 验签、接纳、持久化材料传入 provider，返回时核对 exact inputs；269 项测试通过 | [交付](../cell_system_audit_20261226/objective_canonical_handoff/) |
| Cell Split Linux 单 owner 锁 | 旧实现5项负控失败；独立文件描述修复后296项执行通过、1项ignored未选；fix/fmt差异核验完成 | [源码、原始失败和交付](../../tools/cells/cell_split_lock_20261227/REVIEW.zh-CN.md) |
| 空 signal 上下文修复 | 在迭代之前检查 policy/window/artifact；真实红绿测试与 86 项通过记录 | [证据](../cell_system_audit_20261226/generator_context_binding/) |
| 固定 native ELF 精化 | q32_mul 全 128 位、plasticity_delta 全 384 位输入，独立内部 pointer ABI 和调用组合 | [证明状态](../../tools/cells/hia_plasticity_q32_20261226/independent_refinement/PROOF_STATUS.json) |
| 私有 service consumer | 实际 verify/emit/evaluate/lease/invoke/release，6 返回、2 trap、重放和预算检查 | [证据](../cell_system_audit_20261226/native_consumer_boundary/) |
| Agentd 可选原生数值门控 | 当前 owner/签名在前，完整 Rust 提案链在后；原基线 279/279 + 1 次真服务资格；实际合并源码回归 288/288，未重跑服务资格 | [根审阅](NATIVE_GENERATOR_REVIEW.zh-CN.md) |
| 完整 profile → native → Rust | 17/17 全对象或拒绝结果一致；19 次新 native 调用、4 条历史重放、9 个已释放 lease 全部拒绝 | [完整交付](../../tools/cells/hia_q32_profile_consumer_20261226/README.md) |
| NDU 信用与数值界 | 24 个有理数三路梯度一致、2912 行为前缀；128871 有限域单步、20 Q32 路径、149 严格 margin 比较 | [推导和结果](ndu_credit/RESULTS.zh-CN.md) |
| T1、T2、T3 | 三次实际 Colab 作业收集并释放，全部结果与重放保留 | [T1/T2](t1/)、[T3](t3/CLOUD_RESULTS.zh-CN.md) |
| T5 等实际步长信用比较 | 实际 Colab 18,432 次 native、192 条参数链；normalized recursive−unit 区间跨零，全部原件独立核验 | [完整结果](t5/RESULTS.zh-CN.md) |
| T6 观测 PRED 与区间接受 | 实际 Colab 786,432 轨迹、9,216 次 native；完整审计通过，低样本保守拒绝有益更新 | [结果与全部成本](t6/RESULTS.zh-CN.md) |
| 已学习模型误差信用界 | 162 个精确模型比较、324 次二阶 AD 对照、1,296 对实际更新的方向与有限步下界 | [推导与验证](estimated_model_credit/RESULTS.zh-CN.md) |
| T4 非线性 NDU 学习 | 本地 9216 次真实 native、4608 行更新、96 条参数链全部核对；单位传播在 24/24 个任务族超过正确递归梯度 | [完整结果](t4/RESULTS.zh-CN.md) |

测试集分别对应其冻结源码，不代表整个 Rust workspace 已通过。数值 head 不能自动提供全部认知职责；Objective 测试中的观察 provider 明确返回未就绪。

机器码证明限定固定 ELF、Core 和声明的 caller/loader/ISA/Z3 模型。通用 runtime verifier 注册和生产采用权限分别验收。完整 profile 资格也没有创建 Generator/Observer 签名。

## 实验发现与后续工作

T1 新方案没有优于 never-read；T2 四个新 arm 均未达到原冻结门槛。后续需解决表示、预测和信用，原失败结果不删除。

T3 云端完成 16,384 次真实 native delta，全部匹配整数 oracle。32 个种子的平均 assessment loss：

| 方法 | 平均 loss |
|---|---:|
| exact adjoint | 0.024432084276436658 |
| diagonal eligibility | 0.025460042194966736 |
| one step | 0.028620849976762147 |
| shared broadcast | 0.046592429455885306 |
| frozen initial | 0.07059398023760054 |

四种学习方法均在 32/32 个流上优于初始状态；exact 对 diagonal 为 30 胜、2 负。共享广播理论上有反向更新例子，但这批 T3 没有观测到错误方向。理论反例和实际实验分开记录。

独立本地重放又执行 16,384 次 native delta；七个确定性文件逐字节相同，另两个结果文件只在声明的 CPU/wall 字段上变化。重放增加实现可信度，不增加独立任务样本。Forward/gradient 仍由 Python 计算。

NDU 新推导明确 continuation 导数如何进入跨期信用权重。全局效用标量不能自动成为每个 cell 的正确局部信号。Q32 margin 只控制同 represented inputs 下的舍入误差，不包括模型、统计和完整成本误差。

T4 已完成 24 个已知两状态任务族、每族 12 个训练世界与 32 个后生成 assessment 世界、48 次更新和四种传播规则。v1 的外层超时失败和 v2 Colab 的运行时所有权拒绝均保留；相同冻结 v2 source 随后在本地执行完成，不能称为 Colab 成功。完整原始归档、资源回执和独立记录审计见 [T4 结果](t4/RESULTS.zh-CN.md)。

T4 平均评估 NDU：正确递归 -0.00401800092385，固定折扣 -0.00464673163514，单位传播 0.0474297895186，共享广播 -0.0137860169080。正确递归对单位传播为 0 胜、24 负；共享广播有一个任务族低于初始状态。这些结果完整保留。

初始点事后诊断显示单位传播梯度范数平均约为正确递归的 3.98 倍，平均余弦相似度约 0.99756。T5 于 `781f9b6a390f4c5bef07219d1363055d9b66efc8` 冻结新任务族上的 raw × L2 normalized 对照，20 次预检 native 调用通过，随后在 HeptaRuntime Colab 完成、收集并释放自有运行时。独立核验 18,432 次调用、192 条参数链与全部 4,608 个归一化实际步长，评分最大差 2.78e−17。主要比较 normalized recursive−unit 平均 +0.0000718116，16 胜8负，预设区间 [-0.0000144403,+0.0001597202] 跨零；raw 仍为 0 胜24负、平均 −0.0514248。该固定任务族的等步长结果没有建立递归信用的稳定优效，详见 [T5](t5/RESULTS.zh-CN.md)。所有评估数据由同一操作者控制，属于开发评估。

## 七类职责的验收出口

| 谱系 | 本轮推进或已有基础 | 仍需验收 |
|---|---|---|
| PERC | 输入、source 与数值 runtime tuple 绑定 | 共享多模态表示的任务价值 |
| MEM | 实际 MemoryCell 数值后端、SGD lab、来源绑定与持久恢复 | 快慢巩固、顺序保留和再次可学性 |
| PRED | 已有非零双 Q24 affine head；T6 已从实际轨迹估计有限 PRED 并执行、审计 | 可证伪未来预测、校准和下游控制净效用 |
| CTRL | NDU 数值契约与递归信用推导 | 实际模型估计、约束控制和 feedback |
| VERIFY | Rust 全对象重算、固定机器码证明、身份负控 | 独立评价、数据隔离及生产注册 |
| ACT | FinalUse、实际 worker 执行、双 WAL 及真实 neuron owner journal/witness | 冷 owner 恢复、独立评价及生产入口 |
| LEARN | native scalar delta、完整候选和模型内信用实验 | 真实 eligibility/propensity、独立采用与多代改进器 |

以一个共同生命周期契约、两个计算模板和七个功能谱系作为工程起点。七不是已证明的最优数量；分化数、实例数和共享计算需要同预算消融。主线十一类 role、七种 owner façade 和七职责属于不同层级。

保留 DecisionCell → Circuit → Organ → CNS 及 owner/journal/outbox/CAS/FinalUse/recovery 骨架，针对真实输入、执行绑定、反馈及独立评价接缝重构。

已推送的执行路径把实际 neuron request 与 immutable source、完整模型 tuple、scope、Objective/NDU 一次性绑定，经原 worker 与双 WAL 读回，再由 neuron owner 提交 journal/witness，在原 canonical deadline 内恢复。普通 SequenceReader 的 source-use digest 不能代替 neuron tick 的 semantic digest；异步读回也不能漏计原执行延迟。

## 覆盖与 Git 状态

已整合 main 至 `d03960646fbb1b00f2a7a54b13c453dc74e1c603`。前一批 [bf0c17 增量](main_increments/bf0c17.json) 为 252 路径；新一批 [0de78184 增量](main_increments/0de78184.json) 为 4 提交、40 个 HCSN 路径。主线这两批的 codex-rs tree 均未改变，本分支新增的 neuron 连接保留。

新 HCSN 记录将物理可行目标、双通道实际下降和共同曲率度量分开验证。其共同曲率固定实例在八步内将 Margin SSE 从约 3.89475 降至 3.44239，Risk 从约 0.0404244 降至 0.0301668；全部混合系数为零，实际选择预条件 Risk 端点。原总误差下降但 Risk 恶化的结果也保留。这仍是解析导数优化和固定模型证据，详见 [当前 HCSN 审计](../hcsn_audit_20261227/README.md)。

审计代理在截至 bf0c17 的三个固定快照补齐了原缺失的 2,129 个 research blob，并读取核验 20,321 个唯一 blob。新增 0de78184 增量另行补录。完整字节覆盖、结构扫描、语义审阅与私有非 Git 证据分别记录。[完整覆盖交付](repository_coverage/AUDIT.zh-CN.md) 记录三个快照的 342,466,195 bytes、30 条本批语义来源与另列的 0de78184 增量。第二批对原 7,867 条完成文件类型分类，新增 39 条语义来源（37 全文、2 明确行段），其中 9 条属于原剩余清单；该清单尚余 7,858 条。MEM 已有 SGD、PRED 已有非零预测 head、迭代协调 core 也已实现；相应学习与采用验收仍需继续。[第二批完整审阅](repository_coverage/semantic_batch2/SEMANTIC_REVIEW.zh-CN.md)。分类、字节读取和 AST 扫描不计为语义完成。

第三批新增32条固定来源（31全文、1选定字段），其中31条为原剩余清单首次触及。原7,867清单累计尚有7,827条未新触及；若要求逐路径全文语义完成，仍至少7,828条未达该级别。第三批保留局部正更新组合后平均收益退化的反例，也记录后续三个保护计算图已通过条件模型质量门；两者适用范围不同。[第三批完整审阅](repository_coverage/semantic_batch3/SEMANTIC_REVIEW.zh-CN.md)。根核对交付所有16文件及Git subtree，未重跑原模型/native或独立重读全部32来源。

完成项已推到 research/cell-system-20261226-3aaa，进入 [PR #8815](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8815)。9fcd7873 的原 blob checker 已实际通过；当时没有返回新的独立 status 或 workflow run，当前后续提交仍需按实际 CI 回执验收。推送与合入受保护 main 分别报告。

## T6：从完整行为轨迹学习 PRED

[T6](t6/RESULTS.zh-CN.md) 于 `56f0be69d616d8dc24ac4f5d2399172fa8b4d39a` 冻结，随后 HeptaRuntime Colab 一次完成、收集并释放。24 个新任务族、786,432 条完整轨迹、288 fits 和 9,216 次真实 native 全部保留并独立复核；评分最大残差 5.55e−17。最大观察预算的 guarded 平均 NDU 增益 0.02858585135，24/24 为正；与无保护更新完全相同，未显示保护提高收益。低预算共 512 次拒绝实际有益候选，完整数值输入仅 32 组，反复拒绝成本保留。child CPU 35.817753 秒、wall 129.453274 秒。主机继续计算 forward、gradient 和向外区间；这是有限同模型开发评估，全部七职责生产采用与开放式 RSI 仍待闭合。

## T7：快状态、慢参数与巩固

[T7 冻结协议](t7/PROTOCOL.json) 和 [根审阅](t7/ROOT_REVIEW.zh-CN.md) 已完成；计划24个新family、五臂完整八块顺序、23,040次真实native。固定replay为主强基线，全部数据、函数类、梯度更新和native预算一致；比较清快状态后的durable误差，同时保留hot、遗忘、重学与拒绝成本。原冻结请求已在HeptaRuntime的sunfo Colab账户提交一次；provider返回ReadTimeout并要求原身份对账，实际学习结果/native数量待收集。原外层未知启动已封禁未来重放，历史状态仍未知；未重新执行科学请求。不把热输出补偿恒等当作巩固收益。

## 最新主线增量

[d0396064 增量](main_increments/d0396064.json)合入0de之后7个提交。两份生成器文件与本分支完全相同；主线追加的文档checkpoint、CLI输入错误处理及新增研究目录保留，相关16项Python测试实际通过。该次合入不改变本分支codex-rs树，不需要将旧Rust测试重记为新执行。

主线 `research/cell_system_review_20261227/t7` 是内部峰值NDU步长研究；本目录 `t7` 是五臂快慢记忆研究。编号、样本、运行、结果与成本按完整路径区别，未合并统计或重复计为新样本。主线新增研究资料仍按其原始证据范围引用，合入不等于全文语义审计或复现完成。

## Q24 实际后继的信赖域

[推导与精确检查](q24_effective_step/DERIVATION.zh-CN.md)给出 whole-successor RNE 的实际步长误差、u128范数空间界及效用下界迁移条件。真实阈值下旧bias=201、raw delta=128通过全局2500ppm门，但Q24舍入后的实际delta=256不通过；17个向量上界与162个有理数余量迁移检查已完成。生产接缝必须对实际父子参数差复用原策略/信赖域，并保留原生成器提案身份；本数学片不赋予采用权限。
