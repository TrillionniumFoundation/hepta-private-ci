# HCSN 的学习机制、新颖性与质量—总成本验证

检索与仓内核对日期：2026-12-14（America/New_York）。本章核对了 `research/hcsn_free_boundary_20261214` 中的 README、WEIGHT_PROGRAMMING、recall_benchmark、recall_protocol、programmed_memory 和 CENTERED_MEMORY。下面的外部证据均链接至正式论文的一手发布页、作者机构或官方代码；外部论文的报告结果不计作 Hepta 的复现实验。

## 1. 当前研究应该怎样向前推进

HCSN 最值得继续推进的方向，是**让内生边界成为可训练、可观测、可编辑的状态接口，并把解析通道组织为适合流式任务的计算结构**。现有推导和实现已经提供了边界附近的结构、连续消息和一组具体计算元件。后续决定性证据应来自已开展的独立数据任务中的编码质量、稳定性和完整训练成本，以及新动力学对这些任务的实际影响。

全仓同时已有真实 SHD、RSICD→UCM 图文编码器和多层隐藏权重编辑的研究分支；本章不把这些工作视为尚未开始。已直接阅读下列固定提交中的结果报告；这是源码与报告核对，未把历史训练冒记为本轮重跑。新动态场的数学结果需要接入相同数据和任务，才能改变既有质量结论。

| 已读取的固定历史证据 | 实际结果及研究约束 |
|---|---|
| [跨语料图文编码器，caff3c40](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/caff3c40a6c97623ee1ebe9408d70b99734e1bb2/qualification/hcsn_cross_corpus_8559/RESULTS.md) | RSICD 从零训练、2,099 张独立 UCM 图片外测；literal、匹配平滑、注意力、CCA 的配对一致率分别 .60456、.60263、.60256、.64044。literal 相对两只神经参照的配对区间均跨零，预设优势门槛未满足；各神经方法均有未达到 .60 的种子，不能报告共同质量下的速度倍数。 |
| [两层语音编辑，9db378b9](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9db378b9a7d1f6d317eca0ddc2afa2d6abed9aba/qualification/hcsn_finite_multilayer_edit_20261128/PRIMARY_RESULTS.md) | 修改两个真实隐藏矩阵的 336 个标量；前向灵敏度加阻尼最小二乘达到旧域保持和两个 AudioMNIST 面板的质量要求，同位置 Adam 也达到。配对总墙钟 LM/Adam=1.049，未达到 .80 的预设速度要求；普通声学 ridge 更快，但属于固定表示修正。 |
| [边界与双均值不足反例，bdde9361](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bdde9361bd1daf8e0693dd9b7a929c53c590f67b/qualification/hcsn_query_intervention_20261127/dual/RESULTS.md) | 有限支持上的两份群体分布共享边界、平均权益和平均首达概率，却在新冲击查询下相差 .372999。该结果限制特定聚合消息的充分性；不是任意八字节编码器的通用下界，也不否定单一可观测个体的可逆参数化。 |
| [原目标进度索引，4191cc5](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4191cc5/qualification/hcsn_clock_8559/STATUS.zh.md) | 已记录 SHD 真实批次、算子改进、原始训练权重与其他模态方案。索引二级汇总称关闭跨层边界消融差约 −.00047、区间跨零；本轮尚未定位该消融原始 JSON，不计为独立核实的消融结论。 |

这些已有结果使下一步更明确：复用相同的原始数据划分、冻结权重和独立评价流程，比较新动力学是否改善稳定性、质量与完整成本；不把同一实验换名当作新证据。

现有仓内实验已经排除了几条过于简单的推断：解析通道求值更快，不代表同预算学得更好；给定任务规则后能构造权重，不代表能从数据中以更低成本发现该规则；对固定特征求得最优读出，不代表所有隐藏表示已经最优。这些区分有助于选择真正能增强网络的工作。

