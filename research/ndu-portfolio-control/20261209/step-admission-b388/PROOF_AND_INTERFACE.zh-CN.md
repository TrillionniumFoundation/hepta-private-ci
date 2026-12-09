# 真实 proper-kernel 风险的候选更新统计准入

这项工作针对一个具体缺口：候选参数更新不能只凭其训练梯度、梯度裁剪状态或某次较好样本就替换当前参数。候选先冻结，再用新的独立 FIT/qualification 随机创新比较同一目标风险；证据不足就保留 incumbent。这里的“准入”只指研究训练过程中的参数选择，不替代仓库已有的证据授权、最终 holdout、发布与回滚 owner。

## 1. 已有接口与新增内容

已核读 main 的 `codex-rs/hepta-intelligence-eval/EVIDENCE_ADMISSION.md`、`src/ope_confidence.rs`、`codex-rs/hepta-learning-artifacts/src/admission_v3.rs` 和 `codex-rs/hepta-neuron/src/qualification.rs`。已有 signed evaluation、withdrawal binding、resource summaries 以及 fixed-horizon clustered OPE 区间。其文档也明确指出身份签名和 digest 不证明置信覆盖，fixed-horizon OPE 不能自动用于任意 sequential stopping。

这里新增的是实际四粒子 proper-risk 的成对随机观测、逐候选 fresh draws、可选择停止时刻的明确 alpha 支出、同目标模型比较，以及数值区间进入统计区间的规则。没有另建签名或生产授权系统。

## 2. 唯一估计对象

固定公开输入分布 mu、外部条件目标律 Q_x、完整多模态物理输出核 k∈[0,1]，以及模型执行 profile。需要固定这些对象；不能为候选更新改变目标、codec、服务预算或输入范围。

目标是

\[
R(\theta)=E_{X\sim\mu}\left[
E_{Y,Y'\ iid\sim P_\theta(\cdot|X)} k(Y,Y')
-2E_{Y\sim P_\theta,T\sim Q_X}k(Y,T)
+E_{T,T'\ iid\sim Q_X}k(T,T')\right].
\]

它是原 proper joint kernel risk。这里只比较这个 R；不能把风险下降直接改名为任意递归 NDU 的提升。若另一个注册 NDU profile 已证明是同一全局 R 的严格递减函数，才可据该单独结论作转换。

Q_x 必须是外部固定目标律，不依赖候选样本、参数或质量判断。若输入来自固定三种 qualification 条件，结论只适用于该明确的三输入分布；它不变成 560 条件、未知自然数据或正式 TEST 的结论。

## 3. 一块成对观测是什么

在候选 theta' 与 incumbent theta 均已冻结后，独立采一个 X_r，再分别生成四条完整输出路径。每个模型内部四个粒子相互独立。允许两个模型共用同一组新的外生创新形成 common random numbers；这改变两臂的相关性，不改变各自边际 law。

对一臂定义去掉共同 QQ 常数的 U-statistic

\[
T_r(\theta)=\frac16\sum_{1\le i<j\le4}k(Y_i,Y_j)
-\frac12\sum_{i=1}^4\sum_t Q_{X_r}(t)k(Y_i,t).
\]

