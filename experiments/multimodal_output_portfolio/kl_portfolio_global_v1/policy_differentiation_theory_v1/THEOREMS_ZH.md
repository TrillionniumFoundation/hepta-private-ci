# KL 正则最优输出组合的可微训练接口

## 1. 问题、对象及用途

考虑有限动作集上的条件优化

\[
M(Q,\eta,\tau,\ell)=\max_{p\in\Delta_n}
F(p) ,\qquad
F(p)=-\frac1\eta\log\sum_i p_i e^{-\eta Q_i}
-\tau\sum_i p_i\log\frac{p_i}{p_{0i}},
\quad p_0=\operatorname{softmax}(\ell).
\]

这里 \(\eta,\tau>0\)，所有 \(Q_i\) 有限，先验严格正。动作可以表示一个完整多模态输出方案或一个后续计算动作；其具体语义、费用与状态转移必须在外层固定。以下先对条件向量 \(Q\) 求偏导，不能把动作概率导致的物理状态变化遗漏在该向量外。

已实现的全局区间求解器返回显式有理可行组合和全局目标差上界。本文解决两个不同的训练接口：最优值的包络梯度，以及最优组合本身的隐式导数。前者用于训练以最优 NDU continuation value 为目标的模型；后者用于外层另有依赖输出组合的损失时。两者需要的条件不同。

记 \(a_i=e^{-\eta Q_i}\)、\(m=\min_i a_i\)、\(M_a=\max_i a_i\)。沿用已独立审阅的充分条件

\[
\gamma=\tau-\frac{(M_a-m)^2}{4\eta m M_a}>0.
\tag{1}
\]

此时 \(F\) 关于负熵具有 \(\gamma\) 强凹性，最优组合唯一。该条件是充分条件；不满足时不代表不存在唯一最优组合，亦不能据此停止已有全局区间优化。

## 2. 内点性、唯一性与隐函数

严格正先验和 \(\tau>0\) 使任何最优组合均处于单纯形相对内部。若 \(p_i=0\)，从一个正坐标搬移质量 \(\varepsilon\) 到该坐标，CE 的变化为 \(O(\varepsilon)\)，而负 KL 的增益含 \(-\tau\varepsilon\log\varepsilon\)，故足够小的正搬移会改善目标。因而边界点不能最优。

令 \(p=p^*\)，并定义

\[
S=\sum_i p_i a_i,\qquad w_i=\frac{a_i}{S},\qquad r_i=p_iw_i,
\qquad \sum_i p_iw_i=\sum_i r_i=1.
\]

一阶条件为

\[
-\frac{w_i}{\eta}-\tau\left(\log\frac{p_i}{p_{0i}}+1\right)=\lambda.
\tag{2}
\]

负 Hessian 为

\[
A=-F_{pp}=\tau\operatorname{diag}(1/p)
-\frac{aa^T}{\eta S^2}.
\tag{3}
\]

对 \(\mathbf1^Tu=0\)，有 \(u^TAu\ge\gamma\sum_i u_i^2/p_i>0\)（\(u\ne0\)）。因此带单纯形约束的 KKT 导数矩阵

\[
\begin{pmatrix}A&\mathbf1\\\mathbf1^T&0\end{pmatrix}
\]

可逆。证明：若齐次方程成立，左乘 \(u^T\) 得 \(u^TAu=0\)，从而 \(u=0\)，再得乘子增量为零。隐函数定理给出最优组合在满足 (1) 的参数邻域内光滑。

## 3. 线性时间的切空间逆算子

对任意右端 \(b\)，求解

\[
A\,dp+\mathbf1\,d\lambda=b,\qquad \mathbf1^Tdp=0.
\tag{4}
\]

定义

\[
\zeta=1-\frac{\operatorname{Var}_p(w)}{\eta\tau},\qquad
v_i=p_i(w_i-1),\qquad
C_p=\operatorname{diag}(p)-pp^T.
\]

由 (1) 和同一方差上界，\(\zeta\ge\gamma/\tau>0\)。则 (4) 的解为

