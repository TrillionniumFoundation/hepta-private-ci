# HCSN 权重编辑、无 BP 更新与项目 WSP：研究恢复版

日期：2026-12-27。本文是执行器临时目录丢失后的恢复与更新版，不宣称与丢失的早稿字节相同。正式论文的年份与主要结论重新对照作者或会议原始页面；仓库历史结论使用固定提交链接。本轮时序扩展使用重新执行得到的独立回执，未重造失联运行记录。

## 1. 结论与需要分开的三个问题

**HCSN 的解析结构可以替代一部分 BP 更新；目前证据不支持它已替代全模态模型从零训练。** 可直接求解的是条件明确的问题：冻结特征下的读出、已知下一状态所需的控制、固定仿射 head 下的局部监督目标，以及具有足够共享特征自由度的有限单 cell 轨迹。这里确实可以修改非线性动力学的控制权重而不调用 cell VJP。未知的深层内部目标、表示学习、跨模态对齐和无界时长信用分配仍是其他问题。

需要分别回答：

1. **执行问题**：给定权重，神经元与网络如何推进、是否可微、是否稳定？解析场、单调根和离散伴随解决这一层的一部分。
2. **局部写入问题**：给定合适内部目标，哪些共享权重能实现它，同时保留指定旧行为？逆映射、约束最小二乘和顺序编辑处理这一层。
3. **任务发现问题**：从文本、图像、音频或奖励中，如何获得有用的表示和内部目标？闭式局部解本身没有给出这个答案；固定 head 投影只解决了其中一个明确子问题。

不能把“局部更新不调用反传”“网络整体不用梯度”“训练总时间更短”当成同一句话。ROME/MEMIT/EMMET 等主要编辑已训练模型；TTT/DeltaNet 的局部学习状态仍位于需要整体训练的架构中；ES 则是另一种整体优化路线。它们提供不同的比较对象。[1–3, 9–13]

## 2. 正式文献：哪些结果可借鉴

下表中的年份是正式发表年份。尤其 **AlphaEdit 是 ICLR 2025，不是 2026**。表内描述是对各论文受限问题的概括，不把作者的实验结果自动转成 HCSN 的结果。

| 工作 | 正式来源 | 与 HCSN 有关的内容 | 不能直接推出的结论 |
|---|---|---|---|
| ROME | NeurIPS 2022 [1] | 对已有事实关联定位并作低秩权重修改 | 不等于获得从零学习视觉、语言表示的算法 |
| MEMIT | ICLR 2023 [2] | 将批量目标写入多个已有中间层 | 批量可写不等于无限顺序保留容量 |
| EMMET / unified framework | Findings EMNLP 2024 [3] | 把 ROME/MEMIT 放入保留与记忆的共同目标；比较等式约束和最小二乘 | 线性局部可行性不能替代整网验证 |
| AlphaEdit | ICLR 2025 [4] | 把编辑方向投影到保留表示的零空间 | 保留表示之外的输入、漂移后的特征及数值截断没有自动保证 |
| BetaEdit | IJCAI 2026 [5] | 分析近似零空间泄漏及顺序编辑，结合历史信息控制干扰 | 满秩保留矩阵仍没有免费的严格非零更新空间 |
| MoEEdit | ICLR 2026 [6] | 专家级零空间、路由输入保留及分块求解 | 只保住专家输出并不能保证整个路由稳定 |
| M-ORE | ICML 2026 [7] | 模态分离的局部统计、固定低秩编辑空间、Sherman–Morrison 递推 | 每次编辑开销相对历史长度为常数，不是相对宽度、秩或整个编码器为常数 |
| AnyEdit++ | ICML 2026 [8] | 依 Bayesian Surprise 划分长知识内容并进行编辑 | 长内容编辑不等于从零学习一般序列任务 |
| TTT | ICML 2025 [9] | 把可学习模型作为循环隐藏状态，在线做自监督更新 | 内循环更新不消除输入投影和外层模型的训练 |
| DeltaNet | NeurIPS 2024 [10] | delta-rule 关联记忆及沿序列并行训练 | 局部记忆写入不是已证明的全网无 BP 学习 |
| Gated DeltaNet | ICLR 2025 [11] | 遗忘门与定向记忆修改相结合 | 遗忘提升可写性时也需要计量保留损失 |
| EGGROLL | ICML 2026 [12] | 以低秩扰动提高 ES 的 GPU 算术强度；含整数循环语言模型预训练实验 | 报道的约百倍加速不能写成相对 BP 的百倍加速 |
| Memory Savings at What Cost? | ICML 2026 [13] | 同时比较 BP、checkpointed BP、前向 AD 与零阶优化的内存、计算、质量和收敛 | 节省 activation memory 不保证更低总成本 |

