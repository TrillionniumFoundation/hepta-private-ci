# 从条件矩到 NDU 参数梯度：解析导数与有限 profile 核验

## 结论与边界

`ZΣ=B` 可以提供一个可微的条件回归算子，但 **Z 本身不是训练参数梯度**。当概率、效用或噪声坐标随参数变化时，正确导数必须同时经过 B 和 Σ；遗漏 `−Z dΣ` 会产生错误，即使前向线性方程的残差为零。

本轮补全中心化条件矩导数、多效用行 VJP 和显式 Euler 的链式导数，并完成冻结有限 profile 的独立数值验证：**32/32 个情境通过，384 对参数坐标中心差分，32/32 个不完整梯度负对照被检出。** 不包含训练更新、真实媒体推理、一般 NDU 最优性或连续时间收敛证明。

基线规范是 `docs/learning/NDU_FBSDE_SPEC.md`，SHA-256 `199c18d5cbee45434128b0511e4f5a1de103a85e39d1ada44849f920621d9c17`。本文件没有修改该规范或其 evidence 状态。

| 本轮冻结输入/结果 | SHA-256 |
|---|---|
| ndu_moment_gradient.py | `c65a0060307f2b4a07f266cfa6d0c0984b9dd2c0f282833676ddb9294c60e042` |
| MOMENT_GRADIENT_PROTOCOL.json | `df18318dec4a626dadb9ea5b1491af35503083012c46583d5cf387c2ce534d78` |
| MOMENT_GRADIENT_RESULTS.json，首次 attempt | `d90fcef81323ac64f110ed17d16b99c3b38e9544db42751f2a7e524bddfe7a8e` |

协议在数值执行前写入并冻结源码哈希；首次执行后仍匹配。源码 212 行，结果 156,208 bytes。结果目前仅有一个 attempt；程序重复执行会追加 attempt，保留已有记录。

## 1. 固定条件模型与维度

先固定当前条件信息单元与有限结果索引 i。令参数为 θ，条件概率 pᵢ(θ)>0，且 ∑pᵢ=1；原始噪声坐标 mᵢ(θ)∈ℝᵈ，下一步效用 uᵢ(θ)∈ℝᑫ。记

\[
\mu_m=\sum_i p_i m_i,\quad
\mu_u=\sum_i p_i u_i,\quad
\xi_i=m_i-\mu_m,\quad v_i=u_i-\mu_u,
\]

\[
\Sigma=\sum_i p_i\xi_i\xi_i^T\in\mathbb R^{d\times d},\qquad
B=\sum_i p_i v_i\xi_i^T\in\mathbb R^{q\times d},\qquad Z\Sigma=B.
\]

假定这些有限函数可微，Σ 正定并处于已声明的条件数范围。这里的 ξ 是条件均值为零的增量；原始坐标 m 可以有非零均值。以下 d 表示任意参数方向上的总微分。

对于连续条件分布，需要相应的可微性、可积性和交换微分与积分的条件。若条件事件、filtration、支持、停止规则或状态空间本身随 θ 改变，还必须明确其概率模型与求导规则；固定条件单元公式不自动解决这些问题。

## 2. 中心化矩的完整导数

均值导数为

\[
d\mu_m=\sum_i(dp_i\,m_i+p_i\,dm_i),\qquad
d\mu_u=\sum_i(dp_i\,u_i+p_i\,du_i).
\]

从 dξᵢ=dmᵢ−dμₘ 出发展开 dΣ。所有含 dμₘ 的项都乘以 ∑pᵢξᵢ=0，因此

\[
\boxed{d\Sigma=\sum_i dp_i\,\xi_i\xi_i^T+
\sum_i p_i\bigl(dm_i\xi_i^T+\xi_i dm_i^T\bigr).}
\]

同样，利用 ∑pᵢvᵢ=0 和 ∑pᵢξᵢ=0，

\[
\boxed{dB=\sum_i dp_i\,v_i\xi_i^T+
\sum_i p_i\bigl(du_i\xi_i^T+v_i dm_i^T\bigr).}
\]

均值导数并非被忽略；它们在正确中心化的表达式中相消。若混用未中心化的 B、Σ，或者改变条件权重却冻结均值，这个相消不成立。概率须保持归一化，所以 ∑dpᵢ=0；softmax 的解析 Jacobian 满足该条件。