\[
dp=T b,\qquad
T=\frac{C_p}{\tau}+\frac{vv^T}{\eta\tau^2\zeta}.
\tag{5}
\]

实现时无需构造矩阵：

\[
(Tb)_i=\frac{p_i}{\tau}
\left[b_i-\mathbb E_p b
+\frac{(w_i-1)\operatorname{Cov}_p(w,b)}{\eta\tau\zeta}\right].
\tag{6}
\]

证明：令 \(u=a^Tdp\)。将 (4) 逐分量乘以 \(p_i\)，再利用 \(\sum_i dp_i=0\)，得到
\(d\lambda=\mathbb E_p b+u/(\eta S)\)。代回并左乘 \(a^T\)，得到
\(u=\operatorname{Cov}_p(a,b)/(\tau\zeta)\)。消去 \(u\) 即得 (6)，其矩阵形式为 (5)。因此该切空间逆对每个方向或反向向量只需 \(O(n)\) 算术和 \(O(n)\) 存储；\(T=T^T\succeq0\) 且 \(T\mathbf1=0\)。这不改变全局求解器本身的复杂度。

## 4. 完整参数方向及反向传播

写 \(\mu_r=\sum_i r_iQ_i\)。保持其他条件参数固定时，(2) 的混合导数为

\[
B_Q=F_{pQ}=\operatorname{diag}(w)-wr^T,
\quad b_\tau=-\left(\log(p/p_0)+\mathbf1\right),
\]

\[
(b_\eta)_i=w_i\left[\frac1{\eta^2}
+\frac{Q_i-\mu_r}{\eta}\right],
\qquad
B_\ell=\tau(I-\mathbf1p_0^T).
\tag{7}
\]

从而

\[
dp=T\left[B_Q\,dQ+b_\tau\,d\tau+b_\eta\,d\eta+B_\ell\,d\ell\right].
\tag{8}
\]

若外层损失对组合的伴随为 \(\bar p\)，先计算 \(h=T\bar p\)。最优组合映射对条件输入的伴随为

\[
\bar Q=w\odot h-r\,(w^Th),\quad
\bar\tau=-h^T\log(p/p_0),\quad
\bar\eta=h^Tb_\eta,\quad
\bar\ell=\tau h.
\tag{9}
\]

等式使用了 \(\mathbf1^Th=0\)，因此乘子与先验归一化引入的常向量消失。若同一参数同时决定 \(Q,\eta,\tau,\ell\)，必须继续沿四条路径求导，不能只保留 critic 的 \(Q\) 路。

## 5. 最优值包络梯度

训练目标直接是 \(M\) 时，包络定理消去最优组合的一阶变化：

\[
dM=r^T dQ
-D_{\rm KL}(p\|p_0)\,d\tau
-\frac{D_{\rm KL}(r\|p)}{\eta^2}\,d\eta
+\tau(p-p_0)^T d\ell.
\tag{10}
\]

风险参数项的恒等式来自
\(D_{\rm KL}(r\|p)=-\eta\mu_r-\log S\)，以及
\(\partial_\eta[-\log S/\eta]=\log S/\eta^2+\mu_r/\eta\)。先验项来自 \(\partial_\ell\log p_0=I-\mathbf1p_0^T\)。这些是最优值对条件参数的导数，不是动作概率梯度。

三个一致性关系可用于实现核对：共同加上现金平移 \(dQ=c\mathbf1\) 时 \(dp=0,dM=c\)；给所有先验 logits 加同一常数时 \(dp=dM=0\)；固定其他量时 \(\partial_\eta M\le0\)、\(\partial_\tau M\le0\)。

该层的 \(Q\) Hessian 为

\[
M_{QQ}=-\eta\left(\operatorname{diag}(r)-rr^T\right)
+B_Q^TTB_Q.
\tag{11}
\]

它是一个负半定项与一个正半定项之和。不能据最优组合唯一，就宣称外层神经网络训练目标凸或凹。

## 6. 有限精度最优组合的边界

现有区间求解器返回 \(\hat p\) 和 \(0\le M-F(\hat p)\le\delta\)，通常并不返回精确驻点。已审阅的目标差界给出

