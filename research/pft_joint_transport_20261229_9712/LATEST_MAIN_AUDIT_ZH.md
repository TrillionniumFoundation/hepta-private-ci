# 最新 main 增量审计：条件收缩、WSP 接口与证据边界

审计日期：2026-12-29（America/New_York）。

初始基线为 [036e737ce7c5ba3c811ff5eaef6444c1569acd3a][BASE]，本次固定审阅的 main 为 [62a978739b5d64685309c4c3f2dfed6d117d64a9][HEAD]。以下链接全部绑定后者的完整提交，不随分支继续移动。

本报告整理已经完成的只读审阅：读取指定数学稿、实现、资格脚本和已保存结果，核对若干源码摘要及结果绑定。没有切换工作树，没有重新运行资格程序、模型或第三方实验，也没有重新抓取全部外部文献。文献中的外部数值仅按仓库已保存的来源记录陈述；本报告不增加这些论文的独立复现范围。

## 1. 结论与关闭范围

新 main 提供了真实的局部进展：有限随机 readiness 网络的条件收缩定理及精确有理数准入、Laya 真实共享头与缓存依赖的数学接口、前瞻记录校验中已报告缺陷的修复，以及 LoopedWSP 官方固定权重的小型独立重放。这些成果没有提供一般未知权重反演、真实模型任务质量、递归 NDU 全局改进或端到端计算优势的证明。

| 工作项 | 可以关闭的具体范围 | 仍不能关闭的范围 |
|---|---|---|
| 反馈收缩 | 有限二值 readiness CTMC、有效风险率边界与影响界下的联合律收缩；五个小系统的有理数资格 | 任意真实神经代码的边界自动认证、完整连续/混合状态反馈、语言或交易质量、HIA native 性能 |
| Laya/WSP 数学接口 | 固定特征共享头可达性的必要界、真零空间解析解、PRICE→ACT 数值依赖、明确代理风险目标的条件不退化命题 | 未固定 encoder/scorer.1 的同一特征保证、真实全状态优势界、一般递归 NDU |
| 前瞻记录与缓存 | 独立审查已报告的时间链、身份、类型与去重问题 | 真实时间/来源认证、未披露暴露排除、独立市场数据、完整收益评估与晋级 |
| LoopedWSP | 已发布固定权重在本次 maze/Hanoi 输入上的执行及负控 | 新会话 LLM 权重程序生成成功率、完整论文 benchmark、训练基线优势、HeptaTrader 收益 |
| WSP 原语 | 所测合成 fixture 的真零空间保护及低方差替代的失败、rank-1 定向作用与漂移 | 分布级保留、非线性网络精确修复、端到端任务提升 |

## 2. 有限 readiness CTMC 的条件收缩

### 2.1 条件和证明对象

[收缩理论][C1] 中的状态为有限个二值 readiness 坐标 \(R_i\in\{0,1\}\)。恢复率 \(\rho_i>0\)，发放风险率 \(h_i(R_{-i})\in[0,1]\) 不依赖自身 readiness 位，实际发放强度为 \(R_i h_i(R_{-i})\)。发放改变 readiness 并增加计数。总跳率有界，因此有限时间非爆炸。

给定整个声明状态域上的有效边界

\[
\ell_i\le h_i\le H_i,\qquad
|h_i(r)-h_i(r^{\oplus j})|\le L_{ij},\quad
L_{ij}\ge0,\quad L_{ii}=0,
\]

令 \(D=\operatorname{diag}(\rho_i+\ell_i)\)。共同恢复时钟与共同标记发放构成保持两个边际生成元的耦合，坐标分歧概率满足

\[
z'(t)\le(-D+L)z(t).
\]

这里行 \(i\) 是接收影响的风险率，列 \(j\) 是被扰动的 readiness 坐标。正权重 \(w_i\) 下的充分收缩余量为

\[
\gamma=\min_j\left[
\rho_j+\ell_j-\frac{\sum_i w_iL_{ij}}{w_j}
\right].
\]

