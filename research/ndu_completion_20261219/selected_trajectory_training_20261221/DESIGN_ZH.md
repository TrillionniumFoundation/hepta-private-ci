# 仅执行所选路径的联合训练与 greedy 部署对齐：设计候选

这是纸面设计，没有新实现、模型调用、数据读取或训练。它承接 `trajectory_gradient_20261221/THEORY_ZH.md` 的联合梯度和 `stochastic_greedy_gap_20261221/THEORY_ZH.md` 的完整轨迹总变差界。当前任务先解决可实施梯度与部署目标不一致的问题；不会把随机期望改善预先写成 greedy 改善。

## 1. 完整梯度与实际所选路径

保留原 encoder、heads、refiners、96×3 actor、固定 mean/scale、18,000 MAC 菜单及 `F=quality−5e−6·cost`。每条轨迹先计算公共初态和 draft token，再依实际选择调用 T 或 I，最多两次 actor 决策。显式 STOP 保留当前 token/image；两个 refiner 都使用后强制停止，不收取第三次 actor 费用。

采样索引不求导，但所选 token 的 log-prob 必须从仍连接 θ 的原始 logits/probabilities 取得。actor log-prob 仍连接 h、当前连续 image、selected-token probability、max probability 与 margin。不得对整个 actor feature detach；固定 phi 也不意味着状态相对 θ 为常量。第一项 F 保留连续图像和 encoder 的路径梯度。固定路径费用的导数虽为零，其 `−λC × score` 必须保留。

每个训练输入产生两条条件独立的随机控制轨迹 `(F₁,log p₁)`、`(F₂,log p₂)`。zero baseline 与 LOO surrogate 为

\[
L_0={1\over2}\sum_{k=1}^2[F_k+\operatorname{sg}(F_k)\log p_k],\qquad
L_{LOO}={1\over2}\sum_{k=1}^2[F_k+\operatorname{sg}(F_k-F_{3-k})\log p_k].
\]

两者都是同一随机期望 Jπ 的无偏一阶估计，而非同一样本上的相同梯度。log p 包括 draft、actor 以及实际执行 T 时的新 token。两个副本可以共享确定性 encoder/draft 图，但必须使用不同 categorical 随机流；共享确定性图不破坏条件独立，复用随机 draw 可能破坏 LOO 的证明。训练标签仅在终端评分和构造控制变量时使用，不进入公共状态或动作选择。

实现对 active rows 分组：本轮选 T 的行才进入 text_refiner，选 I 的行才进入 image_refiner。不能先算 320 叶再选择一条并称为单轨迹训练。categorical 分布仍需要全部合法 logits 及归一化，不能只计算选中的一个 logit。

## 2. 有值下界的部署对齐候选

固定同一组 θ/φ、输入、生成核、菜单与费用。π 随机选择控制动作；g 对同一 masked softmax 概率取首个最大项，token 仍随机。定义

\[
W(d)=\prod_{t\in\text{实际actor决策}}π(g(S_t)\mid S_t),\quad H=\mathbb E_gW,\quad v=1-H.
\]

完整轨迹定理给出 `v=TV(Pπ,Pg)`。当前质量在 [0,1]、动态 MAC 在 [6080,14496]，固定回报 span 为

\[
D=1+5\times10^{-6}(14496-6080)=1.04208,\qquad
\mathcal L=J_π-Dv=J_π+D H-D\le J_g.
\]

一个候选估计器可在每个输入的两条 π 轨迹之外增加一条独立 g 轨迹；W 来自该条轨迹已计算的 actor 概率，不使用隐藏标签或运行时 Q。显式 STOP 必须乘相应选择概率；强制 STOP 不乘虚构概率。跨不同生成器或不同费用合同不能直接援用上述密度关系。第 3 节进一步给出不需要额外 g 生成的同目标估计，作为主试验优先候选。

### 新增项的完整梯度

在固定有限输入集合上，假设相应邻域内 confidence 排序和所有可能的 greedy 决策都严格且选择不变。令 `S_g` 为 g 轨迹实际随机 token 的联合 score；确定性 actor 选择没有 score，但 token 核与 W 的连续状态链仍依赖 θ。则

\[
\nabla H=\mathbb E_g[\nabla W+W S_g].
\]

证明：在局部固定的 greedy 支持上对 `Σ_d P_g(d)W(d)` 作乘积法则；P_g 是对应 token 核的乘积。相应的一阶 surrogate 为

\[
L_{align}=L_{LOO}+D\{W+\operatorname{sg}(W)\log P_g(d)\}.
\]

