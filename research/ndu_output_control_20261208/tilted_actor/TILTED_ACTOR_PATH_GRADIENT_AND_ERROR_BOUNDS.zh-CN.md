# 用一条辅助轨迹估计递归 harmonic 控制器梯度

日期：2026-12-08。对象：Hepta 输出组合控制研究中的有限时域、固定生成核、固定 STOP 边界子问题。本文给出 actor 梯度、有限候选预算和误差界；不是实际多模态模型训练成功或全局最优性的结论。

## 1. 解决什么问题

递归 NDU 的 continuation value 出现在倒数和条件期望中。逐节点再展开一棵内层 Monte Carlo 树，成本会随深度迅速增长。固定生成器后，可以把其 actor adjoint 改写为一条有吸收状态的辅助 Markov 轨迹。已知真实 continuation utility 时，这条轨迹给出精确梯度；使用 critic 和有限候选次数时，可以分别界定近似误差与截断误差。

本结论区分三个对象：原控制器的部署过程、只用于梯度估计的辅助过程、实际执行这些计算所花的资源。辅助过程的输出分布已经改变，不能用它的媒体样本冒充原部署策略的质量评估。所有拒绝候选、critic 调用、状态复制和媒体计算都计入真实实验成本。

## 2. 模型与适用条件

令完整状态为 \(s\)，原动作与下一状态联合核为

\[
\nu_t(da,ds'\mid s)=\pi_\phi(da\mid s)K_t(ds'\mid s,a).
\]

\(K_t\) 固定，encoder、状态表示和可行动作集合不依赖所求导的 actor 参数 \(\phi\)。有限时域为 \(0,\ldots,H\)。固定终端与固定 STOP 边界具有正的 utility，且不直接依赖 \(\phi\)。非 STOP 节点满足

