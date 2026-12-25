# 从数值拟合转向可达动作与全局 NDU

本轮沿用已曝光的 177 个有限开发世界、冻结的 E6 模型与 risk159 科学合同。没有重新生成世界，没有使用 confirmation256 选择编辑，没有把模拟 payoff 当作实际交易收益。原 E6 是 85→48→4 的模型；新增残差只作用于三个 continuation 输出，Belief 头没有被改写。分析式 posterior 和 terminal 风险位移属于另一个已明确固定的 decoder 干预。

## 1. 编辑问题

对每个增广状态，取

\[
\phi(s)=[H_{48}(s),1,f(s),(6-t(s))/6,\rho(s)/A(s),A(s)]^\top,
\quad q_\Delta(s)=q_0(s)+\Delta\phi(s),\quad \Delta\in\mathbb R^{3\times53}.
\]

累计费率是原 binary64 边费用的精确有理数和，进入模型时才舍入为 binary64。历史 `charges` 列不能代替这个状态量。完整策略还包括 STOP、PUT、CALL 三个固定分数。动作以原次序比较，只有严格较大才替换当前动作。

对 teacher 动作 \(a_*(s)\) 与每个合法竞争动作 \(j\)，编译

\[
 a_{sj}^{\top}\operatorname{vec}\Delta\ge b_{sj}+m,
 \qquad m=2^{-20},\quad \|\Delta\|_F\le R,
 \quad R=708199901541993/1125899906842624.
\]

若两个动作都固定，就独立检查原 decoder 的冲突。编译器保存的是浮点差值；独立审阅同时重建两个原浮点分数作为有理数的精确差值，避免把已舍入的右端当成精确数学数据。

统一正 margin 是较强的拟合目标。原 first-index 策略只要求比更早的动作严格大、比更晚的动作不小；正 margin 不可行不能单独证明原策略不可行。独立数学审计另检查 margin=0 的弱闭包。

## 2. 为什么不用重复 MSE 训练

动作由排序决定。把每个 Q 值的平方误差降到很小，仍可能在小间隔状态改变 argmax，继而改变进入哪些后续状态。新目标为

\[
 L(\Delta)=\sum_i w_i[b_i+m-a_i^\top\operatorname{vec}\Delta]_+^2.
\]

每个世界贡献总权重 1/177；每个世界内所有纳入的可调比较均分该权重。两个范围分别是 177 个根状态，以及从这些根沿冻结 teacher 动作的所有形式后继闭包。闭包算法包含零概率边；本次实际 teacher 闭包中不存在零概率边，合成对照单独验证了保留行为。第三个范围保留 teacher 闭包，但将每个残差块的第 49–52 列置零。此消融去掉新增风险/时间特征对残差的影响，仍保留冻结分析式 terminal decoder，不能称为彻底移除风险模型。

直接方法使用活动约束的加权最小二乘球内解，加完整凸目标的一维搜索。它没有神经网络反向传播，但使用显式导数和线性代数；若退回投影梯度方向，则单独记账。Adam 对照对相同的仿射目标执行固定 4096 步、相同初始化与半径。它是编辑域内的训练对照，不是全模型端到端训练基线。

## 3. 可核对的下界

对任意非负 \(\lambda\)，令 \(r=[b-Ax]_+\)。平方 hinge 有恒等式

\[
 [r]_+^2=\sup_{\lambda\ge0}\{\lambda r-\lambda^2/4\}.
\]

逐项加入权重后，球内目标满足

\[
\min_{\|x\|\le R}\sum_iw_i[b_i-a_i^\top x]_+^2
\ge \lambda^\top b-\sum_i\frac{\lambda_i^2}{4w_i}
-R\|A^\top\lambda\|_2.
\]

求解器用 \(\lambda_i=2w_i[b_i-a_i^\top x]_+\) 提供浮点数值下界和 gap。这个数值停止条件仅针对编译后的凸 surrogate；它不是精确有理数证明，也不证明 NDU 最优。

