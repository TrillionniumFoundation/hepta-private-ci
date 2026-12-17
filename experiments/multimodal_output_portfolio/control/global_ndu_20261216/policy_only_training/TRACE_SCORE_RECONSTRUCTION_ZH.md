# 从实际策略 trace 重建 85 维梯度：只读核对设计

状态：固定源码的解析推导和事后原件核对方案。没有新增 RNG、rollout、优化步骤或数值门；不改变本轮 512 条训练轨迹、一次 SGD、1024 个 fresh evaluation world 或接受规则。

## 1. 本接口为何可以去掉物理部分的参数梯度

固定 actor 为 `39a098712a83959c9484a92588299a60b7d1aa37`，只学习
\(\phi=\theta[42:127]\)，其余 62 个坐标 \(\psi\) 固定。
策略看到的 16 维特征按原 `_policy` 顺序为

\[
h=(\operatorname{tanh}(xE+e),\operatorname{tanh}(g_{1:4}),
\operatorname{tanh}(b_{1:4}-g_{1:4}),\operatorname{tanh}(n_{1:4}),
\text{remaining}/B,\text{step}/H).
\]

这里 \(n_j\) 是 last count。budget 特征使用**本次 policy 已付费后的** remaining。
对于一个固定的完整观测历史（动作、count、gap 均固定），\(h\) 与 \(\phi\) 无关：
encoder、物理参数、decoder 固定；预算和时间由固定动作历史决定。
这不是说 rollout 的总体状态分布与策略参数无关；那部分变化由实际选中动作的 score 计入。

因此本任务的条件物理 log-density 不含 \(\phi\)。每次 selected policy log-density 加一次，包括显式 STOP；不再加入 reset score。强制终止无 policy 调用，不增加一个虚构 STOP score。固定外部 target 评分与已观察动作费用也没有 \(\phi\) 的直接 path derivative。

## 2. 每个 paid decision 的显式 score

按原参数布局，\(W=\theta[42:122].\mathrm{reshape}(16,5)\)，
\(b=\theta[122:127]\)。令

\[
r=hW+b,\qquad \ell_j=\tfrac32\tanh r_j,\qquad
p_j=\frac{e^{\ell_j}}{\sum_{q\in\mathcal L}e^{\ell_q}}
\quad (j\in\mathcal L).
\]

\(\mathcal L\) 是该 trace 里已经固定的合法动作集合，\(a\in\mathcal L\) 是实际选择的动作。
定义

\[
v_j=
\begin{cases}
\tfrac32(1-\tanh^2 r_j)(1_{\{j=a\}}-p_j),&j\in\mathcal L,\\
0,&j\notin\mathcal L .
\end{cases}
\]

则

\[
\nabla_W\log\pi_\phi(a\mid h)=h^\mathsf T v,
\qquad
\nabla_b\log\pi_\phi(a\mid h)=v .
\]

将 \(16\times5\) 矩阵按原 row-major 顺序展成 80 项，再接 5 个 bias 项，即原接口的 85 维顺序。
非法动作必须为零，不能把合法子数组位置误当成完整五动作位置。
一条完整 trajectory 的策略 score 是所有实际 paid decisions 的和。

本轮 \(\phi_0=0\)，所以所有 \(r_j=0\)，tanh 导数因子恰为 1；
数学上合法动作概率为 \(1/|\mathcal L|\)。
不过事后核对原 F64 程序应使用 trace 保存的 `legal_probabilities`，不能将其擅自重新归一化或换成理想有理数。

## 3. 一次 SGD 的符号、权重与费用

本轮使用 joint-root
\[
J=E[u_\eta(R)],\qquad
u_\eta(R)=-\operatorname{expm1}[-\eta(R-c)]/\eta,
\quad \eta=.7,\ c=0.
\]

目标 return 从原件重组为
\[
R=\gamma^\tau Q-f_{\rm init}
-\sum_{\text{actual decisions }k}\gamma^k(f_{\rm policy}
+1_{\rm refine}f_{a_k})
-\gamma^\tau f_{\rm decoder}.
\]