若 \(\gamma>0\)，加权 Hamming 距离及相应的联合律 Wasserstein 距离以 \(e^{-\gamma t}\) 收缩。证明直接作用于原联合随机过程，没有把未闭合的边际均值方程当作原过程。若 \(\rho(D^{-1}L)<1\)，非奇异 M 矩阵性质允许用 \(w=(D-L)^{-T}\mathbf1>0\) 构造权重；实际仍应检查权重及余量。

计数差结论是期望界，不是逐路径界。其增益

\[
K=\max_j\frac{H_j+\sum_iL_{ij}}{w_j}
\]

与 [gate.py][C2] 一致。若编辑前后恢复率相同、风险率一致误差不超过 \(\epsilon_i\)，则

\[
W_{1,d_w}(\mu P_t,\nu\widetilde P_t)
\le e^{-\gamma t}W_{1,d_w}(\mu,\nu)
+\frac{w^T\epsilon}{\gamma}(1-e^{-\gamma t}).
\]

原风险率的下界与影响矩阵可用于这个扰动界。编辑后要建立同类正收缩结论，应使用编辑后的实际边界重新检查；原模型的判定不能直接当成编辑后的判定。非正余量仅表示该充分条件未通过，不证明不稳定。

### 2.2 保存结果与版本绑定

[资格源码][C3] 和 [结果记录][C4] 的检查数量一致：

\[
416\times4+64\times3+3=1859.
\]

五个预定网络共 416 个成对状态，另有 64 个扰动成对状态；结果为 1,859 项、0 失败。四个准入网络的余量分别为 \(7/10,1/2,3/20,4/5\)，强耦合例余量为 \(-4/5\)，正确保留为不准入。非对称星形负控把无权 Hamming 所需列和误写为行和时，出现两个真实生成元违反，违反量均为 \(2/5\)。

[PROTOCOL.json][C5]、gate.py、qualify.py 的本提交字节摘要均与结果所绑定的摘要一致：

| 文件 | SHA-256 |
|---|---|
| PROTOCOL.json | e560ee1e1421343cd95a5cdf29e6f8c3f33e1ab9ce79e9a21f27be81eed06e7c |
| gate.py | 90d55ed675c5d796022175456e0ce54ace28d8b93e964a66e369d748ef730072 |
| qualify.py | 96dea83b1c418d8b6f5a76c171fa990212dd274d35032d4455ae1e38c8924d3b |

这些是已保存运行的记录与静态版本核对，本次没有重新执行 1,859 项检查。协议中的执行前冻结时刻也是保存的声明，本次没有另行认证其发生时间。

### 2.3 未关闭的工程和质量问题

gate.py 精确处理调用方提供的有理数；它不证明这些数确实包住任意神经代码的风险率与影响。小系统的指数规模状态枚举不能作为大网络算法。真实实现需要对整个实际输入域证明导数/影响界，有限采样最大值不足以替代它。

该定理的 readiness CTMC 也不能自动认证本轮 input_conditioned_frozen_erlang_v1 的完整 encoder/readout 执行图。连续膜电位、theta、reset、共同噪声和遗漏的历史状态均需建立对应模型及证明。联合律稳定不推出新知识正确、NLL/CVaR 改善或相对 BP 的优势。

## 3. WSP 与真实 Laya 接口

[MATHEMATICS_ZH.md][W1] 的固定特征共享头推导、真零空间岭回归、精确可达条件和球约束 SVD 表达均正确，且边界说明已经补齐。

### 3.1 已闭合的接口认识

Laya 的 scorer.3 是共享 \(1\times768\) 行，分别作用于七个候选的隐藏向量。对于所需间隔 \(m\)，每个约束

\[
(h_y-h_j)^T\delta\ge b_j,\qquad \|\delta\|\le\rho
\]

必须满足 \(b_j\le\rho\|h_y-h_j\|\)。加入保留条件 \(K_b\delta=0\) 后，令 \(P\) 为其真零空间投影，必要界收紧为 \(b_j\le\rho\|P(h_y-h_j)\|\)。任何一项违反即可排除该编辑族；所有单项通过不代表同一个 \(\delta\) 能同时满足全部约束。

