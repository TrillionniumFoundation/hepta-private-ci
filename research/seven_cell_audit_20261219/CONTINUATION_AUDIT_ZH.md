# Hepta 七细胞持续审计：完整确认、原生接入与下一阶段开发

日期：**2026-12-19**（用户日期）。本轮已把七细胞研究推进到完整持续学习确认、主线 feature 获取接口、实际 HIA 数值内核和真实学习后 head 的有界导出。**D 获取接口与 E 异步 host 已发布，当前 main 为 a7c6c37848ffaddba8f4addd808c4a97945b3975，E 合并整套 172 项行为门通过、0 skipped、0 retries；两个新 HIA 范数内核已编译运行；identity 与列缩放两种导出均已在真实 HIA 内核上通过预冻结功能验证；研究风险账本也已完成冷进程与并发验证。**[S25–S28][S30][S31]

科学 v2 的两片 Colab fit 已正式 COLLECTED、资源 release confirmed，24 case、8 个新 seed 全部完成确认。主比较 **joint−enumeration 为 +0.013620199774550298，6/8 seed 的 joint 较差**；独立冷复核重算 1,440 个 gate panel 并 VERIFIED。这一负结果与新增功能进展分别保留，联合采纳正确不能替代学习效果。[S6]

本报告承接 [STEM_LEARNING_AND_RSI_V2_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d54066fd5e8d0833f493859e4f60e82cfef3ae7/research/seven_cell_audit_20261219/STEM_LEARNING_AND_RSI_V2_ZH.md)，覆盖七类研究实现、相关 Rust owner/worker/provider、HIA 数值资格及上述实验。普通产品 caller、真实 feature issuer、Cell/Circuit currentness 与学习后模型的产品 next-use 仍须接通。范围盘点不是逐行审完整个仓库，各阶段时长也不拼成“连续 20 小时已完成”；目前没有通用 RSI 或全面超越现存 agent 范式的证据。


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

下表把已执行事实与建议区分。原始七类数值 fixture 的任务很小；持续学习 v1/v2 已扩大任务流，但仍为合成机制实验。HIA 证据现已包括冻结 MEM 数值算子、两个实际范数内核，以及一份真实学习后 direct head 的有界导出；训练本身仍在 Python，不能外推为七类均已 HIA 原生学习。[S4–S7][S26][S27][S30]

| 类别 | 当前有证据的能力 | 下一项研究与开发 | 必须获得的闭合证据 |
|---|---|---|---|
| PERC | 数值 fixture 的固定 identity head；主线有有界表示投影和共享 features 契约 | 接一个真实冻结 encoder；记录模态、缺失值、时间标记、量化和 provider 身份；逐项替换投影算子 | 相同任务和底座下的真实感知收益；输入与表示漂移可定位；重启后使用同一 provider |
| MEM | 私有 head 的真实更新；Q12 算子及冷读回；11×2 学习后 head 的 identity/列缩放导出均通过有界功能验证 | 将域、adapter、导出工件与原 owner 接为 next-use；再测事件绑定、干扰与上下文隔离，保留固定检索/head 更新/replay 对照 | 新请求实际使用已采纳产物，旧请求保持原结果；域外有明确处理；新旧查询质量及全部服务成本共同验收 |
| PRED | GRU/Adam 的真实训练、时序状态、全模型保存；v2 保留完整训练/门控数组 | 扩展动作条件预测、延迟和多步预测；对照固定历史窗口与状态空间模型；再推进 HIA 时序算子 | 多步误差、校准、下游控制收益及完整状态恢复同时通过 |
| CTRL | 当前回路以固定 dot 合并 MEM/PRED margin | 固定任务效用与成本约束后，学习预算内动作或更新选择；保留简单策略对照 | 同信息与预算下的任务收益，包含延迟反馈、错误归因和无贡献组件误更新 |
| VERIFY | 规则、身份、数值回执；新鲜评价界与精确预算核算；风险账本 19 子进程、20 拒绝、12 轮支出已验证 | 接入真实独立数据 owner，把候选、目标、panel 与额度领取绑定；结果预测/校准仍作为单独模型 | 失败/未决不退回支出，重启不重置；数据来源和独立性另证；同时量度误接受、过度拒绝及评价成本 |
| ACT | 本地 action ledger、operation 记录与多种原生故障恢复切片 | 接普通授权工具调用；先完成执行/读回/结算，再研究可学习技能 | 同一请求的故障恢复不重复外部效果；新请求使用正确版本；实际任务完成率 |
| LEARN | 固定 workflow、有限候选与训练回执；两点联合和顺序更新已经比较 | 同起始 checkpoint、同数据和总预算下比较候选生成器与更新规则；再评价学习规则的变化 | 新改进器在新任务族上持续优于旧改进器和匹配的普通搜索，并计入失败候选及全部评价 |

EVAL 是独立评价责任，无须因此增加第八个可训练 lineage。独立 Python evaluator 进程不自动证明权限主体或标签保管独立。当前默认两点、最多三点及 7–128 个逻辑实例是实验/配置范围，不是生物规律或能力规模证明。[S4]

先接全实际推理与恢复链，再让一个可塑组件进入普通请求；随后逐个扩大真实反馈和可塑性点。规则验证和请求授权继续由确定性边界负责。学习组件可以提出候选，不能自行将提议当成执行许可。

新增 [七类细胞 HIA 工作计划 v3](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/df4a611e56b451c4eae3f0afb4c0255660bfd6ec/research/seven_cell_audit_20261219/SEVEN_LINEAGE_HIA_WORKPLAN_V3_ZH.md) 已逐类列明最小算子与宿主合同、任务与强基线、消融及可观察验收。顺序是 ordinary 接线、单点 next-use、局部更新、时序、组合、元改进；第三可塑点在 PERC 私有 adapter、CTRL 或 VERIFY 校准头中按已测任务缺口选择，不同时开放七处更新。计划中的函数形状是拟议端口，不冒称既有 HIA ABI。[S23]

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

