# 连续 NDU 的全局残差、策略改进与训练接口 V1

状态：SOURCE_ONLY，供独立数学审阅。本文只作精确实数推导，未执行候选、ODE、策略迭代、训练、数值参考或新实验。采用已冻结 continuous_ndu_control_source_v1 的有限状态问题；原项目的 8 个 generation 槽加 1 个 setup 层、旧风险时标及所有实际失败费用保持原义。

## 1. 固定问题与可比较对象

状态集 S 有限，各状态合法动作集 A_i 有限且非空。所有比较使用同一实际状态、合法动作、剩余时间、费用时点和效用单位。取
\[
K=[-M,0]^n,\quad \rho>\lambda\ge0,\quad \beta\ge0,\quad \beta M\le1,\quad a_0=\rho-\lambda,
\]
以及 q^a_{ij}≥0、∑_{j≠i}q^a_{ij}≤Λ、0≤c_i^a≤R≤ρM−λ log cosh M。定义
\[
\psi(z)=z-\frac{\beta z^2}{2},\quad
F_i^a(v)=\sum_{j\ne i}q^a_{ij}\psi(v_j-v_i)-c_i^a-\rho v_i-\lambda\log\cosh v_i,\quad
F_i(v)=\max_{a\in A_i}F_i^a(v). \tag{1}
\]
此 F 对应不再乘 d、也不将方差除以 d 的一步风险族
\(\Phi(v)=Ev-\beta(\sqrt{1+\operatorname{Var}v}-1)\) 的有限率连续极限。

已审基础给出 K 的不变性、F 及各固定动作场的一致 Lipschitz 性、最优 ODE u'=F(u)、u(0)=G∈K 的唯一解，以及可测反馈 α_i(t)∈A_i 的值
\[
(w_i^\alpha)'(t)=F_i^{\alpha_i(t)}(w^\alpha(t)),\qquad w^\alpha(0)=G. \tag{2}
\]
t 是剩余时间；真实日历时间 s∈[0,T] 执行 α_i(T−s)，不把两种时间方向混用。本稿的“最优”指该完整有限模型的可测 Markov 反馈类别。原基础另有有限网格上的全部非预见历史策略结论；本稿不借此宣称连续一般部分观测策略已经取得。

旧训练的模型参数、输入编码、失败状态、预算或可行集若改变，必须先确定式 (1) 是同一个比较问题。仅给参数文件换一个版本标签不能满足这个要求。

## 2. 带残差的收缩引理

**引理 1。** 令 x,y:[0,T]→K 绝对连续，几乎处处满足
\[
x'=H(t,x)+r_x,\qquad y'=H(t,y)+r_y,
\]
其中 H 为同一最优 F，或同一可测反馈的动作场 F^{α(t)}。若
\(\|r_x(t)-r_y(t)\|_\infty\le b(t)\)，b 非负可积，则
\[
\|x(t)-y(t)\|_\infty
\le e^{-a_0t}\|x(0)-y(0)\|_\infty
+\int_0^t e^{-a_0(t-s)}b(s)\,ds. \tag{3}
\]

证明。在正向最大差由 i 取得时，x_i−y_i=m≥0，并有
\((x_j-x_i)-(y_j-y_i)\le0\)。盒内 ψ'≥0，因此同动作的跳变项差不为正。若 H=F，取 x 处最大动作，再用 y 处的最大值至少为该动作值，结论不变。折现项满足
\[
-\rho(x_i-y_i)-\lambda(\log\cosh x_i-\log\cosh y_i)\le-a_0m.
\]
对负向最大差交换 x,y；残差贡献至多 b。有限个绝对连续函数的最大值仍绝对连续，其导数几乎处处可用当前最大坐标估计，故 m'≤−a_0m+b。乘积分因子并积分得 (3)。m=0 时同样由单侧最大导数上界成立。

该引理只比较实际位于同一个 K 的路径。把不受限 critic 的小训练损失代入，或将两个任意不同控制当作“同一个 H”，均不满足前提。

## 3. 可直接作用于 critic 和 actor 的全局有限时界