常数 −D 对梯度无贡献，但必须出现在报告的下界值中。`∇W` 包含 phi 和 θ 状态链；只 detach 整个 greedy rollout、只更新 phi，或遗漏 `W S_g`，都不是这个梯度。单条 g 轨迹暂用零 baseline，不预设普通 value baseline 一定降方差。

### 下界上升仍不等于 greedy 上升

取三个动作回报 `(1,0.9,0)`，旧概率 `(0.4,0.35,0.25)`，新概率 `(0.39,0.40,0.21)`。D=1 时，两者 TV 都为 0.6；下界从 0.115 上升至 0.15，greedy 回报却从 1 降到 0.9。这个既有反例也否定“优化 lower 就保证每次部署改进”。

若依据界准入新策略，应比较 **新 lower 与旧 upper**，不能只比较两个 lower。旧 greedy 值精确已知时，可要求 `L_new>J_g,old`；只有估计时须使用事先固定、同时有效的上下界。界分离是充分改进判据，不是所有实际改善的必要数学条件。本设计不把单次随机下界估计当作置信下界，也不以它自动删选 checkpoint。

参数变化会跨越 argmax 边界，进而改变后续可达状态，L 在多阶段系统甚至未必连续。局部梯度公式不能用于平局或切换点的普通可微证明。资格可检查全部有限状态；训练仅记录实际访问的 margin，不能据此断言未访问状态也严格。训练可能集中到差路线、增加 STOP 或牺牲生成质量，所有结果均须保留。

直接对 greedy 期望求 θ 梯度仍需其 token score 和连续载荷项；在固定动作选择邻域内，greedy 对仅控制离散选择的 phi 的普通梯度为零。不能把随机策略梯度称为 greedy 的 phi 梯度；下界目标是一项明确的新 surrogate。

## 3. 主候选：两条 π 路径上的一致事件

令 `A_g` 为所有实际 actor 决策都等于 g 的完整轨迹集合，`I_A(d)=1{d∈A_g}`。沿 π 的真实路径，在每个实际决策处比较采样动作与同一概率向量的首项 argmax；一旦不一致标记永久归零。显式 STOP 必须参加比较；强制 STOP 没有额外事件。不需要为了判断一个已偏离的路径而运行 g 的未访问分支。

固定 greedy 支持的邻域内，

\[
H=P_π(A_g)=\mathbb E_π I_A,\qquad
\nabla H=\mathbb E_π[I_A S_π],\qquad
\nabla\mathcal L=\mathbb E_π[A+(F+D I_A)S_π].
\]

证明：在有限完整轨迹和局部固定的集合 A_g 上逐项对概率求导。指示值不产生路径导数；其集合随参数跨边界变化时不能沿用这一论证。与 W 估计不同，这里 score 包含实际 actor 和 token 的全部随机选择。

令 `R_k=F_k+D I_{A,k}`。第三个新 arm 的两副本 LOO surrogate 为

\[
L_{event}={1\over2}\sum_{k=1}^2
\left[F_k+\operatorname{sg}\{F_k-F_{3-k}+D(I_{A,k}-I_{A,3-k})\}\log p_k\right].
\]

其梯度估计同一个 L，报告值用 `mean(F+D I_A)−D`。直接路径项仍为 F；不能把 stop-gradient 包到整个 F 外面。两个副本的 I_A 分别只由自身路径构造；交叉基线系数完全停止梯度。没有额外生成器、Q 或 critic 调用，只有已计算概率的 argmax/事件记录，但这些标量操作不应被宣称零墙钟成本。

两种 H 值估计有 `Var_g(W)=E_gW²−H²≤H(1−H)=Var_π(I_A)`，因为 `0≤W≤1`。这只比较单次 **值估计** 的方差。它不证明带 `∇W`、score、F 相关性和 LOO 的联合梯度方差更小；加一条 g 轨迹也有真实 forward/backward 费用。主计划先用两 π 的 event 估计，W 形式用于资格交叉对照；任何 2π+1g 训练消融须另行固定预算，不能事后加成有利组。

## 4. 旧 320 叶精确模型作为执行前参照

参照是已冻结 `joint_low_cost_training_20261221/model.py` 的完整随机树，不是新 sampled 实现自身。新资格仅使用原训练文件前两行、已声明 ID 1059/205，以及三 seed 的相同初始参数；不打开 validation/test/external。资格没有优化器更新，诊断扰动或克隆须恢复并核身份。