研究级风险账本已实际实现并发布。其固定 family 记录目标、数值 profile、评价单位和声明的数据 owner；每轮 plan 绑定 source freeze、候选集合、panel、sample count、claim 与 request。额度按 \(\alpha_t=\alpha/[t(t+1)]\) 精确分配，多 claim 再分摊；领取时即支出，HOLD、FAILED 或提交后丢失回复都不退款。[S28]

首跑 PASS：**19 个子进程由 17 个账本子进程和 2 个日志收集负控组成**，其中一次受控退出模拟已提交但丢失回复，不能称 19 个进程都正常退出。8 路同请求并发只得到同一轮次，8 路不同请求得到不同轮次；20 个非法变更/复用/容量操作被拒绝。最终 12 轮精确支出 \(3/65\)，总额度 \(1/20\) 的剩余为 \(1/260\)。原 RESULT、stdio、SQLite 及受控中断的 WAL/SHM 已保存；wall 为 1.127534573 秒，未调用模型或读取标签。[S28]

它关闭的是额度持久化、去重、失败不退还及有限并发的功能缺口。声明 `data_owner_id` 不证明标签独立，ticket 不验证研究决定、不释放数据，也不授予执行许可。下一步仍须由真实独立数据 owner 将领取事实与实际面板绑定，接入生产评价；冻结 v1/v2 的无界 raw NLL 继续保持原描述性口径。[S28]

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

#### 6.6.1 参数范数界已成为两个实际 HIA 内核

两个新内核在固定旧 compiler `ef784f65c50bcc3c72ffffbb715caadcf0f96b44` 的 B3 上实际编译成原生库。第一阶段从不含 bias 行的整数权重计算 \(N_j=Q+\sum_i|W_{ij}|\)；第二阶段输出两种参考下的整数分子，分别除以 \(2Q^3\) 与 \(2Q^2\)：

\[
E_k^{\rm Q24}=\frac{\sum_j|V_{jk}|N_j}{2Q^3},\qquad
E_k^{\rm Q12}=\frac{\sum_j|V_{jk}|}{2Q^2}.
\]

第一项参照同一量化工件在原 Q24 输入上的连续 hard-tanh，包含输入舍入；第二项参照已舍入 Q12 输入，输入误差已经不在该目标中。bias 使用相同精确字节。它们是该冻结结构的保守 raw-logit 界，不能自动认证任意 Python checkpoint 或产品 NLL。[S26]

实际首跑为 **8 个矩阵案例、56 次新内核调用，其中 16 次合法调用和 40 次拒绝；另调用旧 dot/clip/logits 各 6 次，共 18 次**。覆盖最大 n=512、h=1024、b=32 和 int16 边界，最大 \(N_j=16,781,312\)，加权分子为 \(563,087,392,374,784=2^{49}+2^{37}<2^{50}\)。全部检查在写结果前完成，拒绝路径保留原 buffer，源与工件前后无漂移。构建 wall 0.155105801 秒，检查 wall 0.476129552 秒；这是两个新组件构建，没有重新运行或重复计算此前 83-module 自举资格。[S26]

phase packet 及其范围检查只提供算术合同。host 仍须保持同一不可变 artifact 的 W、V、packet 与不别名 buffer；packet 不证明这些数据来源相同。本次未接生产 gate、独立 data owner 或学习更新，调用数量也不是任务效用实验数量。

#### 6.6.2 学习后 affine head 的 identity 导出已实测

新增 exporter 仅接受 `LocalHead.second is None` 的 direct head，n≤512、b≤32，并在有限正半径 \(R_i\) 给出的 \(|x_i|\le R_i\) 上解释原 binary64 系数 \(A,\beta\) 的精确有理数值。设 \(\operatorname{rnd}(t)=\lfloor t+1/2\rfloor\)，使用 exact Fraction 构造

\[
h=n,\quad W=QI,\quad B=0,\quad
V_{ik}=\operatorname{rnd}(QR_iA_{ik}),\quad C_k=\operatorname{rnd}(Q\beta_k),
\quad F_i=\operatorname{rnd}(Qx_i/R_i),\quad q_i=QF_i.
\]

输入域外或 int16 参数溢出明确拒绝，不饱和、不缩小声明的域。由整数恒等式，原 HIA 输入转换及隐藏层都精确得到 \(H_i=F_i\)，没有隐藏层舍入或截断误差。对原有理仿射目标，完整端到端界为

\[
E_k^{\rm id}=\left|\beta_k-\frac{C_k}{Q}\right|
+\sum_i\left|R_iA_{ik}-\frac{V_{ik}}Q\right|
+\sum_i\frac{|V_{ik}|}{2Q^2}.
\]

这已经覆盖该结构的 bias、系数与输入量化，**不再叠加一般 MEM 范数公式里的隐藏舍入项**。后续 source/candidate 配对 gate 的误差应由两端各自的 loss 转移界相加，不能把单坐标 \(E_k\) 与配对总裕量混用。若两侧同用 ±8 clip，则继承 \(\min(E_k,16)\)；本次没有执行生产 owner clip，也没有证明任意 BLAS 路径的机器误差为零。[S27]

首跑 **11 个案例、2,139 行输入、6,417 次实际 HIA phase 调用，33 个拒绝案例新增 native 调用为 0**。其中一例取科学 v2 原封存的 post-warmup 11×2 MEM checkpoint，按事先选择的 \(R_i=1\) 和 2,093 个固定输入验证，没有读取确认标签。两个输出的界同为 \(38448290481745/72057594037927936\)，观测 rational 最大误差同为 \(28533358478929/72057594037927936\)；观测 BLAS 与有理目标之差最多 \(15/72057594037927936\)，该观测不是普遍机器误差证明。[S27]