| 已有证据 | 本轮应增加的独立问题 |
|---|---|
| 218 参数模型中已实现 BP、ridge 头和规则构造 | 在相同先验、相同数据与完整成本下，直接编辑是否比训练更有效？ |
| 金融通道与局部替换已经比较 | 添加完全不使用金融系数的普通平滑门控循环网络，分离门、状态和金融核的贡献。 |
| GRU 参照为 268 参数 | 输入维数 3、隐藏维数 6 的 GRUCell 有 198 参数，加 14 个读出参数后为 212，接近 HCSN 的 218；再报告宽度扩展后的质量—成本曲线。 |
| 构造后的双标记回忆在声明域内有效 | 构造器把 Call 权重置零；需要双通道对独立任务的消融，才能识别 Call 的作用。 |
| GPU 算子和同权重梯度已经验证 | 在同设备上真正执行优化更新、选择验证集 checkpoint，再用冻结测试集评价。 |
| 小规模合成序列、其他分支上的 SHD 与 RSICD→UCM 已有结果 | 复核原始任务回执，将新的边界动力学与正式强基线接入相同任务，扩大可比较的编码器与跨模态证据。 |

### 已发表工作改变了哪些基线

**SNN 的训练基线已经超出“阶跃函数无法 BP”。** NeurIPS 2021 的隐式平衡态方法、NeurIPS 2024 的随机事件系统路径梯度、PRL 2025 的平滑精确梯度，以及 Nature Communications 2025 的 DelGrad，分别解决了不同模型和条件下的梯度问题。HCSN 应与这些路线区分：它把边界及 margin 直接作为通信与建模变量；新颖性需要来自这个结构及其可证明、可测量的效果。[S1–S4]

**流式常量状态和线性长度复杂度已有强模型。** Mamba-2（ICML 2024）、Gated DeltaNet（ICLR 2025）和 Mamba-3（ICLR 2026）都属于必须考虑的对照。TTT（ICML 2025）还把可学习模型作为递归隐藏状态。HCSN 的直接权重更新与 TTT/DeltaNet 的在线记忆很接近，适合比较写入、保持、冲突更新和检索，而不能仅用“可编辑、递归、线性长度”作为独有贡献。[S6–S9]

**局部 BP 是很强的编辑基线。** ICLR 2026 的 LocFT-BF 系统比较了编辑顺序、mini-batch 和参数位置。它提示本项目使用正常 epoch/minibatch 局部微调，并给予同等验证调参预算；逐条拟合到收敛后即丢弃旧样本的对照不足以代表 BP 的能力。[S15]

## 2. 三个适合 HCSN 的明确研究主张

以下是从当前结构出发的研究目标，不是外部论文替本项目完成的结果。

1. **对边界变化敏感的连续时间表示。** 显式保存 `log(V/B)`、绝对状态与适应态，可以区分输入强度、阈值移动和时间尺度。在不规则采样、临近触发、持续状态变化任务中，检验这个归纳偏置是否减少样本需求并提高时间外推。
2. **在给定保持约束下直接修改局部机制。** 用具名的恢复、风险、写入和读出块形成小维线性子问题；编辑前先判定可行性，编辑后检验局部残差和整条轨迹。新能力是可解释的局部改造及其可核算成本，而不是从输入输出自动恢复唯一的全部权重。
3. **可编译的解析计算图。** 对共享物理参数预计算，融合通道、状态更新与梯度，并把局部求解映射到原生实现。模型质量保持成立后，才将相对通用实现的耗时下降记为训练收益。

本轮检索未发现与“滚续风险匹配方程、双通道、内生自由边界消息、Hepta 原生编辑”完全同构的已发表系统。这是一项检索观察，不能据此宣称已经证明全球首创。组合中每个一般性元素均有先行工作；论文应明确哪个新的耦合、定理或实验结果承担贡献。

## 3. 对 SNN、Transformer 和编码器的实际优势空间

对包含 `d` 维状态的稠密 HCSN，若每步做一次状态混合和 `d` 个通道求值，计算规模可写成

\[
O(Td^2+Td\,c_\phi+T\,C_B),
\]

其中 `c_phi` 是单通道代价，`C_B` 是实际边界更新/求解代价。共享静态物理参数可摊销部分准备成本；每步变化的边界参数要重新计算，不能继承共享参数条件下的速度结论。普通 BPTT 仍有序列激活存储；推理时只保留固定维递归状态，才有相对长度固定的状态内存。

