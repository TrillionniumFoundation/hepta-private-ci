# HCSN 基座干细胞：权重编辑文献核验与可执行方案

核验日期：2026-12-28（用户日期）。角色：文献与方法独立评审；本文件不声称已经完成仓库审计或模型实验。

## 1. 研究结论

可以直接编写具有明确功能的 HCSN 参数，并通过 CPU 上的线性代数求解把指定输入—输出关系写入可编辑参数。对于确定性路由、状态转移、时间尺度、阈值、重置规则、可验证算子和有限知识关联，这是一条可执行路线。它不需要 GPU 反向传播，也不必采用 Transformer 自回归或 BERT 结构。

目前核验的文献没有证明：仅由一个助手直接填写 0.1B、0.5B 或 1B 个参数，就能从零获得通用语言、视觉、规划和自我改进能力。当前大多数知识编辑方法建立在已预训练模型的语义坐标之上。把更新方程改成闭式求解不等于消除了知识目标、表征设计、样本覆盖和独立评估的需要。

最符合用户约束的候选方案，是把“可编程连续动力学 + 显式知识/技能键值空间 + 可解析编辑的读出与路由 + 可独立验证的执行接口”作为干细胞内核。模型大小应来自实际功能模块和记忆容量；不能通过重复矩阵、零填充或未参与前向的参数达到 0.1B/0.5B/1B 后宣称能力完成。

## 2. 已核验的主要文献

以下每条说明均为有限范围的研究结论，不代表跨架构通用保证。

| 文献 | 核验内容 | 对本任务的作用 |
|---|---|---|
| ROME，NeurIPS 2022 [S01] | 修改已训练 GPT 中的特定事实关联，采用局部秩一更新 | 可借鉴受约束写入；不是从零构造语义表征的方法 |
| MEMIT，ICLR 2023 [S02] | 在已训练 GPT-J/GPT-NeoX 中批量写入大量关联，并分配更新到若干层 | 提供批量更新参考；仍需要模型内部键值和目标 |
| EMMET，Findings EMNLP 2024 [S03] | 把 ROME/MEMIT 统一到保存—记忆目标，区分等式约束和最小二乘目标 | 适合明确精确写入与软拟合的边界 |
| AlphaEdit，ICLR 2025 [S04] | 将更新投影到保护键所定义的零空间 | 适合保护 HIA/工具接口与稳定内核；保护结论取决于所约束的表示方向 |
| WISE，NeurIPS 2024 [S05] | 主记忆与侧记忆分离，训练路由并采用知识分片 | 可借鉴干细胞稳定核心与分化记忆；其完整方法并非无训练 |
| MeMo，Findings ACL 2025 [S06] | 用多层关联记忆显式写入序列。实验主要是随机生成序列的记忆能力，正文说明尚未接入常见 LLM 评测套件 | 最接近直接构造权重的架构参考；不能将记忆率解释为通用能力 |
| MEMOIR，NeurIPS 2025 [S07] | 在已训练模型旁增加残差参数记忆，通过稀疏激活掩码降低编辑干扰 | 支持按知识/技能域分片，保留核心能力的设计 |
| UltraEdit，TMLR 2026 [S08] | 以隐藏状态和其监督梯度构成编辑信号，使用一次闭式更新和持续归一化。最新 v3 算法明确含反向传播 | “training-free”不能解释为“不使用梯度”。只可借鉴归一化/求解结构，不能作为用户要求的零反传实现 |
| StableEdit，ICML 2026 [S09] | 研究持续归一化，提出统计预热、完整白化和 ridge 更新以改善长序列编辑稳定性 | 借鉴特征统计与条件数控制；结论依赖论文假设与现有预训练模型实验 |
| RLSEdit，IJCAI 2026 [S10] | 累积键值误差、初始参数偏离与锚点映射偏离形成二次目标，并用 Woodbury 递推；报告 7B–8B 模型上 10K 编辑 | 很适合本任务 CPU 解析编辑器的参考目标；不是长期无限容量保证 |
| AlphaEdit+，Findings ACL 2026 [S11] | 指出冲突知识/不一致目标会使刚性零空间编辑困难，增加约束松弛、历史编辑权重和目标平滑 | 必须检测不可同时满足的目标；稳定契约与可修正事实应分开管理 |
| RuleEdit-200/DMLE，EMNLP 2026 [S12] | 公式、描述与实例形式的规则编辑涉及不同层级，局部更新不足以保证迁移 | HIA 算子、文字解释、实例执行都需要单独验证 |
| SA-MCQ，Findings ACL 2026 [S13] | 生成任务高分不一定在新旧知识选择及不同上下文下保持一致 | 评测要包含自由回答、判别、干扰与重复编辑；不能只测写入模板 |