该学习后 head 的工件为 **336 字节**；不含 bias 的 dense 乘积项由原头 **22 增到 143**，dense 算术量增加，尚无等条件加速证据。资格检查 wall 18.380060493 秒、process CPU 17.386850943 秒，包含多种形状和最大形状的功能验证。完整 artifact/manifest 落盘后由 `load_bundle` 重推导再调用内核；这是同进程读回，不是独立冷进程或生产 custody 证明。原 Gaussian/Laplace 任务分布无界，所以此有界导出并未接管原任务的全部输入。[S27]

#### 6.6.3 列缩放导出：更小工件与更大误差的实测取舍

第二个独立冻结方案令 h=b。记 \(a_{ik}=R_iA_{ik}\)、\(L_k=\sum_i|a_{ik}|\)，在 \(2^{-12},\ldots,2^2\) 中选覆盖 \(L_k\) 的最小 dyadic \(S_k\)；\(L_k>4\) 明确不支持。它使用 \(W_{ik}=\operatorname{rnd}(Qa_{ik}/S_k)\)、B=0、\(V_{jk}=QS_k\mathbf1_{j=k}\)，C 与输入 adapter 沿用相同精确规则。理想隐藏值处于 [-1,1]，量化后允许跨过 clip 边界；hard-tanh 的 1-Lipschitz 性质给出

\[
E_k^{\rm col}=\left|\beta_k-\frac{C_k}{Q}\right|
+S_k\left[\sum_i\left|\frac{a_{ik}}{S_k}-\frac{W_{ik}}Q\right|
+\sum_i\frac{|W_{ik}|}{2Q^2}+\frac1{2Q}\right].
\]

输出层的 dyadic 对角精确表示，所以无需添加 S/V 量化项。全部整数前缀、最大形状、canonical manifest 和错误拒绝已纳入冻结合同；原 identity 源码只是固定纯函数依赖，本次没有构造 n×n identity 工件。[S30]

首跑 **10 个案例、2,140 行、6,420 次实际 HIA phase 调用；40 个拒绝案例增加 native 调用为 0**。镜像边界例实际出现一次 −4097→−4096 和一次 +4097→+4096 的隐藏裁剪，均满足界。最大 512×32 支持案例产生 34,968 字节工件。源、输入、依赖与库身份无漂移；没有新训练、新 native build、确认标签或产品 manifest/owner 修改。[S30]

下表只比较同一个学习后 11×2 head、同一半径和同一组 2,093 个固定输入。它是数值与工件工作量对照，不是任务效用或吞吐实验。

| 项目 | Identity | 列缩放 |
| --- | ---: | ---: |
| 隐藏维度 | 11 | 2 |
| 工件字节 | 336 | 84 |
| 每行 dense 乘积项，不含 bias | 143 | 26 |
| 每输出统一误差界，公共分母 \(2^{56}\) | 38,448,290,481,745 | 61,793,404,108,039 |
| 每输出观测最大误差，公共分母 \(2^{56}\) | 28,533,358,478,929 | 34,288,433,544,455 |

列缩放将这份工件的字节减少 3/4、dense 项减少 9/11，代价是较大的误差界与观测误差；原 affine head 本来只需 22 个 dense 项。固定 n=1、b=32 反例中，列缩放反而需要 1,056 项，identity 为 33 项、原头为 32 项，因此不能声称该布局处处更优。自动选择两种导出方案的策略尚未实现。[S30]

column 全套资格检查 wall 4.363437537 秒、process CPU 4.289660042 秒；两套不同案例集合的总 wall 不能作为等条件加速比较。adapter、Fraction 重推导、导出、持久化与加载成本须另记，物理能耗未测。两种导出都只认证各自声明的有界目标，不自动带来无界原任务的 NLL 改善、生产 next-use 或 RSI。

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
| Rossbroich、Zenke，Nature Communications，2026-12-08 | 定向改变兴奋/抑制平衡可编码局部带符号误差信号；默认最优 top-down feedback 由 network Jacobian 构造，需要完整前向权重 | 将前向状态、局部学习反馈和稳态调节分开；它隔离误差编码，不等于消除 BP 或解决生物可信的全局信用分配。[R2] |
| Perks 等，Nature，2026-09-02 | 连接组、记录和计算模型揭示多处可塑性在特定感觉预测回路中协同 | 用联合反事实和连接消融检验协同；单点学习通过不足以推定回路改善。[R3] |
| Bowler 等，Nature Neuroscience，2026-09-03 | RNN 与小鼠单任务研究显示早期经验结构影响后续策略与概括，未证明多任务遗忘已解决 | 除更长训练外，还要控制课程顺序和任务提示；跨任务复用应在新组合上测量。[R4] |
| Rosseau 等，ICML 2026 | 通过动力等距研究持续学习的可塑性维护 | 同时记录新任务学习速度、有效秩和休眠单元；把维护计算纳入总成本。[R5] |
| Vock、Meisel，Nature Communications，2026-12-18 | CritL 使用交叉熵加 \(\alpha L_\lambda\)，α 需要调参；大模型用 power iteration 估计相关指标 | 当前 GRU 状态 Jacobian 不是论文的输入输出 CritL 复现；未来对照实际重新学习质量、完整谱及维护/调参成本。[R7] |
| Zhao 等，ICML 2026 | 经验因果干预显示，部分自演化代理可能忽略或误用压缩经验 | MEM/LEARN 应加入删除、打乱、替换经验的干预；版本变化或答案改善不足以证明真正使用了经验。[R6] |

细胞类型特异的更新规则、多时间尺度反馈和结构化连接值得研究，但它们尚未提供一个可直接搬入产品、并保证通用智能持续增长的完整算法。把这些机制转化为带对照的可执行变化，才是本项目需要完成的工作。

## 8. framework 的接线与 HIA 顺序

