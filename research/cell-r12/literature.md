# 七类 Hepta Cell 的神经科学机制证据与可检验方案

检索截止：2026-12-13（America/New_York）。本文件是原始文献研究与工程建议，不代表下述能力已在 Hepta 仓库中实现。论文中的实证、计算模型与本文件的工程类比必须分别看待。

## 核心判断

七类保留为功能分工：PerceptionEncoding、MemoryAssociation、PredictionSimulation、DecisionCoordination、ActionGeneration、VerificationMetacognition、LearningDevelopment。抑制、调质、胶质启发的慢状态和稳态可塑性作为横跨功能的机制，不用另造七种生物名称取代现有角色。没有生物证据支持恰好七类，也没有上述机制必然产生 RSI、全面优于现有 agent 或全面替代 BP 的证明。

## 十项原始研究

### 1. 类型、状态、拓扑共同决定功能

Shainer et al., *Transcriptomic neuron types vary topographically in function and morphology*, Nature，2025-02-12。

- 原文：https://www.nature.com/articles/s41586-024-08518-2
- 全文：https://pmc.ncbi.nlm.nih.gov/articles/PMC11864986/
- 实证：斑马鱼视顶盖中，转录相似神经元可具有不同形态、连接与视觉响应，位置可细分同一转录类型内部功能。
- 工程推论：CellGenome/配置、运行状态、circuit位置与角色应分别建模。干细胞按端口、时间尺度、可塑性与连接约束分化。
- 限制：不能由生物细胞类型数推出软件角色数。
- 实验：固定总容量，比较固定七角色与角色内可分化/重连；打乱 circuit 位置作为控制。

### 2. 功能依赖连接

Ding et al., *Functional connectomics reveals general wiring rule in mouse visual cortex*, Nature，2025-04-09。

- 原文：https://www.nature.com/articles/s41586-025-08840-3
- 作者代码：https://github.com/cajal/microns-funconn-2025
- 实证：MICrONS支持跨层和跨区的like-to-like连接；训练循环网络显示相关规律，破坏功能相似连接比随机断边更影响任务。
- 工程推论：路由依据任务条件下响应相似性、互补性与通信成本；角色匹配只过滤候选。
- 限制：简单余弦建图不等于完整脑连接机制，相关性不保证 agent 收益。
- 实验：同边数/带宽比较随机、固定角色、功能相似路由，并作定向与随机断边消融。

### 3. 细胞特异教学信号

Francioni et al., *Vectorized instructive signals in cortical dendrites*, Nature，2026-02-25。

- 原文：https://www.nature.com/articles/s41586-026-10190-7
- 实证：小鼠BCI中树突教学相关信号随单神经元因果作用改变符号；干预相关信号破坏学习。
- 工程推论：数据与教学使用不同端口；每cell接收有归属的credit_i，全局NDU增量不能直接复制给所有cell。
- 限制：作者明确瞬时控制信号与导致权重变化的教学信号仍需区分；不证明大脑就是BP或可直接扩展LLM。
- 实验：细胞特异、全局标量、细胞间置换反馈三组对照，设置两个因果贡献相反的cell。

### 4. 兴奋/抑制平衡控制可塑性

Rossbroich & Zenke, *Encoding local error signals by breaking the balance of excitation and inhibition*, Nature Communications，2026-12-08，early access。

- 原文：https://www.nature.com/articles/s41467-026-79423-7
- 作者说明：https://zenkelab.org/2026/12/new-paper-in-nature-communications-encoding-local-error-signals-by-breaking-the-balance-of-excitation-and-inhibition/
- 作者代码：https://github.com/fmi-basel/balance-controlled-plasticity
- 计算研究：针对抑制神经元的反馈暂时扰动E/I平衡形成局部教学信号，模型处理轨迹和分类任务。
- 工程推论：activity_homeostasis与learning_imbalance分别建模，不能把所有负反馈压成同一个标量。
- 限制：主要是模型证据，不证明一般智能任务优于BP。作者代码MIT许可；全量部分图需要GPU和多天，预计算下载仍标LINK TBD。
- 实验：只稳态、只教学、两者组合；固定预算报告误差、发散率与开销。

