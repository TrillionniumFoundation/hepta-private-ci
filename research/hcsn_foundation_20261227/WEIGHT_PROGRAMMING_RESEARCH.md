# HCSN 基座的直接权重编程：研究依据、构造协议与独立验证

审阅日期：2026-12-27（America/New_York）  
用途：Hepta Neuron / Hepta Cell 基座架构决策与实现。  
文献范围：已读取的原始论文、正式会议页面及作者代码；包含 2026 年 11—12 月新工作。  
状态：研究与实验协议。本文不报告尚未执行的模型评估，也不将参数文件生成视为能力验证。

## 1. 研究结论

本项目最适合采用明确的知识、算法和动力学规格直接构造 HCSN 权重，再通过独立输入与组合任务检验所得能力。结构化端口让每个权重块都有可说明的作用，使编辑目标、保护对象、冲突和可用容量能够被直接检查。

这种路线可以把状态保持、事件处理、概率更新、关系计算、效用控制以及细胞分化协议作为最初的基座能力。对每项能力，需要给出结构化输入的含义、网络中的计算位置和独立于构造器的成功条件。自然语言、声音、图像等输入所需的语义表示是另一个必须实际验证的部分；把这些输入映射为固定 ID 不会自动解决语义建模。

现有研究支持直接构造小型算法网络，以及对已有网络进行局部机制修复和能力安装。此次检索没有发现从零直接填写 0.1B、0.5B、1B 全部权重、继而获得广泛通用语义能力的已核实实例。这个结论描述当前检索证据，不是关于该研究方向不可能性的定理。项目应继续实际构造和测试，并把最终能力陈述限定在测得的输入和任务范围。

## 2. 正式发表的相关工作

下表中的“项目判断”是对 HCSN 的设计推论，不是原论文已经验证的结论。

| 工作 | 已核验的原始发现 | 项目判断 |
| --- | --- | --- |
| ROME，NeurIPS 2022 [R1] | 将已有 Transformer 中的事实关联表示为局部可编辑计算，使用秩一更新。 | 为明确 key–value 端口提供参考；已有模型的语义表示不能从方法名称推导出来。 |
| MEMIT，ICLR 2023 [R2] | 将批量关联更新分配到多个 MLP 层。 | HCSN 可借鉴模块化批量写入；跨模块行为仍需重新验证。 |
| EMMET，Findings EMNLP 2024 [R3] | 将 ROME 与 MEMIT 放到共同的保留／记忆目标下，并构造批量等式约束更新。 | 适合明确定义编码后的结构化约束；要检查可解性及病态程度。 |
| AlphaEdit，ICLR 2025 [R4] | 通过受保护知识键的零空间约束更新，以减少编辑干扰。 | 保留对象应当是具体的端口与输入子空间；有限锚点不等于全任务保护。 |
| AnyEdit，ICML 2025 [R5] | 通过分块顺序编辑扩展长篇知识写入。 | 程序、轨迹和因果结构适合分成有关系的槽位，不能只考察单槽位回忆。 |
| ENCORE / Better Regularization，Findings EMNLP 2025 [R6] | 将退化关联到内部激活过度优化及被编辑矩阵的范数增长，并研究相应正则。 | 更新范数、算子尺度及旧能力保持率应成为编辑记录的一部分。 |
| EvoEdit，Findings ACL 2026 [R7] | 在顺序编辑中更新零空间对齐，使先前编辑进入保护机制。 | 适合作为分化后持续编辑的参考，同时追踪剩余可编辑秩。 |
| CrispEdit，ICML 2026 [R8] | 将能力保持写成约束，并利用低曲率投影、K-FAC 和矩阵自由计算。 | 应保护可测任务能力；不能只把中间层一致性当作端到端能力保持。 |
| RLSEdit，IJCAI 2026 [R9] | 对累计键值残差加入原参数与锚点映射正则，用 Woodbury 递推求解。 | 可以作为另列的 CPU 在线拟合实验；它不等于纯粹逐条知识直写。 |
| Tracr，NeurIPS 2023 [R10] | 将人可读程序编译成网络权重，并演示频数、排序、括号等程序。 | 为“程序规格→有含义的权重→可验证执行”提供直接工程先例；HCSN 无需照搬其网络形式。 |

## 3. 2026 年近期直接权重编程研究

本节均引用作者材料；截至审阅日期，所核验页面将其呈现为作者报告或预印本。它们与第二节正式会议论文分开列示。

### 3.1 Sparks of Weight-Space Programming [R11]