标准全注意力训练的核心计算含 `O(T^2 d)`，但公平比较必须使用优化后的精确注意力。FlashAttention 已把 HBM 访问和内存使用大幅改善；不能以显式生成完整注意力矩阵的 Python 实现代表现代 Transformer。[S10] Mamba-3 和 Gated DeltaNet 等固定状态模型又把参照提高到了与 HCSN 更接近的复杂度类别。[S7–S8]

解析通道并不自动产生并行扫描。仿射递推 `h_next = A_t h + b_t` 可通过仿射映射的结合律扫描；若 `A_t`、`b_t` 或自由边界再次依赖当前隐藏态，一般非线性映射没有同样大小的封闭组合表示。需要明确哪些块保留串行依赖，哪些块使用并行结构。

| 任务或指标 | HCSN 可检验的潜在收益 | 必须一起衡量的代价 |
|---|---|---|
| 不规则事件流、时间扰动 | 连续时钟、独立阈值记忆、可解释 margin | 求解成本、离散化误差、事件密度 |
| 长序列在线推理 | 固定维状态、无需随历史增长的完整 KV 存储 | 状态容量、精确关联检索、冲突覆盖 |
| 对边界敏感的控制与检测 | 内生阈值导数、接触几何、恢复反馈 | 接触附近的梯度条件数和模型误配 |
| 局部更新 | 小块线性求解、低秩修改与回滚 | 前向采样、保持集、矩阵构建和验收 |
| 事件硬件节能 | 若能维持足够稀疏的更新，可减少计算 | 连续实数通信与特殊函数可能增加 MAC 和内存流量 |
| 多模态编码 | 统一时间状态、缺失模态和异步融合 | 表示学习、跨模态对齐、数据规模与强预训练基线 |

连续实数通信取消了二值量化障碍，也改变了 SNN 原有的稀疏通信条件。不能同时默认获得“稠密连续表达”和“二值稀疏事件硬件节能”。实际能耗应测完整设备功耗或能量，而非仅按假定的加法/乘法次数换算。

全模态优势还需要任务设计支持。ImageBind（CVPR 2023）表明共享语义空间可以借助图像配对连接不同模态；Perception Encoder（NeurIPS 2025）展示了强视觉表示与对齐配方的重要性。[S18–S19] HCSN 可以先作为这些编码器之后的流式融合和记忆模块，使用完全相同的冻结输入表示；此时得到的结论属于融合模块。要把结论扩展到“从原始模态训练更好的 encoder”，应另做可训练前端或从零训练的等数据比较。

## 4. 最新权重编辑究竟替代了什么

| 方法及正式发表 | 实际编辑对象与学习来源 | 对 HCSN 可迁移的部分 |
|---|---|---|
| MEND，ICLR 2022 [S11] | 预训练模型上的局部编辑；编辑网络学习转换微调梯度 | 学习型局部更新器；要计入编辑器训练与梯度成本 |
| ROME，NeurIPS 2022 [S12] | 在已形成的表示上定位单个关联；目标向量先优化，再做 rank-one 权重更新 | 明确输入 key、目标 value 与保持度量 |
| MEMIT，ICLR 2023 [S13] | 批量写入关联，并把更新分配到若干层 | 小块批量求解；跨层更新仍须重新评价特征变化 |
| AlphaEdit，ICLR 2025 [S14] | 保护已采样旧知识的特征子空间，投影新更新 | 显式保持矩阵、秩检查、投影编辑 |
| BLUE，NeurIPS 2025 [S16] | 研究跨层分配残差引入的误差，并改变更新位置 | 不能把同一残差平均分给多层后假定总效果精确相加 |
| RLEdit，ICML 2025 [S17] | 用编辑序列的回报训练超网络 | 以长期保持和编辑成本为目标训练更新策略 |
| LocFT-BF，ICLR 2026 [S15] | 正常 mini-batch/epoch 的局部 BP 与参数位置选择 | 最新强 BP 对照；验证“编辑更快”必须包括它 |
| SPEED，ICLR 2026 [S20] | 文生图模型特定概念更新、保持子空间与等式约束 | 在目标和保持集可构造时直接求局部改变量 |
| CrispEdit，ICML 2026 [S21] | 对编辑更新施加能力保持约束；以 Bregman 几何、Gauss–Newton 曲率和 K-FAC 构造低曲率方向的投影 | 用局部曲率界定可修改方向；计算投影与曲率的成本属于编辑过程 |
| M-ORE，ICML 2026 [S22] | 预训练多模态模型中的模态分离统计、固定低秩编辑子空间和 Sherman–Morrison 递推 | 模态间干扰与连续写入代价；固定维度下每次编辑的开销不随历史编辑数增长 |
| StableEdit，ICML 2026 [S23] | 对 value 梯度作长期运行统计归一化，结合 ridge 回归、预热和完整白化 | 跟踪更新范数、保持误差与长期稳定性；统计准备和预热仍需计入成本 |