\[
\|\hat p-p^*\|_1\le\sqrt{2\delta/\gamma},\qquad
\|r(\hat p)-r(p^*)\|_1
\le\min\left(2,\frac{2M_a}{m}\sqrt{2\delta/\gamma}\right).
\tag{12}
\]

因此，以风险倾斜权重形成的最优值 \(Q\) 梯度已有可控近似意义；训练只需要 (10) 的 \(Q\) 路时，不必为了该目标额外反传 (8)。该界不包含 critic 误差、物理模型误差或 codec 舍入误差。

还可从严格驻点残差获得另一条界。对内部可行 \(\hat p\) 定义

\[
\varepsilon=\inf_{\lambda\in\mathbb R}
\|F_p(\hat p)-\lambda\mathbf1\|_\infty
=\frac{\max_i(F_p(\hat p))_i-\min_i(F_p(\hat p))_i}{2}.
\]

则

\[
\|\hat p-p^*\|_1\le\varepsilon/\gamma,
\qquad M-F(\hat p)\le\varepsilon^2/(2\gamma).
\tag{13}
\]

证明：相对负熵强凹性给出梯度强反单调关系，其右端为
\(-\gamma[D_{\rm KL}(\hat p\|p^*)+D_{\rm KL}(p^*\|\hat p)]\)。最优点梯度为常向量，残差与差向量的内积绝对值至多 \(\varepsilon\|\hat p-p^*\|_1\)。两条 Pinsker 界相加即得第一式。再从强凹性的一阶上界得到
\(M-F(\hat p)\le\varepsilon d-\gamma d^2/2\)，对 \(d\ge0\) 取最大值得第二式。

若用保存的 \(F_p(\hat p)\) 区间，每个分量真值均在其中，则
\([\max_i g_i^{\rm upper}-\min_i g_i^{\rm lower}]/2\)
是可用的 \(\varepsilon\) 上界；这允许复用原 primal 的 log 区间和原 \(a\) 区间作额外只读核算。

但是，将 \(\hat p\) 直接代入 (8) 并不自动得到区间求解器程序的精确导数，也不自动给出最优策略 Jacobian 的误差界。若产品需要该 Jacobian，还须控制最小概率、曲率裕量及导数算子的连续性，或者另行给出严格灵敏度区间。当前没有以 (12) 的价值梯度界替代这项工作。

## 7. 已有实际结果与后续接入

已完成的五组固定实验中，C01、C03、C04、C05 的保存区间满足正的 \(\gamma\) 下界；C02 的这个充分条件不成立。五组均具有实际全局 gap 上界。实际形状为 3、3、3、3、5，不能写成已实测全部 1 至 5 维形状。

本文件是数学推导，未新增求解器、FD、参数更新或模态输出生成。接入时应显式区分：严格全局目标差、受控最优值梯度、精确驻点上的策略导数、尚需误差控制的近似策略导数。全局优化内层也不能代替 encoder、Hepta 动力学、终端质量与真实计算费用的正确建模。

## 来源

- 冻结 V2 求解源码 SHA256 `89c0c229ce064242f06ff9100d3e4df8719c73ae4f058f51e3bbae6c5eed1344`，实际 HeptaRuntime job `1a2b8cfaa09-49c7-9f8`。
- 完整实际 ZIP：729,670 B，SHA256 `679d1e9857781fb9ca80c630a24694fe2a07679cc1fb941434f2e35d497e0e8c`。
- 独立只读 reader：SHA256 `97ceabb7889e941e95771d82ab41f1d9fed9495518dfce2d7518a63e4f47ead4`；实际 14,768 项保存算术和身份检查通过，0 优化器重跑。
- 前提与证明基础：`root_kl_value_gradient_theory_v1/THEOREMS_ZH.md`，SHA256 `f8c6abd2dfcf39e82a81f108ddbd93280612c7109672cfbd79e3510bcf62dec7`。本文件 (5)–(13) 是在该基础上的新推导；独立同行审阅另行记录。