真零空间约束下的岭回归解

\[
D=V^T(K_ePK_e^T+\lambda I)^{-1}K_eP
\]

具有所述固定特征保护性质。应解线性方程而非显式求逆，且必须在实际写回再读回后检查原始特征上的残差、范数和非有限值。低方差子空间不是自动成立的真零空间；浮点加 delta 再减 delta 也不是精确字节回滚。

PRICE softmax 的最大概率、间距和熵进入 ACT 特征。detach 改变导数传播，不改变数值依赖。因此修改 PRICE 最后读出可以复用它自己的输入，不能复用依赖旧 PRICE 输出的 ACT 输入。

### 3.2 仍开放的接口和全局目标

这些结论要求特征固定；修改 encoder 或 scorer.1 后，旧特征界与旧缓存不能继续直接使用。该数学文件记录当前相关 Rust 仿射编译器 MAX_WIDTH=256，而真实 Laya 宽度为 768，因而现有编译器不构成 Laya 已接入的证据。

对于 First-Passage，\(p_++p_-+s=1\) 使用同一时域和互斥穷尽事件：两侧首次退出为 \(\tau\le T\)，存活为 \(\tau>T\)。允许 reset 后的“曾到上边界”和“曾到下边界”可以重叠，不能混用此三分区。文档所述 FirstPassageMass 检查只约束数值域、质量及指定 F64 运算顺序，不认证路径事件、环境律或 reset 语义。

在有限时域、父子策略同初始律和同固定环境律、相关期望有限的前提下，文档用父策略最优 CVaR 阈值 \(\eta_0\) 固定终端效用。提高 \(E[U_{\eta_0}]\) 足以保证明确的“均值减 CVaR 减调用成本”代理目标不退化。增广状态上的性能差恒等式正确，但其应用需要新策略可达状态上的真实优势或有效一致误差界。旧访问数据上的小拟合误差不足以给出该条件。

这不是一般随机递归 NDU 的全局定理。递归 driver 的状态闭合、单调性和比较原理，以及真实 checkpoint 的完整行为验证，仍需另行建立。

## 4. 前瞻记录与缓存：有限缺陷修复不等于获得独立数据

[前瞻协议][P1]、[实现][P2] 和 [独立审查][P3] 相互一致。补读实现确认下列修复确实存在：

1. 父、子模型分别记录并检查前向开始、前向结束与预测封存，要求它们处于输入可用与决策之间。
2. 捕获层与请求层绑定；推理配置摘要、上游参数摘要和可选的预期 feature bytes 一致性被检查。
3. 行内模型拟合时间严格区分 int、float 和 bool，再比较 canonical 身份。
4. JSON 指数溢出产生的非有限值被拒绝。
5. 只有通过记录才消耗输入去重键，避免无效首行抢占合法补正记录。

验证计数必须保留其实际顺序和范围：原版完整审查为 44/95，首轮修复完整审查为 91/95；随后修复剩余问题，独立审查仅执行对应反例与合法控制，共 **9/9 定向复验通过**。没有执行最终完整 95 项后的“95/95”，不能拼接成该说法。[最终定向回执][P4] 与 [资格回执][P5] 也都声明实际市场行数为 0。

本提交文件与最终审查绑定一致：

| 文件 | SHA-256 |
|---|---|
| prospective.py | 31da38f816ee1808c18af1f631a6bd1a42d29e85cbf8af28d22c82dcac8cc3ec |
| qualify_prospective.py | cb139cbc5156fff71aa0f878ad7e3caf5ed48a043651769c6272492c2cb253a9 |
| MATHEMATICS_ZH.md | 32caac4d7e9721ee66f8546256b865d60146fea36c0d61a158315d5c7e88c1a7 |

