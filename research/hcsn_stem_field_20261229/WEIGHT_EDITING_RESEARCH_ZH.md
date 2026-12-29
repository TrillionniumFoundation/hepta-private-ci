# HCSN 干细胞的无梯度权重构造：一手研究核查与实现建议

核查日期：2026-12-29（America/New_York）。本笔记只覆盖外部研究与可实现的数学模块，尚未审阅当前仓库，因此不声称某个仓库架构已经最优。下文“建议”是针对 Hepta 需求的设计推论，不是文献已经证明 Hepta 能实现通用 RSI。

## 1. 直接结论

可以把有明确语义的状态、知识约束、算子和动作契约编译为权重，再以解析线性代数进行局部编辑。适合当前实施的基座是：固定且可检查的 HCSN 动力学、明确的状态特征、可编辑的知识/策略/读出参数、分化增量，以及独立于候选编辑的评价器。这个路线不要求 GPU 反向传播；CPU QR、SVD、Cholesky 和递推最小二乘即可完成有限规模的参数构造。

现有权重编辑论文主要利用预训练模型已经形成的表示。编辑成功不等于获得了原本不存在的语言、视觉或行动泛化能力。逐条编入知识的工程原型可以有用，但要称为 foundation model，必须额外证明其跨任务迁移、组合泛化、多模态语义和长期学习能力。

还要区分“最后一次权重更新有闭式解”与“整个编辑过程无梯度”。AlphaEdit 官方 `compute_z.py` 明确以 Adam 优化目标隐向量，包含 `requires_grad=True` 和 `loss.backward()`。直接调用这条默认路径不满足完全不用反向传播的要求。HCSN 应优先使用由显式语义契约定义的键和值，避免把目标隐向量优化藏在权重写入前处理里。[S7]

## 2. 核实过的论文及其适用范围

| 方法 | 已核实发表状态 | 可借鉴的部分 | 对 Hepta 的边界 |
| --- | --- | --- | --- |
| ROME | NeurIPS 2022 | 单次事实的局部、低秩参数修改 | 需要已形成的事实表示；不能凭它从空白权重构造通用语言能力 [S1] |
| MEMIT | ICLR 2023 | 批量关联编辑、跨编辑层分配残差 | 多层编辑会改变后续输入表示；局部线性解不是全网络无干扰保证 [S2] |
| EMMET | Findings EMNLP 2024 | 把批量编辑写成等式约束；与 MEMIT 的保留/写入目标统一 | 等式可行性和条件数必须检查；实际正则化会改变精确等式性质 [S3] |
| WISE | NeurIPS 2024 | 主参数记忆、旁路编辑记忆与路由；长期编辑分片 | 它的实现包含学习过程；分化可以借鉴隔离，不能把分支隔离等同于能力获得 [S4] |
| AlphaEdit | ICLR 2025 | 把修改投影到保留键的零空间 | 只对指定、固定的键有局部保证；近似零空间与表示漂移需另测 [S5, S7] |
| AnyEdit | ICML 2025 | 把长知识拆成可编辑片段，检验长输出一致性 | 该文采用自回归编辑；Hepta 可借鉴分解思想，无须采用其生成骨架 [S6] |
| NSE | ACL 2025 长文 | 处理多轮编辑中的目标状态和神经元选择 | 稳定的是特定编辑协议，不是开放式自我改写已经成立 [S8] |
| HSE | NeurIPS 2025 | 旧知识删除、领域隔离与参数回放 | 生物启发是设计来源；不能据此宣称具备生物细胞等价能力 [S9] |
| OTE–SE Alignment | ICML 2026 | 用累计约束对齐一次性和连续编辑；处理冲突与删除 | 等价结论有固定表示和所分析优化目标的条件 [S10] |
| StableEdit | ICML 2026 | 运行统计、白化与正则化抑制长期编辑漂移 | 文献讨论值梯度归一化；严格无梯度路径只能借鉴其尺度控制思想 [S11] |
| BetaEdit | IJCAI 2026 | 近似零空间泄漏、历史约束和周期刷新 | 保护键张成全空间时真实零空间为零；阈值截断会引入泄漏 [S12] |
| RLSEdit | IJCAI 2026 | 累计二次目标及 Woodbury 递推，单次代价不随历史条数线性增长 | 权衡式解不保证每条新旧知识都精确满足；仍需约束冲突策略 [S13] |
| MoEEdit | ICLR 2026 | 编辑专家同时检查路由输入和路由分布 | 分化细胞类似专家时，不能只校验专家局部输出 [S14] |
| EvoEdit | Findings ACL 2026 | 连续更新保留子空间，对齐新旧编辑表示 | 仍受固定键、近似计算和剩余维度约束 [S15] |