研究回路、原生数值执行和普通 Agentd 应汇合到同一条版本链：真实输入固定 population 与组件身份，既有 authority 验证本次执行，实际 backend 产生数值和计量，原始 owner 保存结果，再由独立评价控制候选发布。恢复原请求读取其原结果；新的请求才读取新的已采纳版本。

当前主线实际可见的是 `AuthorityLeaseVerifier`、不透明 `LeaseVerifiedUseToken` 和 worker 的 FinalUse 校验路径。`SharedComputePermit`、`CellExecutionLease`、`CircuitExecutionLease` 不是此次精确基线里可以直接调用的既有类型，不应为了完成图示而制造宽松替代许可。[S3]

`bbe2f802` 已将完整 feature 请求、选定 runtime、数值结果及测量放入同一个独占 journal；后续 A/B 接线连接了完整 FeaturePlanV2、实际 FinalUse worker、ordinary control 与 worker metrics 两份持久日志。C provider 实际加载固定参数、观察 executable 映像并执行 CPU Q24 Sequence Reader。D 随后补齐 `neuron.feature.acquire.v2` 的严格 typed 客户端，已在 main `e833fb6` 发布并通过合并后的 167 项门。C 的历史 161 项包含在新整套门中，不累加成独立测试数。普通 Agentd bootstrap、真实 issuer 和 Cell/Circuit admission 仍须接通；旧 V1 摘要与旧 turn-start 消费语义保持独立。[S10][S25]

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
| **2ac92f4bc93dca813b7954177371a08df951ebb1** | C3 provider 边界及实际数值/双 WAL 验证；C 阶段已测试 tip | 631 变动行；**161 pass、0 skipped、0 retries、34.099 秒** |

三个 C 补丁依次重建，main 最后移到完整已测试 tip，不声称三个中间提交各跑过整套门。最终 fix/fmt/diff-check 均 exit0，九文件与测试前冻结源码字节相同，无后续测试。指定测试和发布回执不能替代最新 GitHub CI 的独立状态。[S10]

LoadedSequenceHeadV1 从宿主已打开 File 读最多 64 KiB 严格 JSON，核独立 expected digest 并解析同一捕获字节，形成真实 SequenceCellHeadV3；原 artifact/语义 head/runtime 摘要分列。SequenceReaderRuntimeV1 在 Linux 有界读取实际 /proc/self/exe（上限 2 GiB），核宿主独立 pin，其他平台 unsupported。[S10]

OnceLock 只缓存本进程实际映像观测，expected pin 每次仍核；不缓存权限、grant、revocation、lease、freshness 或 deadline。source fingerprint、executable digest 与 runtime/profile 分列，不是远程 attestation，不覆盖动态依赖或可变内存。provider 持有原 immutable sequence，绑定完整 values/mask/coordinates、expiry、work cap 和工件；flatten 超过 512 拒绝，不截断。[S10]

公开 run_authorized 自行重建 plan，经私有 bridge 执行原 evaluate_sequence_heads_v3。实测 Linux x86-64 scalar CPU Q24 **score-only**：原/反序 drive 为 10,485,760 / 5,592,405，prediction=[0]。RSS 为实际进程样本，scratch 为四个 Vec 逻辑 payload，latency 含 RSS 读取，不称峰值或模型独占内存。[S10]

B 保留既有 FinalUse 栅栏及唯一 claim：worker intent→control intent→实际 backend→完整数值 control receipt→terminal worker metric。两 WAL 满足才成功；恢复同时核原 request/runtime、实际数组、execution digest。一方不完整保持 reconcile-only，不重模型、不重 claim，也不自行释放原 reservation。文件重开是同一测试进程 drop/open，不是独立 OS crash 测试；原 Agentd 测试通过也不激活新的普通 C caller。[S10]

首次 C 门 160/161 通过，runtime identity 反复未优化 hash 约 1.3 GB debug image 超过原 60 秒；另两项曾自动重试后通过。失败原日志保留。修复仅缓存实际映像观测，最终整套显式 retries=0；没有加 timeout、跳过、strip 或缩小范围。成功 executable **1,299,607,392 bytes**、SHA-256 **0b9b0b948d32c9c37cde0f19487dc14e15821e1449de80697cdb41a3ac6b3a26**；source fingerprint **d70fae6b6fd7e67d53d9fc5d29c8f7faad17078e5f6efea2e8fad830c3a84fac**。成功日志 SHA 290fc70239d4a5629f98b0d2e59778fef54495d5b5eb3763d9a88dd27ed66d64；零漂移回执 SHA 04b0de42eee77cc77a9f29ced97728823ed4b6f849c066e7575f0736f629ec95。[S10]

#### 8.1.1 D：完整 feature 获取客户端已发布

D 从 C tip 分三批发布：`d8d0efe0ac3ef1559998d9402c51514c234a8673`（471 变动行）、`89aa19e891dd5349c3a53029554551f42b39832e`（295 行）、最终 **`e833fb60650dc4c79dd7c9b68e11ccc27fa62494`**（122 行）。合并源码实际完成 **167/167、0 skipped、0 retries**；九个最终文件在远端逐字回读，与测试源码一致。构建同源 CLI 的阶段 wall 为 278.359072 秒，整个 test 命令阶段 wall 为 323.885506 秒，二者不冒称单个模型的执行成本。[S25]

新增 schema=2、operation=`neuron.feature.acquire.v2` 请求完整冻结的 FeaturePlanV2，返回未消费的 `SignedFinalUseGrant`；旧 schema=1、`runtime.codex.turn_start` 及其 `claim_exact` 路径仍按原语义消费。两者没有回退或互换。acquisition 不验签为执行 token、不 claim，仍由原 worker 在最终效果边界完成唯一 claim、freshness、撤销和执行验证；工厂共享原 revocation/nonce store，不创建新的授权状态。[S25]