作者报告包含从零编写小型游戏网络及编辑已有语言模型两种设置。前者在给定规则和输入输出布局后直接构造权重；后者分析现有权重和前向行为。对项目最有用的启示是：明确规格可以被翻译为可执行网络，故障修复也可能作用于少量参数。两类结果分别需要不同的证据。

### 3.2 WeightCode [R12]

该工作把可重跑的权重程序作为产物：程序测量目标网络，再在其坐标中构造修改。协议允许某些无标签闭式计算，排除基于输出目标的梯度、有限差分优化以及标签目标求解。对项目的启示是保留构造程序和来源，不只交付一次数值差分。

### 3.3 CoreTab [R13]

该工作直接设计稀疏 ReLU 表格预测器。协议允许选定统计量为指定权重赋值，同时禁止自动搜索、拟合器和闭式模型拟合。它提供了比“没有反向传播”更严格的定义。项目必须明确采用哪一种协议，不能把不同限制下的结果混合比较。

### 3.4 WSP 的独立扩展评估 [R14]

该工作在已有模型上考察不同任务和编辑轨迹，显示成功与保留原权重两种结果均会出现。它强调对最终留出集独立评估。项目应报告所有指定任务与所有构造版本的结果，而不是仅选择最有利的一项。

## 4. 本项目的权重来源协议

用户要求直接根据知识编写权重，并将 GPU 留作测试。因此主实验采用可解释的直接构造协议；含拟合步骤的实验必须单独命名和记录。

| 来源 | 主实验处理 | 每块权重必须记录的内容 |
| --- | --- | --- |
| 算法、逻辑、解析动力学公式 | 允许 | 规格 ID、公式、变量含义、参数域、精度 |
| 设计者选择的时间常数、阈值、路由 | 允许 | 选择依据、适用域、敏感性结果 |
| 明示知识表到关联权重的确定性编译 | 允许 | 知识来源、编码、冲突和版本规则 |
| 求解明示精确约束 | 明示算法和约束来源 | 秩、条件数、可行性和残差；不得混淆样本拟合 |
| 从带标签轨迹做岭回归或 RLS | 单列实验 | 数据来源、拟合目标、留出方案、CPU 成本 |
| 隐状态 Adam、反向传播、有限差分优化 | 主实验禁用 | 任何使用必须单独标识 |
| 大规模重复填充或随机未使用张量 | 不计为新增能力 | 实际访问路径、独立自由度、非零数和作用 |

官方 AlphaEdit 的 `compute_z.py` 包含 Adam 及 `loss.backward()` [R15]。这直接说明参数更新的闭式形式不能代表整个编辑流程都无梯度。若借用此类算法，必须重新设计目标向量的来源。

建议构建清单至少包含：

```json
{
  "construction_protocol": "explicit_knowledge_direct_write",
  "uses_gradient": false,
  "uses_optimizer": false,
  "uses_labeled_fit": false,
  "tensor_sources": [
    {
      "tensor_name": "<actual tensor>",
      "weight_origin": "<rule, analytical expression, or knowledge item>",
      "specification_id": "<versioned specification>",
      "active_in_forward": true,
      "independent_degrees_of_freedom": "<measured or analytically established>"
    }
  ]
}
```

占位符必须在真实构建中替换为实际内容。构建清单本身不证明代码遵循协议；实现审阅与执行记录仍然必要。

规模核算需要区分：存储的数值个数、非零个数、相互独立的可编辑系数、每次推理访问的系数，以及被测试覆盖的模块。0.1B／0.5B／1B 的增加应该对应可解释的容量或计算结构，并用实验检查其收益。

## 5. HCSN 直接编辑接口的可解性

以下是项目可采用的线性代数构造及其验证条件，不是对通用语义学习的充分性结论。

设显式端口为 `y = W x`，其中 `W` 的形状为 `m × d`。受保护键 `A` 的形状为 `d × p`；待写入键 `K` 为 `d × n`，目标输出 `V` 为 `m × n`。要求更新满足：

\[
\Delta A=0,\qquad(W+\Delta)K=V.
\]

设 `P` 为 `span(A)` 的正交补投影，`X = P K`，`R = V - W K`。构造：

\[
\Delta=R X^\dagger P.
\]

因为 `P A = 0`，保护条件自动成立；新写入的残差为 `R - R X† X`。因此精确写入的兼容条件是：

\[
R=R X^\dagger X.
\]

如果 `X` 列满秩，全部新目标可满足。若保护键覆盖整个输入空间，则 `P = 0`，非零更新通常不可行。这是容量约束，不能通过宣称零空间保护而消失。实现应报告残差和剩余秩；对冲突请求明确拒绝或进入版本化替换流程。

