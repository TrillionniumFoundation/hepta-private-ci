# 七谱系的 HIA 实施与研究验收计划

日期：2026-12-20，America/New_York。本文把系统愿景转为按依赖实施的工作；“计划”不代表相应能力已部署。代码事实、实验和完整来源见 [SYSTEM_AUDIT_AND_NEXT_PLAN_ZH.md](SYSTEM_AUDIT_AND_NEXT_PLAN_ZH.md)。

## 1. 统一干细胞合同

采用一个公共合同、两类计算模板、七个初始功能谱系。实例数由任务和预算确定，不把七谱系、内核数量、模型数量或生物细胞分类混为一谈。

公共合同至少绑定 cell 身份、输入/输出 schema、kernel 版本、私有状态与时钟、可塑参数 mask、优化器历史、数据来源、资源预算及原请求恢复方式。模板 A 为共享 encoder 加私有 adapter/head；模板 B 为私有时间状态核加读出。确定性验证和工具适配也遵守合同，可塑参数为空时无需强行使用神经网络。

公共表征一次驻留，按 kernel 和版本批处理活跃实例。分化先改变端口、时间尺度、私有参数和学习规则，再根据同预算证据选择计算核。基础 encoder 必须接受表示充分性比较：任务相关信息若在 encoder 中合并，后续增加 head 或实例不能自动恢复。

## 2. 七谱系分工

### PERC：可追溯的多模态表征

当前七细胞 closure 主要消费 identity/shared feature，产品已有 SharedEncoderOwnerV1 一类接口。研究重点应从“统一向量接口”推进到输入内容确实可辨、模态缺失和时间对齐确实可解释。

第一实施切片固定一种实际可运行的 encoder，保留原始输入到特征的版本关系。HIA 负责有明确形状和量化合同的投影、低秩 adapter、归一化与缺失模态掩码；大模型 encoder 在得到等价性与成本证据前沿已运行后端调用。第二切片加入音频或视觉，分别测输入增益，避免把额外模型调用归因为 cell 架构。

验收使用相同输入和标签，比较冻结共享 encoder、共享 encoder 加私有 adapter、独立小 encoder。报告任务误差、最差模态、峰值和常驻内存、编码次数、端到端延迟。共享参数更新由单一权重 owner 聚合，不能让多个 cell 对同一权重各自采用更新。

### MEM：快经历记忆与慢语义巩固

当前有 affine/ridge/readout 学习及真实工件链，尚不能由此认定已经获得长期 episodic 记忆。MEM 需要同时保留具体事件及其来源、可更新的概括与明确的遗忘规则。

首个 HIA 切片复用已验证的线性/低秩读出与 Q12 数值边界；检索产生已绑定内容的有限候选集。之后引入 replay 调度和慢巩固，分别保存检索、重构及权重更新的成本。知识修订应形成新版本，并使后续 run 明确消费该版本；原 run 保持其选定的完整表。

任务包括跨会话事实修订、冲突经历、部分线索回忆和长间隔重访。比较检索本身、检索加 replay、检索加慢巩固；报告错误回忆、具体事件保真、泛化概括、旧任务保持和存储成本。压缩 RAG 研究是机制假设来源，不能代替这些系统实验。

### PRED：以需要时间结构的任务决定内核

当前 GRU 存在真实 BPTT/Adam；二维 HIA 时间前向、VJP 与固定共享 drive 学习已有有限数值资格。正式线性任务中 PRED 仍未提供净收益，事后删除其分量甚至改善已观察面板，因此不能直接扩大实例数量。

下一轮保留已有线性族为回归对照，另冻结隐藏状态、非线性观测和不规则采样三类生成任务。先比较线性时间模型、GRU、对角/二维稳定核；各模型获得相同可用信息，调参与训练、校准成本分别计量。提前冻结候选和选择规则，再打开新的确认种子。

HIA 开发按读出更新→共享 drive 更新→核参数/多参数梯度累加推进。每一步同时处理状态、时钟、优化器和量化版本。将二维核接入产品时，需要真实 runner、原生调用回读和 journal 状态；独立 native 程序通过不等于这条接线完成。