令 \(\widetilde v:[0,T]\to K\) 是一个冻结的绝对连续 critic；α 是一个冻结的、共同可行的完整可测反馈。允许用于训练和选动作的近似场 \(\widehat F_i^a\) 与真实 F 不同，记 \(\widehat F_i=\max_a\widehat F_i^a\)。假定以下非负可积包络在几乎所有剩余时间、所有实际状态上同时有效：
\[
\begin{aligned}
\|\widetilde v'(t)-\widehat F(\widetilde v(t))\|_\infty&\le\epsilon(t),\\
0\le\widehat F_i(\widetilde v(t))
-\widehat F_i^{\alpha_i(t)}(\widetilde v(t))&\le\eta(t),\\
\max_{i,a}|F_i^a(\widetilde v(t))-\widehat F_i^a(\widetilde v(t))|&\le\delta(t),\\
\|\widetilde v(0)-G\|_\infty&\le e_G.
\end{aligned} \tag{4}
\]
η 是同一 critic 上的动作搜索缺口，不能换成相对于另一条 critic 路径的缺口。δ 在本推导中只需沿这条冻结路径、对全部动作成立；若路径由同一数据选择，其统计事件必须仍覆盖所选路径，不能事后套用固定点误差条。

定义
\[
E_*(t)=e^{-a_0t}e_G+\int_0^t e^{-a_0(t-s)}[\epsilon(s)+\delta(s)]\,ds,
\]
\[
E_\alpha(t)=e^{-a_0t}e_G+
\int_0^t e^{-a_0(t-s)}[\epsilon(s)+\eta(s)+\delta(s)]\,ds. \tag{5}
\]

**定理 2。**
\[
\|u(t)-\widetilde v(t)\|_\infty\le E_*(t),\qquad
\|w^\alpha(t)-\widetilde v(t)\|_\infty\le E_\alpha(t), \tag{6}
\]
并逐状态有
\[
0\le u_i(t)-w_i^\alpha(t)
\le \min\!\left\{M,\;
2e^{-a_0t}e_G+
\int_0^t e^{-a_0(t-s)}[2\epsilon(s)+\eta(s)+2\delta(s)]\,ds\right\}. \tag{7}
\]

