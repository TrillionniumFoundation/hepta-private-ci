# NDU 全模态输出组合：控制模型、当前证据与训练接口

日期：2026-12-22（America/New_York）。本文接续同一研究分支，统一理论定义与已完成的实验；没有新增模型或科学实验。

## 1. 可行性与初始状态

encoder 将输入变成受控生成过程的初始状态，再以全局递归 NDU 选择多输出生成、细化、核验、提交和停止，作为研究框架可行。Merton 的价值在这里是状态、资源、随机动态和动态配置这一结构；一般多模态生成并不自动具有其金融特例的闭式解。

本仓已得到具体但有限的证据：在冻结 FIT64 实验、完整服务钟和原两风险预算下，公开动作表取得严格正的 NDU 改善。表最优、共享权重可实现、原生链路可运行、新数据有收益是四个不同问题。

令输入为 \(I=(I_{\rm text},I_{\rm audio},I_{\rm image},I_{\rm video},M)\)，M 包含缺失模态及任务说明。初值写成
\[
 s_0=E_\phi(I,\text{task context}),\qquad
 X_0=(s_0,o_0,h_0,t_0,b_0,r_0).
\]
o 是部分输出，h 是合法观察历史与偏好信息，t 是时钟，b 是物理资源余额，r 是风险资本。初始表征之后仍需生成和观察核；“有初值”并不推出最终输出。

encoder 调用本身消耗时间、内存和费用。候选与 cheap baseline 从同一程序起点比较；baseline 不调用 encoder 时，不能给候选免费添加编码前缀。当前 EP11 的两段前缀与后续九段服务钟均已保留。

只有当 X 对未来合法动作的联合转移与输出分布足够充分时，才能写闭合的 Markov 控制问题。若不同历史在同一表征下具有不同条件核，应保留公开 history、更新 belief，或计入表示误差；不能引入隐藏 world、标签或样本编号来消除混叠。

## 2. 输出 portfolio 的控制变量

动作可包含各模态生成、细化、核验的计算分配，合法生成算子或 neuron circuit 的选择，新的付费观察或偏好信息，以及提交、继续、停止或放弃。

不可中断的服务应持续到声明的揭示时刻。随机选择一个完整程序、顺序执行多个算子、并行执行多个算子具有不同的信息、时间和费用合同。资源比例不能被解释成免费获得所有动作的潜在返回。

跨模态一致性需要进入状态和终端评价：文字与图像证据、语音与字幕、视频时间轴与叙述之间的矛盾，不能只用各模态独立分数描述。最终组合包含输出之间的关系。

## 3. 连续子模型与递归效用

可研究的连续子模型为
\[
 dS_t=b_\theta(t,S_t,a_t)\,dt+\sigma_\theta(t,S_t,a_t)\,dW_t,
 \qquad db_t=-c(t,S_t,a_t)\,dt .
\]
停止、提交、重置、第一穿越和离散 tool 另由明确的边界及混合控制语义描述。

递归效用写成
\[
 Y_t=G(S_T,o_T,\text{assessment})
 +\int_t^T f(s,S_s,a_s,Y_s,Z_s)\,ds
 -\int_t^T Z_s\,dW_s .
\]
评价参数由外部任务合同确定。训练可以估计未知偏好，但不能通过自行调高评价标尺制造改善。

有限期限、平方可积终值、对 \((Y,Z)\) 的统一 Lipschitz 条件等可提供经典 BSDE 适定性路线。跳跃、非 Lipschitz driver、反射边界和爆炸风险需分别证明；这条公式本身没有解决所有一般情形。

在动态规划、可测控制选择及所需正则性成立时，平滑 Markov 候选值函数满足相应广义 HJB：
\[
 0=\partial_tV+\sup_{a\in A(t,x)}
 \{b^a\!\cdot\nabla V+
 \tfrac12\operatorname{tr}(\sigma^a{\sigma^a}^{T}\nabla^2V)
 +f(t,x,a,V,{\sigma^a}^{T}\nabla V)\}.
\]
最优停止需要障碍条件，重置需要真实重置算子，硬预算需要可达域边界，风险约束需要下面的资本状态；普通无约束 HJB 不能替代这些条件。

