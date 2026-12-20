# Merton 生成资源控制的独立数学审阅

## 结论与版本

最终审阅对象为 `MERTON_RESOURCE_CONTROL_ZH.md`，SHA256 `5b239c409fc66e7158d7c413808c65262f52346ea9477445146802dcd2d63769`。M1–M6 的代数、优化方向、KKT 符号及 regret 系数正确。本次指出的四组必要范围修正已经采纳：有限指数值、完整 simplex 动作集、切换费用的含义、最优及冻结策略两类比较与边界条件。没有剩余阻断该条件性数学陈述的问题。

这一结论不等于已证明真实全模态 decoder 满足全域残差界、所估 Q 正定、连续扩散近似正确，或已经获得端到端 NDU 最优训练。文档保留这些区别是必要的。

初审对象 SHA256 为 `4af661f737f2d16f118e4dc2364283d40bf72c98f5b87bef57f0decf3faa7f5c`。修正前后身份分别保留，未将历史文档改写为已包含修正。

## M1：指数变换的独立推导

令 \(\mathcal L^a=b^\top D_Y-p\partial_B+\tfrac12\operatorname{tr}(A D^2_{YY})\)，并记指数值为 \(W=\inf_\pi J^\pi\)。在文档限定的动态规划、光滑性和可积条件下，乘法型 Bellman 方程是

\[
0=W_t+\inf_a\{\mathcal L^aW-\kappa rW\},\qquad W|_\Gamma=e^{-\kappa G}.
\]

对于有限且严格正的 \(W=e^{-\kappa V}\)，

\[
W_t=-\kappa WV_t,\quad D_YW=-\kappa W D_YV,\quad W_B=-\kappa WV_B,
\]
\[
D^2_{YY}W=\kappa^2W(D_YV)(D_YV)^\top-\kappa W D^2_{YY}V.
\]

代入后，整个括号等于 \(-\kappa W\{V_t+H[V,a]\}\)。因 \(-\kappa W<0\)，\(\inf\) 变为 \(\sup\)，所得风险项为负号 \(-\kappa(D_YV)^\top A D_YV/2\)，预算项为 \(-pV_B\)。M1 的两处方向都正确。

必要修正已经加入：每个策略的指数期望有限并不自动推出其下确界大于零。必须限定 \(0<W<\infty\) 的值域，并明确 \(V|_\Gamma=G\)。例如一个无界动作族可以逐个产生有限常数净收益 n，而指数下确界为零；此时有限值 HJB 公式不能直接使用。