关于 MEMO 命名：检索同时存在 MeMo（2025，关联记忆架构）、MEMOIR（2025，残差编辑记忆）和 Memory as a Model（2026，外置记忆模型）等不同工作。不能将其方法或实验结果混为一谈。本方案主要参考前两者的结构思想，未复用其源码。

## 3. 可立即实现的解析编辑

### 3.1 硬保护、软写入

约定线性读出为 `y = W k`，`W ∈ R^(m×d)`。保护键为 `Kp ∈ R^(d×p)`，本次编辑键为 `K ∈ R^(d×n)`，目标为 `V ∈ R^(m×n)`。

由带秩阈值的 QR/SVD 得到保护列空间的正交基 `Q`。定义：

```text
P = I − Q Qᵀ
A = P K
R = V − W K
Δ = R (Aᵀ A + λ I)⁻¹ Aᵀ,  λ > 0
W_new = W + Δ
```

实际实现应调用线性系统求解器，不显式构造逆矩阵；也不必形成巨大的 `P`，直接计算 `A = K − Q(QᵀK)`。

这恰好求解：在 `Δ = ΔP` 约束下，最小化 `||ΔK−R||²_F + λ||Δ||²_F`。对于精确算术中的保护键，有 `ΔKp = 0`。这保证的是这个线性模块在保护键上的响应；如果上游表示或其他层同时改变，必须重新提取保护键并做端到端验证。

当使用 `λ = 0` 的最小范数极限时，`Δ = R A†`。精确拟合所有目标的充要条件是 `R = R A†A`。若两个编辑具有相同投影键但要求不同目标，或新键完全落在保护空间中而要求改变，则目标不可同时满足。

因此，编辑器必须返回“精确可行”“正则近似”“冲突拒绝”中的一种真实状态，并记录不可达残差。不能因伪逆返回了一个数组便报告编辑成功。

实现时还需防止一个具体数值错误：若新键完全位于保护空间，有限精度下 `A` 可能是约 `1e-15` 的舍入误差。仅以 `A` 自身最大奇异值为尺度的默认伪逆，会把这些误差当作有效方向并产生极大更新。应使用原始键 `K` 的尺度设绝对秩阈值，并在求解前判断不可达性。

### 3.2 流式软保护

适用于可修正事实与技能读出，而非不可改变的执行契约。可使用目标：

```text
J_t(W) = Σ_s≤t ||W K_s − V_s||²_F
       + λ ||W−W0||²_F
       + μ ||W Ka − Va||²_F.
```

定义 `C0 = λI + μ Ka Kaᵀ`，`B0 = λW0 + μ Va Kaᵀ`；初值应是 `B0 C0⁻¹`。只有当 `Va = W0 Ka` 时初值直接等于 `W0`。随后：

```text
G = C_prev⁻¹ K
S = I + Kᵀ G
W_next = W_prev + (V − W_prev K) S⁻¹ Gᵀ
C_next⁻¹ = C_prev⁻¹ − G S⁻¹ Gᵀ
```

这是一种无反向传播的 CPU 在线二次求解。其保证限于固定特征空间的二次目标。数值上优先使用平方根递推/Cholesky 更新，按实际残差触发重分解；不能把有限精度递推误差隐藏在理论精确式下。

修改或撤回旧事实时，应移除相应充分统计量或从保留账本重建。把“旧事实与新事实”都作为永远有效的等权目标累加，会得到折中答案，而不是语义上的替换。

本次独立 float64 数值核验使用 16 维特征、5 维输出、7 个保护键和6 个编辑键：保护最大漂移 `8.04e-15`，精确编辑最大误差 `7.55e-15`。10 轮、每轮3 个键的 RLS 递推与累计批量解最大差 `2.02e-14`。这只验证了上述线性代数实现，不是 foundation model 能力实验。

### 3.3 稳定性、容量和分化

稳定核心保留动力学、类型、资源和执行接口；可编辑侧记忆按技能/任务域分片。每次编辑保留目标来源、键值版本、受影响模块、条件数/奇异值、前后指标和可逆差分。

硬保护零空间的维数是 `d − rank(Kp)`，不是无限记忆。持续保护越来越多独立方向会耗尽更新自由度。触发阈值后，分配新分区、压缩经验证的冗余约束或明确接受软保存误差；不要把刚性保护和任意长期可塑性同时作为无条件承诺。