CPU 实现使用 QR、SVD 或线性求解，避免显式求大逆矩阵。大模型按可编辑端口和功能块分解，不把全部参数纳入一个密集系统。量化后必须重新检查写入和保持残差，因为实数域结论不自动保证低精度执行。

## 6. 连续动力学的结构约束

可直接构造一个受控连续模块：

\[
\dot z=Az+Bu,\qquad A=-D-LL^\top+S,
\quad D\succeq d_{\min}I,\quad S^\top=-S.
\]

于是：

\[
A+A^\top=-2D-2LL^\top\preceq-2d_{\min}I.
\]

对相同输入下两条轨迹的差 `e`，有

\[
\frac{d}{dt}\|e\|^2\leq-2d_{\min}\|e\|^2,
\qquad \|e(t)\|\leq e^{-d_{\min}t}\|e(0)\|.
\]

这种结构允许在写入参数时直接检查局部收缩性。它只处理连续流；阈值事件、first-passage、reset、耦合和调度需要各自的行为约束。应测试事件顺序、状态重置、密集事件、异常时长和反馈耦合。单模块稳定不能替代整个 Hepta RSI 系统的稳定论证。

## 7. 基座应优先承担的能力

1. **持续状态**：记忆更新、时间尺度、任务阶段、超时和资源状态。
2. **结构化 belief**：观测证据与先验组合、缺失输入、冲突证据和不确定性。
3. **事件与 reset**：区分观测、外部事件、阈值触发及显式重置；保持可复现的先后顺序。
4. **关系计算**：类型约束、反向关系、关系组合、变量绑定，避免只测试 ID 回忆。
5. **效用控制**：NDU 输入语义、资源约束、候选行动和 continuation 信息的组合。
6. **细胞分化**：共享核心、角色特有端口、受保护行为、更新冲突和撤回。
7. **HIA 执行**：明示操作及参数到原生执行的映射，实际验证数值与事件语义。

这份列表是系统设计建议，需要与仓库当前接口逐项对齐。未实现的项应保留为未覆盖，而不是让数据集生成器代替模型执行。

## 8. 独立测试：区分规则执行与泛化

### 8.1 生成与评估隔离

构造器不能读取最终测试用的种子、样本或答案。测试生成器依据公开接口语义生成输入，参考答案由独立实现计算，不调用构造器的权重生成函数。随机输入本身不等于语义泛化；报告应称为“指定算子组合的未见输入测试”，除非存在额外自然语言或多模态证据。

### 8.2 有意义的未见组合

| 测试族 | 生成方式 | 要验证的能力 |
| --- | --- | --- |
| 时间＋状态＋事件 | 随机初态、分段输入、不等时长、一次或多次阈值事件 | 状态跨阶段保持，阈值与 reset 的真实顺序 |
| belief＋效用＋预算 | 独立随机先验、证据强度、资源成本与动作收益 | 输入变化是否按语义影响行动，是否满足预算 |
| 关系＋变量绑定 | 实体重命名、角色交换、不同长度链、无关支路 | 反向／组合规则能否迁移到新实体和新拓扑 |
| 连续控制＋离散路由 | 观测缺失、延迟恢复、角色切换、持续资源不足 | 系统在边界条件下的完整输出，而非单算子一致性 |
| 编辑＋后续推理 | 写入新规则后组合旧规则，交换写入顺序 | 新规则是否进入真实前向计算且不破坏既有结果 |

每种族都应提供边界样本和明显区分候选动作的样本。对动作近似平局，应按预先定义的容差或可接受动作集合评分，不能事后选择有利标签。

### 8.3 对抗保持与冲突

- 相同键、相同目标的重复写入应幂等，或明确说明数值误差来源。
- 相同键、不同目标必须有显式替换／冲突策略；不能同时声称两个互斥目标都被精确保持。
- 保护子空间与编辑子空间完全重合时，应报告不可行，而不是返回“成功”。
- 依次写入独立规则、相关规则和冲突规则，评估早期规则及无关行为。
- 在量化、序列化、重新加载和撤回后重跑同一行为集。
- 对实体排列、特征排列或端口坐标变化进行等价变换，检查是否依赖固定索引巧合。
- 注入 NaN、无穷大、非法概率、负时长、预算缺失和未知类型；结果应遵守接口定义，不能悄悄产生有效行动。

### 8.4 必须报告的指标

报告每族样本数、通过数、失败原因、最大／分位误差、动作或事件错误率、构造时间、测试时间、峰值内存、参数计数和实际前向访问量。连续编辑另报告新规则成功率、早期规则保持率、未知输入行为及冲突检出率。

一项整体成功率可能隐藏 reset 或预算约束的系统性失败，因此必须同时提供分族结果。任何失败都不能仅因不利于结论而删除。

