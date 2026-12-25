# CE critic 的均值与方差边界：固定 v3 与递归适用条件

日期：2026-12-18。v3 沿用原完整终端 law、96 个 Fraction 权重训练行、两档 ridge、费用和求解上限。新增的唯一参数化约束是零风险的一阶斜率；不新增媒体、采样、风险网格或超参数候选。

## 1. 从 v2 的真实结果定位下一项缺口

保存的 v2 结果表明，均值锚定修复了 `eta=0` 的选择，但 `lambda=1/64,1/256` 的 4097 点最大 regret 仍分别为 `0.22383339395918594`、`0.11162194766419609`。两组 risky 线性系数分别为 `-1.4821782043340783` 和 `-2.059104286535613`；因坐标 `x=eta/2`，对应零风险斜率约为 `-0.7410891021670392` 和 `-1.0295521432678065`，与固定训练 law 的正确斜率 `-49/32=-1.53125` 不同。

这些系数只用于既有结果说明和新 mean-only arm 的数值复现，绝不作为新拟合的初值。v3 所固定的斜率从训练 law 的方差恒等式获得，没有使用验证网格的最优动作标签。

## 2. 固定 law 的零风险值与导数

设 X 有界，law 固定，不随 eta 变化。令 `mu=E[X]`、`v=Var(X)`、`K(t)=log E exp(tX)`。由于有界性允许在零点求导，

\[
K(0)=0,\quad K'(0)=\mu,\quad K''(0)=v.
\]

因此

\[
\mathrm{CE}_\eta(X)=-\frac{K(-\eta)}\eta
=\mu-\frac\eta2v+O(\eta^2),\qquad
\mathrm{CE}_0(X)=\mu,\quad
\mathrm{CE}'_{0+}(X)=-\frac12v.\tag{1}
\]

若全部 law 支持在共同长度 R 的区间内，则 `|K'''(t)|<=R^3`，故余项可统一控制为 `R^3 eta^2/6`。这是一条固定 law 的 entropic 结论，不是任意 NDU driver 的零风险公式。

同一原训练行按 action 归一化，直接计算

\[
\widehat\mu_a=
\frac{\sum_{i:a_i=a}w_i X_i}{\sum_{i:a_i=a}w_i},\qquad
\widehat v_a=
\frac{\sum_{i:a_i=a}w_i(X_i-\widehat\mu_a)^2}
     {\sum_{i:a_i=a}w_i}.\tag{2}
\]

这是完整分布的中心二阶矩，不使用 `n-1` 修正，也不把重复风险行当成独立数据。精确 Fraction 结果为

`mu=(1/2,3/4)`，`v=(0,49/16)`。

## 3. 固定参数化与原目标的关系

保留 `x=eta/2`、两 action 分块的三次多项式。mean-only arm 保持 v2：

\[
q_a^{\rm mean}=\widehat\mu_a+
 \beta_{a1}x+\beta_{a2}x^2+\beta_{a3}x^3.
\]

moment arm 改为

\[
q_a^{\rm moment}=\widehat\mu_a-\widehat v_a x+
 \beta_{a2}x^2+\beta_{a3}x^3.\tag{3}
\]

所以原八系数的固定部分为 `(1/2,0,0,0,3/4,-49/16,0,0)`，自由坐标为 `(2,3,6,7)`。系数 `c_1=-v` 只因为本协议使用 `x=eta/2`；换风险归一化必须重新做链式换算。

对每行定义固定 offset `q0_i=mu_hat_a−eta_i v_hat_a/2`。proper loss 仅依赖预测与 outcome 的差值，因此

`ell_eta(q0_i+chi_i beta,X_i)=ell_eta(chi_i beta,X_i−q0_i)`。

源码以该逐行中心化复用原 `proper_loss.py` 和 `fit_model.py`。原 law、权重和费用没有变化；之后恢复八系数，在原未中心化 outcome 目标上独立求导并核对原预测域。

完整旧 ridge 不只包含自由系数。moment arm 的固定常数为

\[
\frac\lambda2\left[\left(\frac12\right)^2+
 \left(\frac34\right)^2+\left(\frac{49}{16}\right)^2\right]
=\frac{2609\lambda}{512}.\tag{4}
\]

mean-only arm 的固定常数仍为 `13 lambda/32`。两个 arm 均报告补回各自常数后的原完整八系数目标。moment 约束是 mean-only 可行参数集的子集，故精确受约束最优的原目标不会更低；决策表现是否改善由保留的结果决定。

## 4. 强凸性与优化误差的阶数

令 `chi_a(eta)` 是分块的 `(x^2,x^3)` 特征，`A=(nu,w)` 表示固定均值与方差锚点，`q0_a=nu_a−eta w_a/2`。自由参数目标为

\[
F_A(\beta)=\sum_i p_i\ell_{\eta_i}
 (q0_{a_i}(\eta_i)+\chi_i^\top\beta,X_i)
 +\frac\lambda2\|\beta\|^2.
\]

与 v2 相同，