另一个无需训练的必要条件是：若 \(Ax\ge b\)，则对任何 \(\lambda\ge0\)，

\[
 \|x\|_2\ge\frac{\lambda^\top b}{\|A^\top\lambda\|_2}
 \quad(\lambda^\top b>0).
\]

独立审计把候选乘子、矩阵原字和真实右端转换为有理数，比较平方量，避免用优化器的 `infeasible` 标志替代证明。单条约束都允许小半径不意味着联合约束允许；多个状态会争用同一组权重方向。数学下界不依赖乘子搜索是否达到最优。

## 4. 将策略错误与 NDU 联系起来

固定 \(\eta\) 后，风险支持目标可写成有限时域的加性价值。令 \(V_*\) 是该目标的精确最优值，\(Q_*(s,a)\) 包含当前费用和一步转移，定义非负 regret

\[
g(s,a)=V_*(s)-Q_*(s,a).
\]

对任何同一状态/动作系统中的策略，Bellman 方程逐步相减并望远镜求和，得到

\[
 V_*(s_0)-V_\pi(s_0)=\mathbb E_\pi\sum_{t<\tau}g(s_t,\pi(s_t)).
\]

因此只在 teacher 可达状态模仿 teacher 有一个明确边界：编辑后的策略一旦走错，就可能进入 teacher 闭包外。根节点准确率或 teacher 支持集准确率都不能代替完整轨迹评价。

对于分数 \(z_\Delta\)，可以构造下一轮的凸上界

\[
\ell_s(\Delta)=\max_{a\in\mathcal A_s}
 [g(s,a)+z_\Delta(s,a)-z_\Delta(s,a_*)]_+.
\]

因为实际 argmax 的分数不低于 teacher 分数，\(g(s,\pi_\Delta(s))\le\ell_s(\Delta)\)。若每个时间层所有可达状态都有上界 \(\epsilon_t\)，则固定阈值目标差距不超过 \(\sum_t\epsilon_t\)。仅用某个经验分布下的平均 hinge，不能推出这个上界；需要显式占用测度界或全状态上界。此处给出的是可检验推导，本轮没有将该新目标混入已经冻结的六臂实验。

## 5. 风险与控制量的边界

\[
 J(\pi)=\mathbb E[Y]-\tfrac14\operatorname{CVaR}_{.95}(-Y)
-\tfrac1{100}\mathbb E[N],
\quad
F_\eta(\pi)=\mathbb E[Y]-\tfrac14\{\eta+20\mathbb E[(-Y-\eta)_+]\}
-\tfrac1{100}\mathbb E[N].
\]

始终有 \(F_\eta(\pi)\le J(\pi)\)。若 \(\eta\) 是基准损失的 VaR，且所采用的离散 CVaR 按分位点质量分配，则 \(F_\eta(\pi_0)=J(\pi_0)\)。因此提高基准的固定阈值支持目标可提高标量 NDU。但提高一个标量并不分别保证平均收益、尾部风险、调用次数三个预算。验收必须逐项检查，且对独立转移律重新计算完整 payoff 分布。

本轮所有候选执行原逐状态 binary64 残差前向。先冻结参数，再冻结全部动作，最后在 learned 与 independent 两套转移律上计算精确根 PMF 和等权世界混合的 CVaR。independent 是这个有限模型的另一个已定义转移律，不是新的真实市场样本。每个失败候选和反向编辑对照均保留。

## 6. 回滚对象

本轮零残差对应 `analytic_terminal_only + zero159`。它不等于原 E6，因为 posterior/terminal decoder 已经改变。参数字节回滚只能恢复固定控制配置下的父模型；若要恢复原 E6，必须同时恢复 decoder 配置，并把配置身份与参数身份一起放入事务。新编辑的科学对照为 E6，事务对照还应包括真正的零残差父策略。