AlphaEdit 的官方 `compute_z.py` 明确创建 `torch.optim.Adam([delta])`，在目标向量循环中调用 `loss.backward()`。[C1] 因此，“最后一步为矩阵闭式更新”不能记成整个编辑流程从未使用 BP。MEND 更明确地以梯度为编辑网络输入；RLEdit 又把学习成本移到了超网络训练。相反，当目标局部 value 能直接从任务规则、已冻结教师状态或可解约束给出时，小块解析更新确实可以完全避开该块的迭代 BP。两个情况需要按真实执行路径计数。

三篇 ICML 2026 论文的正式 PMLR 页已于本轮逐一核对，不能只把文献更新停在 ICLR 2026。它们加强了能力保持、跨模态局部更新与长期编辑稳定性的技术参照；研究对象仍是已有模型上的编辑。将其结论推到从零训练整个 HCSN，需要另外给出表示形成、目标生成、梯度或曲率计算以及验收的完整学习过程，不能只摘取最后一个矩阵更新公式。[S21–S23]

EMMET 已核实发表于 *Findings of EMNLP 2024*，不是 NeurIPS/ICML 主会。它的等式约束思想可供内部方法分析；严格只用顶会主会/顶刊的主参考表时，不把它误写成相应主会论文。出处为 https://aclanthology.org/2024.findings-emnlp.903/ 。

### 对现有 ridge 和程序构造的进一步要求

仓内已经验证固定特征下的 ridge 解和 envelope 梯度关系，无须把同一结果再次计为新算法。下一步应检验三个不同问题：

- **读出消元：** 与 BP 使用相同隐藏特征，比较达到同样质量的总时长，并包含 Gram 矩阵、最终重编码和求解。
- **机制编辑：** 从同一个预训练 checkpoint 出发，保持集、编辑目标与局部 BP 相同，评价新能力、旧能力和自由运行轨迹。
- **从零表示学习：** 所有方法只获得相同训练数据和同等结构先验。规则构造应与同规则的有限状态程序或手工循环网络比较；它的结果单列为可构造性和容量证据。

## 5. 可直接加入 Hepta 编辑器的可行性判据

以下为独立线性代数推导，不依赖某篇编辑论文的性能结论。设固定局部特征下，旧块为 `W`；需保持的 keys 为 `K0`，待编辑 keys 为 `K1`，目标差为 `R = Y1 - W K1`。要求

\[
\Delta W K_0=0,\qquad \Delta W K_1=R.
\]

令 `U` 的列为 `ker(K0^T)` 的正交规范基，记 `Z = U^T K1`。所有可行保持更新均可写为 `Delta W = A U^T`，新约束成为 `A Z = R`。因此：

\[
\boxed{\text{可行}\iff R=R Z^\dagger Z.}
\]

可行时最小 Frobenius 范数的更新为

\[
\Delta W_* = R Z^\dagger U^T.
\]

证明：方程 `AZ=R` 的每一行必须位于 `Z` 的行空间，这等价于右乘行空间投影 `Z†Z` 不变；满足条件时 `A=RZ†` 给出解，其他解在 `Z` 的左零空间增加正交分量，使范数不减。`U` 的列正交规范保证 `||A U^T||_F=||A||_F`。

这给出两个可操作的检查：若 `K0` 已满行秩，`U` 没有列，只有零更新；若 `Z` 的最小相关奇异值很小，精确编辑可能需要很大的参数变化。软约束版本

\[
\min_A\|AZ-R\|_F^2+\eta\|A\|_F^2,\qquad\eta>0
\]

有唯一解 `A = R Z^T (Z Z^T + eta I)^(-1)`。实现采用 QR/SVD/线性求解，不显式求逆；报告编辑残差、保持残差、数值秩、条件数和更新范数。这里的“保持”只覆盖指定固定特征空间。若其他层的编辑改变了 keys，残差还包含 `(W+Delta W) Delta K0`，需要端到端重新计算。