\[
q_t(s)=\mathbb E_{\nu_t}\frac1{U_{t+1}(s')},\qquad
U_t(s)=i_t(s)+\frac{\beta_t(s)}{q_t(s)},\qquad i_t\ge0,\quad\beta_t>0.
\]

同一状态的 \(i_t,\beta_t\) 不依赖所选动作，且不直接依赖 \(\phi\)。状态可以携带已消耗预算和历史，因而未来的效用与预算仍可受当前动作影响。固定有限动作支持上的策略严格为正；若允许概率为零，须另证明其方向导数也为零。连续状态还需要可测性、可积性和微分交换条件。

不能把这一子问题直接外推到同时训练 encoder、Hepta 生成器和 actor 的梯度。生成器变化还需要原生转移、全局 hitting likelihood、survivor transport、媒体 score/pathwise 项及相应 critic 导数。

## 3. 精确 actor 梯度

定义

\[
P_t(da,ds'\mid s)=\frac{\nu_t(da,ds'\mid s)}{q_t(s)U_{t+1}(s')},
\quad \kappa_t(s)=\frac{\beta_t(s)}{\beta_t(s)+i_t(s)q_t(s)}.
\]

\(P_t\) 为概率核，\(0<\kappa_t\le1\)。辅助过程以 \(\kappa_tP_t\) 返回下一条存活 edge，以剩余概率进入吸收态。吸收后没有后续奖励。固定 STOP 节点也直接结束。

令 \(g_t=\nabla_\phi\log U_t\)、\(S_t=\nabla_\phi\log\pi_\phi(a\mid s)\)。固定状态求导有

\[
\nabla q_t=q_t\mathbb E_{P_t}[S_t-g_{t+1}],
\qquad g_t=\kappa_t\mathbb E_{P_t}[g_{t+1}-S_t].
\]

终端与固定 STOP 的 \(g\) 为零，逐层展开得到

\[
\boxed{\nabla_\phi\log U_0(s_0)
=\mathbb E\!\left[-\sum_{\text{存活且返回的 edge}}S_t\right].}
\]

被拒绝的候选和最终导致吸收的候选都不提供 actor 奖励。对已抽出的路径，仅计算负 actor score，不再对辅助采样器自身作一次 likelihood-ratio 反传。状态和 critic 作为这个 actor 求导步骤的固定输入。

若 score 范数逐层不超过 \(B_t\)，则单条精确估计量的范数不超过 \(\sum_t B_t\)，二阶矩不超过 \((\sum_t B_t)^2\)。这里没有来自递归采样树的指数路径数；这也不是在真实 native 状态上已经证明了有限 \(B_t\)。

## 4. 只用正 critic 的近似核

取 continuation critic \(V\)，定义

\[
\bar q=\mathbb E_\nu[1/V],\quad
\bar\kappa=\frac\beta{\beta+i\bar q},\quad
\bar P=\frac\nu{\bar q V}.
\]

当前节点聚合值必须按 \(i+\beta/\bar q\) 重算，不能把一个任意的当前 critic \(V_t\) 填入分母并声称得到合法存活概率。

如果所有需要的后继状态满足 \(|\log V-\log U|\le\varepsilon\)，则包含吸收原子的完整概率核满足 sharp 上界

\[
\operatorname{TV}\big((\kappa P,1-\kappa),(\bar\kappa\bar P,1-\bar\kappa)\big)
\le\tanh(\varepsilon/2).
\]

将存活概率与倾斜概率的误差分别相加仍给出合法的松界，但不能得到这里的 sharp 常数。令 \(r=U/V\in[e^{-\varepsilon},e^\varepsilon]\)、\(h=\mathbb E_P r\)、\(c=iq/\beta\)。完整 TV 为

\[
\frac12\left(\left|\frac1{1+c}-\frac1{1+ch}\right|
+\mathbb E_P\left|\frac1{1+c}-\frac r{h(1+ch)}\right|\right).
\]

固定 \(h\)，绝对值凸性把最坏情形化为 \(r\) 的两个端点。live 差异同号时不超过 \(\tanh(\varepsilon/4)\)；异号时对应表达式随 \(c\) 非增，最大值在 \(c=0\)，再由 \(h+1/h\ge2\) 得到上述界。\(i=0,h=1\) 的端点分布达到等号。完整分段代数在同目录的独立审查文档中。

## 5. 不显式估计 normalizer 的候选采样

假设合法已知范围 \(0<m\le V\le M\)。在一个冻结的原状态上，设置

\[
a=\frac{\beta m}{\beta m+i},\quad b=1-a,\quad
p=m\bar q,\quad d=1-p.
\]

实现不需要知道 \(p,\bar q,d\)；这些量只用于分析。初始处于 race 阶段。每轮若仍在 race，以概率 \(a\) 切换到永久 alive 阶段；随后从同一个冻结状态抽取一个新的原始 proposal \((a_t,s')\sim\nu\)，以 \(m/V(s')\) 接受。接受且仍在 race 则吸收，接受且处于 alive 则返回该 edge。拒绝则继续。所有 Bernoulli 随机量按声明的独立关系生成。

首个接受轮数 \(J\sim\operatorname{Geom}(p)\)，该轮的候选条件分布为 \(\bar P\)，与轮数及 race coins 独立。因此

\[
P(\text{返回存活 edge})=\sum_{j\ge1}p d^{j-1}(1-b^j)
=\bar\kappa,\qquad \mathbb E J=1/p\le M/m.
\]

每个状态最多允许 \(R\) 次 proposal，仍未接受即吸收。有限版本的存活质量和新增吸收质量分别为

\[
c_R=\bar\kappa-d^R+(1-\bar\kappa)(bd)^R,
\qquad \ell_R=\bar\kappa-c_R\le d^R\le(1-m/M)^R.
\]

存活条件分布仍为 \(\bar P\)，所以有限核与无限核的 TV 正好为 \(\ell_R\)。候选次数期望为 \((1-d^R)/p\)，整条路径的硬上限为 \(\sum_tR_t\)。对固定 \(R,m,M\)，期望上限为 \(H\min(R,M/m)\)。真实 proposal 的墙钟、内存和 codec 成本须另计，候选次数界不代替墙钟界。

拒绝一个候选不推进被模拟过程的状态或其中的预算，否则下一次 proposal 的核已改变，以上分布不再成立。训练采样的真实费用须另行记录。若规划开销本身会改变部署剩余预算，应将预算预留和规划作为原控制问题中的明确动作，不能把这些费用隐藏在复制状态之外。

## 6. 显式偏差界

设第 \(t\) 层的完整核误差上界为

\[
\delta_t=\min\{1,\tanh(\varepsilon_{t+1}/2)+(1-m_t/M_t)^{R_t}\},
\quad p_t=\min\{1,\sum_{j=0}^t\delta_j\}.
\]

逐层最大耦合后，\(p_t\) 控制截至第 \(t\) 条 edge 两路径出现分歧的概率。若 score 范数不超过 \(B_t\)，则

\[
\boxed{\|\mathbb E\widehat G-\nabla_\phi\log U_0\|
\le2\sum_tB_tp_t.}
\]

若只能证明两条倾斜路径的阶段奖励二阶矩分别不超过 \(C_t^2,\widehat C_t^2\)，Cauchy–Schwarz 给出 \(\sum_t(C_t+\widehat C_t)\sqrt{p_t}\)。原部署过程下的矩不能直接当成倾斜过程的矩。原生 full-public observation 含高斯 voltage，统一有界 score 不是已经满足的前提。

## 7. 随机输入与“全局 NDU”的位置

上式优化固定输入初态的 \(\log U_0(s_0)\)。若目标为 \(\mathbb E_X\log U_0(X)\)，可在外层按固定数据分布平均对应梯度。若目标是 \(I+\beta_\star/\mathbb E_X[1/U_0(X)]\)，则不能使用相同的数据权重。

后一目标要求 \(I\ge0,\beta_\star>0\)，且它们与外生数据分布均不依赖 \(\phi\)。可以增加一个虚拟根节点：其原始转移只抽取外生输入 \(X\)，actor score 为零，continuation 为 \(U_0(X)\)。虚拟根也使用同样的 reciprocal tilt 和吸收规则，因此数据权重自动变为与 \(P_X/U_0(X)\) 成比例，得到的是整个目标的 log-utility 梯度；要得到 utility 梯度须再乘整个目标的 utility。此为上述递推的直接推论，当前有限参考未另外执行这一输入根节点实例，也不允许把离线 target 暴露给 encoder 或部署 actor。

这没有消除训练目标的 propriety 问题。已经证明的双输出联合 kernel 目标用于学习数据分布；选择递归 NDU 的 filtration、即时效用和资源成本则决定控制偏好。不能仅因两者都有 harmonic 聚合就声称它们学得同一真实分布。

## 8. 已执行的精确参考

`tilted_actor_path_reference.py` 使用纯 Python `Fraction`，独立比较反向 Dual 求导、正向辅助占用和逐轮 race/alive 概率枚举。没有 Torch、随机数、模型构造或 optimizer。

| 实际核对项 | 数量 |
| --- | ---: |
| 两状态、两动作、四步、含固定 STOP 的模型 | 32 |
| 同时传播的 actor 方向 | 2 |
| Dual / 反向矩递推 / 正向占用一致 | 32 |
| 精确/扰动 critic 与五种 cap 的完整路径实例 | 320 |
| 独立逐轮阶段枚举与闭式分布、成本、TV 核对 | 2,440 |
| 不加权部署 score 得零而正确梯度非零的反例 | 32 |

参考还检查辅助梯度的二阶矩、方差非负、路径概率总和、硬候选次数上限、完整路径 actor 偏差上界。全部比较为精确有理数，不以浮点容差判断相等。

最终源码 SHA-256 为 `3c08c4993bfb17b2bbbe6f8b40153d3e369cf116a3854cb5315d286e841e7c99`；完整结果 2,706,199 字节，SHA-256 为 `dded642037223282df4dd7f59a3ad56390e9fec5a0fd8d3ba9c1f2bc87d81237`。独立代理重新执行最终源码一次，完整结果逐字节相同。

初次观察到的执行在结果序列化时超过 Python 的 4,300 位十进制整数限制。原源码、错误和修改 diff 全部保留。修复只将结果中的分数表示为 `signed_hex_numerator/positive_hex_denominator`，用 `Fraction(int(n,16),int(d,16))` 可精确还原；没有更改任何模型、运算或断言，也没有把这次失败删去。

## 9. 接入 Hepta 的下一步

先使用固定原生生成器和明确声明的 actor/critic 新 profile，保留完整 public memory、全 core state、预算、时钟与版本信息。每次候选从同一完整状态复制出发，拥有独立的随机流和完整的已计费输出。actor 的梯度路径、critic calibration 和原生成器梯度应分别验收。

尚待闭合的真实接口包括：连续原生状态上的 critic 误差或可用的加权误差界、倾斜占用下的 actor score 矩、全部 proposal 的实际资源成本、动态 STOP 与动作相关流效用的正确导数，以及与相同成本的现有控制基线比较。当前数学结果给出可实现的辅助算法和可审的误差条件，尚不能替代这些原生实验。