### CTRL：联合目标下的决策与计算分配

现有 closure 的控制主要为 numeric/dot，产品另有 policy、预算和 owner。CTRL 应统一动作收益、计算消耗和长期状态对后续价值的影响，并把目标参数写入版本化实验协议。

第一切片采用可解析或小规模可枚举任务，验证同一 NDU 目标下 value、路由与停止规则；HIA 实现有界价值读出、路由评分和有限候选选择。再扩展到真实多步工具流程，完整记录调用、等待、失败恢复和评价成本。

比较固定策略、固定 agent、固定 cell 路由与可学习路由。局部信用正确并不保证同时更新改善全局目标；已给出的严格凸反例证明这一点。共享坐标先聚合、无共享坐标仍需核对交叉曲率和陈旧状态。只有目标、数据、时钟与控制实现一致时，才能使用联合下降推导。

### VERIFY：有外部判据的独立评价

当前 RuleVerifier 与 typed 校验能检查既有输入和行为条件；任务成功评价仍需要来自环境的可判真结果。VERIFY 的确定性检查、学习式误差估计和最终采用判断应使用明确的输入与输出，分别记录错误。

HIA 可实现有界评分、置信校准、有限数值关系和资源核对。代码任务使用真实测试与可执行行为，知识任务使用预先固定且未参与候选选择的材料，工具任务使用实际回读结果。候选生成器不能以自己的文本结论替代外部结果。

报告误接受、误拒绝、校准误差及评价成本；按任务族保存失败例和分布变化。单条候选通过之后，仍需明确将评价结果送入哪个已有 selection/adoption 消费者。

### ACT：完成一个真实可回读的环境流程

七细胞 closure 的 external_effects=0；产品已有工具执行主干。ACT 的首个交付应是一个有实际状态变化、可查询结果的受授权流程，例如在隔离项目中修改代码并调用既有测试入口。

HIA 负责 typed 参数、状态转换和结果处理，继续复用现有工具 owner、请求标识及回读接口。一个原请求对应一个实际执行与可追踪结果；重开时依据原记录恢复。成功、失败、未知三类结果分别反馈给 MEM、PRED、CTRL 和 LEARN。

验收既看任务是否完成，也看中断前后结果是否一致、反馈何时可见、重复请求如何处理。先完成一个端到端工作流，再增加动作类别，避免七个模块各自通过但没有共同任务。

### LEARN：完成可采用、可在下一 run 使用的局部改进

固定研究分支已有真实 ridge/readout learner、A2 单坐标 temporal-credit 候选、A3 当前来源接纳及 A4b 受控持久 attempt/冷恢复；统一七 crate 门禁已完成 774 项与独立 cold 1 项。下一最小切片是从原 Completed 交接 native head 并绑定独立评价输入，然后沿研究分支既有工件消费者推进发布、选择、授权采用和下一 run 固定版本表。生产数据/轨迹权限仍需真实来源接线；组合测试没有把这条完整采用链变成已完成。

下一项 HIA 工作将已资格 VJP、梯度累加和有界更新接入同一学习 profile，同时保留模型参数、优化器、成本和旧任务评价。局部向量信用应依据真实轨迹和 eligibility 逐组计算，不能只给所有 cell 广播同一标量后假定一致。

长期比较包括普通 L2、replay、慢稳定化、同稀疏度随机对照及必要的优化器状态调整。先证明未来任务收益，再验证结构更新；改进器 M 的修改需要在新任务族上与原 M 比较后续学习效率，完整计入搜索失败和评价成本。

## 3. 实施顺序与明确完成判据