新增六项行为覆盖完整 proposal 字段绑定、真实 Unix 往返且 nonce 未消费、明确拒绝 unsupported/denied/旧 schema、错 grant/response 拒绝、实际 Q24 数值只执行一次且读回不重新获取，以及已创建 worker 能看到后续撤销。这里使用 fixture issuer 和已有真实数值/账本，冷读回仍是测试进程内 drop/open；它证明客户端与 worker 接口，没有证明外部发行方或 ordinary 产品启动已经部署。[S25]

发布后的 GitHub CI 是另一份证据。当次观察两个 run 仍 queued；所读取的前 25 个 postmerge job 中两个 Windows ARM lint 已成功、23 个 queued，不能据本地 167 门宣称整套远端 CI 成功。原构建修正、检查日志和发布回执均保留。[S25]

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

整数 parity 本身不证明 float checkpoint 无损导出。现已新增两种有界 direct-affine exporter，完成真实学习后 head→adapter→HMCELL3→实际 Q12 内核的数值资格，并分别给出完整误差与成本；详见 6.6.2–6.6.3。它们不支持 low-rank `second`，也没有接生产 manifest、ordinary next-use 或新的梯度/optimizer。后续须先把合法模型使用链接通，再迁一个局部更新器及完整状态，之后才扩时序 kernel 和共享表示的依赖闭包发布。[S27][S30]

### 8.4 真实 issuer 与当前许可

private-ci 现在同时保留旧 `runtime.codex.turn_start` 和已发布 D 的新 `neuron.feature.acquire.v2`。前者的 `claim_exact` 会消费自己的 grant；后者返回完整 feature V2 绑定、尚未消费的值，供原 worker 唯一 claim。新客户端源码已经闭合，不能再写成只有旧 operation，也不能把这两类 grant 互用。[S25]

该源码的测试 server 仍是 fixture，实际宿主需要注入独立 issuer；尚无正式部署该 feature operation 的证据。仓库 signer 工具不授权 adapter 给自己签许可。这个结论只限已检查的源码/配置，**不能由 private-ci 单仓检查推断所有外部 hepta-runtime/Hepta 服务都不存在**；实际 capability 仍需非敏感 schema/config 与 owner 证据。[S25]

最小合法链：host 选择 admitted artifact/sequence→C 冻结 full V2 plan→ordinary control 绑定 semantic/payload/model digest 并真实 reserve/assign→独立 issuer 给未消费精确 grant→原 worker 唯一 claim→双 WAL 结果→原 owner 读回。需要 subject、neuron.feature.worker.v2 destination、完整 plan、scope/NDU/generation/authority epoch、snapshot/payload/deadline、资源/runtime。现 native-app-server reserve_native 不是此 ordinary assignment；版本向量不代替 Cell/Circuit currentness。

外部只读核查进一步固定到 hepta-runtime `818d86257d05f859e81ceff25f2f86e8f78e9d4c` 与 Hepta `e3ff51605c1bb3cdfce11f734d9b73096b1fa20b`。前者的原生 library 要求 embedding host 独立验证 final-use，canonical execution 只提供 `NotGranted`、`executable=false` 的 shadow 记录；后者的 prepared-artifact lease 限于 checksum 研究 profile，保持 `DENY_ALL`。这些具体接口不能填上 feature issuer，但没有据此断言一切外部服务都不存在。[S18]

待开发模块与部署依赖分别验收。typed feature acquisition、完整 binding、受保护传输和不支持版本的明确拒绝已有 D 的实际证据；ordinary composition 是其后继工作。真实 issuer 的配置/策略、Cell/Circuit 当前许可和 ordinary assignment 必须来自实际 owner 状态。测试签名、通用 operator 权限或客户端新增字符串不能替代这一层。[S18][S25]

### 8.5 当前跨仓候选与本轮固定资格

已读取 `HIA_Integration_Progress_20261219_b90ab_ZH.md` 的 Library v4，并独立从 GitHub 回读四个 ref：`integration/hia-product-chain-b90ab0bc-r7` 上 Runtime 为 `9e4f7c6eb062388a777c09129d7af339cf2fec29`，Hepta 为 `efbeb39027b18b8ac28270306b69e5f94f89b881`；该次回读的两仓 main 分别为 `818d86257d05f859e81ceff25f2f86e8f78e9d4c` 和 `e3ff51605c1bb3cdfce11f734d9b73096b1fa20b`，与 private-ci 本轮 D 提交是不同仓库。Library 报告记录两仓同一 451,039 字节 HIA catalog，SHA-256 为 `6b6800f9033d8f1e54438b241be86f747f9cb2597258a14fbc478f0eec5b5e18`；这是该跨仓工作已有证据，不是本轮重新运行。[S24]

报告中的 Hepta 146 项原门、109 项 source/preflight 和 Runtime 340 项组件门也分别归于其原 source/owner。实际 producer、Worker、ARM、安装与恢复尚有开放门，生产安装没有切换。上述源码候选、本轮 main Q24 Reader，以及 compiler `ef784f65c50bcc3c72ffffbb715caadcf0f96b44`／83-module build 的 MEM 切片是三套明确的版本范围；新源不能自动继承旧编译器和算子的资格。

本轮 D typed acquisition、两个参数范数 HIA 内核、identity/列缩放导出，以及研究风险账本均已各自完成规定的功能验证并发布；它们没有改变上述跨仓安装状态。范数内核与导出器的原生证据对应本轮固定 compiler/library profile，不能随其他仓的 candidate 更新自动继承。E 异步 host 编排已通过 172 项功能门及最终源码核对；已发布 main `a7c6c37848ffaddba8f4addd808c4a97945b3975` 并完成七文件远端回读，ordinary 产品部署仍是后续依赖。[S25–S28][S30][S31]

### 8.6 ordinary caller 的实际接线位置