## 9. 可检验的架构优势及适用范围

HCSN 值得检验的优势包括持续状态、按事件分配计算、参数的动力学含义、明确的重置过程、分化与局部编辑、对状态估计和控制任务的适配。比较应固定任务、输入语义、部署资源和评估协议。

至少应比较：现有 Hepta 对应模块、普通状态或循环实现、以及不使用 HCSN 动力学的直接规则网络。这样可以判断收益来自连续时间结构、权重写入方式、输入工程，还是额外容量。

增加参数规模后，若能力或容量指标没有改善，就应报告该事实并调整模块设计。将 1B 个数字写入文件，只能证明存储和加载过程；可用的基座能力需要上述行为与组合评估支持。

## 10. 原始来源

所有 URL 均在本次研究中实际打开或通过原始文献页面核验。作者网页、正式出版页面与预印本身份如下。

- **[R1]** Meng, Bau, Andonian, Belinkov. *Locating and Editing Factual Associations in GPT*. NeurIPS 2022. <https://papers.neurips.cc/paper_files/paper/2022/hash/6f1d43d5a82a37e89b0665b33bf3a182-Abstract-Conference.html>
- **[R2]** Meng, Sharma, Andonian, Belinkov, Bau. *Mass-Editing Memory in a Transformer*. ICLR 2023. <https://openreview.net/pdf?id=MkbcAHIYgyS>；作者项目：<https://memit.baulab.info/>
- **[R3]** Gupta, Sajnani, Anumanchipalli. *A Unified Framework for Model Editing*. Findings EMNLP 2024, 15403–15418. <https://aclanthology.org/2024.findings-emnlp.903/>
- **[R4]** Fang et al. *AlphaEdit: Null-Space Constrained Knowledge Editing for Language Models*. ICLR 2025. <https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html>
- **[R5]** Jiang et al. *AnyEdit: Edit Any Knowledge Encoded in Language Models*. ICML 2025, PMLR 267, 27510–27533. <https://proceedings.mlr.press/v267/jiang25b.html>
- **[R6]** Gupta et al. *Lifelong Knowledge Editing requires Better Regularization*. Findings EMNLP 2025, 22653–22675. <https://aclanthology.org/2025.findings-emnlp.1234/>
- **[R7]** Lyu et al. *EvoEdit: Evolving Null-space Alignment for Robust and Efficient Knowledge Editing*. Findings ACL 2026, 1520–1540. <https://aclanthology.org/2026.findings-acl.75/>
- **[R8]** Ikram, Firouzkouhi, Tu, Soltanolkotabi, Rashidinejad. *CrispEdit: Low-Curvature Projections for Scalable Non-Destructive LLM Editing*. ICML 2026, PMLR 306, 49502–49525. <https://proceedings.mlr.press/v306/ikram26a.html>
- **[R9]** Wang et al. *Beyond Hard Writes and Rigid Preservation: Soft Recursive Least-Squares for Lifelong LLM Editing*. IJCAI 2026, 2382–2390. <https://ijcai.org/proceedings/2026/265>；全文：<https://ijcai.org/proceedings/2026/0265.pdf>
- **[R10]** Lindner et al. *Tracr: Compiled Transformers as a Laboratory for Interpretability*. NeurIPS 2023. <https://proceedings.neurips.cc/paper_files/paper/2023/hash/771155abaae744e08576f1f3b4b7ac0d-Abstract-Conference.html>；代码：<https://github.com/google-deepmind/tracr>
- **[R11]** Takehi, Teoh, Zhang, Khattab. *Sparks of Weight-Space Programming: LLMs can natively read & write neural network weights*. 作者报告，2026-11-02. <https://rikiyat.github.io/blog/weight-space-programming/>
- **[R12]** Li et al. *WeightCode: Installing New Capabilities into Neural Networks via Weight-Space Programming*. 预印本，arXiv:2611.25476v2，2026-11-26. <https://arxiv.org/html/2611.25476v2>
- **[R13]** Zenkner, Bartelt, Herre, Birsan. *Neural Engineering with Weight-Space Programming: Efficient Tabular Predictors Built by LLMs*. 预印本，arXiv:2612.01168v1，2026-12-01. <https://arxiv.org/html/2612.01168v1>
- **[R14]** Hu et al. *Exploring Weight-Space Programming: Capabilities, Generalization, and Limitations*. 预印本，arXiv:2611.09382v1，2026-11-06. <https://arxiv.org/html/2611.09382v1>
- **[R15]** AlphaEdit 作者代码，`AlphaEdit/compute_z.py`，包含目标隐状态的 Adam 与反向传播实现。<https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py>