Merton 原论文第 III 节先从预算随机动态写 Bellman 方程，再结合值函数曲率和内点条件求组合；其原始目标是该文自己的消费/遗产期望效用。本文件的终值指数 CE 是明确另设的控制目标，不能归作 Merton 1969 原文已证明的同一目标。[原始论文](https://r.jordan.im/download/investing/merton1969.pdf)，DOI [10.2307/1926560](https://doi.org/10.2307/1926560)。

## M2：线性 Hamiltonian 的适用集合

固定当前值函数的导数，写 \(b=b_0+\sum a_mb_m\)、\(p=p_0+\sum a_mp_m\)、\(r=r_0+\sum a_mr_m\)。由 \(A=A_0+\sum a_mA_m\)，

\[
\ell_m=r_m+b_m^\top D_YV-p_mV_B+\tfrac12\operatorname{tr}(A_mD^2_{YY}V)
-\tfrac\kappa2(D_YV)^\top A_mD_YV.
\]

在完整 \(C=\{a\ge0,\mathbf1^\top a\le1\}\) 上，\(a\) 是顶点 \(0,e_1,\ldots,e_M\) 的凸组合，系数分别为 \(1-\sum a_m,a_1,\ldots,a_M\)。因此最大值恰为 \(H_0+\max(0,\max_m\ell_m)\)，且最优集合是并列最大顶点的凸包。

“恰为完整 simplex”不可省略。若实际动作还受完成门控或耦合容量限制，例如只有 \(0\le a\le1/2\)、\(\ell=1\)，最大值为 1/2 而非 1。修订文档已明确要在真实可行集合重新求解。

时间分配的独立方差按 a 线性变化，与把通道噪声幅度乘 a 后产生的平方方差是两个物理模型。不能只改变噪声参数化、却保持不匹配的吞吐和费用，再把内部份额当作新算法优势。切换费用通常需要处理模式、滞回或切换控制，也不保证平滑内部解；这点已经修正。

## M3：Q 是真实值函数曲率的组合

令 \(g=D_YV\)、\(S=\kappa gg^\top-D^2_{YY}V\)，则

\[
Q_{mn}=\operatorname{tr}(A_{mn}S),\qquad
\tfrac12\operatorname{tr}(A(a)D^2V)-\tfrac\kappa2g^\top A(a)g=-\tfrac12a^\top Qa.
\]

这与 M3 完全相同。对称化不改变二次型；相关随机源的交叉协方差会产生非对角项。即使全部协方差合法，Q 也可能奇异或不定，不能以“协方差为正半定”代替 Q 的条件。

一个明确充分条件是 \(S\succeq0\)。把噪声通道写成 \(C(v)=[v_1\sigma_1\ \cdots\ v_M\sigma_M]\)，相关矩阵为 \(R\succeq0\)，则

\[
v^\top Qv=\operatorname{tr}\{S C(v)RC(v)^\top\}
=\|S^{1/2}C(v)R^{1/2}\|_F^2\ge0.
\]

严格正定还要求右端对每个非零 v 都严格为正。这是点态充分条件，不是当前真实 decoder 已满足的事实。若在某点 \(g=0\) 而值函数 Hessian 为正，风险项不能抵消正曲率，Q 完全可能为负。

## M4/M5：约束 QP 的证明与乘子

对称正定 Q 下，配方得到 Q 度量投影。Q 的正定性同时给出二次惩罚的强制增长；因此非空闭凸 C 即使不有界，也有唯一投影。原文的投影公式成立。

在 simplex 上，用最小化形式的乘子写作

\[
Qa^*-\mu+\lambda\mathbf1-\nu=0,\quad \lambda\ge0,\quad\nu_i\ge0,
\]
\[
\lambda(1-\mathbf1^\top a^*)=0,\qquad\nu_i a_i^*=0.
\]

消去 \(\nu\) 正好得到 M5 的 \(a_i=0\Rightarrow\mu_i-(Qa)_i\le\lambda\)，不等号没有反向。若 Q 仅正半定，KKT 仍可作为这个凸问题的最优性条件，但不能保证唯一性，也不能直接用 \(Q^{-1}\mu\)。原文对逆矩阵的限制正确。

更直接的全局证书是：对任意可行 a、\(d=a-a^*\)，

\[
f(a^*)-f(a)=\tfrac12d^\top Qd+\lambda(1-\mathbf1^\top a)+\nu^\top a\ge0.
\]

因此全局性来自正定性、可行性、完整 KKT 与恒等式，而不是来自抽样比较点数量。代码中 2,112 个精确 gap 核对验证实现与证书的一致性。

显式例中 \(Qa^*=(6,5,4,3)/10\)，\(\mu-Qa^*=(3,3,3,3)/10\)，\(\mu^\top a^*=4/5\)，\(a^{*\top}Qa^*=1/2\)，故目标值 \(11/20\) 正确。这里 \(\lambda=3/10\) 是瞬时 simplex 容量约束的乘子，不是 M1 中连续剩余资源的边际价值 \(V_B\)。

## M6：屏障方向和 regret 系数

定义 \(F[u]=u_t+\sup_aH[u,a]\)，冻结部署策略后定义 \(F^{\widehat\pi}[u]=u_t+H[u,\widehat\pi]\)。设

\[
|F[\widehat V]|\le\delta,\qquad
0\le\sup_aH[\widehat V,a]-H[\widehat V,\widehat\pi]\le\zeta.
\]

立即得到 \(-\delta-\zeta\le F^{\widehat\pi}[\widehat V]\le\delta\)。由于 H 不含值函数本身，取

\[
U=\widehat V+\varepsilon+\delta(T-t),\qquad
L=\widehat V-\varepsilon-(\delta+\zeta)(T-t),
\]

即有 \(F[U]=F[\widehat V]-\delta\le0\)、\(F^{\widehat\pi}[L]=F^{\widehat\pi}[\widehat V]+\delta+\zeta\ge0\)。对这个终值问题，前者是上屏障，后者是下屏障。比较得到 \(V^*\le U\)、\(V^{\widehat\pi}\ge L\)，再利用部署策略可行即得

\[
0\le V^*-V^{\widehat\pi}\le2\varepsilon+(2\delta+\zeta)(T-t).
\]

原文系数及时间方向正确。修订已经明确：最优方程及冻结策略方程都需比较原理；所有屏障需属于同一适用的增长/比较类；终端及真实吸收终止边界要有同一误差控制。预算耗尽若是状态约束，则不能自行添加 Dirichlet 终值，必须另证屏障属于状态约束比较类。

另一种核对符号的方法是令 \(Z_s=e^{-\kappa\int_t^s r\,du}e^{-\kappa u(s,Y_s,B_s)}\)。Itô 漂移为 \(-\kappa Z_sF^a[u]\)。在局部化及一致可积性足以使可选停止有效的条件下，U 给出次鞅及所有策略的价值上界，L 给出部署策略的上鞅及价值下界，方向与上述比较证明一致。可积性不能用一次有限测试替代。

## 估计模型的误差接口：非执行性补充

M6 的 \(\delta,\zeta\) 应相对指定的真实 Hamiltonian；估计 \(\mu/Q\) 的小 KKT 残差本身不足以给出它们。若另有同一真实可行集合上的一致模型界

\[
\sup_a|H[\widehat V,a]-\widetilde H[\widehat V,a]|\le\beta,
\]

并且估计模型残差有界为 \(\widetilde\delta\)、估计模型的部署动作损失有界为 \(\widetilde\zeta\)，则真实最优残差上界为 \(\widetilde\delta+\beta\)，真实部署残差下界为 \(-\widetilde\delta-\widetilde\zeta-\beta\)。沿同一个屏障论证可得

\[
V^*-V^{\widehat\pi}\le2\varepsilon+
(2\widetilde\delta+\widetilde\zeta+2\beta)(T-t).
\]

这只是明确模型误差必须进入证明的条件性接口。当前自然语言/全模态实验没有给出这个全域 \(\beta\)，也没有给出 M6 所需全域 \(\delta\)。本补充没有增加模型调用或实验宣称。

## 已有 QP 执行记录的复核

只读检查了 `verify_resource_qp.py`、`RESOURCE_QP_RESULTS.json` 和 `RESOURCE_QP_EXECUTION.json`。源码构造的每个 Q 都是严格正对角矩阵加正半定项；精确枚举检验了可行性、两种容量活跃状态、所有坐标的驻点及不等式条件。已有结果记录 33 例、2,112 次 exact gap、SLSQP 最大坐标差 `1.8761119380261704e-07`、脚本实际 wall `1.040965533000417` 秒。执行回执中的源码与结果 SHA 与本地文件一致。

本审阅没有重跑该脚本、SLSQP 或模型，也没有读取 sealed 标签。结果文件中的 `raw_stdout_archive=false` 保持原样；本审阅没有补造历史 stdout。源码冻结提交为 `aa7b639acd3b3708f004fc6ee0c9791af3797a39`，文档及结果发布由 root 管理。