本轮 \(\gamma=1\)。explicit STOP 已付 policy fee；forced/static STOP 没有该调用；
static baseline 的 init/decoder 仍收费。
这些费用在固定历史下是常数，但会改变 \(u_\eta(R)\)，必须出现在 score 的系数中。

在理想算术下，固定 16 个 prompt、每 prompt 32 条轨迹给出

\[
\widehat{\nabla_\phi J}
=\frac1{16\cdot32}\sum_{p=1}^{16}\sum_{m=1}^{32}
u_\eta(R_{pm})S_{pm},
\qquad
\nabla_\phi\mathrm{loss}=-\widehat{\nabla_\phi J}.
\]

原 `propose_policy_only_step` 保存的是 **loss gradient**，更新为
\(\phi_{\rm candidate}=\phi_0-1.0\,\nabla\mathrm{loss}\)。
比较原件时不能把 ascent gradient 与 loss gradient 的符号混淆。
这里没有条件 CE 的 inverse normalizer；两种目标不能混用。

## 4. 与已冻结 F64 VJP 对照的两个限制

原 utility `a30362c156377ba8538e813210a15735d5bf9fc8` 调用 degree-one
`polynomial_law_value`，其 law cotangent 为 \(w_{pm}u_\eta(R_{pm})\)；
\(w\) 来自已冻结 `4288aef86f1b57718c6d499f5feaf88127c36c4f` 的归一 DP 反向。
实数算术下 \(w=1/32\)，但该递推中的 F64 乘除未被证明逐字等于常数 1/32。
与原实现对照时应保留真实 \(w\) 或按冻结代码重建它，而不是将理想均值公式当成程序逐位身份。

其次，首稿 entry `7eff2d463f50def1c1b700bfc8731e4eb9874139` 保存每 world 的 return 和每 prompt 的 utility 均值，
并未保存 transform 内部每 world 的原始 \(u_\eta(R)\) 字。
从 return 重新用 math/Decimal/NumPy/Torch 求 expm1，会引入明确的重计算口径；不能称为已经读取了原前向 transform 的逐字中间结果。
若后续只增加这些中间字的保存，应区分直接捕获与按同一输入重计算，并在运行前冻结实现；不需要改变科学 cohort 或增加一次优化。

完整程序级对照对应
\[
-\sum_{p,m}\alpha_p\,w_{pm}\,u_{pm}\,S_{pm},
\qquad \alpha_p=1/16,
\]
以及原 autograd 的运算次序/舍入。
把保存的 F64 因子转成 exact Fraction 后求和，可以得到这些**所选表示值**的精确数学和；
它本身不证明 transcendental 因子精确、不证明实际 F64 backward 每步无误差，也不证明数字 sampler 的连续-law score 无偏。

## 5. 原件到达后的最小核对顺序

1. 先绑定实际 source manifest、原始 bases、候选冻结文件、训练 trace 与 proposal NPZ 的 bytes/SHA；只读，不重新采样。
2. 按 prompt/replica 核完整 16×32 顺序、每条 decision 的合法 action、policy 调用数与原预算账本；trace 缺失或截断就报告缺口。
3. 用保存的 features/probabilities/selected actions 建立每次 85 维 score；本轮 phi0=0 无需再次求 tanh 导数。
4. 从保存的外部 Q、真实费用和 gamma 重建 return，并核对 proposal 中的原 return；不得改写失败 world 或替换负结果。
5. 明确采用理想 1/32 公式还是 frozen DP 数值权重，明确 utility 字的来源，再比较全部 85 坐标与 `policy_loss_gradient`，报告最大绝对误差和各项口径。
6. 核候选恰为一次固定 LR 的更新、其余 62 个坐标和 incumbent 身份未变。之后再单独审阅 fresh heldout；训练梯度一致不能当作任务收益。

这份设计只说明未来可以用保存的 trace 构造独立梯度检查，或在另行冻结的实现中移除不需要的物理 autograd 图。
第一轮仍使用已审的原算法，当前没有任何新梯度原件、通过值、提速或收益结论。