关闭的是已报告的记录一致性缺陷。调用方仍可不完整地声明暴露或提供不真实时间；校验器没有认证真实时钟、模型执行和来源。区间不重叠不等于样本独立。历史 32 行已经用于训练、校准及选择，重新拆成 16/16 不能恢复未见性质。

代码继续返回 independent_samples_proved=false、market_return_evaluation_permitted=false、promotion_permitted=false，符合其能力边界。新市场输入、可信封存、标签成熟、完整行为重放和晋级没有因元数据校验修复而自动完成。

## 5. LoopedWSP 与工具原语的固定范围

### 5.1 官方固定权重重放

[LoopedWSP README][L1] 与 [结果摘要][L2] 一致。上游固定提交为 faa5fa4f7fc5c0d82a7a47895ad7521d9cbc40dd；记录使用作者已发布参数和未修改的 NumPy 通用运行器，以 float64 执行。

| 任务 | 作者固定权重 | 共享 block 清零负控 | 测试范围 |
|---|---:|---:|---|
| maze | 9/9 | 1/9 | 三个边长、三个固定种子的新生成迷宫；独立 BFS 与指定 tie-break |
| Hanoi | 10/10 | 0/10 | 1–10 个盘，累计 2,036 个合法最优动作 |

maze 输入不是论文原 Maze-Hard 测试集。Hanoi 两分支使用相同外部停止预算，正常网络都在预算前终止。负控未经过训练，因此不能用于声称充分训练也失败。迷宫负控通过的相邻 S/G 简单例保留在结果中。

初版 Hanoi checker 只接受 tuple，官方词表使用 list；修正后复评既有不变预测，并保存了纠错记录。这是评估器格式纠正，不是重新生成更好预测。

这项结果支持所测算法可以存在于并执行于固定网络权重。没有重新让 GPT/LLM 生成程序，因此不测新会话生成成功率；没有训练基线、完整论文 benchmark 或实际交易评估。

### 5.2 WSP 原语与文献

[文献与原语记录][L3]、[原语结果][L4] 保留了合成任务范围。真零空间背景的未见样本最大漂移不超过约 \(3.88\times10^{-7}\)；满秩背景下默认比例低方差方向产生明显漂移，证明该比例规则不能自动认证精确零空间。rank-1 SwiGLU 编辑在目标方向上产生作用，也有干净样本漂移；其线性代理解必须经过完整非线性前向验证。

该工作线涉及 wsp-toolkit、WeightCode、LoopedWSP 等，与 Ahmed Bahloul 的 wsp-compiler 不是同一个实现。因此这里的复现既不替代，也不撤销本轮另行完成的 wsp-compiler 正阈值 dead-slot 剪枝反例。两者共同支持域条件、误差预算与独立 oracle 应进入 HIA 契约。

## 6. NDU 中声明的 tariff 与实测 wall clock 必须分开

本次读到的明确成本项为 [数学稿][W1] 中的 \(\kappa E_\pi[N]\)：\(N\) 是调用数，\(\kappa\) 是目标内声明的单位调用惩罚或计费系数。此类 tariff 定义代理目标中如何折算成本；它本身不测量机器运行时间、能耗或实际账单，也不能自动代表完整递归 NDU。

提高含该 tariff 的代理效用，仅能按该声明的成本模型解释。若没有计入候选生成、编辑器调用、证明/验证、前向、求解、数据采集、同步通信和恢复等实际发生的成本，就不能据此宣称端到端净计算优势。是否存在、以及如何核算这些开销，应由实际工作流记录决定，不能用固定单位调用数代替。

已读材料中的 wall-clock 数值具有不同测量对象：

| 保存记录 | 报告耗时 | 能支持的解释 |
|---|---:|---|
| LoopedWSP 作者权重累计 | 约 17.62 秒 | 此 CPU 环境、所测 19 个小任务的运行时间 |
| LoopedWSP 清零负控累计 | 约 11.40 秒 | 同环境所测负控运行时间；不等于训练成本 |
| LoopedWSP 完整流程 | 约 29.19 秒 | 该小型复现含写记录的总运行时间 |
| WSP 合成原语 | 约 0.106 秒 | 56 个合成 case 的原语复现时间 |
| 反馈收缩有理数资格 | 约 0.218 秒 | 五个有限 CTMC 的小规模代数检查时间 |