公式同时包含概率的 score 项和样本值的 pathwise 项。pᵢ>0 时可写 dpᵢ=pᵢ dlog pᵢ；这不允许把离散外部环境行为直接当作可重参数化的连续函数。数值实验使用显式有限条件分布，所需导数都已定义。

## 3. 隐式线性解与多行 VJP

对 ZΣ=B 求微分：

\[
(dZ)\Sigma+Z(d\Sigma)=dB,
\qquad\boxed{dZ=(dB-Zd\Sigma)\Sigma^{-1}.}
\]

实现应使用线性 solve，而非显式构造逆矩阵。不能因为前向已算出 Σ 就在反向把它视为常数；只有当前求导方向确实满足 dΣ=0 时才可省去第二项。

对标量损失 ℓ，设上游伴随 G=∂ℓ/∂Z∈ℝᑫˣᵈ，采用 Frobenius 内积。令 H=GΣ⁻ᵀ，则

\[
d\ell=\langle H,dB\rangle_F-\langle Z^TH,d\Sigma\rangle_F,
\qquad\boxed{\bar B=H,\quad\bar\Sigma=-Z^TH.}
\]

对于协方差的对称变化使用 `sym(−ZᵀH)`；反对称部分与 dΣ 的内积为零。代码中的 H 通过 `solve(Σ,Gᵀ)ᵀ` 获得。该公式适用于多个效用行。

线性方程可解也不意味着梯度稳定，例如

\[
\|dZ\|\le(\|dB\|+\|Z\|\,\|d\Sigma\|)\|\Sigma^{-1}\|.
\]

必须检查特征值/条件数、求解残差和数据误差。秩变化时不能静默换用伪逆并沿用这套导数；支持子空间、不可识别方向和 rank-changing 点需要另行审阅的 profile。

## 4. 显式 Euler 递归的完整链式导数

投影前的一步效用写为

\[
V_k=\sum_i p_i\,[u_i+\Delta t\,f_i(u_i,Z,\zeta_i,\phi)],
\qquad U_k=\Pi_U(V_k),
\]

其中 ζ 收集时间、状态、动作、观测、成本、偏好和其他 driver 输入。对标量效用，

\[
\begin{aligned}
dV_k={}&\sum_i dp_i\,(u_i+\Delta t f_i)\\
&+\sum_i p_i\left[(1+\Delta t f_{u,i})du_i
 +\Delta t f_{Z,i}:dZ
 +\Delta t f_{\zeta,i}\,d\zeta_i
 +\Delta t f_{\phi,i}\,d\phi\right]\\
&+\left(\sum_i p_i f_i\right)d\Delta t.
\end{aligned}
\]

多效用行用对应 Jacobian 替换标量导数。若 driver 还显式依赖 Σ 或协方差率 Q，其直接偏导项也必须加入；这些不是经由 dZ 的间接项。如果 Q=Σ/Δt，则

\[
dQ=\frac{d\Sigma}{\Delta t}-\frac{\Sigma}{\Delta t^2}d\Delta t.
\]

uᵢ 是下一步递归值。例如