路由也是被测组件：如果键只由人工枚举标签构成，其成功说明了受限接口能力，不能自动推论自由自然语言意图识别。应报告键构造方式、未知输入行为与分化策略的覆盖范围。

## 4. Parameter Field Theory 的具体落点

将参数场写为 `θ(z,t) = Σ_j a_j φ_j(z,t)`，在固定基函数和固定观测算子下，收集多条边界/轨迹/执行约束后，对系数 `a` 解有正则的线性或局部线性逆问题。这能表达平滑性、不同细胞共享系数、局部更新与边界条件。

单个初始输入与最终输出通常不唯一确定参数场。最简单的线性例子 `Wk=v` 已存在解族：

```text
W = v kᵀ/||k||² + B(I − k kᵀ/||k||²),  k≠0,
```

其中 `B` 任意。正则化选出一个解，只能证明所选准则下的最优性；不能证明该解含有未观测的世界知识。应增加不同输入、时间截面、事件条件、任务结果及可独立检验的结构约束，并记录剩余不可识别方向。

如果 PFT/FBSDE 的未知系数和状态路径相互依赖，问题一般不再是一次线性求解。应明确实际线性化、局部收敛条件和残差，避免把形式上的边界方程写成已完成的全局求解。

## 5. HCSN 的条件性优势与验收

HCSN 可以把多时间尺度状态、事件阈值、首次到达与重置行为直接纳入干细胞状态。通过显式参数化，相关权重可由时间常数、阈值和已知算子构造。把知识写入外部可解析读出，减少修改动力学核心的必要，有利于定位编辑影响。

这些结构优势不自动意味着更好的语言能力、GPU 吞吐或能耗。稀疏事件模型只有在事件率、路由开销、内存访问和内核实现共同合适时才可能节省执行成本；若前向仍扫描全部 1B 参数，参数带宽仍然是实在的成本。

必须分别测试：状态传播误差、重置/事件顺序、长期记忆、跨任务迁移、各细胞分化能力、真实工具任务和编辑后的稳定性。显式结构化任务成功，是有用的内核成果；通用多模态 foundation 能力需要额外的跨域证据。

## 6. 盲测与规模验收规范

1. **编写集与盲测集分离**：按任务族、关系组合和工具轨迹分组，不能仅把同一模板随机分行。编写器不能读取盲测标签。修复后使用新的盲测集。
2. **编辑有效性**：目标键写入成功率、保留键漂移、未约束输入变化、顺序重写/撤回、冲突检测、dtype 降精度后的行为。
3. **泛化**：未见的词序/别称/数值范围、组合深度、时间间隔、事件速率和长时任务。分别报告记忆与组合迁移。
4. **多种读出**：自由回答或实际动作；新旧目标判别；加入无关、矛盾或支持上下文的稳定性。语言测试不使用正确答案前缀作为条件。
5. **真实前向**：统计总参数、唯一参数、活跃参数、非零参数、编辑参数、张量形状和 dtype。通过消融证明功能路径中的权重被使用。
6. **规模比较**：0.1B/0.5B/1B 使用同一任务族、容量负载、编写预算和推理预算，报告能力—存储—CPU 编写成本—GPU 测试成本。更大文件并不是更强模型的证据。
7. **独立执行**：HIA 实现与参考实现比较端到端任务结果；测试工具返回的真实结果，不把生成了一段计划等同于完成任务。
8. **RSI 验收**：提案、参数变更、验证、盲测、晋升和回滚构成可重放循环。至少多轮在未见任务上带来可测净增益，并计入提案与评估成本。执行了一次自编辑不能证明持续 RSI。

建议基线包括：未编辑 HCSN；同大小的随机/解析初值；显式查表/规则控制器；无动力学记忆；无侧记忆；无保护约束；同等 CPU 构造预算的简单线性或关联记忆。这样才能判断贡献来自 HCSN、权重编辑、接口规则还是测试模板。

## 7. 一手来源和可复核检索引用

根代理若要在用户回复中使用以下工具引用，需自行 open 或 search+find 原页面。