| 阶段 | 交付 | 完成判据 |
|---|---|---|
| I：组合功能已完成 | 多 cell 执行器与 typed temporal 持久记录同源组合 | 原仓工具链下 774 项与独立 cold 1 项通过；测试原源码与最终格式化差异分别保留，尚非同一次任务中的训练采用闭环 |
| II | 独立评价、候选工件、已有采用与下一 run | 选定的新权重确实改变后续真实任务输出，正在执行的旧 run 继续使用旧表 |
| III | 第二种可恢复私有内核 | 同一 runner 实际消费两类 kernel/state，状态/时钟/优化器版本及旧请求解释可核对 |
| IV | 七谱系共同完成真实任务 | 相同基础模型和预算下与固定 agent、固定 cell 组织逐层比较收益 |
| V | 分化、split/merge 与路由学习 | 当前函数、未来优化轨迹及在途请求迁移分别验证；结构收益超过迁移和评价成本 |
| VI | 多代改进器比较 | M′ 在未参与搜索的新任务族上提高后续改进效率，重复多代且计入全部成本 |

阶段 II 的消费者定位固定于研究提交 98035e9，见 [SOURCE_TO_ADOPTION_GAPS_ZH.md](SOURCE_TO_ADOPTION_GAPS_ZH.md)。先补 temporal 完成记录到 native head 的明确交接，保留不同 payload digest 与同一 semantic head，再绑定独立评价输入；已有 ridge-fit held-out helper 不可伪造 fit 复用。main 7e6060e 的 tabular/shared-terminal 链与研究分支 dense-head 链分别登记。最终验收要求新 run 的真实消费与任务效果，增加字段或产生候选文件本身不完成该阶段。

分化时保存当前输出与保持后续学习轨迹是两个不同验收。凸加权复制可保持当前加性贡献；SGD 的步长、Adam 的历史矩与 epsilon、正则项分配需要按推导变换。见 [CELL_DIFFERENTIATION_AND_OPTIMIZER_ZH.md](CELL_DIFFERENTIATION_AND_OPTIMIZER_ZH.md)。组织切换同时冻结其版本表，旧 run 继续原表；新 run 只有在采用完成后取得新表。

## 4. 新任务实验协议

一个比较矩阵按固定基础模型与信息权限逐层增加能力：固定 agent、固定 cell 组织、局部学习、可学习路由、可变组织、改进器更新。每层明确唯一变化、模型/状态参数、唯一观测数、训练与搜索预算、采用规则和未来确认集。既有确认面板已被查看，新增假设使用新确认数据；原线性结果持续保留。

主指标应由目标任务决定，同时报告质量、旧任务保持、总调用、有效训练/搜索时间、峰值/常驻内存和环境动作成本。速度比较在同一硬件、批量、精度和输入上测端到端分布；本轮 ctypes 小核时间不能充当完整系统速度结论。

## 5. 研究依据

- [Continuous cell-type diversification in mouse visual cortex development, Nature (2025)](https://www.nature.com/articles/s41586-025-09644-1)：类型和分化方向。
- [The neuronal circuit architecture of mouse brains, Nature (2026)](https://www.nature.com/articles/s41586-026-11381-y)：类型与回路组织。
- [Vectorized instructive signals in cortical dendrites, Nature (2026)](https://www.nature.com/articles/s41586-026-10190-7)：局部教学向量的实验动机。
- [Intrinsic stabilization of synaptic plasticity improves learning and robustness in artificial neural networks, Nature Communications (2026)](https://www.nature.com/articles/s41467-026-70920-3)：慢稳定化及对照设计。
- [Hippocampo-neocortical interaction as compressive retrieval-augmented generation, Nature Communications (2026)](https://www.nature.com/articles/s41467-026-74357-6)：快速经历与慢巩固的计算模型。
- [Dendritic computation bridges neuroscience and foundation models, Nature Communications (2026)](https://www.nature.com/articles/s41467-026-77929-8)：局部结构与计算实现。
- [Loss of plasticity in deep continual learning, Nature (2024)](https://www.nature.com/articles/s41586-024-07711-7)：长期可塑性的必要检验。
- [Darwin Gödel Machine, ICLR (2026)](https://openreview.net/pdf?id=pUpzQZTvGY)：代码改进器的已有相关工作。

上述研究为机制选择提供依据；Hepta 的能力按各阶段的实际任务和执行记录验收。
