# Hepta Cell 系统：当前实现、研究判断与下一闭合点

**会话日期：2026-12-31，America/New_York。** GitHub 和原执行记录中的 UTC 时间保留；部分原件时间为 2027-01-02。本文重整此前 20 段滚动追加内容，使当前状态只有一套表述。完整历史保留在[原版本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/877d36426a16b8c628fa87870e252856cfdd88ac/research/cell_system_review_20261231/CURRENT_CELL_SYSTEM_STATUS_ZH.md)。本次状态依据截至提交 `22a11d1567bc80d9c00bbc765c79de57885efbd8` 的已发布结果及下述明确标识的原运行；每个结果依然绑定自己的源码和原回执。

## 1. 三个核心判断

**Hepta 的 Cell 路线已有可工作的工程基础，继续建设成立；自主 RSI 和对现存 Agent 的全面优越尚缺端到端证据。** 现有类型化状态、共享编码、原 owner、持久 journal、受限编辑、独立选择及采用接口可以支持这条路线。当前关键距离是把同一个真实任务的结果变成有效修改，再让不同的新任务实际消费修改后的内容，并在完整成本下持续胜过强基线。[2027-01-01 历史审计原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a180e11f7aae1f5790260139a742a8349aced123/research/cell_system_review_20261231/CELL_RSI_AUDIT_AND_ROADMAP_20270101_ZH.md)、[源码审计](CELL_FRAMEWORK_SOURCE_AUDIT_20270101_ZH.md)和[近期主线增量](MAIN_INCREMENT_REVIEW_R3_ZH.md)给出各项依据。

**基本干细胞应是共同计算协议加可替换内核。** 一个 stem 至少包含：

`kernel + parameter bundle + typed state + ports + editable mask + eligibility definition + cost model + owner/lineage`

不同 Cell 可以共享不可变 encoder、向量批次、线程和参数底座；逻辑 Cell 无须各占一个进程或数据库。状态与参数必须同时绑定模型版本、时间含义、迁移规则和可编辑面。HCSN、Gaussian 后验、有限相位与 Program 状态机有不同充分状态和数值合同，应在共同协议下组合。

**框架需要增量重构，现有 owner/journal/recovery 核心继续保留。** 优先扩展异构 checkpoint、参数型信用、全状态迁移、父子谱系和原 owner 路由交接。把稳定性与恢复边界整体替换会增加当前最难验证的部分；纯数值 HIA 内核与外部效果控制应保持明确接面。

## 2. 分化：7 个功能族，11 个角色，17 个合法绑定

目前维持 **PERC、MEM、PRED、CTRL、ACT、VERIFY、LEARN 七族**。CTRL 的主角色为 Value、Decision、Planner、Router，其余六族各一主角色；Communication 可附于七族，合计 11 种角色、17 个合法 family-role 绑定。这是现有协议分类，不能解读成七个已训练完成的基础模型。[角色逐源审计](CELL_RUNTIME_AUDIT.md)

当前 Mixed 的版本标签为 **Sparse、Temporal、TemporalV2、Program、PhaseBelief、PhasePairProgram 六个**。版本标签不等于生物细胞类型；Temporal/V2 不能重复计为两种功能族。Gaussian 的新 typed checkpoint／worker-owner 接线仍在独立资格流程，尚未作为生产 Mixed 第七核通过。