这里只列已检索并打开官方会议、论文库或作者代码的资料；不把检索不到的所谓 2026 后续成果列作事实。

### 2.1 权重空间编程与直接构造的相邻研究

Tracr（NeurIPS 2023）展示了把明确的 RASP 程序编译成网络权重，例子包括排序、括号检查和频率计算。这支持“把已说明的算法直接变成权重”作为实际工程路线，但它不是从空白权重自动取得开放领域语义的证明。[S16]

Text-to-LoRA（ICML 2025）由训练过的超网络从任务描述生成适配器；Doc-to-LoRA（ICML 2026）由元学习过的超网络把文档上下文变成适配器。两者在生成新适配器时可以只做一次前向计算，但依赖已经训练过的编译器和目标语言模型，不能改写为“整个系统没有训练”。[S17, S18]

Program-as-Weights（作者项目页标注 NeurIPS 2026，官方会议下载目录也列出同名论文）采用编译器/解释器接口，从自然语言规格生成可复用的神经程序；作者说明其编译器和权重映射器经过训练。它与 Hepta WSP 的任务封装、版本化和复用需求接近，但其传统 LLM 基座不符合本次从 HCSN 直接构造的目标。[S19]

《Compile by Training》（EMNLP 2026 System Demonstrations）则明确用教师生成样例再训练适配器；本次严格无 GPU 训练的路径不能直接采用这一步。可以借鉴其编译后独立执行与组合接口。[S20]

## 3. 首选的解析编辑算子

本节用标准线性代数重新写出适合实现的约束形式。它是设计建议，不声称为新论文贡献。

令固定 HCSN 特征为 \(\phi(x,s)\in\mathbb R^d\)，读出或动作评分为 \(y=W\phi\)，\(W\in\mathbb R^{o\times d}\)。保护键矩阵为 \(A\in\mathbb R^{d\times p}\)，待编辑键为 \(B\in\mathbb R^{d\times m}\)，目标输出为 \(Y\in\mathbb R^{o\times m}\)。求更新 \(\Delta\)：

\[
\min_\Delta\|\Delta\|_F^2,
\qquad \Delta A=0,
\qquad \Delta B=Y-WB=:R.
\]

取正交投影 \(P=I-AA^\dagger\)，\(Q=PB\)。精确解存在当且仅当

\[
R=RQ^\dagger Q.
\]

满足时最小 Frobenius 范数更新是

\[
\Delta_*=RQ^\dagger P.
\]

由于 \(Q\) 的列在 \(P\) 的像空间内，\(Q^\dagger P=Q^\dagger\)，实现可省去最后一个乘法，但应保留显式残差检验。可行性条件等价于 \(\ker Q\subseteq\ker R\)：被特征映射混在同一方向的输入不能被同一个确定性线性读出赋予互相矛盾的目标。

验证很直接：\(PA=0\) 给出保护约束；\(\Delta_*B=RQ^\dagger Q=R\) 给出编辑约束；任何多余的自由零空间分量只会增加范数。应以 SVD/QR 求解，避免显式构造病态逆矩阵。

建议返回的编辑结果至少包括 `accepted`、`reason`、保护秩、剩余秩、最小有效奇异值、条件数、更新范数、新约束残差、保护残差和候选版本。不可行时拒绝写入，或者在明确语义下分配新的特征/细胞容量，不能静默用伪逆把矛盾“平均解决”。