## 4. 全局风险的动态表示

第 j 个输出的终端错误为 \(e_j\)，要求
\[
 R_j^\pi=\mathbb E_\mu^\pi[e_j]\le\alpha_j,\qquad
 b_t\ge0\ \text{on every admissible path}.
\]
所有候选采用共同根 law \(\mu\)。效用最优不意味着每个输出的错误率下降；平均资源可行也不意味着逐路径可行。

有限图的资本 \(C_j(s)\) 在终端支配相同 assessment atom 的错误，在服务满足
\[
 \sum_c p(c\mid s,a)C_j(c)\le C_j(s),
\]
在选择节点只允许子资本不超过当前资本的动作，共同根资本不超过预算。逆序归纳即得完整策略的风险门。风险按普通条件概率运输；NDU 按递归算子运输，两者不同。

在同一过滤下，若 \(e_j\) 平方可积，可取 \(r_t^j=\mathbb E[e_j\mid\mathcal F_t]\)，使 \(r_T^j=e_j,r_0^j\le\alpha_j\)。反过来，可积鞅满足 \(r_T^j\ge e_j\) 时，取期望即得风险门。Brownian 表示适用时写 \(dr_t=\kappa_t\,dW_t\)；增广 HJB 必须保留 S 与 r 的交叉协方差及合法终端域。该表示不允许 agent 提前读取终端标签。

把 \(-\lambda e\) 扣进终值后再递归，通常不等于根目标 \(V^\pi-\lambda R^\pi\)。对偶乘子可以定义根级上界或帮助搜索，但普通 terminal penalty 并未自动解原约束问题。

## 5. Hepta 的现有有限算子

当前服务备份为
\[
 B_s(v)=F_{E_s}\!\left(\sum_c p_{sc}v_c\right),\qquad
 F_E(y)=\frac{4Ey}{4+(1-E)y},\quad y\in[-4,0].
\]
E 由本段 held-P 与时长确定，原实现使用有向有理数包围。必须先条件平均再应用 flow；一般 \(F_E(\mathbb E[V])\ne\mathbb E[F_E(V)]\)。

同一服务、同一条件核的两组值满足
\[
 F_E(m)-F_E(n)=
 \frac{16E}{[4+(1-E)m][4+(1-E)n]}(m-n).
\]
正割线系数把局部改进运输到根。在冻结完整时钟和值盒内，已有保守乘积界 \([1/3,3]\)；改 driver、时长或盒后需重证。

解析算子给出了可审计的递归语义。真实多模态生成器、完整 belief 更新和未知条件核仍需要实现，并保持相同的信息揭示顺序与费用。

## 6. 已完成的实际证据

| 项目 | 已核事实 | 范围 |
|---|---|---|
| 旧四列训练 | 200 更新后损失下降，但 NDU 改善约 -0.0899408233；风险为 11/64、12/64 | 原负结果完整保留 |
| 风险约束 oracle | 2438 次原 flow，低于 4096 上限；完整可行 witness | 原 FIT64、同一服务图 |
| 两风险 | 10/64、11/64，等于预算 | 已公开经验 law |
| NDU 改善 | 对 free cheap 严格为正，约 +0.00754887967 | 完整 EP11 起点 |
| 最优值差上界 | \(155/1267650600228229401496703205376\) | 有限公开策略类；未证明精确 argmax |
| 可达动作 | 88 个 key；初始 9 RefineLeft、23 RefineRight；后续 50 EmitPair、6 Abstain | 800 Q24 输入＋四 legal 位 |
| 共享权重 | 此特定表已被真实四点 native 加性矛盾排除；拟合未派发 | 改求可实现替代表或计费的交互表示 |
| 原生资格链 | 两机 source_v2 素材化通过；首次 desktop 入口在 Owner 命令前失败 | 原 13 项操作尚未执行 |