| 功能族 | 当前实现与原证据 | 下一项实际能力／HIA 工作 |
| --- | --- | --- |
| PERC／感知 | 单次 shared encoder、不可变特征共享、有界投影 | 冻结真实多模态 encoder，比较共享底座加专用 head 与独立 encoder；测缺失模态、容量、跨域与完整成本 |
| MEM／记忆 | HMCELL3 整数 readout、冷加载与引用绑定 | 测真实查询容量、干扰、撤销及长期保持；现有零预测字段不能充作预测能力 |
| PRED／预测 | 六类 mixed 状态语义；Gaussian 连续历史、因果 forecast、概率转换的独立数值资格 | 完整 Gaussian checkpoint 接原 owner；参数型 eligibility；T64 后有界迁移及新轨迹校准 |
| CTRL／控制 | native router、弃权、选中 child 执行、有限决策 oracle、NDU 接口 | 同预算选择性计算与多步查询；将预测、风险、费用和全部搜索成本统一到真实决策 |
| ACT／行动 | prepare/infer/decide/commit、原截止时间和 durable receipt；收益保持整数算子 | 原行动 owner 的 FinalUse 与真实终态；宽域含费 ACT 原生资格后接同模型、同预测、同费用 |
| VERIFY／验证 | 角色／metric profile、结构检查、独立评价和实际原件读回 | 冻结候选与测试口径，完整保持集和新任务集；评价规则与候选编辑面分离 |
| LEARN／学习 | 三因子统计、受保护参数面、有限候选、原长期 owner；F1 持久化修复和 F2 完整产物合同 | 原 outcome→credit→typed signal→实际参数字节→独立评价→采用→下一不同任务冷使用 |

新增子类型应由不同充分状态、时标、稳定的负迁移或净计算收益来决定。先在匹配预算消融中证明拆分收益超过通信、迁移、维护成本，再扩充类型。当前没有证据支持先命名几十或上百种细胞。

## 3. 本轮已实际闭合的工程与数值项

### 3.1 Current120 固定源码集成门：通过

[Current120 R1 完整资格](current120_qualified_r1/QUALIFICATION_R1_ZH.md)完成原 run `53257250874` 的完整保管与两套独立读回。触发提交 `55b05c53f17cdedb61f1c78bfde5c7cd0e12eb15`，120 件覆盖基于 `da321d218b4bb5444322873aa05080b9a8cb50c5`。75 新增、45 修改；其余 56,373 条基线身份记录不变，完整预期清单 56,493 件。

20 个 GitHub 步骤成功、13 条原命令退出 0。正式 native-selfhost 完成 B1/B2/B3，三代 compiler SHA 相同，构建 **192 模块＋2 平台组件**。精确 **4 项 Cell 回归＋1 项真实 Codex 进程续接集成测试**通过，覆盖六核错配、wire 双向兼容、冷恢复身份／witness、配置／时钟／advice 和原检索 ACK 后只发一次。旧 2,395 项没有在这次重跑。

原 ZIP 117 成员完整 CRC／摘要通过。独立源码读取器重新哈希全部 120 份内容，并比较全部基线身份；根读取器核原 13 条命令、leader/reap/cgroup、构建记录和 JUnit／PASS 日志。两套 reader 均退出 0，没有新编译或 native。大型编译产物只保管身份，不声称全部二进制已上传。MemoryPeak／CPUUsageNSec 原值未提供，保留 null。

R0 的 just ENOENT 失败仍保留，R1 只修隔离 PATH 与工具绑定。这个结果属于固定源码工程门，不替代新 Gaussian 集合、全 workspace 或自然任务收益。

**生产路径更新：** 本次已将原 120 件冻结内容逐字晋升到实际 `codex-rs/` 路径（75 新增、45 修改），旧胶囊发布与这次生产路径合入分别留证。[晋升范围与三层验证](current120_production_integration_r0/README_ZH.md)记录原 Current134、Current140 R3 和此次 Current120 R1 的关系；相关服务没有因此被自动部署或替换。

### 3.2 Gaussian 因果 forecast 与概率转换：分别通过

Gaussian 连续历史保管了原 seed→64 次实际状态传递，每一步使用上一真实输出，T64 后明确拒绝继续。独立科学面板涵盖 12 条固定结构轨迹、每条 64 步，两实现共 1,524 个 Fraction 比较、48 项拒绝和 1,560 个完整状态帧；它们是有限结构面板。