\[
\nabla^2F_A=\sum_i p_i e^{\eta_i(q_i-X_i)}\chi_i\chi_i^\top
 +\lambda I\succeq\lambda I.\tag{5}
\]

故实数目标强凸且有唯一自由参数最优点。计算梯度的误差若至多 `e_g`，记 `r=||g_hat||+e_g`，则参数距离至多 `r/lambda`，经验目标差至多 `r^2/(2lambda)`。

本协议的 mpmath 70 位求导只给独立数值残差；没有形式化的 `e_g` 严格误差界，所以源码继续保留 null 误差界和 conditional residual diagnostics。不会把显示更多小数位当成严格数值证明。

由于 `||chi_a(eta)||<=sqrt(2)*eta^2/4`，自由参数误差向值预测的传播是 `O(eta^2)`。同时 `chi(0)=chi'(0)=0`，所以它既不改变零风险值，也不改变零风险一阶斜率。

## 5. 均值、方差锚点估计误差怎样传播

本次 (2) 是同一完整训练 law 的精确矩，没有抽样估计误差。以下结论说明未来只知道估计矩时应另付出的误差；它不替代训练 law 与部署 law 的差异分析。

设真实锚点为 `(mu_a,v_a)`，使用的锚点为 `(nu_a,w_a)`，且

\[
|\nu_a-\mu_a|\le\epsilon_{\mu,a},\qquad
|w_a-v_a|\le\epsilon_{v,a}.
\]

每个原训练行的固定 offset 误差至多

\[
e_i=\epsilon_{\mu,a_i}+\frac{\eta_i}{2}\epsilon_{v,a_i}.
\]

在所算自由参数 `beta_tilde` 处，令 `q_i=nu_ai−eta_i w_ai/2+chi_i^T beta_tilde`，并定义

\[
B=\sum_i p_i\|\chi_i\|e_i
 \exp\{\eta_i(q_i-X_i)+\eta_i e_i\}.\tag{6}
\]

proper loss 的预测梯度对 q 的导数是 `exp(eta(q-X))`，沿两种 offset 之间线段应用中值定理，得到两种自由梯度之差至多 B。若 `r=||g_hat||+e_g` 界定所用锚点目标的真实梯度范数，`beta_star` 是**同一冻结训练 law、真实锚点**目标的最优点，则强凸性给出

\[
\|\widetilde\beta-\beta_\star\|\le\frac{r+B}{\lambda}.
\]

对任一 action 和 `eta in [0,2]`，

\[
|q_{\rm used}(\eta,a)-q_{{\rm true\ anchor},\star}(\eta,a)|
\le\epsilon_{\mu,a}+\frac\eta2\epsilon_{v,a}
 +\|\chi_a(\eta)\|\frac{r+B}{\lambda}.\tag{7}
\]

特别地，零风险值误差至多 `epsilon_mu`，零风险斜率误差至多 `epsilon_v/2`。这是一条给定确定误差界后的路径上结论；锚点和拟合可以使用同一数据，不要求它们相互独立。若要转为部署分布上的 CE 误差，还必须加上 law 偏移、受限多项式表达误差与 ridge 偏差，不能把 (7) 误称为完整泛化界。

例如，未来 action a 真有 `n_a` 个独立同分布且落在 `[L_a,U_a]` 的样本，写 `R_a=U_a−L_a`，使用经验均值与分母为 n 的经验中心方差。对 M 个 action 和 `alpha in (0,1)`，取

\[
t_a=\sqrt{\frac{\log(4M/\alpha)}{2n_a}},\quad
\epsilon_{\mu,a}=R_at_a,\quad
\epsilon_{v,a}=\min\{3R_a^2t_a,R_a^2/4\}.\tag{8}
\]

对 `Y=X−L in [0,R]` 的经验一阶、二阶矩分别使用 Hoeffding 界并作 union bound，可使 (8) 对所有 action 同时成立，概率至少 `1−alpha`。方差差界来自 `|m2_hat−m2|+2R|muY_hat−muY|`；双方方差均不超过 `R^2/4`，故可再取该上界。跨 action 样本无需相互独立，但每个 action 内的上述抽样条件必须成立。本实验重复的 32 个风险行不满足这种独立样本解释，不能代入 `n_a`。