先强制执行每个合法完整历史，得到所选路径的 F、概率、log-prob、公共状态和账本；每输入 320 叶与旧树对齐，总计 3 seeds×2 inputs×320=1,920 个强制 π 路径。分别累计 direct、token score、actor score，并核全部 18 个参数张量：

\[
\sum_d\operatorname{sg}(p_d)\nabla L_d=\nabla\sum_dp_dF_d.
\]

枚举权重 p_d 必须停止梯度，避免重复计入 score；F 与 log-prob 内部的连续链不能停止。枚举仅用于资格，不进入正式 sampled 更新。报告逐项 θ/phi 梯度、概率和成本误差，不能以总目标接近替代梯度检查。

实际双副本 baseline 代码需另通过有理数反例对应的 Torch 标量图，验证 `F_i−F_j`、停止梯度及自含 batch mean 的已知偏差。真实初始化可能让某些项接近零；一次删项低于浮点容差不证明该项一般无效。有限反例和真实网络资格分开报告。

对对齐项，用旧完整树独立构造当前 greedy 支持 A_g，令 `H=Σ_{d∈A_g}pπ(d)`；支持选择停止梯度，保留每叶概率图。该完整树梯度需同时匹配 π 路径的 `I_A Sπ`，以及 greedy 可达 token 路径的 `∇W+W S_g`。每输入 greedy 支持在 10–100 叶之间，实际数量如实记录，不将所有 320 个候选称为可执行 greedy 路径。检查 H、两种 TV 表达式、值下界和事先声明的反例。

候选资格容差沿用旧 F64 合同：概率 2e−10、特征 2e−11、回报 2e−12、目标 2e−10、归一化 2e−13；梯度 `atol=2e−9, rtol=2e−8`。若采用差分参照，步长固定 1e−5/3e−6，并先核 confidence 和 greedy 排序没有跨界。后继源码须预先固定全部检查及范围；不能按执行结果放宽。

五条路线均在 forced-history 资格中出现。观察实际 Linear 调用，检查未选 refiner 不执行、STOP 载荷不变、forced STOP 无 actor 和逐路径硬预算。采样器另核实际概率、选中 log-prob 及 RNG 状态/重放，不能仅凭 forced-history 通过便称随机采样器合格。

## 5. 成本、部署比较和未解决事项

共享 encoder 降低的是实际训练图工作，不减少每条独立部署路径的账本。分别记录真实训练 forward Linear 工作、采样路径推理 MAC、backward 次数、CPU/墙钟、峰值内存和评分/写盘开销；没有测量 backward MAC 就注明未知，不能用 forward MAC 替代。相同更新数和同一学习率都不等于相同算力。

所有新 arm 部署时仍是同一个 288-MAC actor；训练 baseline 和事件估计不进入推理。非线性、内存、采样、调度和传输不在旧 MAC 口径中。暂不接入 HIA/量化 actor，也不修改已有 native/scalar 资格。

初末全训练集诊断同时报告精确 stochastic、greedy、TV、lower、路线分布与静态 T 差值。旧完整树 joint 以及已训练 static_T 是固定比较工件，不重复训练。新方法同初始参数、同输入批次、同优化器配置、同固定更新数，保留所有结果。

以后若使用已重复使用的 validation，须另行冻结所有模式和 checkpoint 的导出/评分；本设计阶段不打开它，也不借旧结果挑学习率、停止点或获利 seed。训练 lower 超过旧 greedy upper 至多是相同训练输入分布上的判据，不能替代泛化证据。

下一步依赖为 selected-path 实现、精确梯度和采样资格、固定资源工具链、真实退出与完整日志。当前设计没有赋予训练许可，也没有取得新训练、方差或 greedy 收益结果。

## 来源与状态

- [原联合模型](../joint_low_cost_training_20261221/model.py) 与 [原固定协议/工具链常数](../joint_low_cost_training_20261221/common.py)：架构、18 张量、费用、训练行 ID、同初值与数值容差的来源。
- [完整联合梯度理论](../trajectory_gradient_20261221/THEORY_ZH.md) 与 [已完成的有限资格](../trajectory_gradient_results_20261221/RESULTS_ZH.md)：路径项、score、baseline 和 LOO 的依据；有限资格不等于本设计的 Torch 实现资格。
- [完整轨迹 TV 与 greedy 差界](../stochastic_greedy_gap_20261221/THEORY_ZH.md)：H/TV 恒等式、回报 span 和三动作反例的依据。本稿新增的是两个 selected-path 梯度估计及其候选训练组织，未把任何候选结果写成实测成功。
