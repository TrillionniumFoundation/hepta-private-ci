# Hepta 七细胞持续审计：完整确认、原生接入与下一阶段开发

日期：**2026-12-19**（用户日期）。本报告承接 [STEM_LEARNING_AND_RSI_V2_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/research/seven_cell_audit_20261219/STEM_LEARNING_AND_RSI_V2_ZH.md)，复核七类研究实现、相关 Rust owner/worker/provider、HIA 数值资格与完整持续学习实验。范围盘点不等于逐行审完整个仓库；各阶段时长不能拼成“连续 20 小时已完成”。目前没有通用 RSI 或全面超越现存 agent 范式的证据。

**最新状态：两片 Colab fit 已正式 COLLECTED、资源 release confirmed；科学 v2 的 24 case、8 个新 seed 全部完成确认。主比较 joint−enumeration 为 +0.013620199774550298，6/8 seed 的 joint 较差。独立冷复核重算 1,440 个 gate panel 并 VERIFIED。C provider 已发布 main 2ac92f4bc93dca813b7954177371a08df951ebb1，最终 161 项通过、0 skipped、0 retries。** 这些具体工作不再列为待办；普通产品 caller、真实 feature issuer 与 Cell/Circuit currentness 仍须接通。[S6][S10]


## 1. 对原来三个问题的直接回答

**以 cell 为基本单位构建可持续学习的系统是可实施的。真正的递归自我改进，需要额外证明“产生改进的方法”本身在新任务上变得更好。** 目前已有参数候选、版本固定、评价、原子采纳和恢复的可执行切片，但只有少数可塑组件和有限合成任务。现有证据尚未支持全面超越现存 agent 范式。

基本干细胞应定义成共同的计算与生命周期契约，并为其保留两类可训练数值模板：共享表示上的私有 head，以及持有明确状态和优化器状态的时序 kernel。检索、规则、效果执行等组件也服从这个契约，但无需为了“像生物”而变成可训练神经网络。当前七类可以继续作为组织责任，不应预先成为不可改变的生物学常数。

架构需要有针对性的重构：将实际产品输入、完整推理回执、共同 population 版本、独立评价和下一次使用接起来。现有请求 owner、资源预留、授权验证及持久化边界应继续使用。本轮主线已增加原生 population consumer、`CellPopulationRunV1` 和完整 feature journal；仍需把它们与普通启动中真实可用的模型提供者连接。[S1–S3]

## 2. 干细胞的具体选择

建议把一个可恢复 cell 表示为

\[
C_i=(F_i,U_i,h_i,w_i,o_i,M_i,\sigma_i),
\]

其中，\(F_i\) 是前向状态转换；\(U_i\) 是允许的局部更新规则；\(h_i\) 是短时状态；\(w_i\) 是慢参数；\(o_i\) 是优化器状态；\(M_i\) 是可选的离散记忆；\(\sigma_i\) 固定输入输出、数值范围、反馈语义和版本约定。这个表示是工程设计，不声称等同于一种生物细胞。

| 共同基础 | 第一阶段实现选择 | 分化时允许变化 | 应保持一致的内容 |
|---|---|---|---|
| 表示与私有 head | 固定 provider 的 features，加小型关联、排序或分类 head | 输出目标、head 维度、局部损失、更新时间尺度 | provider/schema/weights 身份、输入来源和输出范围 |
| 时序 kernel | 当前可复现 GRU 作参照；再与简单窗口和有界状态空间模型比较 | 状态维度、时间常数、动作输入、局部更新规则 | 完整状态、优化器、重置边界及冷恢复 |
| 确定性服务 | 检索、规则验证、资源计量、工具效果记录 | 具体算法或工具实现 | 请求身份、实际成本、结果读回和效果去重 |

这保留“一个公共契约、两类可训练模板、七类初始职责”的结构。现有 `multimodal_stem` 的有界投影与缺失模态处理不等于一个已经具备语言、视觉、声音理解能力的预训练 encoder；真实 encoder 必须单独选择、绑定并评价。共享 feature buffer 也只证明共享了相同数值，不证明共享表示已经足够好。

分化至少应在下列某一项形成可测差异：状态或记忆结构、时间尺度、局部误差信号、允许连接、训练数据来源、更新规则、资源约束。如果两个所谓类型只有名称不同而执行同一算子、同一更新和同一路由，就不应把数量增加算作能力进展。

### 2.1 将组织职责与计算表型分开

七个 lineage 描述系统承担的职责。一个 cell 的计算表型则描述它怎样保持状态、接收反馈、改变参数及连接其他 cell；二者是不同坐标。一个 PRED 组织可以容纳不同时间常数的状态单元，同一种有界时序 kernel 也可以服务 PRED 或 CTRL。这个设计允许真正的分化、合并和重组，同时保留可检查的共同生命周期。它是拟议工程结构，当前还没有七种生物细胞对应关系的实证。

| 独立端口 | 应承载的材料 | 首项可测验收 |
| --- | --- | --- |
| 前向数据 | provider/schema、输入范围、时标、mask 与只读特征 | 同一输入与固定 population 给出可恢复的同版结果 |
| 局部学习反馈 | 已释放的误差/目标、来源、资格迹与作用时间范围 | 延迟反馈归到产生行为的原状态，不更新无贡献组件 |
| 稳态调节 | 激活/状态/谱诊断和实际维护成本 | 新任务重新学习与旧任务保持均有同预算对照 |
| 版本和效果 | 参数、optimizer、短时状态、依赖闭包和动作事实 | 旧请求读回旧事实，新请求使用完整新版本 |

授权和统计预算由独立确定性 owner 管理。上述端口不要求为每个 cell 启动一个操作系统进程；相同算子可在受限 worker 内批处理。是否添加新的表型、第三个可塑点或结构增长，应由净任务收益与完整服务成本决定，不能以实例数量替代能力测量。

## 3. 为什么暂时保留七类，但不预设七类最优

七类 lineage 是 PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN。主线的 11 个 `CellRoleV1`、七个 HNMF population 和运行分区属于其他分类轴；它们不能按名称直接合并为同一套“七种细胞”。[S4]

增加类型的合理条件是：在相同基础模型、数据机会、有效参数和总预算下，分化确实减少冲突，改善新任务适应或旧任务保持，而且收益超过新增路由、状态、评价和恢复成本。合并类型也应接受相同对照。初期只开放 MEM/PRED 两个更新点，是为了识别贡献和控制组合数量，并不是“两点天然稳定”的定理。

当 \(k\) 个组件各有一个冻结候选时，全部旧/新组合有 \(2^k\) 个。候选数增加会增加评价工作及统计选择负担；因此不应先同时开放七个可塑性点，再期待一个全局标量解决全部归因问题。应先证明第三个点解决了现有两个点不能处理的明确任务，再扩大共同更新范围。

## 4. 七类的实测能力和下一步开发

初期数值 fixture 的 PERC 是二维固定 identity、MEM 是 6 参数线性头（64 步交叉熵更新）、PRED 是 hidden=4 GRU（64 步 Adam），CTRL 固定 dot、VERIFY 规则、ACT 为零外部效果的本地 ledger、LEARN 为固定 workflow。六个 cue 曾使 NLL 从 0.763306085722319 降至 0.00007566185991748826、错误从 5/6 降至 0/6；这是六个 cue 的证据，不是七类通用能力。初期有限改进研究中 promoted 与 ordinary search 的程序、模型、损失、成本相同，不能据此支持 RSI 超越。[S11]

下表把已执行事实与建议区分。原始七类数值 fixture 的任务很小；持续学习 v1/v2 已扩大任务流，但仍为合成机制实验。原生 HIA 切片只覆盖冻结 MEM 数值算子，不能外推为七类均已 HIA 原生学习。[S4–S7]

| 类别 | 当前有证据的能力 | 下一项研究与开发 | 必须获得的闭合证据 |
|---|---|---|---|
| PERC | 数值 fixture 的固定 identity head；主线有有界表示投影和共享 features 契约 | 接一个真实冻结 encoder；记录模态、缺失值、时间标记、量化和 provider 身份；逐项替换投影算子 | 相同任务和底座下的真实感知收益；输入与表示漂移可定位；重启后使用同一 provider |
| MEM | 私有线性 head 的真实更新；原生 Q12 冻结算子、结果保存及冷读回已有验证 | 事件绑定、干扰下检索、上下文隔离；比较固定检索、head 更新、局部重放 | 旧查询保持与新事件检索共同改善；新请求使用已采纳权重；完整存储和服务成本 |
| PRED | GRU/Adam 的真实训练、时序状态、全模型保存；v2 保留完整训练/门控数组 | 扩展动作条件预测、延迟和多步预测；对照固定历史窗口与状态空间模型；再推进 HIA 时序算子 | 多步误差、校准、下游控制收益及完整状态恢复同时通过 |
| CTRL | 当前回路以固定 dot 合并 MEM/PRED margin | 固定任务效用与成本约束后，学习预算内动作或更新选择；保留简单策略对照 | 同信息与预算下的任务收益，包含延迟反馈、错误归因和无贡献组件误更新 |
| VERIFY | 规则、身份和数值回执检查；新鲜独立评价的有限样本界已推导并做离散核算 | 将确定性契约检查与结果预测分开；评价数据、候选和损失范围先冻结；单独研究校准 | 同时报告误接受和过度拒绝；独立确认确实满足统计假设；评价成本被计入 |
| ACT | 本地 action ledger、operation 记录与多种原生故障恢复切片 | 接普通授权工具调用；先完成执行/读回/结算，再研究可学习技能 | 同一请求的故障恢复不重复外部效果；新请求使用正确版本；实际任务完成率 |
| LEARN | 固定 workflow、有限候选与训练回执；两点联合和顺序更新已经比较 | 同起始 checkpoint、同数据和总预算下比较候选生成器与更新规则；再评价学习规则的变化 | 新改进器在新任务族上持续优于旧改进器和匹配的普通搜索，并计入失败候选及全部评价 |