[因果 forecast 原生资格](gaussian_causal_forecast_r2/actual_native_r0/ACTUAL_NATIVE_QUALIFICATION_R0_ZH.md)的 **46 次 native 调用**包括 12 成功、33 输入拒绝、1 数值拒绝。输入完整模型＋原状态，19,328 B→8 B，cursor 不推进；seed、t1、t64 三份真实状态的下一观察概率进入后续固定面板。它与旧字段 `forecast_before_observation_bits` 的时间语义不同，不能混用。

[概率转 Q16 分阶段资格](gaussian_q16_converter_staged_r0/STAGED_RESULT_R0_ZH.md)覆盖 395,584 个实际调用索引：393,528 成功、2,019 UNIT、31 Core 域／长度拒绝、6 ABI 拒绝。原标准阶段错误汇总导致 outer1 的历史保留；后继只执行未进入的 11 个特殊调用，独立读回原件。未用新期望重造旧机器输出。

### 3.3 点态保护与含费收益保持：原生及独立读回通过

[概率保持原生](retention_native_r0/ACTUAL_NATIVE_RESULT_ZH.md)有 10,009 次完整调用，包含 9,970 成功、27 Core 拒绝、12 ABI 拒绝，全部 4,984 个选择值幂等核对。独立原件读回完成 139,873 项检查。

[含费净收益保持原生](net_return_closed_native_r0/README_ZH.md)现已完成原执行与独立 reader 两层资格。固定 HIA 8,636 B、5 函数／9 块／186 操作，闭式端点只需 4 次整数除法；原官方 dc7 hosted-direct x86-64 路线产生 22,216 B ELF。**4,095 次调用＝4,052 成功＋31 Core 拒绝＋12 ABI 拒绝**，其中包含 2,025 个幂等检查及 2 个相邻区间。

独立 reader 用 Fraction 和最多 17 步／侧的另一套二分，而非复制闭式实现，检查原输入／输出／缓冲区、225 区间、2,025 参考行和邻格紧性，共 172,500 项检查，实际退出 0。完整公开数值捕获和原 ELF 已发布；控制环境原件另行保管。这是固定数值面板，不产生新统计样本、模型训练或业务采用。

[有限网格证明](net_return_finite_grid_r0/PROOF_ZH.md)说明当前 Q16 动作网格、五种费用及 β=(d−1)/d 下，**d≥130378 时所有父动作均冻结**。这一结论限制该动作保护合同的可采用变化。学习系统应显式分配允许变化的预算，不能把逐渐收紧的全历史硬约束无限叠加后仍假定持续可塑性。

### 3.4 原研究存储与完整产物绑定：机械缺口已修

[F1 原锁内重试同步](composite_retry_profile_r0/PROFILE_ENTRY_REVIEW_ZH.md)修复 replace 成功、目录 fsync 失败后的过早 ACK。两个真实 EIO 回归保留基线失败与候选通过；实际 CLI create/snapshot 通过。精确重试在原 flock 内再次同步目录，不重写状态或重复模型调用。

[F2 完整产物合同](composite_artifact_binding_v2_r1/F2_COMPLETE_ARTIFACT_BINDING_REVIEW_ZH.md)把 18 件完整原产物纳入 FINAL V2：消费者语义检查与清单核对复用同一批已读字节，保留无跟随符号链接、前后 fstat、单件／总量上限。12 项测试和 3 个 NO_MODEL 夹具通过；原 reader tar 根表示失败被单独只读 R2 修正并保留历史。**真实科学生产→新 V2 消费者→原 owner 采用尚未执行通过**，当前准备冻结复用旧 12,000 种子的机械链验证，不计为新增独立样本。

### 3.5 新并发 HCSN 结果：因果 belief、局部记忆与连续反馈

本轮全文审读了最新提交 `1431adb67bea9686da75c99925ab13796f2026e3` 下的[因果 belief 实际审计](../ndu_portfolio_continuation_20261229/hcsn_progress_readback_20270101/CAUSAL_BELIEF_ACTUAL_AUDIT_ZH.md)、[独立数组审阅](../../tools/hcsn/causal_belief_readout_20270101/runs/github_v1/review/INDEPENDENT_REVIEW_ZH.md)及[连续反馈 V4 报告](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/bounded_actuator_20270101/continuous_enclosure_20270102/v4_b691c3bc/runs/github_v4/RESULT_REVIEW_ZH.md)。以下为这些已发布原运行报告的结论；本轮没有重新计算其全部数组或重新运行科学。