D 发布后的 69 行接口映射逐项读回 15 个关键文件，并在 Rust 定义/调用检索中区分测试 fixture。现 Agentd 的 run admission 负责 AuthBus/Fleet generation 与 fence，已有 shared-terminal bootstrap 可提供异步 owner 注入的结构参照；但它们不自动选择 feature source、参数或 Cell/Circuit 准入。普通 control 的 submit/reserve/assign 是持久生命周期，`native-app-server` 的 `reserve_native` 是另一条路径，不能改名冒充同一 assignment。[S29]

下一层 ordinary feature owner 至少要取得三份真实依赖：**已准入的 artifact/sequence owner、实时 Cell/Circuit currentness、实际批准 reservation/assignment 的 owner**。C 负责从实际参数与 sequence 冻结计划，D 获取未消费 grant，B/原 worker 唯一 claim 并留下双账本事实。源码里的 plan 重建只验证字段一致，不能从 digest 反推出真实 sequence/mask/coordinates 的来源资格。

已完成功能资格的 async host 在首次 await issuer 前持久记录 acquisition fence，处理“请求可能已经发出、执行账本尚未有 intent”的取消或断连窗口。它只编排既有 Assigned 请求，不 submit/reserve/assign、不签名、不结算，也不启动 Agentd。fence 是调用事实，不是新权限；缺记录或不明结果不能自动重新获取。`CellPopulationRunV1::step` 的同步接口与 D 的 async 之间仍需真实 prepare/pending→await→原 readback/recover 编排及正确等待成本，不能用假 receipt 或临时 `block_on` 填空。[S29][S31]

#### 8.6.1 E：异步 host 的功能门与原请求恢复

E 首次整 crate 门实际为 **172/172 passed、0 skipped、显式 retries=0**，不把前一阶段 167 项与其相加。nextest 汇总为 77.859 秒，包含编译的 `just test` 命令 wall 为 272.225091 秒；二者嵌套，不能相加。其后 fix、fmt、两项 diff check 全部 exit0，七个最终源码文件与测试前冻结版本逐字相同，没有再次运行测试。源码/lock/toolchain 与原 C/D 映像分别保全；发布后当次 GitHub 两个 workflow 仍 queued。[S31]

该 host 将已经存在的 Assigned 普通请求与 D/C/B 组合：完整双 WAL 数值事实可直接 Recovered；已有 acquisition fence、孤立 intent 或不明执行记录保持 ReconcileOnly；只有全部 fresh、Assigned 且原 worker preflight 通过，才 fsync 40 字节的完整计划 fence，再首次 await issuer。一次获取后重建同一计划，进入原 worker 的唯一 claim 与执行边界。取消、断连、拒绝或不明持久化不清除 fence，也不自动换请求重试。fence 与两份 WAL 不是一个三存储原子事务；只有 fence 而无完整结果时，即使未发生计算，也有意保持 reconcile-only。

实际测试覆盖服务端已收到获取请求、两个执行 WAL 仍未改变时取消，然后重新打开 host 与原文件，确认没有再次联系 socket 或运行模型。它使用真实 Unix 传输和 CPU Q24 Reader，但 admission/issuer 仍是 fixture，恢复仍是同一测试进程的 drop/open，未资格化跨 executable 的恢复或真实 OS 崩溃。文件锁互斥测试只覆盖独立打开同一原文件；descriptor 别名不能据此扩张为同等并发保证。[S31]

E 不选择或准入 source、不 submit/reserve/assign、不发行许可、不结算 token，也没有激活 Agentd 或实现同步 CellPopulation control port。返回的是原模型回执，不包含 issuer 等待、整个 host 队列/调用 wall、全 allocator 内存或能耗；await 前传入的资源样本不能代表后续整个调用。剩余 ordinary owner、真实授权与模型 next-use 依赖仍按前述边界接通。

本轮镜像 fetch 失败后采用固定树等价的本地 snapshot：实际 local HEAD 为 `8d59ea742233a1d21b944c3fc3821adc1e96c4f5`，测试及最终完整 source tree 为 `fcf92c91d8d27e13aba7c1133f7d129dd71f424c`，canonical base 是 D 的 e833。原失败与树身份核对保留，不表述为成功 checkout 了 e833；正式 main 已分两批发布为 `3cd4e1f2494f2d4b2355feec68bb5c68c5612776`、`a7c6c37848ffaddba8f4addd808c4a97945b3975`；最终 tree 与受测 tree 完全相同，七个文件远端逐字回读匹配。[S31]

## 9. RSI 应怎样成为可验收目标

建议将验收对象固定为改进器 \(A\)、初始系统 \(S\)、任务分布 \(\mathcal D\) 和总预算 \(b\)。一次比较从相同 \(S\) 出发，允许两个改进器消耗相同数据和全部计算预算，然后在此前未用于选择它们的任务族上评价实际行为。成本包含候选训练、失败候选、评价、数据处理、持久化、重试和服务。

“学习率由程序改了”“保存了一批新权重”“有一次候选通过”只覆盖这个过程的一部分。递归层至少需要新改进器 \(A_{t+1}\) 对未来系统改进的净收益，优于旧改进器 \(A_t\) 和预算匹配的普通搜索；还需在多轮独立任务上保持旧能力与恢复能力。评价者的目标和授权边界不由改进器自行改写。

即使每次在固定且有下界的目标上至少改善 \(m>0\)，也只能推出这种固定幅度改善次数不超过 \((J_0-J_{min})/m\)，前提是其余操作不改变目标值。这个事实说明“无限固定速度自我提升”不能由单步门控推出。开放任务分布、变化目标、结构扩张和新能力，需要另外的定义与实验。

下一项 RSI 研究应让 LEARN 在固定候选生成与预算分配空间中学习，再检验它能否在新的任务族上更有效地产生后续改进。完成这个最小闭环后，再扩大算法与结构搜索空间。

## 10. 下一阶段具体 open dependencies