### 3.1 近似零空间的泄漏必须显式记录

如果实现用 \(P_\tau\) 将很小的奇异方向当成零，则 \(P_\tau A\) 通常非零。对于 \(\Delta=ZP_\tau\)，

\[
\|\Delta A\|\leq\|Z\|\,\|P_\tau A\|.
\]

这给出可以直接测试的泄漏上界。每次编辑应报告实际 \(\|\Delta A\|\)，并对累计漂移单独设阈值。不要用“投影了”替代误差检查。BetaEdit 的原文专门指出真实保留协方差往往满秩，截断阈值因此是实际方法的重要近似。[S12]

### 3.2 保护局部读出不等于保护递归状态

若上游特征也从 \(\phi\) 改成 \(\phi+\delta\phi\)，则输出变化是

\[
\delta y=\Delta\phi+(W+\Delta)\delta\phi.
\]

即使第一项为零，第二项仍然可能破坏行为。对 HCSN 这尤其重要：编辑动力学、reset 或 first-passage 参数会影响之后整条状态轨迹。应把读出编辑和状态生成元编辑分成不同验证路径；后者必须重放保留任务的完整轨迹。

## 4. 软约束路径：累计统计与递推写权重

如果任务允许误差，使用一个明确的累计目标，而不是每轮只拟合最新样本。以列向量特征记号，可定义

\[
J_t(W)=\lambda\|W-W_0\|_F^2
+\mu\|(W-W_0)A\|_F^2
+\sum_{i\leq t}\|WK_i-V_i\|_F^2,
\quad\lambda>0,\ \mu\geq0.
\]

其充分统计为

\[
S_t=\lambda I+\mu AA^\top+\sum K_iK_i^\top,
\qquad
T_t=\lambda W_0+\mu W_0AA^\top+\sum V_iK_i^\top,
\qquad
W_t=T_tS_t^{-1}.
\]

记 \(H=S_{t-1}^{-1}\)，新块 \((K,V)\) 的递推为

\[
G=HK(I+K^\top HK)^{-1},
\quad
W_t=W_{t-1}+(V-W_{t-1}K)G^\top,
\quad
H_t=H-GK^\top H.
\]

这条路径可在 CPU 执行，无需反向传播。建议用平方根更新或周期性 Cholesky 重建控制数值误差；单元验证是递推解与同一数据的批量解一致。其依据与 RLSEdit、OTE–SE Alignment 的累计约束思想一致，但不要把本式与原论文所有目标、符号和假设混为一谈。[S10, S13]

如旧知识被新知识替代，应先通过标识符移除旧约束的贡献，再加入新约束；不能把同一上下文的互相矛盾目标同时列为硬约束。时间、版本、环境或作用域有意义时应进入键。删除导致正定性风险时应重建统计，而不是未经检查连续做数值降秩。

## 5. 与 HCSN、参数场和 HIA 的结合建议

### 5.1 参数场只把已经说明的约束变成权重

可令参数字段 \(\theta(\xi)=\theta_0(\xi)+\sum_j c_j\psi_j(\xi)\)，将观测、初值、边界值和动作契约写成有限约束。当被编辑参数对这些约束是线性的，直接解系数；非线性的生成元、reset 和 first-passage 边界必须另行处理，不能把一般 FBSDE 的边界反演宣称成闭式参数构造。

将知识来源、参数位置、适用域和验证域绑定到每次编辑。直接填写由显式逻辑、数值算子或控制规律得到的权重是可执行路径；任意开放语义转成高维隐向量的映射不是自动给定的。

### 5.2 干细胞和分化

建议基座共享状态协议、受控动力学、记忆接口和编辑器，分化体持有独立输出头、参数增量、约束集与评价任务。细胞分裂先创建语义相同、存储隔离的子体；分化随后添加新约束。必须测试子体写入不会改变亲本或兄弟细胞，合并分化结果须重新检查约束冲突和路由行为。

器官应有自己的整体验证：局部细胞都正确，不代表组合任务可完成。通信延迟、共享状态、工具执行失败和重复动作都可能破坏成功率。MoEEdit 提示了与此相关的具体风险：专家参数更新会改变后续路由。[S14]