EVAL 是独立评价责任，无须因此增加第八个可训练 lineage。独立 Python evaluator 进程不自动证明权限主体或标签保管独立。当前默认两点、最多三点及 7–128 个逻辑实例是实验/配置范围，不是生物规律或能力规模证明。[S4]

先接全实际推理与恢复链，再让一个可塑组件进入普通请求；随后逐个扩大真实反馈和可塑性点。规则验证和请求授权继续由确定性边界负责。学习组件可以提出候选，不能自行将提议当成执行许可。

新增 [七类细胞 HIA 工作计划 v3](SEVEN_LINEAGE_HIA_WORKPLAN_V3_ZH.md) 已逐类列明最小算子与宿主合同、任务与强基线、消融及可观察验收。顺序是 ordinary 接线、单点 next-use、局部更新、时序、组合、元改进；第三可塑点在 PERC 私有 adapter、CTRL 或 VERIFY 校准头中按已测任务缺口选择，不同时开放七处更新。计划中的函数形状是拟议端口，不冒称既有 HIA ABI。[S23]

## 5. 完整持续学习：结果、执行与成本

### 5.1 原 v1 负结果仍保留

科学 v1（执行包装 v4）的 24 case/8 seed 确认均值为 frozen 1.2831824933264757、strong sequential 0.7613222063043676、joint 0.7780546429549203。原主比较 joint−sequential 为 **+0.016732436650552546**，5/8 seed 较差；不能删去不利 seed 或在其确认面板上继续调参后重新称为确认。[S5]

已存 trace 诊断中，joint 240 round 的有限 gate regret 均值为 0.013105947068000485，漏掉更好单点 126 次；sequential 240 round 为 0.0008344141050441068，漏掉更好双点 4 次。原 v1 gate 数组未完整留存，这只复算保存的 scalar，不声称重跑真实 gate；不同 arm 参数轨迹也不能用于因果解释 held-out 差距。[S14]

### 5.2 结论与样本单位

**全取或全拒的联合更新没有胜过普通四组合枚举。** 主比较 joint minus enumeration 的 seed 等权确认 NLL 差为 **+0.013620199774550298**；NLL 越低越好，8 个 seed 中 6 个差值为正。这个结果要求把“选择哪个组件组合”和“如何原子发布选定组合”分开设计。

两份 Colab 训练分片共 24 个案例：8 个预先指定的新 seed（2026121941–2026121948），每个 seed 有三个输入相关性条件 −0.6、0、0.6。每个案例都是 A、B、C、A 四阶段，反馈延迟 2 个 batch；确认覆盖原 Gaussian 与 shifted Laplace 两种声明的输入族。sampling unit 是 seed，相关性、阶段、任务面板和输入族均不作为额外独立样本。

各 seed 先等权聚合相关性、阶段、已引入任务及两种输入族，然后对 seed 等权平均。raw NLL 无界；固定 old panel 在门控中重复使用。本结果保持描述性，不给出显著性、置信区间、一般任务支配或 RSI 的结论。新鲜有界 gate 的理论另见 `FRESH_GATE_DERIVATION.md`，没有追溯套用于本实验。

| 方法 | 确认平均 NLL |
| --- | ---: |
| Frozen | 1.2334823021761763 |
| Sequential | 0.7922823867564568 |
| Joint | 0.7999298231190842 |
| Enumeration | 0.7863096233445339 |

| Seed | Joint − Enumeration |
| ---: | ---: |
| 2026121941 | +0.00013085579096416833 |
| 2026121942 | −0.0036776932040736288 |
| 2026121943 | +0.028053223207958 |
| 2026121944 | +0.0007849836788301756 |
| 2026121945 | −0.020956712423708446 |
| 2026121946 | +0.06239053985779408 |
| 2026121947 | +0.018428482583574546 |
| 2026121948 | +0.02380791870506349 |

次要描述性比较：joint minus sequential 为 +0.0076474363626274；enumeration minus sequential 为 −0.0059727634119229。v1 使用不同 seed、协议与比较对象，因此不能把 v1/v2 的数字变化当成同任务因果改进。

### 5.3 实际比较了什么

每个适应方法在每次释放反馈时，分别从自己的当前状态生成一个 MEM SGD 候选和一个 GRU/Adam 候选；顺序决策之间不追加训练。四个旧/新组合都用缓存的组件 logits 评分。三个适应方法具有相同的候选生成次数和四组合评价结构；采纳后各自轨迹会分开，后续候选并非逐参数相同。

- Sequential 在每一步中间状态通过门控后，进行一次或两次有序单点采纳；先后顺序按冻结规则交替。
- Joint 只允许保持 00 或一次 `adopt_group` 采纳 11。
- Enumeration 在同一可行集内选择 gate NLL 最小的 00、10、01、11；平局优先更少变更、再按 mask。选中 11 时同样使用一次真实 `adopt_group`。

gate 目标是当前已释放任务面板与固定 task-0 old panel 的等权 NLL。绝对 old guard 绑定初始模型的 task-0 NLL，容差 0.02；任务 1/2 的保持被测量，但没有宣称它们也受到同样的 gate 约束。source 若违反绝对 old guard，案例在采纳前失败；不会悄悄把它当成可行保持选项。

在**同一个冻结候选对**上，枚举的可行集合最小值不会高于任何其他可行选择，这来自集合最小值定义。它不保证跨轨迹、跨未来训练或新确认数据的长期支配。本次完整确认提供了独立于这个单步事实的描述性轨迹比较。

### 5.4 全 cohort 封存后才确认

两份训练分片均由原请求身份正式完成 collect，状态 `COLLECTED` 且 release confirmed。两个 prepare 阶段各恢复 924 个 sealed pair 和 12 个 prewarmup pair，合计 **1,872 个模型对**，均记录尚未生成确认标签。随后全部 24 案例形成同一个 global seal；confirm 子进程再次恢复 1,848 个 sealed pair 后才生成确认数据，后续独立 verifier 再覆盖 sealed 与 prewarmup。这里的 1,872 是模型对的范围数，不是所有阶段恢复调用次数的总和。

保存的材料包括 warmup、固定 old、stream train/gate 数组，无标签在线输入，反馈释放逻辑时钟，MEM/GRU 参数与 Adam 状态，owner 的观测、消耗记录、单点/组采纳模式，以及所有确认数组。完整证据归档保留原训练映像和失败历史。

新进程独立复核状态为 **VERIFIED**：重新计算 **1,440 个 gate panel**，核对 owner/模型/数组身份、实际四组合选择、确认与 prequential 风险，以及 seed 主结果。重新聚合的主差为 +0.01362019977455027；与结果原件差 2.8e−17，属于浮点归约顺序差异。

本次复核没有重新逐 optimizer step 训练，也不等于独立标签保管、所有单点多写者 population CAS 或完整物理总成本的证明。这些边界写在原 `COLD_VERIFY.json` 中。

### 5.5 固定身份

| 原件 | SHA-256 |
| --- | --- |
| Source manifest | `fdce1a21015579df60a5f06136682574f1b2efe58b5ceaec41416cc48705708e` |
| Frozen driver | `c97174c0d94dc310c9df2a5ba521c0011fd4eb4e73a34505bb9109efbd73edb6` |
| Global fit seal | `ee6fbca857895bfcee2174b49b4710689b4b0597d046a3fd0bc943cbcd2eb0db` |
| RESULT.json | `f4173959c64300f639256a54822369e62416bf1e4d6a59275516ca40d2b132d6` |
| COLD_VERIFY.json | `2b4da97afee339b73689164380eb6fa2ab49ebf404435c8e88ba1673e4e14fef` |
| PIPELINE_RECEIPT.json | `50472680b080d25005279a1e39f340c6ff791bf3c5a98c45d1065774299b5a4c` |
| Fit0 collected receipt | `fd0c2a8df18be58b5a9d54a26bd060cd2e483eaa45764c3082bcc57a16813f0d` |
| Fit1 collected receipt | `07507cc846a727fbd27653db8614ed243808d4f8b4d32f2a9ecf22c4621d841f` |

Fit0 请求 `hepta-cell-37580-v5-fit0-20261219`，digest `e94e12f9287678225353781a208ed835d9b1ef19cd4a80f83b038d4ddd20ad4a`，provider job `17220647-c222-4aec-946f-765669aa4d52`。Fit1 请求 `hepta-cell-37580-v5-fit1-20261219`，digest `faf3eb5ddec7fc95e57e4334cd8078e24a874de577a0f7594ee756b9390874d4`，provider job `182d7092-6b1e-4ac6-8356-31e07418560b`。

第一轮 launch unknown、宿主命令 timeout、fit1 首次 collect 的 `PROVIDER_OBSERVATION_TIMEOUT`、后续 `DISPATCH_LEDGER_INVALID` 都保留。对同一实际账本的只读复核由原函数返回 VALID，SQL schema/quick_check/唯一性/身份检查通过，内容 SHA 前后相同；原错误根因没有重现。没有删除账本、放宽检查或用新业务身份绕过未知状态。之后仍用原身份正式 inspect/collect 成功。SHM 元数据时间发生变化，因此只声明内容 SHA 不变。