### 保留零空间的含义

对保留设计矩阵 K，严格约束是 `K ΔΘ=0`。若 K 满列秩，唯一更新是零。用较大的奇异值阈值获得“近似零空间”时，实际 `K ΔΘ` 可以非零；编辑次数增加、上游表示变化或动态状态变化后，这些误差可能累积。BetaEdit 对近似保留和历史更新的讨论，正好对应 HCSN 必须测量的失效方式，而不是绕过这个线性代数事实。[4,5]

MoEEdit 对路由的处理提示：将来若 HCSN cell/organ 之间有可学习选择器，要把选择器输入、激活分布和实际选路加入保留面板。M-ORE 提示文本与视觉投影不宜未经检查就共用一套统计；当 encoder 改变时，原统计和保留特征也可能失效。这些是架构设计上的借鉴，尚非本仓库已完成的多模态验证。[6,7]

### 无 BP 训练并非逻辑上不可能

EGGROLL 的正式论文报告了无需梯度的整数循环语言模型预训练，以及其他训练场景的实测结果。因此不能断言“一切有用表示都只能靠 BP”。但其 GPU 收益来自针对 ES 扰动结构的设计；比较背景是朴素 ES 和相关实验，不是任意架构上相对 BP 的统一加速。[12]

HCSN 的代价还包括特殊函数、边界逆解、每步隐式根、候选验证及保留集自由重放。低秩扰动对稠密矩阵乘法的好处不自动覆盖这些部分。Memory Savings 的研究也说明应把 checkpointed BP 放进基线，并报告达到相同质量所需的总计算，而不是只比较某一步的显存。[13]

## 3. 仓库已有证据，不能重复包装为本轮首创

以下历史记录在静态基线 `c56c787266bb3f56fc28bab0330014bd4688e9c8` 上重新读取。它们比“解析求解成功，所以模型更好”更有约束力。

| 既有实现 | 已验证内容 | 原样保留的结果边界 |
|---|---|---|
| [frozen_readout_rls](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c56c787266bb3f56fc28bab0330014bd4688e9c8/tools/hcsn/frozen_readout_rls_20261222/README.md) | 冻结真实历史特征上的 batch ridge 与 RLS 一致 | 开发集正确数 `1135/1495 → 1019/1495`；平方目标下降，分类变差 |
| [frozen_readout_ce](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c56c787266bb3f56fc28bab0330014bd4688e9c8/tools/hcsn/frozen_readout_ce_20261222/README.md) | 固定 head 的精确 CE 梯度、Hessian 与四次 Newton 更新 | 开发 CE 改善，正确数 `1135 → 1127`；使用解析导数，不是完全无梯度 |
| [feedback_edit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c56c787266bb3f56fc28bab0330014bd4688e9c8/tools/hcsn/feedback_edit_20261221/README.md) | 已有真实前向候选接受门 | 拟合面板改善，开发正确数 `1135 → 1133`；继承方向含解析 CE 信息 |
| `fixed_upper_moving_implicit_edit_20261222` | 已知 margin/Risk 下一状态的严格逆解及数值误差预算 | 内部目标由外部提供，且共享控制必须可实现 |

历史 head 求解的毫秒时间排除了生成那些 body 特征、历史搜索及完整验证的成本。已暴露的开发集也不能重新称为未触碰测试集。本轮新增的是保留/版本/实际重放机制和受限监督目标发现，不重新声称发明了 RLS、局部逆解或前向接受门。

## 4. 已实现的条件编辑问题

设 X 为新特征的含截距设计，K 为要保留的设计，Θ₀ 为当前 drive/logit 参数，U* 为物理逆解给出的目标控制。取 Q 为 `ker(K)` 的正交基，求

\[
B_* = \arg\min_B\|XQB-(U_*-X\Theta_0)\|_F^2+\lambda\|B\|_F^2,
\qquad \Delta\Theta=QB_*.
\]

实际实现解增广最小二乘，不显式形成正规方程逆矩阵。它先计算不可约控制残差，再检查更新范数、目标残差和实际 `K ΔΘ`。正则化通常引入非零偏差，因此“求解器成功”还不是目标实现证明。

[顺序保留编辑模块](../../tools/hcsn/sequential_preserved_edit_20261227/README.md) 将候选绑定到来源哈希、模型配置、原状态对象、特征版本和 evaluator 版本。接受时重新执行实际锚点及旧/新完整重放；任务必须改善，指定保留轨迹漂移必须在预算内，才在锁内一次替换状态。异常和拒绝不改权重，原子性范围是进程内。版本字符串属于调用者契约，不证明外部 feature_fn 或评价器的语义正确。