这些已有记录既不是新的本次计时，也不是通用模型训练与直接编辑的匹配预算比较。本次所审文件没有提供将代理 tariff 校准为完整工作流实测 wall clock 的证据。也不能将上述小型 CPU 时间、目标中的调用惩罚与真实 HIA/去中心化训练吞吐合并成同一个“效率提升”数值。

## 7. 对本轮联合 transport 成果与负结果的影响

| 本轮结论 | 此次 main 增量的影响 |
|---|---|
| 初始输入与最终输出一般不能唯一恢复未知全部权重 | 不变。新数学稿也承认内部坐标与低秩因子的非唯一性。 |
| 已知基座、新表示冻结后的精确读出补偿、可达性和最小范数条件 | 保留为本轮增量。新主线的固定特征零空间公式不处理未知表示变化后的联合补偿。 |
| 陈旧残差重定位、压缩/量化误差、后验 gap 与非线性下降准入 | 保留为本轮增量。此次新增文件没有替代这些结论。 |
| 32 锚点病态放大、400 锚点投影不精确、HCSN holdout 质量未通过 | 不变。随机联合律收缩不能推出这些候选的 NLL 或尾部改善。 |
| R16/R17 真实模型质量失败 | 不变。此次审阅没有新增独立质量结果可将它们改判为通过。 |
| wsp-compiler 固定函数的正阈值 dead-slot 反例 | 不变。此批文件没有修复或重新限定该第三方函数。 |
| HIA 的实际用途 | 支持条件和语义契约、缓存身份、误差预算、精确回滚与准入实现；完整接入与性能收益仍需实际证据。 |

总审计应分别登记：反馈 CTMC 条件理论/资格已闭合，前瞻校验已报告缺陷已闭合，LoopedWSP 小型固定权重重放已完成；实际模型边界认证、独立数据、真实任务质量、一般 NDU 和完整成本优势继续开放。局部程序资格与理论证明的通过数，不应转写成原始研究总目标的完成比例。

[BASE]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/036e737ce7c5ba3c811ff5eaef6444c1569acd3a
[HEAD]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/62a978739b5d64685309c4c3f2dfed6d117d64a9
[C1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/research/hcsn_continuation_20261229_r2/FEEDBACK_CONTRACTION_ZH.md
[C2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/tools/hcsn/feedback_contraction_20261229_r2/gate.py
[C3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/tools/hcsn/feedback_contraction_20261229_r2/qualify.py
[C4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/tools/hcsn/feedback_contraction_20261229_r2/RESULTS.local.v1.json
[C5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/tools/hcsn/feedback_contraction_20261229_r2/PROTOCOL.json
[W1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/research/wsp_checkpoint_bridge_20261229_c072/MATHEMATICS_ZH.md
[P1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/research/wsp_checkpoint_bridge_20261229_c072/PROSPECTIVE_PROTOCOL_ZH.md
[P2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/research/wsp_checkpoint_bridge_20261229_c072/prospective.py
[P3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/research/wsp_checkpoint_bridge_20261229_c072/INDEPENDENT_REVIEW.md
[P4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/research/wsp_checkpoint_bridge_20261229_c072/review_evidence/final_targeted_results.json
[P5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/research/wsp_checkpoint_bridge_20261229_c072/prospective_qualification.json
[L1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/research/wsp_checkpoint_bridge_20261229_c072/loopedwsp_reproduction/README.md
[L2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/research/wsp_checkpoint_bridge_20261229_c072/loopedwsp_reproduction/results.json
[L3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/research/wsp_checkpoint_bridge_20261229_c072/wsp_literature/literature.md
[L4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/research/wsp_checkpoint_bridge_20261229_c072/wsp_literature/primitive_reproduction_results.json