### 5.6 时间与成本范围

| 阶段 | 实测 wall 秒 | 实测 process CPU 秒 |
| --- | ---: | ---: |
| Colab fit0 内部拟合/选择阶段 | 275.145139336 | 196.217101279 |
| Colab fit1 内部拟合/选择阶段 | 445.210748254 | 283.689801577 |
| 冷恢复/复制/确认内部阶段 | 25.836874447 | 11.912638864 |
| 冷处理外部 pipeline：prepare-fit1、seal、confirm、verify | 64.093287864 | 未在该层汇总 |

外部 pipeline 包含内部确认阶段，不能与它相加。并行 arm/case 的 process-clock 区间也不能相加成总 CPU。Colab 两分片的训练时间、宿主等待、正式回收、归档与服务开销分别保存；没有把这些阶段包装成一次“20小时实验”。dense MAC 只计已执行的指定 dense products，不包含所有标量、优化器逐元素、I/O；能耗和峰值物理内存未测量。

### 5.7 文件与重建

仓库保存未改写的 `results/joint_continual_confirmation_v2.json`、明确标注摘要的 `results/joint_continual_cold_summary_v2.json`，以及 `plot_joint_continual_v2.py`。完整 COLD_VERIFY.json 的 5,188 项输入摘要、8,022,348 字节 global seal、完整模型/数组/owner、原始 provider 失败与回收记录均在 `Hepta_Continual_V2_Full_Evidence_20261219.tar.xz` 中。摘要不能替代原件。

作图程序要求原 RESULT 与 COLD_VERIFY 两个 SHA 都匹配，重新聚合全部 seed；图中保留所有不利 seed，不加显著性标记。重建使用归档内冻结源码与原数组进行 `joint_continual_verify_v2.py --require-confirmation`；重新训练是另一项复现实验，不会被描述成原运行。

下一项方法改进应在新的开发任务上优化组合选择、评价预算或候选生成，再冻结新的确认任务。原子采纳继续负责把已经选定的组合一致发布；它本身不会使选中的组合更好。

**计量补充。** Colab fit0/fit1 外层包装 wall 分别为 285.76374857400003 / 457.92979903700007 秒，包含表中内部训练，不能再相加。confirm/verify 子进程 wall 分别 28.071264640195295 / 29.163469335995615 秒；内部确认 25.836874447 秒和内部 verifier 28.815336701925844 秒均包含在相应外层及 64.09328786400147 秒 cold pipeline 中。fit0 前置 prepare 27.269048749934882 秒在该 pipeline 之外。训练 Python 3.13.18 / NumPy 2.3.5，冷处理 Python 3.14.4 / NumPy 2.3.5，各自记录，不跨进程补证。本批实际两片使用 Colab CPU，没有 Kaggle 执行证据。[S6]