[9 项资格记录](../../tools/hcsn/sequential_preserved_edit_20261227/QUALIFICATION.json) 包含三次顺序编辑和容量耗尽、近似零空间泄漏、陈旧来源/特征/状态、异常及可写缓冲区复用等负例。一个候选的局部锚点误差约 `5.7e-13`，却产生 `0.0671656` 的实际保留轨迹漂移，被正确拒绝。它们是合成功能验证，没有真实任务泛化或训练速度结论。

## 5. 从外部监督到完整有限轨迹：本轮的实际进展

固定仿射 head 为 `Yhat=ZA+c`，残差 `R=Y−Yhat`，最小范数内部方向为 `D=RA⁺`。令 `P=DA`，则

\[
\|R-\alpha P\|_F^2=\|R\|_F^2-\alpha(2-\alpha)\|P\|_F^2.
\]

这给出了一个可计算的任务方向；head 行空间外的残差不可由该 pair 消除。单步模块限制步幅、严格检查物理可达性，然后实际拟合和验收。[单步资格](../../tools/hcsn/supervised_target_edit_20261227/QUALIFICATION_current.json) 中两条合成样本的真实平方损失由 `0.0499264031` 降至 `0.0359102547`，12 步保留轨迹观测漂移为零。部分账目为 `4+2+28=34` 个真实 cell step、零 VJP；逆几何与线性代数另有成本。

[时序扩展](../../tools/hcsn/temporal_target_edit_20261227/README.md) 进一步自行运行真实基线，对全部选定时刻或终端 mask 投影，使用一个共同 α。每次缩步都从原始初态重新规划，逐时调用 `prepare_targets`，并在**计划中的旧状态**上重新计算特征。未监督时刻的 pair 保持原值，是额外的充分限制，不是全部终端控制策略的刻画。

物理可达仍不够。若堆叠的计划设计与控制为 Xα、Uα，则精确共享实现要求

\[
(I-X_\alpha X_\alpha^+)U_\alpha=0.
\]

带保留约束时，要求 `Uα−XαΘ₀` 的每一列落入 `range(XαQ)`。精确拟合、相同初态/输入及固定确定性 feature_fn 给出自由重放一致的时间归纳。近似拟合可能随时间放大，仍须真实接受门。[完整理论](../../tools/hcsn/temporal_target_edit_20261227/THEORY.md)

[恢复后独立执行的完整回执](../../tools/hcsn/temporal_target_edit_20261227/QUALIFICATION_recovered.json) 通过 30 项检查：

| 合成情形 | 真实平方损失：前 → 后 | 决定 |
|---|---|---|
| 6 个监督时刻 | `0.0218984088 → 0.000591249165` | 接受 |
| 只监督终端 | `0.0057819761 → 0.000156111276` | 接受 |
| 全序列可达性回退，α=0.125 | `0.1887088357 → 0.144480202350` | 接受 |
| 计划/实际状态特征均重算 | `0.0218984088 → 0.000591249165` | 接受 |
| 错用基线轨迹的旧特征 | `0.0218984088 → 0.024012106454` | 拒绝 |

最后一项的 teacher-forced 损失仅约 `0.000591249165`，锚点误差约 `3.25e-12`，实际自由重放却变差。这说明不能以局部拟合代替完整轨迹验证；与 WILD 对模型编辑评价方式的批评在逻辑上相呼应，但它们是不同模型上的独立证据。[14]

可行样例使用 **6 维 one-hot 时间输入、T=6、14 个仿射控制参数**，其中两个 bias 受零输入保留约束固定。它提供六个独立可编辑方向，是条件可实现性验证。成功后加入这六行历史，保留设计可以满列秩；不能因此声称固定低维输入、无限顺序编辑或无界时长总能拟合。另有 T=2 常量特征反例：完整计划物理可达，却要求两个不同控制，共享参数必须拒绝。

整个恢复资格共计 272 次真实 cell 调用、3,211 次隐式根方程求值、零 cell VJP。该计数覆盖多个成功及失败对照，不是单个训练更新的成本；仍未逐项计量几何逆解、SVD、特征运算、来源检查及 I/O。

## 6. Hepta 项目 WSP 的作用与已知边界

此处 WSP 指用户的 **Hepta Weight-Space Programming 项目**，不把同名外部概念或论文当作其证明。本报告核对了并发提交 [c1024d731ec166ea1ba421d9ef15415785da47c6](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c1024d731ec166ea1ba421d9ef15415785da47c6) 的元数据及两份主要结果说明；没有重跑其私有原始调用或全部求解链。