风险 oracle 的 Root 验收包含 48 类、3602 项检查，8 件完整原始输出共 1,844,623 字节。这是有限实验的证据，不是外部泛化或生产采用。

slot 语义依节点而变：初始 slot0 是 charged compiled LR，后续 slot0 是 EmitPair。50 个后续 slot0 不能写成 50 次 charged LR。

## 7. 为什么损失下降仍然失败，下一目标怎样改变

平方误差减少与实际动作改善不同。四列共享参数受约束，部署经过定点转换、三次 RNE、clip、legal mask，以及“任意 legal top tie 回 slot3”。连续拟合更准仍可能改变关键动作，使风险与效用恶化。

后继先固定风险可行的完整参考策略，再实现其可达动作。设 \(c=1/16\)，裁剪后目标 a 对合法竞争动作 b 的 margin 至少 \(\eta\)，等价于
\[
 f_a-f_b\ge\eta,\qquad f_a\ge-c+\eta,\qquad f_b\le c-\eta .
\]
可在原参数域内优化三个线性不等式的平方 hinge。\(805/2^{24}\) 是通用充分量化 margin，不是 native 实现的必要条件；slot3 还可能由真实平局语义实现。

接受条件是全部 88 个可达 key 的原 native selected slots 一致。分类头只能称动作评分器；是否校准为真实 continuation NDU 是另一项问题。不能把排序分数再次当作 Bellman 值而省略验证。

原拟议的固定 200-step、原 C 四列提案在派发前因结构性证据停止：实际 keys 223/222/233/232 构成左右 packet 矩形，目标 1/2/2/1 与原 native 加性恒等式矛盾。阶段门或更长优化都不能实现这张表；应改求原类可实现的完整参考，或显式计费地加入跨侧交互。详见 [四点不可实现性](../native_representation_v1/NATIVE_ADDITIVE_RECTANGLE_IMPOSSIBILITY_ZH.md)。

## 8. 相同动作向正收益的转移

若候选在参考策略全部可达公开 key \(R_\pi\) 上输出同一合法 slot，且初始 law、任务/观察核、时间、价格、失败和 assessment 不变，则第一次分歧不可能出现：相同状态给相同公开输入，相同动作给相同后继。有限归纳得到相同 operational 路径、终端联合 law、费用、风险和递归 NDU。

本缓存 profile 中，query 分数暂存于 scores；commit_selection 读取 selected_action 后清空 scores/select_scope，后续队列由 slot 和原状态决定。权重改变会改变分数日志，但同 slot 不改变后续操作状态。不能因此说 raw trace 字节相同。

本轮只改变 CRITIC，TASK_HEAD 不变。P 来自冻结 p_table 与付费揭示，旧 P estimator 执行次数为 0；任务返回来自固定分数和细化历史；当前 profile 没有新的 Belief 更新。转移结论限定为这套缓存有限图，不是已经完成 Rust/Cell 在线生成的实测等价。

## 9. 训练与推理的实际分层

训练分为三个接口清楚的部分：学习 encoder、生成/观察核与公开状态；在相同信息、费用和风险下求完整策略或 continuation 目标；把策略实现为部署参数并验证真实算术与控制程序。三部分可以交替改进，但每次改变都要重核受影响的假设。

规模扩大后可研究约束 actor-critic、近似动态规划、模型预测控制或有限候选程序搜索。关键是保留递归 NDU 的真实备份、合法信息、风险资本和完整费用；近似误差需运输到根，不能只报告 critic MSE。

推理从真实 encoder 结果和资源余额开始，选择下一段合法服务，观察真实结果后更新状态，再决定继续、提交或放弃。重规划的模型调用和既有预算消耗均需计费。

直接权重编辑是策略实现的一种方式，可以减少某些局部实现任务对反向传播的依赖。一次有限表实现或编译成功，不足以证明它能替代全模态基础模型的全部表示学习。