### 5. gBTSP与深度/循环限制

Cone, Clopath & Costa, *Theoretical frameworks for credit assignment via behavioral timescale synaptic plasticity*, Nature Communications，2026-11-14，early access。

- 原文：https://www.nature.com/articles/s41467-026-79000-y
- 已核对全文：https://www.nature.com/articles/s41467-026-79000-y_reference.pdf
- 计算研究：秒级输入痕迹与plateau教学事件组合，用于监督/无监督、前馈/循环任务。
- 工程推论：eligibility_trace、plateau_event、时间核与有界更新是独立HIA原语。
- 限制：即使最优信用分配，深/循环网络仍不能直接保留单cell few-shot速度，存在爆炸/消失项。
- 实验：延迟长度、网络深度与循环增益扫描，对照常规梯度和简单eligibility。
- 因果约束：原公式的核覆盖plateau前后输入；在线实现必须延后结算或通过pre-trace与plateau-trace在未来事件到达后更新，不能提前读取未来轨迹。

### 6. 不确定性驱动的持续学习与遗忘

Bonnet et al., *Bayesian continual learning and forgetting in neural networks*, Nature Communications，2025-10-30。

- 原文：https://www.nature.com/articles/s41467-025-64601-w
- 作者代码：https://github.com/kellian-cottart/mesu-pmnist
- 计算研究：MESU使用参数不确定性及有界记忆目标协调学习/遗忘，不依赖任务边界，验证包括连续pMNIST、CIFAR-100与OOD。
- 工程推论：cell维护参数重要性/不确定性及可塑性恢复机制，而不只是固定学习率。
- 限制：不是无梯度、永不遗忘或必然更低墙钟成本；后验采样有开销。
- 实验：稳定任务→突变→恢复旧任务，去除遗忘项、去除不确定性、锁死重要权重分别消融。

### 7. 低位宽主动持续学习

Cottart et al., *Active Continual Learning with Metaplastic Binary Bayesian Neural Networks*, ICML 2026。

- 官方论文集：https://proceedings.mlr.press/v306/cottart26a.html
- 作者代码：https://github.com/kellian-cottart/active-continual-learning-bayesianbinn
- 计算研究：BiMU防止Bernoulli后验饱和，结合有界记忆目标与不确定性主动查询；测试1000-task pMNIST及OpenLORIS。
- 工程推论：低位宽cell应决定何时值得请求标签/更新，把预算节省计入NDU。
- 限制：最多32倍是特定OpenLORIS条件下标签/更新节省，不是普遍墙钟加速，仍使用BP。
- 实验：固定标签数、更新次数、墙钟预算分别报告，不互换指标。

### 8. 胶质启发的慢痕迹与选择性巩固

Dewa et al., *The astrocytic ensemble acts as a multiday trace to stabilize memory*, Nature，2025-10-15。

- 原文：https://www.nature.com/articles/s41586-025-09619-2
- 全文：https://pmc.ncbi.nlm.nih.gov/articles/PMC12675280/
- 实证：小鼠经验后的慢性星形胶质状态变化与之后去甲肾上腺素响应参与记忆稳定，形成跨日资格痕迹。
- 工程推论：首次出现登记候选，重复且可信经历再巩固，作为记忆/学习/验证共用机制。
- 限制：软件缓存更名不等于机制复现；软件时间尺度无需照搬生物日尺度。
- 实验：同存储量比较即时写入、单指数痕迹、两阶段巩固，区分重复噪声、重复真证据、矛盾证据。

### 9. 不同端口/部位的结构可塑性

Klimmt et al., *Learning reorganizes dendritic and stabilizes axon initial segment inhibitory synapses in CA1 pyramidal neurons*, Nature Communications，2026-09-14。