- S01: Meng et al., *Locating and Editing Factual Associations in GPT*, NeurIPS 2022. https://proceedings.neurips.cc/paper_files/paper/2022/hash/6f1d43d5a82a37e89b0665b33bf3a182-Abstract-Conference.html 。检索引用：`turn301361070search3`。
- S02: Meng et al., *Mass-Editing Memory in a Transformer*, ICLR 2023. https://openreview.net/pdf?id=MkbcAHIYgyS 。检索引用：`turn301361070search67`。
- S03: Gupta et al., *A Unified Framework for Model Editing*, Findings EMNLP 2024. https://aclanthology.org/2024.findings-emnlp.903/ 。官方代码：https://github.com/scalable-model-editing/unified-model-editing 。检索引用：`turn301361070search1`、`turn301361070search11`。
- S04: Fang et al., *AlphaEdit: Null-Space Constrained Knowledge Editing for Language Models*, ICLR 2025. https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html 。检索引用：`turn814412165search0`。
- S05: Wang et al., *WISE: Rethinking the Knowledge Memory for Lifelong Model Editing of Large Language Models*, NeurIPS 2024. https://proceedings.neurips.cc/paper_files/paper/2024/hash/60960ad78868fce5c165295fbd895060-Abstract-Conference.html 。检索引用：`turn301361070search0`。
- S06: Zanzotto et al., *Position Paper: MeMo: Towards Language Models with Associative Memory Mechanisms*, Findings ACL 2025. https://aclanthology.org/2025.findings-acl.785/ 。PDF：https://aclanthology.org/2025.findings-acl.785.pdf 。官方代码：https://github.com/humancentricart/MeMo 。检索引用：`turn570323253search1`、`turn397355900view3`、`turn278650858view4`。后者定位到实验与 limitations。
- S07: Wang et al., *MEMOIR: Lifelong Model Editing with Minimal Overwrite and Informed Retention for LLMs*, NeurIPS 2025. https://papers.neurips.cc/paper_files/paper/2025/hash/809a560bf60984be05180c071c352eaa-Abstract-Conference.html 。检索引用：`turn814412165search2`。
- S08: Gu et al., *UltraEdit: Training-, Subject-, and Memory-Free Lifelong Editing in Language Models*, TMLR 2026. https://openreview.net/forum?id=GoJLp3BlRV 。PDF：https://arxiv.org/pdf/2505.14679 。官方代码：https://github.com/XiaojieGu/UltraEdit 。当前 arXiv v3 修订日 2026-03-10；不要混用旧版关于编辑数量的宣传。检索引用：`turn326037622view0`、`turn278650858view0`、`turn775570317view0`；第三个定位 Algorithm 1 的 backward pass。OpenReview 论坛当时返回校验页，PDF 与官方代码可读取。
- S09: Ma et al., *More Edits, More Stable: Understanding the Lifelong Normalization in Sequential Model Editing*, ICML 2026. https://proceedings.mlr.press/v306/ma26f.html 。官方代码：https://github.com/MINE-USTC/StableEdit 。检索引用：`turn397355900view4`、`turn326037622view2`。
- S10: Wang et al., *Beyond Hard Writes and Rigid Preservation: Soft Recursive Least-Squares for Lifelong LLM Editing*, IJCAI 2026. https://ijcai.org/proceedings/2026/265 。DOI：10.24963/ijcai.2026/265。检索引用：`turn397355900view0`、`turn326037622view4`。
- S11: Liu et al., *AlphaEdit+: Model Editing in the Presence of Conflicting and Inconsistent Knowledge*, Findings ACL 2026. https://aclanthology.org/2026.findings-acl.728/ 。官方代码：https://github.com/zjh-vinky/AlphaEdit_plus 。检索引用：`turn397355900view1`、`turn814412165search8`。
- S12: Wang et al., *Editing Rules in LLMs Requires More Than a Localized Update*, EMNLP 2026. https://aclanthology.org/2026.emnlp-main.421/ 。检索引用：`turn326037622view3`。
- S13: Gu et al., *The Model Agreed, But Didn’t Learn: Diagnosing Surface Compliance in Large Language Models*, Findings ACL 2026. https://aclanthology.org/2026.findings-acl.119/ 。官方代码：https://github.com/XiaojieGu/SA-MCQ 。检索引用：`turn631562008search0`；作者版 PDF `turn575842616view1`。

## 8. 可对外宣称的状态边界

如本轮实现通过相应测试，可准确报告“解析构造了三个规模的参数文件”“在指定结构化任务上完成无反向传播权重编辑”“完成 CPU 构造和 GPU 前向测试”。只有完成并公开跨任务/跨模态的独立结果后，才能进一步报告对应的 foundation 能力。未知能力、尚未完成的 GPU 执行或长期 RSI，应保持为未验证状态，不由文件体积、闭式公式或人工设计意图代替证据。