### 5.3 HIA 适合固定 ABI 与可重放编辑

应在 HIA 中实现推理、状态迁移、读出、编辑计划检查和原子提交；CPU 参考解可用于数值对照。若先由 Python 生成权重，再由 HIA 执行，应明确标记这条边界，直到 HIA 独立生成并验证同样权重后才称为完全原生。

编辑事务至少绑定：基座版本、特征映射版本、输入约束、候选权重、数值容差、验证结果、回滚信息。这里的版本/完整性校验是工程一致性用途，不涉及研究或削弱密码系统。

## 6. 推荐实验与失败判据

| 实验 | 应测结果 | 失败意味着什么 |
| --- | --- | --- |
| 精确可行编辑 | 新约束残差与保护残差达到指定精度 | 解算器、维度或投影实现有错 |
| 矛盾重复键 | 拒绝写入且原权重逐字节不变 | 静默平均会掩盖语义冲突 |
| 满秩保护集 | 无非零精确编辑空间时拒绝 | 不能把近似零空间当作精确零空间 |
| 近共线编辑 | 条件数、更新范数与容差都有记录 | 高成功率可能由数值爆炸换来 |
| 连续 1/10/100/1000 次编辑 | 早期编辑、未编辑任务、路由、动态稳定性曲线 | 只测最后一轮不能发现累积退化 |
| 批量与递推一致性 | 同固定目标下权重/输出一致 | 历史统计或删除处理有错误 |
| 特征漂移负对照 | 改上游编码器后应触发失效或重新验证 | 固定键局部保证被误用到全网络 |
| 分裂隔离 | 修改子体后亲本与兄弟行为不变 | 权重/状态别名破坏分化独立性 |
| 组合泛化 | 保留关系、操作顺序、对象组合的独立测试 | 只记住训练条目，不具有迁移 |
| 多模态与设备任务 | 原始观测到实际工具结果的闭环成功 | 合成特征分类不等于图像理解或设备操作 |
| 自编辑循环 | 自生成候选在隐藏任务上提高，旧任务退化受控，可回滚 | 候选能写权重不等于具有持续自改进 |

至少比较固定未编辑基座、直接无保护写入、硬约束投影、累计软约束、同容量符号/规则基线。任务结果应按定义统计，不能把模拟工具回执算作真实设备完成。评估用的隐藏任务、通过条件和资源限制不应由候选编辑器自行修改。

## 7. 一手来源及引用标识

父代理在最终使用下列网页引用之前，需要自己打开相应 URL；这份表给出已核实的来源，不代表父代理已经读取。