因果 belief＋两份监督原型记忆在旧 768 条上从 637 到 643 正确，新预冻结 192 条从 153 到 156，两个面板均未观察到回退。新面板含 96 镜像种子对，不能按 192 个独立随机样本推断。在线消费者使用实际历史和时钟，未接收族标签、真值或 seed；生成律及混合先验则已知。纯 Bayes 同信息事后基线在新面板达到 172，但 markov 族从 50 降至 48，而且不满足候选原有的逐点保持与位移预算。下一轮必须保留这项强基线并匹配保持合同，分别测推断、决策约束和费用。当前仍无 live adoption、全模型 FP32、HIA 或端侧资格。

连续有界反馈 V4 在固定单 Cell、全观测、单事件窗口内完成 2,584 格精确包络；报告的首达风险区间约 [0.27662,0.32432]，上界低于原 0.35 门。它给出该固定反馈的连续可行性与费用区间；多 reset、多 Cell 共享预算、部分观测和端侧执行仍需新资格。该报告还保留了优先 Colab 路由不可提交、Kaggle 401 与后继同源 CI 成功的不同事实，不能把其他原 allocation 的状态归给本轮操作。

## 4. 当前尚在执行或待实测的具体项

| 工作 | 可确认的当前状态 | 闭合条件 |
| --- | --- | --- |
| Gaussian 43 件 owner 接线 | 提交 `983150711b9ee3e90d1979c84b885a0370cac68e`，原 run `53261957837` attempt1；最近读到前 14 步成功、正式有界构建／28 测试步骤 in_progress | 原完整终态、全部 28 项实际用例、fmt/fix 后精确源码和 artifact 独立读回 |
| Gaussian 失败终态扩展 | 独立 17 件增量，11 修改＋6 新增，合成 49；root 已全文审查 60,814 B patch，静态逐字重建通过；Rust/native 测试为 0 | 先读取原 43 CI 末态，精确合并；验证原 Child 实际 wait 后，同 journal 记录 tag9、保留 checkpoint、成本未知不补零，持久化后才释放 |
| 宽域含费 ACT | 数学原件 8,633 行分阶段通过；旧 native R0 原缓冲归档丢失，仍不接受整体资格。Actions R1 `53263515116` 在环境 probe 退出 1，native 步骤跳过 | Python 静态库清单的单文件读取改为有界分块哈希，完成机械回归后新 R2 身份；原数值源、8,633 面板、native 资源门保持 |
| F2 真实科学消费者 | 新 V2 源码与机械合同已发布；真实消费者链尚未资格化 | 固定完整源与旧种子、保留所有输出和失败成本、原消费者实际接纳及下一任务读取 |
| 非 Sparse 学习接面 | Gaussian 节点 1,089，与旧 eligibility 上限 256 不匹配；有解析 score 及四基连续 prior 参考 | 参数型维度、完整 joint／history、独立保持集、迁移、真实采用 |
| 长期预测与模型迁移 | T64→T128 精确重投影参考通过，容量随历史增长 | 预算明确的 bounded migration、F64 数值资格、HIA 实现及原 owner 冷恢复 |
| 端到端自主改进 | 局部算子、存储、原生和集成各有进展 | 不同任务实际消费新字节；扣除全部成本后的独立净收益；多代改进器效率证据 |

ACT R1 的原失败保管完整：artifact 3,021,424 B、75 成员；probe 实际 exit1、stderr 1,341 B。失败位于标准库 `libpython3.12.a` 的 32 MiB 单文件守卫，原件未保存该文件确切长度。已经发生官方 Python 模块导入及一次 probe，未进入 assemble／compile／native。新修订不能声称旧 run 成功，也不能预言总额检查一定通过。