| 优先级 | 尚未闭合 | 最小验收 |
| --- | --- | --- |
| P0 普通 caller | C/D/E 库编排功能已完成；普通 Agentd/serve 未整链消费 | 原 ordinary request/reservation 实际加载 admitted artifact/sequence 并调用 C/D/B，不伪造 assignment |
| P0 真实 feature issuer | 未核实部署独立 feature operation | 真实服务 typed acquisition 返回精确未消费 grant，worker 唯一 claim，不由 adapter 自签 |
| P0 Cell/Circuit currentness | 版本向量和 fixture 不是当前许可 | 真实 lease/freshness/deadline/source admission；撤销拒绝，原读回不重执行 |
| P1 产品模型 next-use | 两种有界学习后 head 导出已验证，研究采用与产品加载未统一 | 绑定真实域/adapter/artifact，产品独立 admission；新请求使用新工件，原请求保留旧结果/成本 |
| P1 统计预算与数据 owner | 研究账本已通过，真实独立面板领取与生产 owner 未接通 | 将已持久支出的 ticket 与实际数据领取绑定；未决/失败不退款，标签来源、独立性与评价决定另验 |
| P1 HIA 更新 | 范数与导出资格已完成；训练/optimizer 仍非 HIA | 保留误差与成本对照，先迁一个有完整 optimizer/state 的局部更新器，再验证有界任务收益与保持 |
| P2 共享/组合发布 | 单 writer 研究不证明全部多 writer serving | 评价依赖闭包、共同发布、原请求完整 cohort，顺序加载不混代 |
| P2 第三点与 RSI | 通用七类能力/改进器跨代优势未建立 | 第三点先补明确任务；新任务族同起点/数据/总预算胜旧改进器与搜索，保留失败和旧能力 |

两片 fit、global seal、完整 v2 冷确认、C/D/E 功能门、两个范数内核、两种导出器及研究风险账本均已完成各自已声明的验收，不再列为未实现。产品接线、真实数据与许可来源、任务收益和元改进是剩余的不同层级，不能由这些功能通过自动推出全部 blocker 闭合。[S6][S25–S28][S30][S31]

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

[S23] [七类细胞 HIA 工作计划 v3](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/df4a611e56b451c4eae3f0afb4c0255660bfd6ec/research/seven_cell_audit_20261219/SEVEN_LINEAGE_HIA_WORKPLAN_V3_ZH.md)，列出七类独立工作包、共享表示变更的依赖闭包、第三可塑点的对照要求与分阶段验收。