| 编号 | 来源与 URL | 本代理网页引用 |
| --- | --- | --- |
| S1 | ROME，NeurIPS 2022：<https://proceedings.neurips.cc/paper_files/paper/2022/hash/6f1d43d5a82a37e89b0665b33bf3a182-Abstract-Conference.html>；作者项目页 <https://rome.baulab.info/> | `turn731255298search5`，`turn624511521view0` |
| S2 | MEMIT，作者项目页（确认 ICLR 2023）：<https://memit.baulab.info/> | `turn624511521view1` |
| S3 | EMMET，Findings EMNLP 2024：<https://aclanthology.org/2024.findings-emnlp.903/>；原文 <https://aclanthology.org/2024.findings-emnlp.903.pdf>；代码 <https://github.com/scalable-model-editing/unified-model-editing> | `turn107868919search3`，`turn693905151view0` |
| S4 | WISE，NeurIPS 2024：<https://proceedings.neurips.cc/paper_files/paper/2024/hash/60960ad78868fce5c165295fbd895060-Abstract-Conference.html>；代码 <https://github.com/zjunlp/EasyEdit> | `turn107868919search1`，`turn624511521view3` |
| S5 | AlphaEdit，ICLR 2025：<https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html>；代码 <https://github.com/jianghoucheng/AlphaEdit> | `turn107868919search0`，`turn734318559view1` |
| S6 | AnyEdit，ICML 2025：<https://proceedings.mlr.press/v267/jiang25b.html>；代码 <https://github.com/jianghoucheng/AnyEdit> | `turn624511521view2` |
| S7 | AlphaEdit 原始目标隐向量实现：<https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py> | `turn487370975view2`，`turn941909348view0`，`turn941909348view1` |
| S8 | NSE，ACL 2025：<https://aclanthology.org/2025.acl-long.815/> | `turn854315272view0` |
| S9 | HSE，NeurIPS 2025：<https://proceedings.neurips.cc/paper_files/paper/2025/hash/0d230e3015b806e7c9cc9afd5ac2c4a9-Abstract-Conference.html> | `turn854315272view1` |
| S10 | OTE–SE Alignment，ICML 2026：<https://proceedings.mlr.press/v306/wang26ki.html>；代码 <https://github.com/Wangzzzzzzzz/OTE-SE-Alignment> | `turn676897721view1`，`turn487370975view4` |
| S11 | StableEdit，ICML 2026：<https://proceedings.mlr.press/v306/ma26f.html>；代码 <https://github.com/MINE-USTC/StableEdit> | `turn676897721view2`，`turn608008577view2` |
| S12 | BetaEdit，IJCAI 2026：<https://ijcai.org/proceedings/2026/508>；原文 <https://ijcai.org/proceedings/2026/0508.pdf>；代码 <https://github.com/lbq8942/BetaEdit> | `turn676897721view0`，`turn608008577view1` |
| S13 | RLSEdit，IJCAI 2026：<https://ijcai.org/proceedings/2026/265>；原文 <https://ijcai.org/proceedings/2026/0265.pdf> | `turn676897721view3`，`turn734318559view5` |
| S14 | MoEEdit，ICLR 2026：<https://proceedings.iclr.cc/paper_files/paper/2026/hash/da8abfd153886b745278b40b5df0be93-Abstract-Conference.html> | `turn676897721view4`，`turn693905151view4` |
| S15 | EvoEdit，Findings ACL 2026：<https://aclanthology.org/2026.findings-acl.75/> | `turn676897721view5` |
| S16 | Tracr，NeurIPS 2023：<https://proceedings.neurips.cc/paper_files/paper/2023/hash/771155abaae744e08576f1f3b4b7ac0d-Abstract-Conference.html>；代码 <https://github.com/google-deepmind/tracr> | `turn961482197view0` |
| S17 | Text-to-LoRA，ICML 2025：<https://proceedings.mlr.press/v267/charakorn25a.html>；代码 <https://github.com/SakanaAI/text-to-lora> | `turn673213975view1` |
| S18 | Doc-to-LoRA，ICML 2026：<https://proceedings.mlr.press/v306/charakorn26a.html>；代码 <https://github.com/SakanaAI/doc-to-lora> | `turn673213975view2` |
| S19 | Program-as-Weights，作者项目页：<https://programasweights.com/reading-list/papers/2607.02512/>；作者方法说明 <https://programasweights.com/research/hypernetworks-and-lora-generation/>；官方会议目录 <https://neurips.cc/Downloads/2026>；代码 <https://github.com/programasweights/compiler> | `turn266465647view0`，`turn961482197search7`，`turn939864748view0`，`turn266465647view1` |
| S20 | Compile by Training，EMNLP 2026 System Demonstrations：<https://aclanthology.org/2026.emnlp-demos.78/> | `turn961482197view1` |

补充检索到一篇 2026-11-30 上线的 PMPh（Data Research and Applications）：<https://www.sciengine.com/doi/10.3724/dra-202600102>。其关于固定键、可行性与正则残差的讨论有参考价值，但不是顶会来源，故未纳入本任务的主论据。

## 8. 当前证据能支持的表述

可以说“构造了无梯度编辑的 HCSN 干细胞原型，并在指定任务上验证了编辑、保留、分裂和分化”。只有跨模态、跨环境、设备执行和多轮自我改进的独立测试通过后，才能分别报告这些能力。现有论文不能替我们把尚未运行的测试变成已经实现的 foundation model 或 RSI。