## 5. 最新计算神经科学怎样影响研发

[最新原文研究与具体接线](NEUROSCIENCE_AND_PLASTICITY_UPDATE_20261231_ZH.md)已纳入 2026-12-23 Nature 的树突平台电位快速可塑性、2026 Nature Communications 的 iTDS，以及持续可塑性、选择性学习和反馈信用相关工作。这里把生物现象变成待检验机制，不把物种／细胞层面的结果直接当成 Hepta 的能力证明。

实施重点为：快 eligibility 与慢参数的双时标；输入与反馈特异的三因子门控；有预算的结构重组；稳定记忆与可塑性分工；异步局部信号与全局 NDU 之间的信用分配。iTDS 的监督和缓慢跟踪反馈条件要在消融中保留，不能改述成任意无梯度权重编辑。

仓内已有可用于设计的反例与推导：错误门控可把 Brier 平均梯度从 +3/10 翻为 −3/10；正概率加权恢复均值但增大方差。Gaussian 完整 joint 的两种状态可以保留相同边缘量，却给出不同下一预测；只存少量矩会丢失决策所需信息。posterior 重新作为 prior 再沿用同历史会重复计证据。上述结果决定实际接口和消融，而非只给 Cell 增添仿生名称。

## 6. 架构与 HIA 下一顺序

1. **原始执行事实闭合。** 先完成 Gaussian 同源 owner 的成功、迟到、取消及失败终态；保留原 invocation、request、完整状态、真实 wait 与成本。所有 UNKNOWN 只按原 operation 对账，避免重复派发。
2. **纯数值接线。** 因果 forecast→概率域转换→同费用 ACT→收益保持，各步绑定同模型、同历史 cursor 和精确原字节。单独通过的算子接起来后仍要验证完整顺序与拒绝路径。
3. **参数型学习。** 定义有量纲、版本及维度的 eligibility／credit；四基连续 prior 作为可审查的小参数面，迁移保留完整历史含义。参数编辑与状态变换同时验证。
4. **原 owner 的独立选择与采用。** 候选生成、保持集与新任务评价分开；采用后必须让另一不同任务冷读新内容。所有搜索、失败、评价、部署、恢复与通信成本纳入目标。
5. **可测的多代改进。** 固定基线、预算、任务分布和评价期；比较第 g 代改进器与第 g−1 代发现有效改进的收益和成本，再判断是否产生递归改进。

HIA 适合实现可独立审查的数值内核、状态 codec、原生 ABI 和受限迁移。当前固定构建门的 B1/B2/B3 成功属于其准确源码与模块集合；整套 Rust host／编排仍存在，不能据此宣布全量 HIA 替换完成。运行时发现合同本身也不等于执行或采用许可。

## 7. 如何判断接近 RSI

闭环必须逐项留证：

**真实 outcome → 可归因 credit → 改变后的模型／策略内容 → 独立选择 → 原 owner 采用 → 不同未来任务使用新内容 → 全成本下净收益 → 改进器跨代效率提升。**

一个可检验的净收益定义是独立任务上效用差的保守估计，减去搜索、训练／编辑、评价、部署、通信、恢复和失败成本。成本缺失保留未知；不能以局部 NLL、动作一致、单个 benchmark 或一次构建通过替代该目标。保持历史能力与获得新能力分别评价；IID、突变、多模态、延迟反馈及跨来源任务分层保留，负向结果用于改进设计。

本次的审计覆盖包含固定全树／分支清单、相关核心源全文审阅、实际构建和定向回归。早期树清单 55,836 路径／6,092 分支与本次不同基线的 56,493 件预期源码并非同一时间切片；清单覆盖也不等于逐文件形式证明。当前工作未擅自删除 HIA 分支，未以定时续研替代执行，所有已发布修改按原回执记录。持续推进以上具体闭合点，完成一项即更新实际状态。