## 10. HIA 的作用与验收出口

HIA 可承载定点投影、RNE/clip、选择器、预算账本、风险资本、服务调度、状态转移和生成算子调用合同，也可实现 Hepta neuron 的解析流与重置边界，使参考实现与部署算序一致。

原生算子需要稳定的形状、数值域、效果、资源和失败语义。同输入、同权重、同预算的 reference/native parity 通过后，再测速度和端到端收益。语言本身不能补齐世界模型或证明策略可表示。

当前原生 blocker 是 desktop 对 libc 的单硬链接身份检查失败：内容与旧 pin 相同，nlink 为 2，文件由 root 拥有。修复先做只读 metadata/fullhash 观察，再审阅明确路径、内容、身份的窄规则和新 source/run 版本；保留旧失败，不修改系统库或删除链接。11 项 desktop Owner 操作及后续 2 项 ROG 操作尚未执行。

## 11. 剩余缺口与闭合证据

| 缺口 | 闭合证据 |
|---|---|
| 表到共享权重 | 先选择可实现的新完整参考，再核原 C、typed 导出和全部可达 native 动作；原88表的精确实现已被排除 |
| 原生端到端链 | 原 13 项操作真实执行、完整日志、同源 ELF、ORT/Cell parity 和费用 |
| 状态充分性 | 真实多模态公开历史和联合核；混叠误差或必要 belief 的证据 |
| 真实生成动态 | 生成/细化核、跨模态一致性、停止/失败/重置和全路径预算 |
| 新数据风险与收益 | 候选冻结后取得未暴露数据，同起点、同任务、完整失败记录及联合统计门 |
| 计算优势 | 包含 encoder、控制器、校准、编译、失败的同资源端到端比较 |
| 大规模扩展 | 近似误差和风险余量、计算量/内存界、跨任务独立复现 |

当前先推进共享权重和原生执行；其他项目需要新增可识别数据、生成核或规模实验。负结果、已暴露分区和实际费用均保持原始记录。

## 12. 可复查来源

仓内实际和推导：

1. [原 200-step 负结果](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1ad45f5d1c1d8ab9d703e610066c5884c6f02727)。
2. [有限风险 oracle 全部实际](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/174afcef02aa62c5b19237f7d1f0e1f4eaee08ee)，[节点语义校正](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2a463c208782b4349ec41cdea6af1364379427b2)。
3. [表到共享仿射实现条件](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9d5c9b24ed89ba8c605c479964887d7f27ff40a2)。
4. [损失、风险与递归效用](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/35bb2cca85de64c4ee7dfa2b38be7bebeed8e71e)，[接口和阶段门](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4d81ebb19f1908661d4ef07f9e8dc94733d25298)。
5. [source_v2 实际](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a276daf960090f01c83d843356f297848850954b)，[desktop 完成](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4e127d349e35f757fe612f17b5c4ddddd2b5929e)。
6. [原生入口失败原件](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ef86b0905064e18916b57bed633ae9e5b6f50d22)。

理论背景的一手来源：

- Merton (1971), “Optimum Consumption and Portfolio Rules in a Continuous-Time Model,” Journal of Economic Theory 3, 373–413。[原文](https://www.sfu.ca/~kkasa/Merton_71.pdf)。借用动态配置结构，不移植特定金融假设下的闭式公式。
- Duffie and Epstein (1992), “Stochastic Differential Utility,” Econometrica 60(2), 353–394。[原文](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)。时间一致性和广义 HJB 有明确前提，本项目仍需验证自己的 driver、状态和边界。
- Pardoux and Peng (1990), “Adapted solution of a backward stochastic differential equation,” Systems & Control Letters 14(1), 55–61。[出版社](https://www.sciencedirect.com/science/article/pii/0167691190900826)。BSDE 适定性为连续子模型提供基础，不替代混合控制与数值实现的证明。