Hoeffding 原始来源：[Probability Inequalities for Sums of Bounded Random Variables, 1963](https://doi.org/10.1080/01621459.1963.10500830)。式 (6)–(7) 为本协议的直接推导。

## 6. 风险依赖 continuation 的边界：不能漏掉目标本身的导数

式 (1) 要求 X 的 law 不随 eta 改变。若 `X_eta` 在同一底层概率空间可微，且有足够的统一有界性或支配条件以交换求导和期望，则

\[
\left.\frac{d}{d\eta}\mathrm{CE}_\eta(X_\eta)\right|_{0+}
=E[\dot X_0]-\frac12\operatorname{Var}(X_0).\tag{9}
\]

若 law 本身也为 `P_eta`，在相应可微和支配条件下，第一项应换成 `d E_{P_eta}[X_eta]/d eta|0`，包括 outcome 的直接变化和 law 的变化。不能只固定当前 target 的方差就删除该项。原 NDU 中偏好动态、生成器、策略或 continuation 参数随风险率变化，均需单独核对这一条件。

### 固定 policy、完整 joint transition 下的多步命题

设 policy 和各步 transition law 均冻结且与 eta 无关；有限期内每一子树总回报及逐步 r 均有界，`0<=D<=d_bar<infinity`。令 G 包含本步实际观察的完整 `(r,D,S')` 以及未来条件分布所需的信息。子树总回报为 `R_child`，其条件矩为

\[
\mu_c=E[R_c\mid G],\quad
M_{2,c}=E[R_c^2\mid G],\quad
v_c=\operatorname{Var}(R_c\mid G).
\]

若要把这些量仅写成 `mu_c(S')` 等函数，必须另有 S' 对未来条件 law 充分的假设；否则应扩充状态。所有下式的外层期望取同一个完整 joint law，不能把 r、D、S' 独立化。

总回报 `R=r+D R_c` 满足

\[
\mu=E[r+D\mu_c],\qquad
M_2=E[r^2+2rD\mu_c+D^2M_{2,c}],\tag{10}
\]

以及全方差分解

\[
\operatorname{Var}(R)=\operatorname{Var}(r+D\mu_c)+E[D^2v_c].\tag{11}
\]

定义条件子树 CE `U_c(z)=CE_z(R_c|G)`，在 `D=0` 时按连续极限约定。塔式期望直接给出

\[
\mathrm{CE}_\eta(R)
=\mathrm{CE}_\eta\bigl(r+D\,U_c(\eta D)\bigr).\tag{12}
\]

由 (9) 与链式法则，其零风险导数为

\[
E[D^2U'_c(0)]-\frac12\operatorname{Var}(r+D\mu_c)
=-\frac12\operatorname{Var}(r+D R_c),\tag{13}
\]

最后一步使用 `U'_c(0)=−v_c/2` 和 (11)。其中 `D^2` 是 `D U_c(eta D)` 求导的结果；若实际 backup 是 `D U_c(eta)`，对应项为 `E[D U'_c(0)]`，一般不能合并成总回报方差。固定风险率的 nested CE 与按折扣缩放风险率的总回报 CE 应分别说明，不能因为二者都使用 entropic aggregator 就混为一个命题。

这给出了固定 policy 时正确的均值和二阶矩递推，以及为什么完整 joint transition 必须保留。v3 源码只处理原固定终端 law，没有运行多步实验，也没有将 (13) 推广到一般 y-dependent NDU driver。

## 7. 优化 policy 时，均值并列如何确定右导数

固定 policy 的方差不能直接作为最优值的斜率。一个充分条件版本如下。设 Pi 是紧致度量策略类（例如有限维紧参数域），`mu(pi)`、`v(pi)` 连续，所有回报支持在同一个有界区间内；对每个 eta 最优值可达到。更一般地，共同有界性可换成一致的一阶展开及同样的最优点紧性条件。令

\[
V(\eta)=\sup_{\pi\in\Pi}\mathrm{CE}_\eta(R_\pi),\quad
\mu_\star=\max_{\pi\in\Pi}\mu(\pi),\quad
\Pi_0=\arg\max_{\pi\in\Pi}\mu(\pi).
\]

则右导数存在，且

\[
V'_{0+}=-\frac12\min_{\pi\in\Pi_0}v(\pi).\tag{14}
\]

证明：在 Pi_0 中选择方差最小的 policy，式 (1) 的一致展开给出右差商的下界。对任意 eta 向零的最优 policy 序列，由紧性选收敛子列；一致展开保证其极限属于 Pi_0。由于 `(mu(pi_eta)−mu_star)/eta<=0`，上差商至多该极限 policy 的 `−v/2`，进而至多 Pi_0 中 `−v/2` 的最大值。上下界相同，得到 (14)。

均值最优 policy 若唯一，(14) 使用该 policy 的方差；若并列，使用均值最优集合中的**最小方差**。没有上述一致性、紧性或其他有效 envelope 条件时，不能默认神经策略优化满足该公式，也不能拿当前任一均值最优 policy 的方差充当全局最优值斜率。这里的 eta 是风险率，和物理时间、资源时钟以及原始 NDU 的偏好控制 theta 分别定义。

## 8. 固定比较的范围与交付判据

本次只运行四组预先声明的凸拟合：mean-only 与 mean+variance，各用 `lambda=1/64,1/256`。全部使用原零自由参数初值、40 次 Newton 更新上限、原线搜索和预测域。每组保留完整 trace、八系数、原完整 ridge 目标、独立数值残差、33 点与 4097 点网格结果；任何失败、较差目标或 positive regret 都保留并收件。

拟合使用同一已知终端 law 的结构恒等式；新网格只诊断该 law 的风险响应，不作为独立媒体或内容泛化。原 v2 结果与系数按文件 hash 固定，用于 mean-only 数值复现，不做 warm start、候选筛选或重调参。数值求解通过、结构边界满足、策略 regret 改善分别报告，彼此不互相代替。