- 原文：https://www.nature.com/articles/s41467-026-77800-w
- 更正：https://www.nature.com/articles/s41467-026-78865-3
- 实证：小鼠CA1的学习伴随树突抑制连接重组与轴突起始段抑制连接稳定。
- 工程推论：输入选择、内部状态门控、最终动作门控采用不同重连速度和约束。
- 限制：不支持所有边统一增删策略或脑区机制直接移植。
- 实验：统一重连与按端口类型重连，分别扰动感知边与动作门控边。
- 2026-11-26更正仅涉及作者姓名拼写，已核对，非结果更正。

### 10. 局部回放与并行记忆系统

Thompson et al., *Replay of procedural memory is independent of the hippocampus*, Nature Neuroscience，2026-07-23。

- 原文：https://www.nature.com/articles/s41593-026-02362-5
- 实证：小鼠程序性任务的背侧纹状体回放在双侧海马损伤后仍存在，内容预测随后表现。
- 工程推论：动作和预测cell拥有局部经验与回放，以共同预算/证据协议协调，不必强制中心记忆统管。
- 限制：尚需选择性扰动纹状体replay闭合因果证据；不证明完全去中心化或无需协调。
- 实验：同缓存/采样/通信成本比较中心、局部和混合回放，单独中断局部回放。

## 七类的研究接口

|角色|状态与端口|首要区分实验|
|---|---|---|
|PerceptionEncoding|观测、缺失掩码、编码不确定性、功能响应摘要、教学反馈|固定/在线编码、随机/功能连接、分布偏移|
|MemoryAssociation|快慢痕迹、来源、冲突、巩固阶段、分离查询和写入|即时/延迟巩固、重复证据/噪声、遗忘曲线|
|PredictionSimulation|信念、预测分布、条件动作、预测误差、局部信用|真实干预预测、闭环误差、校准|
|DecisionCoordination|动作候选、NDU、风险、计算通信预算、信用归属|全局/局部信用、同预算成功率和尾部失败|
|ActionGeneration|状态条件策略、动作前置条件、结果、动作门控|局部回放消融、输入扰动、真实效果|
|VerificationMetacognition|外部证据、错误类型、置信度、回滚原因|冻结盲评、错误接受率、评价不可随候选变化|
|LearningDevelopment|更新提案、不确定性、资格痕迹、谱系、分化回收|容量匹配1/3/7/14类、固定/动态分化、去元学习|

## 干细胞抽象与可证明局部性质

建议将细胞定义为(id,lineage,role,config,parameters,fast_state,slow_state,eligibility,typed_ports,capabilities,budgets,version)。可继承配置、可学习参数、一次任务状态与外部评价证据应分离。七类是初始工程接口，不是生物学唯一答案。

可用的简单有界更新（本研究推导，并非宣称复现某论文）：

    w[k+1] = (1-a[k]*lambda)*w[k] + a[k]*e[k]
    0 <= a[k]*lambda <= 1, abs(e[k]) <= E, lambda > 0

由三角不等式与凸组合得 abs(w[k]) <= max(abs(w[0]), E/lambda)。该结论只保证本标量规则有界，不保证网络稳定、任务改善或RSI。带符号reward不应直接当作a[k]，须将非负步长与有符号信用分离或采用显式投影。

HIA实现需验证时间因果、episode reset、重复事件幂等、非有限值拒绝、参数/状态/预算一致回滚以及局部信用来源。原语通过不等于运行时已调用，端到端必须另验。

## RSI验收分层

1. 适应：固定学习程序在新数据上改善。
2. 自修改：依据自身失败修改学习规则/结构/工具策略，并通过独立评价。
3. 递归改善：下一代在固定预算未见任务上更有效生成/筛选下一轮改进，多代保持，优于关闭自修改与固定结构基线。

相关可比系统：DGM https://arxiv.org/abs/2505.22954 ；AlphaEvolve https://deepmind.google/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/ 。二者提供自修改/候选生成加外部评价闭环的比较对象，不支持Hepta提前声称全面超越。

下一步报告必须同时包括任务成功率与不确定区间、学习速度、遗忘、新任务可塑性、错误接受/回滚率、通信/存储/推理/更新成本。分化收益须排除仅由额外参数或更多搜索产生的收益。