对于宽度很大的层，构建完整稠密投影和求解的成本可达到三次方量级；HCSN 具名小块的机会在于缩小局部问题。块分解本身会限制可编辑方向，应把性能与计算同时记录。

## 6. 可执行的质量—总成本实验

本节是实验设计，不填入未实际执行的结果。主仓另有 `research/hcsn-shd-*` 分支；应先审查其代码、训练回执、数据划分和已完成结果，再确定需要补跑的比较。本章只读核对的 12 月 14 日 donor 目录不能用来断言全仓尚未开展 SHD。当前正在处理的动态场恢复、confinement、不变性、非停滞和导数验证，应使用各自的新实测结果；它们也不会被这里的后续真实数据方案替代。

### 6.1 继续扩展现有真实事件与跨模态任务

[SHD 官方数据页](https://zenkelab.org/resources/spiking-heidelberg-datasets-shd/)提供 20 类音频事件、700 个输入通道和官方 train/test 划分，原论文为 TNNLS 2022，DOI `10.1109/TNNLS.2020.3044364`。[D1] 既有 SHD 分支可以承担新动力学的真实 encoder 对照入口；无须重新把合成回忆当作全仓唯一任务。

使用官方训练集内部的 speaker 分组建立验证集，保持官方测试集冻结；模型使用相同事件输入与预处理。新增比较至少包括 HCSN、完全独立的普通平滑门控 RNN、参数接近的 GRU，以及具有适应态的 LIF 参照；已有符合该条件的训练结果直接复用并核验身份。精确事件梯度方法须遵守自己的模型适用条件，不能把任意 ALIF 换上普通事件公式后称其为 DelGrad。正式性能比较扩展至作者实现的强 SSM 和优化注意力。

后续事件视觉使用 CVPR 2017 的 DVS Gesture 原始任务与官方划分。[D2] 图文编码/检索可使用 ICCV 2015 Flickr30k Entities 的官方问题设定及图像划分。[D3] 先用相同冻结前端隔离融合模块，再用可训练前端评价编码器；单模态与图文结果不能直接合成为“所有模态训练”结论。

### 6.2 设计新的机制任务，避免旧回忆结果重复计数

新增任务应分别检验关联冲突更新、不同时间尺度的选择性保持、临界输入检测、同一连续信号的不同采样密度。每个任务的数据规则独立于金融通道。固定总物理时长的重采样与总时长趋零是两种不同干预，应分别给出结果。

消融矩阵至少分开：Call/Risk 双通道；单通道；固定边界；独立适应态边界；完全非金融核；有/无时间间隔；相同模型的 BP/ridge/局部直接编辑。这样才能发现性能来自边界、核形状、记忆门还是训练方法。

### 6.3 按到达目标质量的全部代价比较

定义总成本

\[
T_{\rm total}=T_{\rm preparation}+T_{\rm editor\ training}
+\sum_j(T_{\rm feature}+T_{\rm target}+T_{\rm solve}
+T_{\rm update}+T_{\rm validate}+T_{\rm rejected}).
\]

其中 target 生成中的 BP、候选前向、代理模型或 LLM 的编辑成本都应计入。若两个方法共享完全相同的预训练底座，可以另报增量成本，同时保留底座来源与摊销约定。

每个独立训练种子记录质量曲线、完成更新数、训练与推理耗时、峰值分配显存、稳定性失败和保持集退化；在预设验证质量下比较 `time-to-quality`，未达到者作为未达标记录，不能凭最后一步时间换算加速。种子是重复单位；测试样本数不能充当独立训练次数。至少报告匹配参数和匹配总时间两种视角，调参候选预算也应相同。

HeptaRuntime 优先在 Colab/Kaggle 的相同设备会话执行。精确记录 GPU、dtype、后端、编译、warmup 和同步时钟。若 HIA 方案使用原生融合，参照也使用其适用的优化后端；单独列出源码生成、编译和首次运行成本。数学核误差、训练质量和完整应用吞吐分别验收，最后才能判断整网优势。

### 6.4 对 2026 年末新编辑方法的成本范围补充

新增一手实现核查进一步支持区分编辑阶段和模型取得全过程。POME 的输入是已经存在的预训练与微调 checkpoint；作者实现先对两者的权重差作 FP64 SVD，再调整保留奇异值并加回底座。它不要求再次优化这些权重，但源模型训练、checkpoint 取得、矩阵分解和最终验证仍有成本；后处理不能被写成从数据开始替代源训练。[P1]

CRANE 的作者机构将其列为 NeurIPS 2026 论文；公开实现明确区分两个阶段：Taylor 校准按层块分别对 reasoning/tool-use 目标反向求梯度，GSP 投影器阶段则只做前向特征采集。因而“投影阶段仅前向”“不再作完整模型优化”和“整个流程没有 BP”是不同陈述。完整比较需要同时记录源 checkpoint、目标生成、校准反向、投影与评估成本，不能把新编辑论文一概称为零梯度训练替代。[C2][S24]

## 7. 正式一手来源索引

- **S1** Xiao et al. *Training Feedback Spiking Neural Networks by Implicit Differentiation on the Equilibrium State*. NeurIPS 2021. https://proceedings.neurips.cc/paper/2021/hash/79a49b3e3762632813f9e35f4ba53d6c-Abstract.html
- **S2** Holberg and Salvi. *Exact Gradients for Stochastic Spiking Neural Networks Driven by Rough Signals*. NeurIPS 2024. https://proceedings.neurips.cc/paper_files/paper/2024/hash/3855b10f44494f5ba4c283a00079f1e2-Abstract-Conference.html
- **S3** Klos and Memmesheimer. *Smooth Exact Gradient Descent Learning in Spiking Neural Networks*. Physical Review Letters 134, 027301 (2025). https://journals.aps.org/prl/abstract/10.1103/PhysRevLett.134.027301
- **S4** Göltz et al. *DelGrad: exact event-based gradients for training delays and weights on spiking neuromorphic hardware*. Nature Communications (2025). https://www.nature.com/articles/s41467-025-63120-y
- **S5** Van den Berghe et al. *Adaptive Surrogate Gradients for Sequential Reinforcement Learning in Spiking Neural Networks*. NeurIPS 2025. https://papers.nips.cc/paper_files/paper/2025/hash/d94b46ec30adee2bbb134f813fc9dde0-Abstract-Conference.html
- **S6** Dao and Gu. *Transformers are SSMs: Generalized Models and Efficient Algorithms Through Structured State Space Duality*. ICML 2024. https://proceedings.mlr.press/v235/dao24a.html
- **S7** Yang, Kautz and Hatamizadeh. *Gated Delta Networks: Improving Mamba2 with Delta Rule*. ICLR 2025. https://proceedings.iclr.cc/paper_files/paper/2025/hash/4904fad153f6434a7bcf04465d4be2cc-Abstract-Conference.html
- **S8** Lahoti et al. *Mamba-3: Improved Sequence Modeling using State Space Principles*. ICLR 2026. https://proceedings.iclr.cc/paper_files/paper/2026/hash/8abd2043b71a074278d5f687947bff9c-Abstract-Conference.html
- **S9** Sun et al. *Learning to (Learn at Test Time): RNNs with Expressive Hidden States*. ICML 2025. https://proceedings.mlr.press/v267/sun25h.html
- **S10** Dao et al. *FlashAttention: Fast and Memory-Efficient Exact Attention with IO-Awareness*. NeurIPS 2022. https://proceedings.neurips.cc/paper/2022/hash/67d57c32e20fd0a7a302cb81d36e40d5-Abstract-Conference.html
- **S11** Mitchell et al. *Fast Model Editing at Scale*. ICLR 2022. https://openreview.net/pdf?id=0DcZxeWfOPt
- **S12** Meng et al. *Locating and Editing Factual Associations in GPT*. NeurIPS 2022. https://proceedings.neurips.cc/paper_files/paper/2022/hash/6f1d43d5a82a37e89b0665b33bf3a182-Abstract-Conference.html
- **S13** Meng et al. *Mass-Editing Memory in a Transformer*. ICLR 2023. https://openreview.net/pdf?id=MkbcAHIYgyS ; 作者发表确认页 https://memit.baulab.info/
- **S14** Fang et al. *AlphaEdit: Null-Space Constrained Knowledge Editing for Language Models*. ICLR 2025. https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html
- **S15** Yang et al. *Fine-tuning Done Right in Model Editing*. ICLR 2026. https://proceedings.iclr.cc/paper_files/paper/2026/hash/74b8ccb5ad21871fd436867df19c35ac-Abstract-Conference.html
- **S16** Li et al. *Rethinking Residual Distribution in Locate-then-Edit Model Editing*. NeurIPS 2025. https://proceedings.neurips.cc/paper_files/paper/2025/hash/70d4ef44dc973586cfa3ea92b4868b72-Abstract-Conference.html
- **S17** Li et al. *Reinforced Lifelong Editing for Language Models*. ICML 2025. https://proceedings.mlr.press/v267/li25an.html
- **S18** Girdhar et al. *ImageBind: One Embedding Space To Bind Them All*. CVPR 2023. https://openaccess.thecvf.com/content/CVPR2023/papers/Girdhar_ImageBind_One_Embedding_Space_To_Bind_Them_All_CVPR_2023_paper.pdf
- **S19** Bolya et al. *Perception Encoder: The best visual embeddings are not at the output of the network*. NeurIPS 2025. https://proceedings.neurips.cc/paper_files/paper/2025/hash/57bc0a850255e2041341bf74c7e2b9fa-Abstract-Conference.html
- **S20** Li et al. *SPEED: Scalable, Precise, and Efficient Concept Erasure for Diffusion Models*. ICLR 2026. https://proceedings.iclr.cc/paper_files/paper/2026/hash/6d892051f91812700f427250e95e04f5-Abstract-Conference.html
- **S21** Ikram et al. *CrispEdit: Low-Curvature Projections for Scalable Non-Destructive LLM Editing*. ICML 2026, PMLR 306:49502–49525. https://proceedings.mlr.press/v306/ikram26a.html
- **S22** Li et al. *Modality-Decoupled Online Recursive Editing*. ICML 2026, PMLR 306:72428–72455. https://proceedings.mlr.press/v306/li26ji.html
- **S23** Ma et al. *More Edits, More Stable: Understanding the Lifelong Normalization in Sequential Model Editing*. ICML 2026, PMLR 306:84195–84250. https://proceedings.mlr.press/v306/ma26f.html
- **S24** Zhu et al. *CRANE: Constrained Reasoning Injection for Code Agents via Nullspace Editing*. IBM Research publication page, NeurIPS 2026, 2026-12-06. https://research.ibm.com/publications/crane-constrained-reasoning-injection-for-code-agents-via-nullspace-editing
- **C1** AlphaEdit 官方目标向量优化实现。https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py
- **C2** CRANE 作者实现的 Taylor 两次反向校准与前向 GSP 分工。https://github.com/rpi-nsl/CRANE/blob/main/src/README.md
- **P1** POME 作者代码与 checkpoint 后处理说明。https://github.com/NUS-HPC-AI-Lab/POME ; FP64 分解实现 https://github.com/NUS-HPC-AI-Lab/POME/blob/main/pome.py
- **D1** Cramer et al. *The Heidelberg Spiking Data Sets for the Systematic Evaluation of Spiking Neural Networks*. IEEE Transactions on Neural Networks and Learning Systems 33, 2744–2757 (2022). DOI https://doi.org/10.1109/TNNLS.2020.3044364 ; 作者数据页 https://zenkelab.org/resources/spiking-heidelberg-datasets-shd/
- **D2** Amir et al. *A Low Power, Fully Event-Based Gesture Recognition System*. CVPR 2017. https://openaccess.thecvf.com/content_cvpr_2017/papers/Amir_A_Low_Power_CVPR_2017_paper.pdf
- **D3** Plummer et al. *Flickr30k Entities: Collecting Region-to-Phrase Correspondences for Richer Image-to-Sentence Models*. ICCV 2015. https://www.cv-foundation.org/openaccess/content_iccv_2015/html/Plummer_Flickr30k_Entities_Collecting_ICCV_2015_paper.html

正式论文的可检索版本、代码实现和所报告的实验各有范围。本章未把未发表稿或只有接收不明的投稿当作已发表结果；也未把本次文献核对当作原作者代码的性能复现。