完整原归档 **Hepta_Continual_V2_Full_Evidence_20261219.tar.xz** 已完成 386 块续传、整包 SHA 和全部 10,073 成员的集合/大小/内容校验，并保存为 [Library 版本0](https://chatgpt.com/library?file_id=libfile_fde3_f-d97dad9c2498819181fedba4e13cc0cc_8da960a3c0b48191a74898256d846263&account_id=personal)。包为 **25,288,232 bytes**，SHA-256 **1859e32060a7422061c84ba4cab2dfc1f032045eb4fe184a815c7d141015bdaa**；展开内容合计 747,386,000 bytes，验收只作流式读取，没有磁盘展开。workspace offline、磁盘空间保护、SSH 失败及本地初版验收器遗漏固定归档根前缀的错误均保留；纠正验收器后，对同一未改动包通过。研究结果已发布 [6d54066fd5e8d0833f493859e4f60e82cfef3ae7](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/6d54066fd5e8d0833f493859e4f60e82cfef3ae7)，前序冷操作提交为 f882054287853ca0cacea42a8d0de8184be4336f；结果发布提交不替代冻结科学源 423817d64e5f07251c0dc9d9bf4f0b75506e46af。[S6]

### 5.8 逐案例预算的独立算术审计

后续只读脚本重新聚合了全部 24×4 条轨迹的 phase/task/family 记录和成本项，51 份原输入运行前后 SHA 一致。三个自适应 arm 在每个 case 的已记录拟合 dense MAC 都是 **8,486,432**；原确认与互作用评价之后，每 arm/case 为 **13,178,400**。[S19]

| 每 adaptive arm / case | 已记录 dense MAC |
| --- | ---: |
| 10 轮候选训练 | 6,214,080 |
| 当前/旧任务 gate | 1,617,920 |
| owner 观测 | 290,400 |
| 在线预测 | 364,032 |
| 拟合小计 | **8,486,432** |
| 原确认风险 | 1,456,128 |
| 原确认四组合互作用 | 3,235,840 |
| 拟合至原确认 | **13,178,400** |

owner 观测项只计实际执行的 MEM 与 recurrent 部分，没有补计未执行的 PRED head。全部 24 case 的三个适应 arm 各 316,281,600，frozen 43,683,840，共享预热/初始 anchor 318,658,560，共享确认 anchor 3,883,008，合计 **1,315,070,208**。这是“拟合至原确认的已记录 dense MAC”，不含随后冷验证器的再次前向、标量优化器、加载、存储和 I/O，不代表完整物理成本或能耗。[S19]

因此，在本轮已完整计算四组合的入口中，枚举选择没有靠更多候选训练或额外 dense 评分获得预算优势；事务次数、I/O 和完整物理成本仍需另行计量。该只读核算是在原科学包封存之后产生，单独保留其源码、原始完整结果、执行回执及摘要，没有改写原拟合或确认材料。

## 6. 可以成立的数学结论与数值边界

### 6.1 同一候选对上的有限集合选择

令四组合为 \(00,10,01,11\)，其中 00 是现有 MEM/PRED，另外三个分别替换一个或两个组件。先要求 source 00 满足绝对 old guard，否则终止该案例；将满足预先声明的 gate 改善和旧任务约束的组合纳入 \(\mathcal F\)，并保留已验证的 00 作为不变选项。选取

\[
j^*=\arg\min_{j\in\mathcal F}\widehat L_{gate}(j),
\]

并按更少变更、再按 mask 整数处理平局，则 \(j^*\) 在这一个冻结候选对的可行集合上不会比其他可行选择的 gate 损失更大。现有 v2 的选择模块和冷复核分别计算这些条件，测试覆盖有限组合与实际单点/组采纳。[S8]

这个结论不涉及下一轮会训练出什么候选，不保证新的确认样本、更长任务流或不同数据分布上的支配关系。不同方法采纳后具有不同参数轨迹；不能用单步有限集合结论替代长期实验。

### 6.2 局部改善为何不能直接相加

二分类 logistic NLL 的 logit 二阶导数在 \([0,1/4]\)。对一个样本，MEM 与 PRED 的 logit 改变量分别为 \(a,b\)，则四组合交互项

\[
I=\ell(s+a+b)-\ell(s+a)-\ell(s+b)+\ell(s)
\]

可写成二阶导数的双重积分，故 \(|I|\le |ab|/4\)。对样本平均仍有 \(|\overline I|\le \overline{|ab|}/4\)。该界说明仅知道两个局部改进量不够，还需考虑组合交互；它不决定交互符号，也不保证两个同时采纳更好。复核程序从保存的模型和确认输入重新计算相应数值。[S8]

### 6.3 将经验 gate 改善变成明确范围的期望改善

冻结候选后再取得独立的新鲜评价样本，且每个独立单位上的损失事先限制为 \([0,B]\)。对 \(M\) 个预先声明的比较/约束、\(n\) 个独立单位和失败概率 \(\alpha\)，配对损失差的一个统一上界半径为

\[
r=B\sqrt{\frac{2\log(M/\alpha)}{n}}.
\]

若经验差加 \(r\)、再加预先声明的确定性成本差仍低于负改善阈值，则相应有界期望风险满足该阈值。完整假设和条件概率证明见 [S9]。新鲜样本包括输入及派生信息，不能在冻结候选前被候选生成器查看；有状态评分应对独立 episode 重置状态，或把整条相关轨迹作为一个独立单位。

当前重复使用 old panel 的原始无界 NLL 实验不满足这套完整条件，因此上述界没有被追溯套在 v1/v2 结果上。若以后采用截断 NLL，必须同时报告截断频率和未截断尾部行为，不能把截断后的目标当成原始 NLL 的保证。

本轮对一个有界两点分布做了精确二项式尾概率核算：在 \(B=1,M=3,\alpha=0.05\) 时，\(n=32\) 的半径约 0.50586；真实均值改善 0.2 的候选仅约 2.482% 能通过。\(n=512\) 时对应通过率约 95.371%。因此评价样本成本可能比小 head 的参数更新成本更重要。这是声明分布下的离散核算，不是 Hepta 真实任务的检验功效估计。[S9]

### 6.4 VERIFY 多轮错误预算与功效成本

以下承接已有条件历史/并集界；新增的是严格有理实现、长期查看的精确有限分布核算及功效预算，**不把已有 alpha spending 重新当成新定理**，没有修改冻结 v1/v2。[S15]

#### 6.4.1 条件界与整条运行

第t轮的候选、源模型、目标、损失界、权重、样本数、比较总数M与错误预算均在接触新评价面板的输入、标签及派生信息前封存。允许依赖历史；各独立单位是完整episode，评分不共享可变状态、不更新参数。

对于独立分层样本，成对差 \(D_{j,h,i}\in[-B_h,B_h]\)，权重 \(w_h\ge0,\sum_hw_h=1\)，每层 \(n_h\ge1\)。定义

\[
V_t=\sum_h\frac{w_h^2B_h^2}{n_h},\qquad r_{t,\alpha}=\sqrt{2V_t\log(M_t/\alpha_t)}.
\]

条件于封存历史，Hoeffding界和候选并集界给出 \(\Pr(E_t\mid\mathcal H_t)\le\alpha_t\)。若每条历史路径上 \(\sum_t\alpha_t\le\alpha\)，则

\[
\Pr(\exists t:E_t)\le\sum_t\mathbb E[\Pr(E_t\mid\mathcal H_t)]\le\mathbb E\sum_t\alpha_t\le\alpha.
\]

不同轮次无需独立；每轮需要新的条件独立合同。\(\alpha_t=\alpha/[t(t+1)]\) 的前T轮支出是 \(\alpha T/(T+1)\)。失败、重启、HOLD或请求改名不能把同一声明范围的预算重置。分批查看仍需原文的额外查看预算。基础来源为 [Hoeffding, JASA 1963, Theorem 2](https://doi.org/10.1080/01621459.1963.10500830)。此处把各层不同的损失范围 \(B_h\) 显式吸收进V。

#### 6.4.2 主gate的检出能力与预算

固定候选的真实有界风险加确定性成本改善为 \(g>m\)，m是要求的改善门槛。预设漏检预算β，并取 \(r_{t,\beta}=\sqrt{2V_t\log(1/\beta)}\)。若 \(r_{t,\alpha}+r_{t,\beta}\le g-m\)，则概率至少 \(1-\beta\) 时，该候选满足 \(\widehat\Delta+r_{t,\alpha}+c\le-m\)。证明是在 \(\widehat\Delta\le\Delta+r_{t,\beta}\) 的事件上代入 \(\Delta+c=-g\)。

这只保证一个预指定候选的**数值主gate检出能力**。旧任务guard、资源、版本或权限仍可能拒绝，不能将其称为完整adoption概率；各轮至少1−β也不自动成为所有轮同时的功效保证。g是预设目标效应/设计假设，不能把当前评价面板估出的改善代入后继续声称功效保证。若实际gate用更保守的U替代log，以上两个半径和预算也必须一起使用U。

设每层样本成本 \(c_h>0\)，\(S=\sum_hw_hB_h\sqrt{c_h}>0\)。连续预算C下最小 \(V=S^2/C\)，所以一个连续设计条件为

\[
C\ge\frac{2S^2[\sqrt{\log(M_t/\alpha_t)}+\sqrt{\log(1/\beta)}]^2}{(g-m)^2}.
\]

B已吸收进S；若改用旧文 \(S_0=\sum_hw_h\sqrt{c_h}\) 且全部层共用B，分子应为 \(2B^2S_0^2\)。整数样本应使用已有可行分配并检验实际整数V，不能将连续松弛预算当成已经实现的整数方案。固定效应、比较数和分布时，维持这个保守检出能力的单轮预算随 \(\log t\) 增长。

#### 6.4.3 严格有理数实现与长期反例

`check_sequential_gate_budget.py` 使用 \(D\in\{-1,+1\},B=1,M=1\)，成本差和门槛都为零。真实差为0时正差概率1/2；真实差为−1/5时正差概率2/5。这是声明的有限分布，不是Hepta的实测误接受率。

实现不以浮点log/sqrt决定阈值：整数比较求 \(K=\lceil\log_2x\rceil\)，取 \(U(x)=7K/10\)。因 \(1+0.7+0.7^2/2+0.7^3/6>2\)，指数正项展开推出 \(\log2<0.7\)，故 \(\log x\le U(x)\)。接受用负均值及其平方与有理半径平方做严格比较。

全部二项概率、预算、乘积与大小比较均为精确Fraction。\(1-\prod_t(1-p_t)\) 只适用于本数值夹具的独立轮次；第一节自适应保证使用条件并集界。程序没有生成所谓128000条真实样本：nT仅是该假想实验的面板预算。

| 每轮n | 轮数T | 重置α：至少一次零改善误接受 | 可求和α：至少一次零改善误接受 |
| ---: | ---: | ---: | ---: |
| 32 | 100 | 0.2957573662 | 0.0026431725 |
| 32 | 1000 | 0.9699929618 | 0.0026442066 |
| 128 | 100 | 0.3969673415 | 0.0036214740 |
| 128 | 1000 | 0.9936407144 | 0.0036332981 |

总目标α=0.05；16个固定案例全部核算完成。n=128、T=1000的改善−0.2夹具中，可求和方案的预期通过次数仅约1.82944。这是该固定假想序列的数学期望，不是模型升级次数，也不是至少一次通过的概率。严格拒绝与持续检出需要一起设计。

#### 6.4.4 增加预算后的精确功效核算

`check_sequential_gate_power.py` 预设g=1/5、m=0、β=1/20，选

\[
n_t=\left\lceil\frac{4[U(1/\alpha_t)+U(1/\beta)]}{(g-m)^2}\right\rceil.
\]

由 \((\sqrt a+\sqrt b)^2\le2(a+b)\)，这是实施半径和条件的保守充分设计。独立整数递推CDF先与直接二项式求和做32项精确对照（30个不同参数组合，n=1时cutoff 0出现重复），再检查4个预算点。

| 轮次t | 本轮α | 评价n | 零改善误接受概率 | 改善−0.2接受概率 |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 1/40 | 770 | 0.0017421841 | 0.9962273094 |
| 10 | 1/2200 | 1190 | 0.00002139224 | 0.9978631536 |
| 100 | 1/202000 | 1610 | 0.000000264269 | 0.9989113313 |
| 1000 | 1/20020000 | 2100 | 0.000000001593 | 0.9995252849 |

四项均以精确数通过误接受≤本轮α及主gate检出≥95%的检查。真实任务的损失范围、依赖单位、效应与分布尚需分别核实，不能迁移成真实任务的95%功效声明。

#### 6.4.5 已完成与仍需接入

跨轮16项核算wall3.41030秒、CPU2.70635秒；功效4项核算wall0.05675秒、CPU0.05560秒，均截止于最终JSONL写出前。逐轮额度、原始概率、重置反例和源码身份完整保留。`results/sequential_gate_budget_summary_v1.jsonl`明确是完整逐轮文件的摘要；完整文件及SHA保留在研究证据归档。功效原始结果为`results/sequential_gate_power_v1.jsonl`。

下一步需要将风险额度消耗与实际候选、目标、数据领取绑定，使未决和失败保留历史支出；目前没有产品统计预算账本。数据独立保管、真实issuer、Cell/Circuit当前许可是另外的接入层。数学gate不授予执行权限，冻结v1/v2的raw NLL仍按原描述性口径报告。

### 6.5 PRED 状态导数和完整谱

已发布 [dc7a24ab45d3a0c3c0bc4b5ea02b07ad16ee04d0](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/dc7a24ab45d3a0c3c0bc4b5ea02b07ad16ee04d0) 的诊断只读取既有开发 case 2026121931-rho1 的 warmup 与 17 快照，实际为 **6 个不同 checkpoint**；相同阶段的三个自适应策略不能作为独立重复。[S16]

实际 GRU 为 \(h'=(1-z)h+zn\)，
\[
J=\operatorname{diag}(1-z)+\operatorname{diag}(n-h)D_z+\operatorname{diag}(z)D_n,
\quad
D_n=\operatorname{diag}(1-n^2)U_n^\top[\operatorname{diag}(r)+\operatorname{diag}(h)D_r].
\]
已核六步乘积 \(J_6\cdots J_1\)，6,528 个状态位置、714 次局部/多步中心差分矩阵比较，最大逐元素绝对误差 **4.283851495756608×10⁻⁹**。[S16]

末阶段六步最大奇异值均值约 1.001592，同时最小均值约 0.000295812、能量熵有效秩约 1.230027。最大增益近 1 仍可伴随多数方向收缩，因此要关联全谱、重新学习速度和目标相关作用。当前没有无限时间 Lyapunov/临界性、可塑性收益或 RSI 证明，也没有修改 v5 模型/阈值/seed。首次输出父目录不存在的失败和成功原件均保留；成功约 3.02 秒 wall 不冒充包括失败尝试的总成本。[S16]

### 6.6 HIA 数值误差怎样进入接受门

已在固定的原 HIA dot/clip/logits 二进制上完成独立算术研究，并发布 5ce87fb6005fa27a34100326990ddd224c1d7cf1。检查器先格式化，再冻结两个新源码与相关输入；首次执行通过，13 个输入前后零漂移，没有读取 v1/v2 确认数据。[S20]

令 \(Q=4096\)，HIA 的实际计算为

\[
F_i=\left\lfloor(q_i+Q/2)/Q\right\rfloor,\quad
A_j=QB_j+\sum_iF_iW_{ij},\quad
H_j=\operatorname{clip}_{[-Q,Q]}\left(\left\lfloor(A_j+Q/2)/Q\right\rfloor\right),
\quad L_k=QC_k+\sum_jH_jV_{jk}.
\]

对同一量化工件的连续 hard-tanh 参考，Q24 输入到 Q12 的误差也必须传播。解码权重为 \(w=W/Q,v=V/Q\) 时，冻结模型可使用

\[
d_j=\min\left(2,\frac{1+\sum_i|w_{ij}|}{2Q}\right),\qquad
E_k=\sum_j|v_{jk}|d_j
\]

界定 raw logit 误差；两侧使用相同 ±8 owner clip 时可取 \(\min(16,E_k)\)。这不是任意浮点 checkpoint 的导出保证。全合法权重域的统一保守界很宽，实际接入应从每个冻结工件计算范数界，或直接评价目标部署算子。[S20]

标量 binary NLL 对 logit 为 1-Lipschitz；一般 softmax NLL 则需要 \(e_y+\max_k e_k\)，不能套同一个常数。若评分实现与目标实现对 source/candidate 的全域 loss 误差分别不超过 \(\varepsilon_0,\varepsilon_j\)，安全接受条件应是

\[
\widehat\Delta_{\rm score}^{\,upper}+r^{upper}
+\varepsilon_0+\varepsilon_j+\lambda(c_j-c_0)\le-m.
\]

实际内核验证了只加一端会误报连续参考改善的合法反例：两模型参考 logit 相同，都是 \(-8+1/8192\)；native 输出却为 \(-8\) 与 \(-8+1/4096\)。各端误差都是 \(1/8192\)，实际 binary NLL 差严格落在约 \(-0.000244058742418\) 附近的有理数区间。只加一端裕量会接受，加两端则保持原模型。如果目标就是 native NLL，此例仍是实际部署改善，不能把所有舍入收益都算作无效。[S20]

| 冻结后检查 | 实际数量 |
| --- | ---: |
| 原生 phase 调用 | 7,601 |
| hidden 舍入余数/饱和边界 | 24,576 |
| Q24 代表余数/边界 | 16,385 |
| dot / logits 各自的 int16 乘积 | 各 196,608 |
| 精确误差传播比较 | 1,215 |
| 非法范围/phase 拒绝且原字节不变 | 8 |
| 有界配对转移检查 | 2,646 |
| 其中接受 / 数值误接受 | 653 / 0 |

Q24 样本不是穷举全部 33,554,433 个合法输入；全域结论来自舍入周期性及误差传播证明。运行 wall 0.945084926 秒、CPU 0.939455498 秒。该检查没有新增完整 Rust 行为门，也没有把认证 NLL、误差裕量或统计预算接入生产 VERIFY；MEM 局部界不能直接替代下游 GRU/全局 NDU 的误差分析。[S20]

### 6.7 数值不确定性与评价样本成本

数值门还需要检出能力。令 E 已是 source/candidate 两端的总误差界，g 是目标实现的真实改善（含条件固定的成本差），并认证均值上界比精确样本均值至多宽 \(\eta_{\rm eval}\)。主 gate 至少 \(1-\beta\) 功效的一个充分条件为
\[
R_{\alpha,\mathrm{actual}}+r_\beta+2E+\eta_{\rm eval}\le g-m.
\]
一次 E 用于接受安全校正，另一次来自评分实现相对目标的最坏偏移。仅知道“均值上界有效”不能保证功效；任意宽的上界可以一直拒绝。g 若定义为评分实现自身的改善，公式不同，不能互换。[S21]

分层时 \(E=\sum_hw_hE_h\)，令 \(S=\sum_hw_hB_h\sqrt{c_h}\)，实际对数上界为 \(U_\alpha,U_\beta\)。效应余量 \(d=g-m-2E-\eta_{\rm eval}>0\) 时，连续设计可用
\[
C\ge2S^2(\sqrt{U_\alpha}+\sqrt{U_\beta})^2/d^2.
\]
整数分配须再验证实际半径。新的精确 Fraction 研究使用预设 \(g=0.2,\beta=0.05\)、轮次 t=1/10 和独立有界损失夹具；没有生成这些数量的真实 episode，也没有训练或运行模型。[S21]

| 配对 E | 原功效 t=1 / t=10 | 设计评价量 t=1 / t=10 | 新功效 |
| --- | --- | --- | --- |
| 0 | 99.6227% / 99.7863% | 770 / 1190 | 保持 |
| 1/36864 | 99.6220% / 99.7858% | 770 / 1190 | 保持 |
| 1/24576 | 99.6217% / 99.7855% | 770 / 1190 | 保持 |
| 1/64 | 96.9532% / 96.1113% | 1080 / 1598 | 99.7061% / 99.7009% |
| 1/32 | 83.9615% / 74.4456% | 1626 / 2407 | 99.7176% / 99.7035% |

小误差下原预算仍满足充分条件，不必机械增加评价量。E=1/64 时充分条件失效，但此夹具的实际精确功效仍超过95%；E=1/32 才同时出现本夹具的实际功效不足。上述 E 部分来自六个小量化工件的范数上界，功效分布则是另行声明的假想损失分布；不能把这张表当作这些模型或 Hepta 的真实任务功效。[S21]

E=g/2 的边界还可构造“目标有改善/目标无改善”两个世界，而 A 评分分布和共同辅助信息相同。因此只观察这些 A 样本与共同信息的安全门不能靠加样同时得到95%功效；直接评价目标或取得新的有向误差信息不受此信息限制。这不证明实际 Hepta 无法改善。

本轮 12 个设计点、30 个精确 CDF 记录首次冻结执行通过，15 个输入前后零漂移；计算 wall 0.263907 秒，完整命令 0.374869476 秒，0 native 调用、0 训练。生产 gate、评分计算和统计预算账本仍未因此接入。[S21]

### 6.8 时序与闭环误差的组合

新的条件性推导把单点误差接到状态、读出和完整 episode：若完整状态域上有状态/输入 Lipschitz 常数 \(\rho_t,\kappa_t\)、实现差 \(\nu_t\) 和输入差 \(\delta_t\)，则
\[
e_{t+1}\le\rho_t e_t+\kappa_t\delta_t+\nu_t.
\]
逐步展开含所有后续状态增益乘积；再经读出与 loss 常数累计整个 episode 的两端误差。当前 GRU 的行向量与转置范数已核对，状态盒及扩大 H 盒都有明确条件；终端 head 使用 \(e_T\)，不能使用观察前状态界。[S22]

若输出改变离散动作，下一次输入就可能改变，必须把环境、动作和共享状态纳入闭环。任意小的 logit 差都可能跨过零阈值并改变一个损失为0/1的动作；没有 margin 或完整闭环条件，不能由局部 parity 推出全局 NDU 接近。当前最清晰的接入选择是直接评价真实部署系统的完整独立 episode，再分别证明数据、成本和恢复条件。

该文是独立复审通过的条件性证明，没有运行新模型，没有获得原生 GRU、全局 NDU 或 RSI 资格；旧六步谱诊断也不变成全域 Lipschitz 上界。[S22]

## 7. 最新计算神经科学怎样影响下一步

下列文章已由正式期刊/会议发布；其中 BTSP 与兴奋/抑制误差信号论文是期刊提供的同行评审提前版本。这里提取机制与对照需求，不将生物实验的结果当作 Hepta 的实验结果。

| 正式研究 | 有用的观察或机制 | 本项目的具体推断与对照 |
|---|---|---|
| Cone、Clopath、Costa，Nature Communications，2026-11-14 | gBTSP 研究行为时间尺度可塑性如何参与前馈和递归网络学习 | MEM/PRED 的 eligibility 应明确时间与作用范围；将短迹、长迹、明确局部反馈和 BP 参照放在相同延迟任务中比较。[R1] |
| Rossbroich、Zenke，Nature Communications，2026-12-08 | 定向改变兴奋/抑制平衡可编码局部带符号误差信号 | 前向状态、局部学习反馈和稳态调节应是不同端口；先验证同一目标下的方向与成本。[R2] |
| Perks 等，Nature，2026-09-02 | 连接组、记录和计算模型揭示多处可塑性在特定感觉预测回路中协同 | 用联合反事实和连接消融检验协同；单点学习通过不足以推定回路改善。[R3] |
| Bowler 等，Nature Neuroscience，2026-09-03 | RNN 与小鼠单任务研究显示早期经验结构影响后续策略与概括，未证明多任务遗忘已解决 | 除更长训练外，还要控制课程顺序和任务提示；跨任务复用应在新组合上测量。[R4] |
| Rosseau 等，ICML 2026 | 通过动力等距研究持续学习的可塑性维护 | 同时记录新任务学习速度、有效秩和休眠单元；把维护计算纳入总成本。[R5] |
| Vock、Meisel，Nature Communications，2026-12-18 | CritL 在所研究任务中调节网络动力学并改善持续学习；最大奇异值不描述完整谱 | 已完成本项目开发 GRU 的状态导数/完整谱诊断；与论文的输入输出 CritL 目标区分，后续以实际重新学习质量作对照。[R7] |
| Zhao 等，ICML 2026 | 经验因果干预显示，部分自演化代理可能忽略或误用压缩经验 | MEM/LEARN 应加入删除、打乱、替换经验的干预；版本变化或答案改善不足以证明真正使用了经验。[R6] |

细胞类型特异的更新规则、多时间尺度反馈和结构化连接值得研究，但它们尚未提供一个可直接搬入产品、并保证通用智能持续增长的完整算法。把这些机制转化为带对照的可执行变化，才是本项目需要完成的工作。

## 8. framework 的接线与 HIA 顺序

研究回路、原生数值执行和普通 Agentd 应汇合到同一条版本链：真实输入固定 population 与组件身份，既有 authority 验证本次执行，实际 backend 产生数值和计量，原始 owner 保存结果，再由独立评价控制候选发布。恢复原请求读取其原结果；新的请求才读取新的已采纳版本。

当前主线实际可见的是 `AuthorityLeaseVerifier`、不透明 `LeaseVerifiedUseToken` 和 worker 的 FinalUse 校验路径。`SharedComputePermit`、`CellExecutionLease`、`CircuitExecutionLease` 不是此次精确基线里可以直接调用的既有类型，不应为了完成图示而制造宽松替代许可。[S3]

`bbe2f802` 已将完整 feature 请求、选定 runtime、数值结果及测量放入同一个独占 journal；待定操作为终态回执预留空间，重启时从实际数组重建摘要。后续 A/B 接线已经将完整 FeaturePlanV2 与实际 FinalUse worker、ordinary control 和 worker metrics 两份持久日志连接；C provider 在 main `2ac92f4` 实际加载固定 Sequence Reader 参数、观察 executable 映像并执行真实 Q24 算子。最终库门 161/161、0 skipped、retries 0，fix/fmt 后九文件与测试源码一致。冷恢复覆盖同一测试进程中的 drop/open；测试发行方仍为明确 fixture。普通 Agentd bootstrap、真实未消费 feature grant issuer、Cell/Circuit 当前 admission 仍需接通。旧 microbatch V1 摘要语义保持独立。[S10]

HIA 开发顺序应为：冻结 MEM kernel 的功能与恢复一致性 → 真正可消费的 ordinary inference 路径 → 一个局部更新器及其完整状态 → 时序 kernel → 多组件共同版本发布。每一步都同时保留参照实现与任务质量评价。Q12/Q24 数值正确、HIA 机器码被实际调用、任务质量改善和产品使用新模型，是四个各自需要证据的事项。

原生验证中已有实际模型调用和冷读回计数；对原请求的冷恢复没有再次调用该模型算子，不表示整个恢复流程零计算。GNU ar/objcopy 的构建 profile 也仍需如实记录，不能因此声称工具链已经全量自举为 HIA。[S7]

### 8.1 主线 A/B/C 已发布范围

| 固定提交 | 实际变化 | 行为证据 |
| --- | --- | --- |
| fe1649dfdc3f0d9c296f33de3e13e1b565cc08da | 完整 FeaturePlanV2；旧 V1 wire/digest 保持 | 257 项先通过、1 项缺 CLI 失败；构建同源 CLI 后原失败项通过，非一次全绿 |
| 5294d3be9e7344a47bc346810c97cbf3241a9b62 | 原 worker execution digest 与 dispatch intent 恢复事实，旧磁盘格式不变 | 300 项通过 |
| e793edc221216de8916d17c0db8ed7bd7458cb2d | B 授权 feature adapter、ordinary binding、双 WAL 对应恢复 | 151 项通过，8 项新增含真实 Sequence 数值 |
| 1f4a9247e34b44d96d28b24deae7c8a5a678e124 | C1 有界参数工件 | 285 变动行；纳入最终合并门 |
| ea37bd298e87543c78c5d5758bd3c140d1ed981b | C2 executable/provider/私有 bridge | 500 变动行；纳入最终合并门 |
| **2ac92f4bc93dca813b7954177371a08df951ebb1** | C3 provider 边界及实际数值/双 WAL 验证；main 最终 tip | 631 变动行；**161 pass、0 skipped、0 retries、34.099 秒** |

三个 C 补丁依次重建，main 最后移到完整已测试 tip，不声称三个中间提交各跑过整套门。最终 fix/fmt/diff-check 均 exit0，九文件与测试前冻结源码字节相同，无后续测试。指定测试和发布回执不能替代最新 GitHub CI 的独立状态。[S10]

LoadedSequenceHeadV1 从宿主已打开 File 读最多 64 KiB 严格 JSON，核独立 expected digest 并解析同一捕获字节，形成真实 SequenceCellHeadV3；原 artifact/语义 head/runtime 摘要分列。SequenceReaderRuntimeV1 在 Linux 有界读取实际 /proc/self/exe（上限 2 GiB），核宿主独立 pin，其他平台 unsupported。[S10]

OnceLock 只缓存本进程实际映像观测，expected pin 每次仍核；不缓存权限、grant、revocation、lease、freshness 或 deadline。source fingerprint、executable digest 与 runtime/profile 分列，不是远程 attestation，不覆盖动态依赖或可变内存。provider 持有原 immutable sequence，绑定完整 values/mask/coordinates、expiry、work cap 和工件；flatten 超过 512 拒绝，不截断。[S10]

公开 run_authorized 自行重建 plan，经私有 bridge 执行原 evaluate_sequence_heads_v3。实测 Linux x86-64 scalar CPU Q24 **score-only**：原/反序 drive 为 10,485,760 / 5,592,405，prediction=[0]。RSS 为实际进程样本，scratch 为四个 Vec 逻辑 payload，latency 含 RSS 读取，不称峰值或模型独占内存。[S10]

B 保留既有 FinalUse 栅栏及唯一 claim：worker intent→control intent→实际 backend→完整数值 control receipt→terminal worker metric。两 WAL 满足才成功；恢复同时核原 request/runtime、实际数组、execution digest。一方不完整保持 reconcile-only，不重模型、不重 claim，也不自行释放原 reservation。文件重开是同一测试进程 drop/open，不是独立 OS crash 测试；原 Agentd 测试通过也不激活新的普通 C caller。[S10]

首次 C 门 160/161 通过，runtime identity 反复未优化 hash 约 1.3 GB debug image 超过原 60 秒；另两项曾自动重试后通过。失败原日志保留。修复仅缓存实际映像观测，最终整套显式 retries=0；没有加 timeout、跳过、strip 或缩小范围。成功 executable **1,299,607,392 bytes**、SHA-256 **0b9b0b948d32c9c37cde0f19487dc14e15821e1449de80697cdb41a3ac6b3a26**；source fingerprint **d70fae6b6fd7e67d53d9fc5d29c8f7faad17078e5f6efea2e8fad830c3a84fac**。成功日志 SHA 290fc70239d4a5629f98b0d2e59778fef54495d5b5eb3763d9a88dd27ed66d64；零漂移回执 SHA 04b0de42eee77cc77a9f29ced97728823ed4b6f849c066e7575f0736f629ec95。[S10]

### 8.2 HIA 冻结 MEM 的实际资格

产品 base **e20ab931d1ebe5c4facf218a1e08df998b90c58c**、compiler **Hepta ef784f65c50bcc3c72ffffbb715caadcf0f96b44**；独立 qualification 分支 research/seven-cell-memory-qualification-20261219-37580 的 Rust 核心 **e86862f626c57ae1cd24dfe3188af4d6605a54fe**，没有改写原产品分支，不能与 main Q24 provider 混同。[S7]

| 验证层 | 实际完成 |
| --- | --- |
| 构建 | native-selfhost 83 模块，B1/B2/B3 固定点；仍有 GNU ar/objcopy |
| ABI | 原 staged 151 门，**1,446 次 native 调用，0 failed/skipped**；未重跑旧 131 门不冒算通过 |
| 两 profile 回归 | reference 312/312、hia-native 333/333、types 104/104，全过且 0 skipped |
| Rust owner | **23 真实子进程、6 组断言**，包括冷读、后续 operation、冲突及三 crash 窗口；预定 crash 非每个进程 exit0 |
| 实际符号 | Q12 dot/clip/logits 新 operation **[1,1,1]**，新进程冷读 **[0,0,0]** |
| 七类端口 | 冻结 MEM 经 CellOwner→ToolCell→HostToolPort→native adapter；**11 冷 Python 进程**核执行/ACK/readback/作用域/预算 |

冷恢复仍可能重放 sparse tick 核状态，所以三个模型符号不再调用不等于零计算。core 原子 receipt 保存实际 clipped representation、policy/checkpoint 与原 model cost；诊断 raw logits 和整个 child wall 不冒充相同成本。Python 原 outer invocation elapsed 缺失时仍 pending，不以 child wall 或零补账。[S7][S12]

API 由默认关闭 memory-cell-qualification feature 限定，普通 inference.control 未被旁路，receipt 仍 DENY_ALL，未取得外层 Circuit/shared compute admission。precommit 未知窗口仍 UNKNOWN，postcommit ACK 丢失能读回原结果。旧 HIA_INTEGRATION_PLAN 的 fresh build、operation adapter、七类调用待办已在这个资格范围完成；旧 hosted worker 127 不再作为源码路线永久阻断。hosted service 的 v9/buffer 能力仍需其自己的资格证据。[S7][S17]

### 8.3 数值与 HIA 次序

Python LocalHead.predict 是 **float64 线性/低秩仿射头，无 tanh**；HMCELL3 是 int16 权重、dot→hard-tanh→i64 logits，main Sequence Reader 又是另一 Q24 算子。Q12 取 Q=4096，舍入 floor((x+2048)/4096)，half tie 向正无穷而非 ties-to-even。owner drive 再裁剪至 ±8×2^24，宽度 max(b,5)，prediction 零；golden 分别核 raw logits、bitset、实际 representation。[S7][S17]

Core v9 / borrowed-buffers-u32-v1，每 buffer 上限 1 MiB；n≤512、h≤1024、b≤32 时三阶段 source/output/workspace 最大 bytes 为 dot **1,048,576/8,200/1,024**，clip **2,048/8,200/0**，logits **65,600/256/8,200**。完整最大 artifact 1,116,248 bytes 超过单 buffer；三阶段是实际边界需要。[S17]

整数 parity 不证明 float checkpoint 无损导出，也不证明 GRU/optimizer/浮点 ABI 已存在。后续先接合法 ordinary next-use，再冻结一个 head exporter、误差与任务对照；然后迁一个局部更新器及完整 optimizer/state，再扩时序 kernel，最后处理共享表示依赖闭包/共同发布。[S7][S17]

### 8.4 真实 issuer 与当前许可

已核 private-ci 的 final_use_authorizer.rs 有受保护 Unix socket client，但现 operation 是 runtime.codex.turn_start，claim_exact 已消费 grant。B 需要尚未消费、完整 feature V2 绑定的 SignedFinalUseGrant；不能复用 turn_start 或先 client claim 再 worker claim。[S10]

已核该源码的 server 能力由 fixture 提供，实际 AgentdFinalUseGrantProvider 仍需宿主注入；尚未核实部署 feature operation。仓库 signer 工具不授权 adapter 给自己签许可。这个结论只限已经检查的源码/配置，**不能由 private-ci 单仓检查推断所有外部 hepta-runtime/Hepta 服务都不存在**；外部实际 capability 仍需非敏感 schema/config 与 owner 证据。[S10]

最小合法链：host 选择 admitted artifact/sequence→C 冻结 full V2 plan→ordinary control 绑定 semantic/payload/model digest 并真实 reserve/assign→独立 issuer 给未消费精确 grant→原 worker 唯一 claim→双 WAL 结果→原 owner 读回。需要 subject、neuron.feature.worker.v2 destination、完整 plan、scope/NDU/generation/authority epoch、snapshot/payload/deadline、资源/runtime。现 native-app-server reserve_native 不是此 ordinary assignment；版本向量不代替 Cell/Circuit currentness。

外部只读核查进一步固定到 hepta-runtime `818d86257d05f859e81ceff25f2f86e8f78e9d4c` 与 Hepta `e3ff51605c1bb3cdfce11f734d9b73096b1fa20b`。前者的原生 library 要求 embedding host 独立验证 final-use，canonical execution 只提供 `NotGranted`、`executable=false` 的 shadow 记录；后者的 prepared-artifact lease 限于 checksum 研究 profile，保持 `DENY_ALL`。这些具体接口不能填上 feature issuer，但没有据此断言一切外部服务都不存在。[S18]

待开发模块与部署依赖应分别验收。typed feature acquisition、完整 binding、受保护传输、服务端不支持版本的明确拒绝，以及 ordinary composition 都可以继续实现；真实 issuer 的 socket/process/key/epoch/revocation/policy、Cell/Circuit 当前许可和 ordinary assignment 则必须来自实际 owner 状态。测试签名、通用 operator 权限或客户端新增字符串不能替代后一层。[S18]

### 8.5 当前跨仓候选与本轮固定资格

已读取 `HIA_Integration_Progress_20261219_b90ab_ZH.md` 的 Library v4，并独立从 GitHub 回读四个 ref：`integration/hia-product-chain-b90ab0bc-r7` 上 Runtime 为 `9e4f7c6eb062388a777c09129d7af339cf2fec29`，Hepta 为 `efbeb39027b18b8ac28270306b69e5f94f89b881`；main 仍分别为 `818d86257d05f859e81ceff25f2f86e8f78e9d4c` 和 `e3ff51605c1bb3cdfce11f734d9b73096b1fa20b`。Library 报告记录两仓同一 451,039 字节 HIA catalog，SHA-256 为 `6b6800f9033d8f1e54438b241be86f747f9cb2597258a14fbc478f0eec5b5e18`；这是该跨仓工作已有证据，不是本轮重新运行。[S24]

报告中的 Hepta 146 项原门、109 项 source/preflight 和 Runtime 340 项组件门也分别归于其原 source/owner。实际 producer、Worker、ARM、安装与恢复尚有开放门，生产安装没有切换。上述源码候选、本轮 main Q24 Reader，以及 compiler `ef784f65c50bcc3c72ffffbb715caadcf0f96b44`／83-module build 的 MEM 切片是三套明确的版本范围；新源不能自动继承旧编译器和算子的资格。

本轮另有 typed feature acquisition 的隔离实现和两个参数范数界 HIA 内核正在开发验证；当前不计为已通过。后者只拟提供既定 Q12/Q24 参考目标下的整数误差上界，仍需实际编译、原生调用、同一 artifact 的宿主管理及独立 oracle。它不能直接完成 NLL 评价、学习更新或生产采纳门。

## 9. RSI 应怎样成为可验收目标

建议将验收对象固定为改进器 \(A\)、初始系统 \(S\)、任务分布 \(\mathcal D\) 和总预算 \(b\)。一次比较从相同 \(S\) 出发，允许两个改进器消耗相同数据和全部计算预算，然后在此前未用于选择它们的任务族上评价实际行为。成本包含候选训练、失败候选、评价、数据处理、持久化、重试和服务。

“学习率由程序改了”“保存了一批新权重”“有一次候选通过”只覆盖这个过程的一部分。递归层至少需要新改进器 \(A_{t+1}\) 对未来系统改进的净收益，优于旧改进器 \(A_t\) 和预算匹配的普通搜索；还需在多轮独立任务上保持旧能力与恢复能力。评价者的目标和授权边界不由改进器自行改写。

即使每次在固定且有下界的目标上至少改善 \(m>0\)，也只能推出这种固定幅度改善次数不超过 \((J_0-J_{min})/m\)，前提是其余操作不改变目标值。这个事实说明“无限固定速度自我提升”不能由单步门控推出。开放任务分布、变化目标、结构扩张和新能力，需要另外的定义与实验。

下一项 RSI 研究应让 LEARN 在固定候选生成与预算分配空间中学习，再检验它能否在新的任务族上更有效地产生后续改进。完成这个最小闭环后，再扩大算法与结构搜索空间。

## 10. 下一阶段具体 open dependencies

| 优先级 | 尚未闭合 | 最小验收 |
| --- | --- | --- |
| P0 普通 caller | C 库 consumer 已完成，普通 Agentd/serve 未整链消费 | 原 ordinary request/reservation 实际加载 admitted artifact/sequence 并调用 C/B，不伪造 assignment |
| P0 真实 feature issuer | 未核实部署独立 feature operation | 真实服务 typed acquisition 返回精确未消费 grant，worker 唯一 claim，不由 adapter 自签 |
| P0 Cell/Circuit currentness | 版本向量和 fixture 不是当前许可 | 真实 lease/freshness/deadline/source admission；撤销拒绝，原读回不重执行 |
| P1 产品模型 next-use | 研究采用与产品加载未统一 | 一个 MEM/head 从真实反馈到评价/采用；新请求用新模型，原请求保留旧工件/结果/成本 |
| P1 统计预算账本 | 推导/工具未接 owner | 数据领取绑定冻结候选/目标/范围；失败/UNKNOWN 保留支出，重启不重置，标签保管另证 |
| P1 HIA 更新 | 冻结推理不等于量化学习 | exporter/误差/任务对照，再迁一个完整 optimizer/state 的局部更新器 |
| P2 共享/组合发布 | 单 writer 研究不证明全部多 writer serving | 评价依赖闭包、共同发布、原请求完整 cohort，顺序加载不混代 |
| P2 第三点与 RSI | 通用七类能力/改进器跨代优势未建立 | 第三点先补明确任务；新任务族同起点/数据/总预算胜旧改进器与搜索，保留失败和旧能力 |

两片 fit、global seal、完整 v2 冷确认与 C provider 构建已完成，不再列为待办。[S6][S10]

## 固定源码和结果

[S1] 主线原生 population consumer：[`8e76d87`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8e76d87df1a8d8d62b49565137b79d6ed58aee7c)。

[S2] 原生运行状态接线：[`e0385bd`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e0385bd113d27568abcb475562941a243409f9c0)。

[S3] 完整数值推理回执：[`bbe2f802`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/bbe2f802c42748a3fbc53ad04937058f0dc459d9)。

[S4] [七类初始定义与责任](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/scripts/hepta_cells/POPULATION.md)，以及最初审计报告 `Hepta_Seven_Cell_Audit_20261219_ZH.md`。最初清单的 12,595 tracked 文件是范围盘点，不是已逐行审完的声明。

[S5] [冻结 v1 完整确认](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/research/seven_cell_audit_20261219/JOINT_CONTINUAL_CONFIRMATION_V1.md)、[全部 seed 数值](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/research/seven_cell_audit_20261219/results/joint_continual_confirmation_v1.json)、[作图程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/research/seven_cell_audit_20261219/plot_joint_continual_v1.py)。

[S6] [冻结 v2 四组协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/research/seven_cell_audit_20261219/joint_continual_protocol_v2.json)、[完整确认和成本范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/research/seven_cell_audit_20261219/JOINT_CONTINUAL_CONFIRMATION_V2.md)、[全部 seed 原始数值](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/research/seven_cell_audit_20261219/results/joint_continual_confirmation_v2.json)、[明确标记的冷复核摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/research/seven_cell_audit_20261219/results/joint_continual_cold_summary_v2.json)。科学源码冻结于 `423817d64e5f07251c0dc9d9bf4f0b75506e46af`；v1/v2 协议和 seed 不同，不能据均值变化宣称跨版本因果收益。

[S7] [原生资格验证及精确 adapter 身份](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d0f4e4852580f7a810ceea49a64a1a5ef25b6ec/research/seven_cell_audit_20261219/NATIVE_CORE_QUALIFICATION.md)。该分支来自现有 HIA 产品候选；未改写原有 HIA 分支。

[S8] [四组合选择实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/scripts/hepta_cells/joint_continual_selection_v2.py)与[独立冷复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/scripts/hepta_cells/joint_continual_verify_v2.py)。

[S9] [新鲜 gate 的完整推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/research/seven_cell_audit_20261219/FRESH_GATE_DERIVATION.md)、[精确二项式核算](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/research/seven_cell_audit_20261219/check_fresh_gate_bound.py)及[原始结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/research/seven_cell_audit_20261219/results/fresh_gate_exact_binomial_v1.json)。

[S10] [实际 Sequence Reader provider 和最终行为门](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2ac92f4bc93dca813b7954177371a08df951ebb1)，其三片提交各 285、500、631 变动行；完整首次失败和成功日志在 `Hepta_Sequence_Reader_Provider_Evidence_20261219.tar.xz` 中。[多轮风险与功效成本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/research/seven_cell_audit_20261219/FRESH_GATE_MULTIROUND_COST.md)已提供精确有限分布核算，生产统计预算账本仍未接入。

[S11] [初期 owner/有限改进原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/research/seven_cell_audit_20261219/results/RESULTS.json)、[源映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/research/seven_cell_audit_20261219/results/PROVENANCE.md)、[population_closure.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/scripts/hepta_cells/population_closure.py)。初期 v1/v2 不与持续学习协议 v1/v2 混用。

[S12] [NATIVE_MEMORY_INTEGRATION.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/research/seven_cell_audit_20261219/NATIVE_MEMORY_INTEGRATION.md)。adapter 自摘要为实例身份；旧 store 不自动接受新字节，原 outer elapsed 未知仍 pending。

[S14] 原 diagnose_v4_traces.py / TRACE_DIAGNOSTIC.json 与 v1 原归档保留；原包 SHA-256 c1a43c76665c1046b6e10d3639e18ad60916347e553b4dc9c581cd19fa9fe30b。未重训或生成确认标签。

[S15] [FRESH_GATE_ALLOCATION.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/research/seven_cell_audit_20261219/FRESH_GATE_ALLOCATION.md)、[FRESH_GATE_MULTIROUND_COST.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/research/seven_cell_audit_20261219/FRESH_GATE_MULTIROUND_COST.md)。多轮脚本 SHA-256 8726e53ed9354473db9462e14dca65f583378ff2b4207b8bcc104d57326a861c，原结果 f681d7c5d641b0285d4fdc4490fdba76a1205cf4eea2da7e9197d8a2ea22e232；功效脚本 d3d673dd88b219675041ba90c5a07a512a4443fe9773c67954da28985ca10001，原结果 3fe694d0d623ef569f26071e34dba1b8c8b0874daa2221d245b5cca05b57fd2f。分配发布 fa8e13cc1135fb5913a2cfed13d9d35debf9e5f6。

[S16] [PRED_STATE_SENSITIVITY_V1_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dc7a24ab45d3a0c3c0bc4b5ea02b07ad16ee04d0/research/seven_cell_audit_20261219/PRED_STATE_SENSITIVITY_V1_ZH.md)。脚本 SHA-256 0227f1cc41c22c00cde66f85a02b646ff27ee9bce3ce596b3c08ba4e348554ed，结果 d840e21e4aeee3a3c27582828e8c8c42fd3c2e836dad8e142de5d612c21cdd3e；首次失败保留。

[S17] [HIA_INTEGRATION_PLAN.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/research/seven_cell_audit_20261219/HIA_INTEGRATION_PLAN.md) 固定数值/ABI，历史待办由本报告更新。core 原包 SHA-256 6e471bb753f6094a6b31048322f760964c0051690f78add5fac3bae57bc3a9e8；ledger DIAGNOSIS SHA-256 004f2251afbfcef0ad6d5fe565e6e2fd06403569c866b340b26e4418d48565bb。私人账号、远端用户路径与端点不复制进报告。

[S18] [hepta-runtime library](https://github.com/TrillionniumFoundation/hepta-runtime/blob/818d86257d05f859e81ceff25f2f86e8f78e9d4c/src/lib.rs)、[shadow execution](https://github.com/TrillionniumFoundation/hepta-runtime/blob/818d86257d05f859e81ceff25f2f86e8f78e9d4c/src/mcp/runtime/execution.rs)、[Hepta prepared-artifact leases](https://github.com/TrillionniumFoundation/Hepta/blob/e3ff51605c1bb3cdfce11f734d9b73096b1fa20b/docs/HIA_PREPARED_ARTIFACT_LEASES_20261029.md)。逐文件 Git blob 身份及可实施依赖清单见仓库 `FEATURE_ISSUER_DEPENDENCIES_20261219.md`。

[S19] [独立成本与聚合审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/779c2d0b6ee50b62be1f26b98625916ca1945ad4/research/seven_cell_audit_20261219/JOINT_CONTINUAL_COST_AUDIT_V2.md)。脚本 SHA-256 e34baf7013343d7c03a670bcd7a86e9b6d3f16773fa1125b3ddfcddac2441c19，完整原结果 6129b7c1259daa08dd96dd289d91ff12e89278995076b269dc6e94aa202f9d1d；仓库明确标注摘要，完整结果另存补充证据。

[S20] [HIA 数值与两端门推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5ce87fb6005fa27a34100326990ddd224c1d7cf1/research/seven_cell_audit_20261219/hia_gate_numeric_derivation.md)、[冻结检查器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5ce87fb6005fa27a34100326990ddd224c1d7cf1/research/seven_cell_audit_20261219/hia_gate_numeric_check.py)、[原始结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5ce87fb6005fa27a34100326990ddd224c1d7cf1/research/seven_cell_audit_20261219/hia_gate_numeric_result_v1.json)。检查器 SHA-256 ada9dd83d1cf43d18b83b55f9b09188951c5be63d379a81f812219aa267adcbe，结果 28a0732a93351c0aca6f3c7bf3e75e0ddfe54a9036200de018d373fa8ae3b949。独立审查、格式化前后 AST、冻结、原始命令和首次运行日志均保留。

[S21] [数值裕量与功效/整数预算](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/80b2f6e4de52ebe11bbc02051b71df32b6272fdb/research/seven_cell_audit_20261219/hia_gate_numeric_power_derivation.md)、[精确原始结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/80b2f6e4de52ebe11bbc02051b71df32b6272fdb/research/seven_cell_audit_20261219/hia_gate_numeric_power_result_v1.jsonl)、[独立成本/功效审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/80b2f6e4de52ebe11bbc02051b71df32b6272fdb/research/seven_cell_audit_20261219/HIA_NUMERIC_POWER_REVIEW.md)。检查器 SHA-256 60c72f4879d58c3581dc111c501541fbb7d3ea3a2092abae57c2940fd5ac7f45，结果 9b67c87d0387b3c0f636af8c4c0946e00b69855c135cb5d6d558fdba58c935be；完整精确分数与冻结计划保留于 Hepta_HIA_Numeric_Gate_Power_Evidence_20261219.tar.xz。

[S22] [时序和闭环误差组合](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/80b2f6e4de52ebe11bbc02051b71df32b6272fdb/research/seven_cell_audit_20261219/HIA_TEMPORAL_ERROR_COMPOSITION.md)及[独立审查记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/80b2f6e4de52ebe11bbc02051b71df32b6272fdb/research/seven_cell_audit_20261219/results/hia_temporal_independent_review_v1.json)。正文 SHA-256 af2f2f78bf2d5df5107f4801a3996ac13ffd7c73797895ba2605ca026c1034ff；固定 models.py 已从科学源 423817d64e5f07251c0dc9d9bf4f0b75506e46af 逐字回读匹配。

[S23] [七类细胞 HIA 工作计划 v3](SEVEN_LINEAGE_HIA_WORKPLAN_V3_ZH.md)，列出七类独立工作包、共享表示变更的依赖闭包、第三可塑点的对照要求与分阶段验收。

[S24] [HIA 跨仓整合进度 Library v4](https://chatgpt.com/library?file_id=libfile_fde3_f-8dc27de721c88191bd4e15f8100b6339_8da960a3c0b48191a74898256d846263&account_id=personal)。本轮的 `upstream-hia-context-v4.json` 分别记录该报告及配套 JSON v6 的读取范围、四个独立回读 ref 和固定 MEM 资格边界，没有复跑其跨仓原门。

## 正式研究来源

[R1] Cone, Clopath, Costa. *Theoretical frameworks for credit assignment via behavioral timescale synaptic plasticity*. Nature Communications, 2026-11-14. https://www.nature.com/articles/s41467-026-79000-y

[R2] Rossbroich, Zenke. *Encoding local error signals by breaking the balance of excitation and inhibition*. Nature Communications, 2026-12-08. https://www.nature.com/articles/s41467-026-79423-7

[R3] Perks et al. *Connectome analysis of a cerebellum-like circuit for sensory prediction*. Nature, 2026-09-02. https://www.nature.com/articles/s41586-026-10690-6

[R4] Bowler et al. *Structured experience shapes strategy learning and neural dynamics in the medial entorhinal cortex*. Nature Neuroscience 29, 2552–2565, 2026. https://www.nature.com/articles/s41593-026-02409-7

[R5] Rosseau, Müller, Nowe. *Preserving Plasticity in Continual Learning via Dynamical Isometry*. ICML 2026, PMLR 306. https://proceedings.mlr.press/v306/rosseau26a.html

[R6] Zhao et al. *Large Language Model Agents Are Not Always Faithful Self-Evolvers*. ICML 2026, PMLR 306:162243–162268. https://proceedings.mlr.press/v306/zhao26aw.html

[R7] Vock, Meisel. *Critical dynamics governs deep learning, enhancing performance, enabling continual learning and mitigating model collapse*. Nature Communications, 2026-12-18. https://doi.org/10.1038/s41467-026-79645-9 。其最大输入输出奇异值指标没有给出完整谱保证；过强的调节亦可能损害所测任务表现。这里的状态 Jacobian 诊断不是 CritL 复现。