[原生控制结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c1024d731ec166ea1ba421d9ef15415785da47c6/research/wsp_continuation_20261226_29b5/native_root_control/NATIVE_CONTROL_RESULTS.zh.md) 记录 127,458 次原生控制调用，另有固定 80 个旧输入上的 248 次原生调用与完整模型预测。控制内核通过 u64 操作判断 F64 位型的有限性、次序和零；**没有浮点算术、模型数组或外部内存访问**。因此该结果不能表述为完整 HCSN 已在 HIA 原生执行 FP64 训练。

[共同策略结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c1024d731ec166ea1ba421d9ef15415785da47c6/research/wsp_continuation_20261226_29b5/common_policy_attainment/COMMON_POLICY_FINDINGS.zh.md) 在两个冻结开发上下文和两种环境律中，对相对各自父策略的最小 J 增益给出约 `0.10125` 的精确闭合。它利用既有有限 oracle 的上界和同一个可观察根策略；没有重新训练权重，也没有证明一般神经网络权重最优、未知世界泛化或一般全局 NDU。记录中的调用价格不包含全部辅助推理 CPU 成本。

结合 HCSN，WSP 适合承担可审核的外层构造工作：选择受约束参数块、提出明确目标、组合解析求解与局部程序变更、生成验证任务、读取实际反馈并接受或回退。HCSN 的 U/V、边界余量、Risk 与恢复参数有显式语义，能让这类程序更容易定位和验证。这个推断依赖目标、可达域、共享容量和真实行为评价，不是从“可以读写权重”直接推出“无需学习任何表示”。

HIA 可承担有契约的执行部分，如输入/输出检查、边界松弛、控制流、定点近似或将来有误差预算的数值核。其价值是让候选程序与实际机器行为之间的关系可检查；实现某个整数控制核，不自动提供矩阵数值 ABI、特殊函数、梯度系统或全网性能。原生化应逐个核、逐个数值 profile 验收，且保留失败尝试和完整成本。

## 7. 复杂度与训练时间如何公平比较

下列是常规稠密算法量级，实际硬件与稀疏结构可改变常数或算法选择，不能作为现成速度结论。

| 工作 | 主要计算与存储 |
|---|---|
| 冻结 d 维特征的 RLS | 每样本通常 O(d²) 更新及 O(d²) 统计量；特征生成另算 |
| 保留矩阵 K 的 SVD | 若 K 为 m×d，通常 O(md·min(m,d))；统计压缩有额外误差/秩选择条件 |
| 保留零空间维数 k 的增广拟合 | T 个目标、两个控制下通常 O(Tk²+k³)，并保存设计与分解 |
| 时序目标规划 | 真实基线 T 步，加每次共同缩步中的顺序几何逆解和特征重建 |
| 候选验收 | 实际锚点、旧/新任务、所有声明保留轨迹；失败候选也计账 |
| 稠密 HCSN 前向 | L 层宽 w、T 时刻约 O(TLw²)，另加通道与求根成本 |
| 普通 BPTT | 保存或重算轨迹；前向状态小不等于训练常数内存 |

本轮 one-hot 示例让特征维数随 T 增长，因此不能把它的有限拟合能力与固定维度循环网络的长序列成本混为一谈。外层 WSP 若由模型生成程序，还要计入该模型的推理、候选构造、定位、失败尝试及验证；复用已有表示时也要明确其来源和历史成本。

有效比较应在相同数据、目标、前端、输出头、精度和硬件上，报告达到预先声明质量与保留约束的总 wall time、峰值内存、实际工作量、失败率与多个随机种子结果。至少包含 BP、checkpointed BP、适用时的解析编辑/局部更新，以及可承受预算下的零阶或 ES 基线。单独报告成功编辑耗时和首次建统计耗时，不混用冷启动、缓存和摊销口径。[13]

## 8. 与 SNN、Transformer、SSM 的比较边界

EventProp 已在硬阈值 SNN 中利用正确事件跳跃导数进行精确反传；HCSN 不应把“脉冲网络终于能用 BP”作为首创。[15] CfC 早已研究连续时间神经网络的闭式近似，因此“有解析表达式”本身也不足以构成新颖性。[16] 值得检验的是 HCSN 特定自由边界语义、条件逆解、状态可达性和可编辑性是否带来更好的任务/成本权衡。

Transformer 的显式内容寻址、SSM/DeltaNet 的固定规模状态与记忆更新、SNN 的事件稀疏性，分别解决不同问题。Mamba-2、DeltaNet 和 Gated DeltaNet 已有针对现代硬件的训练算法；不能只用朴素 Transformer 或未优化 SNN 作为比较对象。[10,11,17]