成对差是 D_r=T_r(theta')−T_r(theta)。共同 X_r 和 Q_x 使 target-target 项逐块精确抵消。

在每臂四粒子独立、完整 Q_x 和相同输入的条件下，

\[
E[D_r\mid\text{proposal history}]=R(\theta')-R(\theta)=\Delta.
\]

核对所有可能输出都有 0≤k≤1，因此 0≤PP≤1、0≤PQ≤1，T∈[−2,1]，从而 **D∈[−3,3]，range 为 6**。此界来自注册核而非样本的最小／最大值。四粒子中的六个 pair 相互相关；整块只有一个独立统计单元，不能虚增为六个或八个。

`proper_kernel.py` 直接计算实际交付完整输出的 kernel intervals 和 exact rational Q 权重，得出 D 的向外区间。不使用 CV proxy、训练梯度、输出头预测分数或优化器 loss 的近似代替这里的风险。

## 4. 候选自适应与真正独立的新随机数

设 H_j 是提出第 j 个候选之前全部历史，包括以往训练数据、梯度、被拒候选及它们的资格结果。theta_j、theta'_j 必须对 H_j 可测，然后冻结。该候选的 X_r、四粒子创新在冻结后产生，并条件于 H_j 独立。

因此下一候选可以利用以前的资格信息，但不能继续使用以前已看过的 qualification draws 作为新的检验样本。正式 DEV/TEST 不参与任何一步选择。把早已公开的 study-id 哈希再算一次不构成 fresh independent seeds；同样，改个 request 名称也不刷新统计独立性。

API 先写 `FREEZE.json`，再通过 `secrets.randbits(63)` 分别产生 input seed、每粒子三次 core seeds 与 emission seed。同一 block 的两臂共用它们；下一 block 使用新调用。罕见的随机 seed 碰撞保留，不按结果重抽。数学结论以该随机源及实际输入 sampler 的条件独立性为假设；digest 本身不能证明独立性。

这里不要求理想连续 Gaussian 才能成立。只要 fresh seed 向量按声明的分布独立抽取，每个固定程序诱导的有限 PRNG 输出律也是合法的 P_theta，直接风险评估仍然有效。这与“score gradient 在全部有限 PRNG 状态上严格无偏”是两件事。若想把 input sampler 的有限 seed law 等同于某个精确有理输入分布，必须另验证该 sampler，或直接用精确整数累计质量抽取输入；本 API 不替调用方证明这一点。

## 5. 两种固定时刻界

以下 n 是独立 paired blocks 的数量，alpha_(j,n) 是本次 look 的总双侧错误预算。

### Hoeffding

\[
r_H(n,\alpha)=6\sqrt{\frac{\log(2/\alpha)}{2n}}.
\]

至少以 1−alpha 的概率，Delta∈[bar D−r_H,bar D+r_H]。

### Empirical Bernstein

对 n≥2，令 s_n² 是 D 的无偏样本方差。对 [0,1] 变量应用 Maurer–Pontil 的单侧 Theorem 4，再对反方向分配 alpha/2，并按 range=6 缩放，得到

\[
r_{EB}(n,\alpha)=
\sqrt{\frac{2s_n^2\log(4/\alpha)}n}
+\frac{14\log(4/\alpha)}{n-1}.
\]

其双侧覆盖同样至少为 1−alpha。不能为了得到好看的结果，观察数据后在两个各用完整 alpha 的区间中选择较窄者。本协议在看样本前指定一种方法；若未来要取两者交集，应为两种方法再分配 alpha。

原始已发表来源为 [Maurer 与 Pontil, COLT 2009, Theorems 1 与 4](https://www.cs.mcgill.ca/~colt2009/papers/012.pdf)。这不是把固定时刻定理直接当成 confidence sequence；下一节明确支付 repeated looks 的成本。

## 6. 有限次与 anytime alpha 支出

若预先规定最多 J 个候选，每个候选有 L 个固定样本量检查点，则 alpha_(j,n)=alpha_total/(J L)。检查点必须在观察数据前固定。

若候选数量没有预定上限，分配

\[
\alpha_j=\frac{\alpha_{total}}{j(j+1)},\quad j=1,2,\ldots,
\qquad\sum_j\alpha_j=\alpha_{total}.
\]

在一个候选内部若希望对任意 n≥2 检查，分配

\[
\alpha_{j,n}=\frac{\alpha_j}{n(n-1)},
\qquad\sum_{n=2}^{\infty}\alpha_{j,n}=\alpha_j.
\]

API 可以只检查其中预定的有限子集，仍然合法。不能把“第 k 次实际检查”的序号当成 n，然后按观察结果挑一个未覆盖的样本量；这里直接对样本量 n 支出，覆盖全部可能停止点。

条件于每个 H_j，固定时刻界成立。先对 n 求 union bound，再对 j 用条件期望和 union bound，得到至少 1−alpha_total 的事件 E：所有已实际评估候选、所有合法 look 的区间同时覆盖其各自真实 Delta_j。候选数量与最终停止时刻可以依赖历史。

`reserve_alpha` 给每个候选序号建立一次性研究 slot；失败、被拒或 inconclusive 均消耗该序号，不退款、不用相同序号换新 seed。所有候选必须使用同一保留的 family directory。这个研究文件夹不是生产持久化 owner；跨 host、故障恢复与权限仍接现有 ledger 契约。

## 7. 采用与停止规则

设预定最低改进 eta≥0。只有区间上端 U_(j,n)<−eta 才选择候选。若下端 L_(j,n)≥−eta，可以提前判定不满足注册改进要求；否则继续到下一预定检查点。在资源上限、用户停止、数值错误、缺失交付或其他失败时保留 incumbent，记录已经执行的前缀。

在事件 E 上，每个被采用的更新都满足

\[
R(\theta_{new})<R(\theta_{old})-\eta.
\]

若同一固定风险定义贯穿全过程，所有已采用步骤构成风险严格下降链。alpha_total 控制的是整条链出现任何错误采用的概率，而不是“每步各有同一个 95% 就等于全程 95%”。

如果多个候选并行比较同一个 incumbent，只能相对那个仍然当前的 incumbent 应用证据。另一个候选已更新 incumbent 后，旧对照证明不能保证再次更新仍改善；`verify_current_incumbent` 拒绝这种 stale comparison。

独立审查发现并修复了 objective binding 缺口：每个 `PairedBlock`、冻结 proposal 和最终 decision 都带同一个 objective 与 population digest；应用 decision 时连同当前 model digest 一并匹配。kernel callback 的实际来源、bandwidth、codec、Q 的固定来源及完整执行 profile 必须进入注册 objective/运行 source seal 并由调用方验证；仅给一个相同 digest 字符串不证明函数语义正确。

候选应在 model/optimizer 独立副本中生成。被拒时保留原参数、buffers 和原 optimizer state；评价随机源绝不随回滚而回退。成本也不会因拒绝而取消。

这项保证不说明总能找到改善步骤，不说明梯度方差必降，不说明收敛到驻点或全局最优，也不说明真实 NDU、多模态语义或自然数据泛化已经改善。若以往的坏步确实可见，这个机制能够阻止有足够反向证据的步骤被采用；它不创造新的好梯度。

## 8. 数值区间如何进入统计区间

令物理核与精确 Q 运算给出每个真实 D_i 的区间 [l_i,u_i]。m_i=(l_i+u_i)/2，e_i=(u_i−l_i)/2。真实样本均值属于 [mean(l),mean(u)]。

记 C 为去均值投影，则

\[
\sqrt{s_n^2(D)}=\frac{\|CD\|}{\sqrt{n-1}}
\le\sqrt{s_n^2(m)}+\sqrt{\frac{\sum_i e_i^2}{n-1}}.
\]

故右侧平方给出 EB 所需样本方差的确定上界。该式使用 ||C(D−m)||≤||D−m||，没有把浮点 midpoint 方差当成已认证的真实方差。

实现对端点、均值和二阶矩使用 Python Fraction。平方根按 2^64 网格向上取整；对所有 x≥1，用整数 ceil(log2(x))≥ln(x) 作保守上界。统计区间是 [mean(l)−r,mean(u)+r]。因此没有未声明的 libm 尾差或 1e−12 经验容差决定接受方向。代价是常数比使用已证明定向 log 的实现更保守。

## 9. 样本量与真实工作量

一个完整 block 对两臂各执行四条路径。如果沿用当前三次 shared transition 的 native profile，每块是 8 次 encode、24 次 core transition、8 个完整四模态交付，共 32 个媒体文件。父 profile 每条 185 logical service credits，因此每块 1,480；这是逻辑服务计价，仍须单独记录真实 wall/CPU time。kernel intervals 至少有 12+8s 次，其中 s 是 Q_x 的支持大小。

`sample_budget.py` 生成两种界下为某个**观察到的**负均值留下余量所需的最小 n，以及相应路径和 credits。EB 表的方差是假设已经观察到的方差场景，不是一个被先验保证的未知真方差。表不能被叫作“给定真改善的 power 保证”。Hoeffding 若要从真差距 gamma 推导高概率按时采用，需要 r<gamma/2；这比仅要求观察均值超过一个 radius 多约四倍样本。

只有 16 个 blocks 时，即使 observed paired variance 为零，EB 的线性项也可能非常大。这个现象不能通过宣称 gradient clipping 或 decoder 变化小而消除：量化、事件分支和罕见路径仍可能产生大的风险差。

分布无关的线性成本也有实际必要性。若未观察到的坏事件有概率 p，而该事件上的差为 3，其余差约为 −epsilon，则均值仍可能非负；完全没见到坏事件的概率约为 (1−p)^n，其中 p 约 epsilon/3。排除这种模型需要 n 至少达到 log(1/alpha)/epsilon 的量级。更小预算只能增加 inconclusive，不能合理地把不确定改名为已改善。

## 10. 可接入调用

`run_gate(plan, proposal, evaluate_block, kernel, output, family_directory)` 会依次封存、领取 fresh case、调用实际生成器、计算 paired kernel intervals、形成合法 confidence look，最后返回 selected model digest。`evaluate_block` 必须返回 `PairedBlock`，包含两臂实际交付、完整 Q、共同 input identity、冻结 checkpoint identity 与原路径 evidence。`parent_native_kernel` 直接连接当前 `proper_joint_data_v1.kernel_intervals.pair_record`。

这个 API 已能消费真正的原生交付与外部目标并作统计判断；它没有替运行方重新实现完整训练 worker。下一个神经研究应在新的冻结协议中选定候选更新、FIT/qualification 输入 law、预算和检查点，再接现有原生 path runner。当前目录的 deterministic qualification 仅验证区间、系数、支出和状态行为，不是已经运行新的神经更新实验。