\[
du_i=\partial_\theta U_{k+1}(S'_i,\theta)
      +D_sU_{k+1}(S'_i,\theta)\,dS'_i.
\]

所以参数依赖的前向状态转移、概率/行为策略、终端 G、时间步、driver 参数和后续递归值都进入链式导数。对固定有限可微 unroll 可以逐步反传或使用等价伴随；这不是隐式 FBSDE 解存在、唯一、可微的证明，也没有提供截断误差保证。

只有 Π 在当前点可微时才能写 dUₖ=DΠ(Vₖ)dVₖ。离散 stopping、不可微控制选择或参数依赖的分支集合，需要另行声明估计器。

## 5. 注册 quadratic-Z profile：显式 Σ 项不能漏掉

本轮固定 η=0.8、β=0.35、Δt=0.2，使用

\[
f_i=r_i-\beta u_i-\frac\eta2 ZQZ^T,\qquad Q=\Sigma/\Delta t.
\]

单行 Euler 目标为

\[
J=(1-\beta\Delta t)\mu_u+\Delta t\mu_r-\frac\eta2 Z\Sigma Z^T.
\]

Σ 是增量协方差，最后一项没有额外的 Δt。该目标是声明的显式 quadratic profile，不是精确 entropic CE 的另一种写法。

风险项的完整微分为

\[
d(Z\Sigma Z^T)=2dZ\Sigma Z^T+Z\,d\Sigma Z^T
              =2dB Z^T-Z\,d\Sigma Z^T.
\]

故固定 η、β、Δt 时，

\[
\boxed{dJ=(1-\beta\Delta t)d\mu_u+\Delta t d\mu_r
 -\eta\,dB Z^T+\frac\eta2 Z\,d\Sigma Z^T.}
\]

等价地，Z 的上游伴随为 −ηZΣ，目标还对 Σ 有直接伴随 −ηZᵀZ/2；合并 solve 路径后，B 的总伴随为 −ηZ，Σ 的总伴随为 +ηZᵀZ/2。漏掉目标对 Σ 的直接依赖，同样错误。若 η、β 或 Δt 可训练，还需加入其乘积法则项；本轮没有把这些固定常数计作已测试参数。

## 6. 独立方差 oracle 与坐标不变性

实验使用固定 seed 202612149，32 个三结果、二维噪声情境。前六个共同参数影响 softmax 概率、三行 tanh 终端值和 tanh running utility；另外四个参数控制可逆矩阵 A，两个参数控制 shift。每个情境共 12 个参数坐标。

基础点为 (1,0)、(0,1)、(−1,−1)，它们不共线；概率严格为正。三个结果上的加权零均值函数空间维数为 2，中心化噪声的两列张成该空间。因此任意效用行都满足

\[
u_i-\mu_u=Z\xi_i,\qquad
Z\Sigma Z^T=\operatorname{Var}(u).
\]

独立 oracle 直接计算

\[
J_{\rm oracle}=(1-\beta\Delta t)\mu_u+\Delta t\mu_r
              -\frac\eta2\operatorname{Var}(u).
\]

它不构造 B、Σ 或 Z，不调用 solve。每个 θ 坐标使用 step=10⁻⁵ 的中心差分，同时检查 Σ、B、Z 的解析导数和三行 VJP。没有拟合参数、挑选最佳 seed 或删除失败情境。

对纯坐标变换 m=A m₀+c，固定 p、u、r 时，

\[
\xi=A\xi_0,\quad\Sigma=A\Sigma_0A^T,\quad
B=B_0A^T,\quad Z=Z_0A^{-1}.
\]

因此 Z 会变，ZΣZᵀ 和 J 不变。零导数只针对本轮独立的 A/shift 参数块；若同一 θ 同时改变 p、u、r，整体效用导数通常不为零。

### 首次实际执行结果

| 检查 | 全 32 个情境的最大绝对误差 |
|---|---:|
| solve 目标 vs 独立方差 oracle | 6.938893903907228e−17 |
| ZΣ−B | 5.551115123125783e−17 |
| 完整表示 u−μᵤ−Zξ | 2.220446049250313e−16 |
| 完整 θ 梯度 vs 独立 oracle 中心差分 | 7.452399808371979e−12 |
| 完整 θ 梯度 vs solve 目标中心差分 | 8.032269294133698e−12 |
| Σ/B/Z 导数 vs 中心差分 | 3.1799718414049494e−10 |
| 三行 VJP vs 中心差分 | 4.0381781252207816e−11 |
| VJP 内积恒等式 | 8.881784197001252e−16 |
| 纯 A/shift 参数的正确总导数 | 4.4408920985006264e−17 |
| A/shift 坐标的 solve 目标中心差分 | 2.775557561562891e−12 |

最小协方差特征值为 0.08489818473361896，最大条件数为 8.78820932809036。全部小于冻结误差门槛，且满足冻结的特征值/条件数准入。总计 384 对中心差分、3 个效用行、1 个额外正交残差 fixture；没有训练更新。实际 wall 0.287943 秒，process CPU 0.374885 秒；这是小型 CPU 代数核验。

### 保留的不完整梯度负对照

负对照把 dZ 错写成 dBΣ⁻¹，仍保留目标对 Σ 的显式导数。32 个情境全部超过预注册的 10⁻⁵ 错误阈值。每个情境的最大梯度误差中，最小值为 0.0018072035575260764，中位数为 0.08475174032117352，最大值为 **0.4040821748876294**；完整错误梯度保存在结果中。

错误可直接理解：若纯坐标缩放 m=eᵃm₀，a 是独立的坐标参数，真实 dJ/da=0；错误 dZ/da=Z，而实际 dZ/da=−Z。只漏 `−Z dΣ` 会得到错误风险导数 −2ηVar(u)。本轮最严重错误出现在本应不改变目标的坐标方向，不能解释成正常的数值精度损失。

## 7. 满秩 solve 仍不能证明完整 martingale representation

独立四结果 fixture 取等概率的四个点 (1,1)、(1,−1)、(−1,1)、(−1,−1)，效用 u=x₁x₂。此时

\[
\Sigma=I_2,\quad B=0,\quad Z=0,\quad\operatorname{Var}(u)=1.
\]

实际执行获得 solve 残差 0、残差与两维噪声的交叉矩均为 0，但未解释方差恰为 1。投影 quadratic penalty 为 0，完整方差 penalty 为 −0.4。这里的差不是求解误差，也不是三结果 oracle 失效后可以忽略的项。

四结果上的零均值空间维数为 3；二维噪声只能表示其中一个二维子空间。需要写成

\[
u-\mu_u=Z\xi+\Delta N,\qquad
\mathbb E[\Delta N\xi^T]=0,
\]

并显式处理额外正交 martingale，或者拒绝当前表示。Σ 正定、条件数良好和 ZΣ=B 的零残差只能证明回归正规方程成立，不能代替完整 representation 检查。

## 8. 显式 Euler 的单调性需要额外条件

在完整表示的标量情形，固定 p 与 r，

\[
\frac{\partial J}{\partial u_i}
=p_i[(1-\beta\Delta t)-\eta(u_i-\mu_u)].
\]

即使终端值在 tanh 的有界范围内，这也可能为负。沿用本轮 η=0.8、β=0.35、Δt=0.2，取 p=(0.1,0.45,0.45)、u=(0.9,−0.9,−0.9)，则 μᵤ=−0.72，第一个偏导为 **−0.0366**。提高该分支的未来效用反而降低一步 Euler 输出。这是解析反例，不计作额外随机实验。

因此不能由连续时间 generator 的声明或线性 solve 正确推出离散 Euler 自动 monotone。这个特例需要域内 `(1−βΔt)≥η max_i(u_i−μᵤ)` 等条件；一般 driver 还需分析其状态、Z 和条件矩耦合。当前核验验证导数，没有宣称消除了数值方案限制。

## 9. Q32、clipping 与真正训练的下一层要求

本轮使用 float64 的连续训练 profile。Q32 ties-to-even 舍入映射对连续输入几乎处处局部常量，边界处不连续；其普通导数不能直接充当有用的训练梯度。若采用连续 surrogate、straight-through 或其他估计器，必须单独绑定精度、偏差、舍入和量化一致性验证，不能将它们称为原 Q32 算子的精确导数。

实数 clipping 在区间内部导数为 1，在饱和区为 0，在边界不可微；是否使用广义导数或 surrogate 也需要声明。前向和后向投影的计数与预投影违规不能被反向传播隐藏。

把本轮算子用于实际训练，还需要明确真实条件矩的估计与误差、状态/历史充分性、forward 模型或 likelihood-ratio 估计器、递归梯度的稳定性和截断、固定外部目标、独立未来评价及量化后行为。当前文件不修改生产协议，也没有运行通用 FBSDE 训练器。

## 复现与证据范围

在本目录执行 `python ndu_moment_gradient.py`。程序核对冻结源码和规范哈希，保留全部情境及负对照，并追加新 attempt。它不使用 GPU、数据下载、优化器或神经网络训练；独立理论复核也核对了中心化相消、三行 VJP、显式 Σ 项和表示空间条件。

本轮关闭的是条件矩 solve 的参数敏感度推导及指定有限 profile 的 conformance 缺口。它没有把 Z 重新命名为参数梯度，没有把投影方程视为完整 BSDE，也没有把解析一致性提升为模型学习有效性。