建议先做固定前端的时序编码器比较，再评估需要学习前端的多模态任务。统一输入时间轴、有效上下文、参数与状态预算、任务头、训练数据和保留面板。离散 spike 的稀疏加法与 HCSN 的连续特殊函数/求根应按实际执行计费。长程检索、跨模态对齐、噪声/缺失模态、任务切换和连续编辑均应有独立留出评价。

本轮结果支持继续研究“可微动力学 + 条件解析编辑 + WSP 外层构造”的组合。它没有建立全模态模型的普适 BP 替代定理，也没有给出优于现代 Transformer、SNN 或 SSM 的同质量训练时间实测。

## 9. 原始来源索引

1. Meng et al. **Locating and Editing Factual Associations in GPT**，NeurIPS 2022。[会议页面](https://proceedings.neurips.cc/paper_files/paper/2022/hash/6f1d43d5a82a37e89b0665b33bf3a182-Abstract-Conference.html)。
2. Meng et al. **Mass Editing Memory in a Transformer**，ICLR 2023。[作者项目与代码入口](https://memit.baulab.info/)。
3. Gupta, Sajnani, Anumanchipalli. **A Unified Framework for Model Editing**，Findings EMNLP 2024。[ACL Anthology](https://aclanthology.org/2024.findings-emnlp.903/)。
4. Fang et al. **AlphaEdit: Null-Space Constrained Knowledge Editing for Language Models**，ICLR 2025。[会议页面](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html)。
5. Liu, Liu, Li. **BetaEdit: Null-Space Constrained Sequential Model Editing**，IJCAI 2026。[正式论文页面](https://ijcai.org/proceedings/2026/508)。
6. Gu et al. **MoEEdit: Efficient and Routing-Stable Knowledge Editing for Mixture-of-Experts LLMs**，ICLR 2026。[会议页面](https://proceedings.iclr.cc/paper_files/paper/2026/hash/da8abfd153886b745278b40b5df0be93-Abstract-Conference.html)。
7. Li et al. **Modality-Decoupled Online Recursive Editing**，ICML 2026。[PMLR](https://proceedings.mlr.press/v306/li26ji.html)。
8. Tian et al. **AnyEdit++: Adaptive Long-Form Knowledge Editing via Bayesian Surprise**，ICML 2026。[PMLR](https://proceedings.mlr.press/v306/tian26e.html)。
9. Sun et al. **Learning to (Learn at Test Time): RNNs with Expressive Hidden States**，ICML 2025。[PMLR](https://proceedings.mlr.press/v267/sun25h.html)。
10. Yang et al. **Parallelizing Linear Transformers with the Delta Rule over Sequence Length**，NeurIPS 2024。[会议页面](https://proceedings.neurips.cc/paper_files/paper/2024/hash/d13a3eae72366e61dfdc7eea82eeb685-Abstract.html)。
11. Yang, Kautz, Hatamizadeh. **Gated Delta Networks: Improving Mamba2 with Delta Rule**，ICLR 2025。[会议页面](https://proceedings.iclr.cc/paper_files/paper/2025/hash/4904fad153f6434a7bcf04465d4be2cc-Abstract-Conference.html)。
12. Sarkar et al. **Evolution Strategies at the Hyperscale**，ICML 2026。[PMLR](https://proceedings.mlr.press/v306/sarkar26a.html)。
13. Panchal et al. **Memory Savings at What Cost? A Study of Alternatives to Backpropagation**，ICML 2026。[PMLR](https://proceedings.mlr.press/v306/panchal26a.html)。
14. Yang et al. **The Mirage of Model Editing: Revisiting Evaluation in the Wild**，ACL 2025。[ACL Anthology](https://aclanthology.org/2025.acl-long.745/)。
15. Wunderlich, Pehle. **Event-based backpropagation can compute exact gradients for spiking neural networks**，Scientific Reports 11, 12829，2021。[论文](https://www.nature.com/articles/s41598-021-91786-z)。
16. Hasani et al. **Closed-form continuous-time neural networks**，Nature Machine Intelligence 4, 992–1003，2022。[正式页面](https://www.nature.com/articles/s42256-022-00556-7)、[作者机构保留 PDF](https://research-explorer.ista.ac.at/download/12147/12355/2022_NatureMachineIntelligence_Hasani.pdf)。
17. Dao, Gu. **Transformers are SSMs: Generalized Models and Efficient Algorithms Through Structured State Space Duality**，ICML 2024。[PMLR](https://proceedings.mlr.press/v235/dao24a.html)。