[S24] [HIA 跨仓整合进度 Library v4](https://chatgpt.com/library?file_id=libfile_fde3_f-8dc27de721c88191bd4e15f8100b6339_8da960a3c0b48191a74898256d846263&account_id=personal)。本轮的 `upstream-hia-context-v4.json` 分别记录该报告及配套 JSON v6 的读取范围、四个独立回读 ref 和固定 MEM 资格边界，没有复跑其跨仓原门。

[S25] D 主线 [e833fb60650dc4c79dd7c9b68e11ccc27fa62494](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e833fb60650dc4c79dd7c9b68e11ccc27fa62494)，[完整协议与资格范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-infer-worker-host/NEURON_FEATURE_GRANT_V2.md)。原发布与九文件远端回读分别保留于 `feature-acquisition-v2-publication-receipt.json`、`feature-acquisition-v2-remote-readback.json`；CI 状态取当次 `seven-cell-ci-observation-d-latest.json`。完整原件：[Hepta_Feature_Acquisition_V2_Evidence_20261219.tar.xz](https://chatgpt.com/library?file_id=libfile_fde3_f-fe08f275bec081919bb980e7fd023f37_8da960a3c0b48191a74898256d846263&account_id=personal)，Library v0，233,432 字节。

[S26] 两个新 HIA 范数内核：[a63bcbae70b1b1e6bfcf40ac25dd4c97f961369d 下的合同、源码与复现说明](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a63bcbae70b1b1e6bfcf40ac25dd4c97f961369d/research/seven_cell_audit_20261219/hia_gate_numeric_norm)。原 BUILD/CHECK SHA-256 分别为 `2a8a30801c357b3cf53c77174505c2926d7372d691e552d66e3c0e369537cad5`、`e1689eca3847ce9ca1cb010b8782c0baf09ba30e772a4acdd3a102d2edbf3709`；仓库结果是明确的发布摘要。完整原件：[Hepta_HIA_MEM_Norm_Qualification_Evidence_20261219.tar.xz](https://chatgpt.com/library?file_id=libfile_fde3_f-3effc07bc2fc81918932df1c2b486341_8da960a3c0b48191a74898256d846263&account_id=personal)，Library v0，175,692 字节。

[S27] Identity exporter：[7d81172b5c2e718a8ba7e945abcc99e4272ee4f5 的证明、冻结、实现及完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7d81172b5c2e718a8ba7e945abcc99e4272ee4f5/research/seven_cell_audit_20261219/affine_export)。原 RESULT SHA-256 `7a1e0df6fbc68ffd51bf16117922ff16f39e3ba1dce1ce6a144d8f18853a3e72`，source freeze `cc0e4500a7a491c23bd311da618649290799ab11827baac3b520ed6d1b4ae53e`。完整原件：[Hepta_Affine_Identity_Export_Evidence_20261219.tar.xz](https://chatgpt.com/library?file_id=libfile_fde3_f-19d9daf30f548191a7ba72772ba81ed9_8da960a3c0b48191a74898256d846263&account_id=personal)，Library v0，192,468 字节。

[S28] 研究风险账本：[aa218b199ff07ab1327b0d919cbdb242716eb8ce 的六个源码/结果文件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/aa218b199ff07ab1327b0d919cbdb242716eb8ce/research/seven_cell_audit_20261219/eval_risk_ledger)。14 行 `RESULT_V1.jsonl` 可无损重构原结果，原 SHA-256 `a3b9c6673d8e9ebb745b37f8159c90b71f9ebe4acec3215bbb57640e0863d70c`。完整原件：[Hepta_Evaluation_Risk_Ledger_Evidence_20261219.tar.xz](https://chatgpt.com/library?file_id=libfile_fde3_f-30367a49a83c81919bcd95f73a3642d4_8da960a3c0b48191a74898256d846263&account_id=personal)，Library v0，26,428 字节，SHA-256 `47ad16b1c81c485bef6665edf3b9ea7dd98e90dac87f1a97ea507a6af3d9009f`。

[S29] D 后固定源码的 ordinary 映射已逐字发布为 [ORDINARY_CALLER_MAP_V1_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/df4a611e56b451c4eae3f0afb4c0255660bfd6ec/research/seven_cell_audit_20261219/ORDINARY_CALLER_MAP_V1_ZH.md)，保留 e833 历史快照的 69 行，SHA-256 `581894b00a3cbf32103b43c04a2bcfc728e4c91466f4ca6d7d82d04fb23457a9`；其源包括 [Agentd runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-agentd/src/runtime.rs)、[普通 control](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-infer-core/src/durable_control.rs)及 [D acquisition](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-infer-worker-host/src/final_use_feature_grant_v2.rs)。映射不冒称部署观察。

[S30] 列缩放 exporter：[348e337f1f03db9daa5d67dc9f6e19f0331b0fe2 的冻结源码、12 行无损结果与复现说明](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/research/seven_cell_audit_20261219/affine_column_export)。原 RESULT SHA-256 `03d5e6e9ab55f5b49e979ca9c4ed3d7d3b99afd371a29ac548e0759b167ca7c0`，source freeze `b10ec13dfac073748fe8c79bf25c056c434ca619c66111130d6d86630a1b29b4`；原逐行数据、工件、独立审查与首次日志完整保留。发布分两批 559/795 行，八个远端文件逐字回读匹配。完整原件：[Hepta_Affine_Column_Export_Evidence_20261219.tar.xz](https://chatgpt.com/library?file_id=libfile_fde3_f-c558456613cc8191ab38b1e65c38b6dc_8da960a3c0b48191a74898256d846263&account_id=personal)，Library v0，141,972 字节，SHA-256 `735ce35b12161becf109db63673b28b302e1b29f8b9c4e689bc11d9891b8d3ed`。只读归档检查的首次字段解析错误与后续同包通过回执均保留。

[S31] E 异步 host 原件位于本轮 `sequence-reader-host-v2/evidence-v1/`：`test-v1.json` SHA-256 `4e0fa00d2778f770e0e97a9a5a5442b2810d0e062b799ea5cc17c0c2f84faa49`，原 log `7654029d0e448e4ef429dbe408f75740634d72666248da952d62b785c02250a5`，`final-v1.json` `eb212ebceaf7ef5cf18f0cc52c95cf5843b87e4886c90bd34b83226d5b38c069`。实际测试 executable 为 1,292,579,280 字节、SHA-256 `ed78475ecd86db9877987ee53bf6b8133ccc04ebb876458ae8ffa83658a767f7`。固定源码及合同见 [main a7c6c37848ffaddba8f4addd808c4a97945b3975](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a7c6c37848ffaddba8f4addd808c4a97945b3975/codex-rs/hepta-infer-worker-host/SEQUENCE_READER_HOST_V2.md)；原发布/回读回执确认最终 tree 与受测 tree 相同。完整已发布原件：[Hepta_Sequence_Reader_Host_V2_Published_20261219.tar.gz](https://chatgpt.com/library?file_id=libfile_fde3_f-1c79411d66c08191bee1d86df2ca4f89_8da960a3c0b48191a74898256d846263&account_id=personal)，Library v0，473,975 字节，SHA-256 `16874cc0048fd29acb9c193556683687c136fb2f069eb89ee6282ed2ee88a525`。E workflow 状态取本轮 `seven-cell-ci-observation-e.json` 的当次尝试与首屏观察。

## 正式研究来源

[R1] Cone, Clopath, Costa. *Theoretical frameworks for credit assignment via behavioral timescale synaptic plasticity*. Nature Communications, 2026-11-14. https://www.nature.com/articles/s41467-026-79000-y

[R2] Rossbroich, Zenke. *Encoding local error signals by breaking the balance of excitation and inhibition*. Nature Communications, 2026-12-08. https://www.nature.com/articles/s41467-026-79423-7 。默认最优反馈及完整前向权重的限定见[原文 PDF 第 4 页](https://www.nature.com/articles/s41467-026-79423-7_reference.pdf#page=4)。

[R3] Perks et al. *Connectome analysis of a cerebellum-like circuit for sensory prediction*. Nature, 2026-09-02. https://www.nature.com/articles/s41586-026-10690-6

[R4] Bowler et al. *Structured experience shapes strategy learning and neural dynamics in the medial entorhinal cortex*. Nature Neuroscience 29, 2552–2565, 2026. https://www.nature.com/articles/s41593-026-02409-7

[R5] Rosseau, Müller, Nowe. *Preserving Plasticity in Continual Learning via Dynamical Isometry*. ICML 2026, PMLR 306. https://proceedings.mlr.press/v306/rosseau26a.html

[R6] Zhao et al. *Large Language Model Agents Are Not Always Faithful Self-Evolvers*. ICML 2026, PMLR 306:162243–162268. https://proceedings.mlr.press/v306/zhao26aw.html

[R7] Vock, Meisel. *Critical dynamics governs deep learning, enhancing performance, enabling continual learning and mitigating model collapse*. Nature Communications, 2026-12-18. https://doi.org/10.1038/s41467-026-79645-9 。其最大输入输出奇异值指标没有给出完整谱保证；过强的调节亦可能损害所测任务表现。这里的状态 Jacobian 诊断不是 CritL 复现。