证明。最大值之差不超过逐动作最大差，因此
\(\|\widetilde v'-F(\widetilde v)\|_\infty\le\epsilon+\delta\)。
又
\[
\widetilde v'-F^\alpha(\widetilde v)
=[\widetilde v'-\widehat F(\widetilde v)]
+[\widehat F(\widetilde v)-\widehat F^\alpha(\widetilde v)]
+[\widehat F^\alpha(\widetilde v)-F^\alpha(\widetilde v)],
\]
其范数至多 ε+η+δ。对 F、同一冻结 α 分别用引理 1，得 (6)。真实最优取得给 w^α≤u，再用三角不等式与盒宽 M 得 (7)。

若包络均为常数，式 (7) 的积分项就是
\[
\frac{1-e^{-a_0t}}{a_0}(2\epsilon+\eta+2\delta). \tag{8}
\]
若只核了离散时点，需要额外验证相邻时点间的残差包络；不能把这些点上的最大值自动称为时间一致上界。内层数值求值误差应进入 (4) 的向外包络，不通过“高精度看起来很接近”消去。

当近似模型有相同状态、动作和偏好，且真实 off-diagonal 率 L1 误差≤η_q、费用率误差≤η_c 时，可使用
\[
\delta\le(M+\beta M^2/2)\eta_q+\eta_c. \tag{9}
\]
这里的 L1 率差不是概率 TV，单位是每时间。对真实 input/HCSN 未识别的率或费用，式 (9) 的右端仍是未知量。

## 4. 有限状态平稳解及精确策略改进

本节进一步要求问题时间齐次；π=(π_i) 为一张完整、确定且不随剩余时间变化的合法动作表。记相应流为 S^π(t)，最优流为 S(t)。

**定理 3。** F 与每个 F^π 在 K 中分别有唯一平衡点 v*、v^π，所有盒内初值以至少 e^{-a_0t} 的速率收敛至该平衡点，且 v^π≤v*。存在完整平稳表 π* 使 v^{π*}=v*。

证明。任取 t_0>0，S(t_0):K→K 是严格压缩映射，K 在 sup 范数下完备，故有唯一不动点 z。由半群交换性，S(s)z 也是 S(t_0) 的不动点；唯一性给 S(s)z=z 对所有 s≥0 成立，因此 F(z)=0。任何平衡点都是 S(t_0) 不动点，故唯一，记为 v*。与常值解比较给指数收敛。固定 π 同理。对相同 G 的有限时最优比较 w^π≤u 取极限，得 v^π≤v*。在 v* 上取首次最大动作的完整表 π*，有 F^{π*}(v*)=F(v*)=0，固定表平衡点唯一性给结论。

**定理 4。** 从任意完整平稳表 π 开始，精确求其 v^π。若 F(v^π)=0，则 v^π=v*。否则取
\[
\pi_i'=\operatorname{firstargmax}_{a\in A_i}F_i^a(v^\pi). \tag{10}
\]
有 v^{π'}≥v^π，且至少一个状态严格增加。反复进行精确评价、精确全动作比较和上述停止检查，在至多 \(\prod_i|A_i|\) 张不同平稳表内达到 v*。

证明。F^{π'}(v^π)=F(v^π)≥F^π(v^π)=0，所以常值路径 v^π 是 π' 方程的子解。比较给 v^π≤S^{π'}(t)v^π；顺序保持与半群性还给该路径随 t 不减。若 F(v^π)≠0，则某坐标初导数严格为正，故一段正时间后该坐标严格超过 v^π，极限 v^{π'} 在该坐标也严格较大。每个非终止步骤都给逐坐标非减且至少一处严格增加的值向量，所以不可能重访之前的完整表或其值。平稳表总数有限，因此必在有限次内终止；停止处由定理 3 唯一性得到 v*。

这个有限终止论断要求精确的平衡点评价和精确符号判断；它不是对浮点程序的迭代次数实测，也不提供多项式复杂度。动作表数量可能随状态数指数增长。近似值和神经参数优化不能直接继承精确有限终止结论。

## 5. 平稳近似解的残差界

对任何冻结的 v∈K 和完整表 π，令
\[
\|\widehat F(v)\|_\infty\le\epsilon,\quad
0\le\widehat F_i(v)-\widehat F_i^{\pi_i}(v)\le\eta,\quad
\max_{i,a}|F_i^a(v)-\widehat F_i^a(v)|\le\delta. \tag{11}
\]
把常值路径 v 代入引理 1，与从 v 出发的真实流比较，然后令 t→∞，得到
\[
\|v-v^*\|_\infty\le\frac{\epsilon+\delta}{a_0},\qquad
\|v-v^\pi\|_\infty\le\frac{\epsilon+\eta+\delta}{a_0}, \tag{12}
\]
\[
0\le v_i^*-v_i^\pi
\le\min\left(M,\frac{2\epsilon+\eta+2\delta}{a_0}\right). \tag{13}
\]
δ=0、π 在同一 v 上精确贪心时，η=0；仍须保留 2ε/a_0，不能把“贪心”解释为 critic 已等于平衡点。

实际程序可在有限状态、全部合法动作上用向外区间算式求 \(\widehat F_i^a(v)\) 的包络，再由这些包络构造 ε 与 η 的上界。若 v 本身是区间数，必须把 v 的不确定性也传播进去。尚未实现的包络、未完成的预算或未识别的真实 δ 均不能记成零。某些状态没有得到实际覆盖时，不得用已访问状态的最大 residual 代替式 (11)。

## 6. 用实际策略值包络接受一次训练或权重编辑

考虑 old/new 两套已冻结的完整策略，各自在同一真实任务下有 critic \(\widetilde v_o,\widetilde v_n\)，以及由式 (5) 得到的策略评价误差 \(E_o,E_n\)。在共同初始状态 i、剩余时长 T 上，实际数值区间满足
\[
l_n\le\widetilde v_{n,i}(T),\qquad
\widetilde v_{o,i}(T)\le u_o.
\]
则
\[
l_n-u_o-E_n(T)-E_o(T)>0 \tag{14}
\]
充分保证 \(w^{\alpha_n}_i(T)>w^{\alpha_o}_i(T)\)。这是分别取真实新策略下界、真实旧策略上界的直接结果。若要求对每个初始状态都不劣，须逐状态核相应不等式，不能只核平均值后称全状态改善。

此处两个 E 是“同一策略的评价误差”，不必额外要求两套策略都对同一 critic 贪心。可以直接对各自固定策略求 \(\|\widetilde v'-F^\alpha(\widetilde v)\|\) 包络得到更紧的评价误差。平稳问题相应用固定策略的式 (12)。每次比较的实际初始状态、完整可行策略、支付时钟、终值标定及共同统计事件仍必须一致。

式 (14) 比较的是合同已包含的真实递归效用。若训练、编译、加载、提交、运行失败或回滚支出并未进入该任务的状态与费用，就不能据此声称净物理效用改善。这些支出发生在推理前还是生成中，必须依真实时间建模；不能任意追加一个风险层或把未知费用置零。有限候选家族上接受一次提升也不意味着全神经权重空间全局最优。

## 7. 对 encoder → HCSN → 多输出组合的训练接口

本稿提供如下可核验接口，而不规定神经网络一定采用反向传播或直接权重编辑。

1. **冻结控制问题。** encoder 的状态应保留合法输出动作、剩余预算、版本、历史信息、已付费用和终值标定。输出动作可选择各模态生成、追加观察、继续计算或停止，但须有其真实后继与成本合同。输入编码为初值只解决状态初始化。
2. **提出 critic。** 可以训练神经 \(\widetilde v_\theta(t,z)\) 来近似全局剩余 NDU。样本 residual loss 是拟合目标；式 (4) 要求的完整状态/时间包络另核。可用盒内参数化或合法投影保持值域；AC 投影在几乎处处有导数，但仍须检查其真实导数 residual。
3. **提出 actor。** 在同一 critic 上计算全部合法动作的 Hamiltonian，取最大或已量化缺口 η 的动作。输入不同、观察更新或预算变化时，执行的是同一完整反馈规则对新状态的响应，不能只给原轨迹一串固定动作。
4. **核对完整误差。** 分开终值、critic residual、动作搜索、实际条件模型、encoder 约化、数值求值与真实费用。相同误差项只记一次；未知项保留未知。对随机数据选出的版本须使用覆盖该选择的共同事件。
5. **比较旧新策略。** 根据式 (14) 或更直接的真实策略区间决定采用。失败保留实际路径和费用；回滚是显式动作，不能当成免费恢复。提出更新的方法可改变，接受目标仍是同一个全局 NDU。

如果修改的 θ 是 HCSN/decoder 的真实 forward 生成器参数，而不只是 critic 或 actor，q、可观察状态或终值分布也会改变。此时必须将版本/参数及编辑成本纳入共同受控系统，或给出两个模型到同一真实任务的统一约化误差；不能拿固定 F 的定理直接评价已换了生成器的系统。有限版本/参数候选可作为有限状态扩充的研究实例，连续全参数族仍须另外证明覆盖和可行性。

结合已审 encoder_control_reduction_source_v1：若 original→compressed 的同动作约化对最优值及同一执行策略有统一误差 \(E_{\mathrm{enc}}(T)\)，而压缩模型上式 (7) 的界为 \(B_{\mathrm{critic}}(T)\)，则原系统对 lifted 同一策略的损失至多
\[
\min\{M,\;2E_{\mathrm{enc}}(T)+B_{\mathrm{critic}}(T)\}. \tag{15}
\]
证明仍是插入压缩最优值和压缩同一策略值的两次比较。若 encoder 误差预算已经包含某项率/费用校准误差，该项不再重复计入 critic 的 δ。共同合法动作和实际执行映射缺失时，式 (15) 不成立。

## 8. HIA 的实现位置与本稿交付范围

HIA 可承担有界状态数据布局、Hamiltonian 数值算子、向外求值、完整动作选择、版本与费用日志及提交/回滚的明确接口。其机器码性能、所有权与效果检查需以真实实现另测；一种语言不会使未知条件核变成已知，也不会消除神经训练的非凸性。

在已知有限模型内，本稿补上三件事：critic/actor 误差如何转成全局策略损失；平稳最优解与精确有限策略改进为何成立；一次真实策略改进如何由评价上下界接受。实际均匀 residual 求值、q/费用识别、首达/reset 灵敏度、四模态自然质量和全图 HIA 执行仍是独立开发项。本稿没有调用它们、产生数值改进记录或关闭这些实证项。

## 9. 固定数学依据

- continuous_ndu_control_source_v1/CONTINUOUS_NDU_CONTROL_THEOREM_V1_ZH.md：本稿采用其有限状态算子、盒条件、比较、剩余时间反馈定义及收缩。该稿及独立审阅与 ROOT 接受记录按 SOURCE_FREEZE 固定。
- encoder_control_reduction_source_v1/ENCODER_CONTROL_REDUCTION_V1_ZH.md：只用于式 (15) 所声明的共同可行约化和同一反馈 lifting 条件。
- conditional_calibration_source_v2/CONDITIONAL_CALIBRATION_V2_ZH.md：用于说明同数据策略选择和版本冻结需要共同统计事件，不作为实际 δ 已识别的证据。

本文各新增界和策略改进证明已在正文给出。作者自核与独立审阅分别记录；源码冻结状态不等于数值资格或运行通过。
