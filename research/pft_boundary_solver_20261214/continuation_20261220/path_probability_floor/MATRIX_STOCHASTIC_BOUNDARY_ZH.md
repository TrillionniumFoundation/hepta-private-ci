# 矩阵随机硬终端边界：有限能量可达性、软惩罚极限与伴随终端条件

## 0. 结论和范围

本文件给出一个**确定性系数、加性 Brownian 噪声、固定信息流、二次控制能量**问题的完整解析结论。没有执行数值积分、随机模拟、solver、模型或 ROG 进程。本文的证明逐项写出，外部论文仅用于定位研究背景，不替代证明，也不据此主张新颖性。

在下述假设内，有限期望能量控制把状态精确送到确定终点的充要条件是

$$
 I_1=\int_0^T\operatorname{tr}(W_t^{-1}G_tG_t^\top)\,dt<\infty.
$$

它不是“只要确定性可控就能以有限能量消除任意终端噪声”。规范伴随过程具有平方可积终端，还需要更强的

$$
 I_2=\int_0^T\|W_t^{-1}G_t\|_F^2\,dt<\infty.
$$

软终端误差趋于零本身不蕴含前一个条件。有限能量最优控制在给定动力学和度量下唯一，也不意味着历史控制或大模型历史权重由两个边界唯一识别。

## 1. 假设、记号与可容许控制

设 $0<T<\infty$，状态、控制、噪声维数分别为 $d,m,k$。为避免同名歧义，Brownian motion 记为 $\mathcal W_t$，剩余可控 Gramian 记为 $W_t$。

概率空间及 $(\mathcal F_t)_{0\le t\le T}$ 固定，取 $k$ 维 Brownian motion 的通常增广自然滤过。控制不能提前知道未来噪声。初始状态 $z_0\in\mathbb R^d$ 和目标 $y\in\mathbb R^d$ 都是确定常量，并在初始时已知。

系数为确定性的 Lebesgue 可测矩阵：

$$
D_t\in\mathbb R^{d\times m},\quad
G_t\in\mathbb R^{d\times k},\quad
Q_t=Q_t^\top\succ0\in\mathbb R^{m\times m}
$$

（正定性要求几乎处处成立）。令

$$
K_t=D_tQ_t^{-1/2},\qquad A_t=K_tK_t^\top=D_tQ_t^{-1}D_t^\top.
$$

假设

$$
\int_0^T\|K_t\|_F^2\,dt<\infty,\qquad
\int_0^T\|G_t\|_F^2\,dt<\infty,\qquad
W_t:=\int_t^T A_s\,ds\succ0\quad(0\le t<T).
\tag{A}
$$

由此 $W$ 绝对连续，$\dot W_t=-A_t$ 几乎处处成立，$W_T=0$，且 $W_t\downarrow0$ 为 Loewner 序收敛。在每个严格内部区间 $[0,r]$, $r<T$，$W_t^{-1}$ 有界。这里没有要求 $Q$ 一致椭圆；因此结论中的控制范数始终是加权范数，不能擅自换成未加权 $L^2$。

可容许空间为

$$
\mathcal H_Q=
\left\{u\text{ 可预测}:\ 
 \|u\|_Q^2:=\mathbb E\int_0^T u_t^\top Q_tu_t\,dt<\infty
\right\},
$$

按 $dt\otimes d\mathbb P$ 几乎处处相等识别。它通过 $u\mapsto Q^{1/2}u$ 与通常的可预测 $L^2$ Hilbert 空间等距。

系统和代价为

$$
dZ_t=D_tu_t\,dt+G_t\,d\mathcal W_t,\quad Z_0=z_0,\qquad
J(u)=\tfrac12\|u\|_Q^2.
\tag{1}
$$

对任意 $u\in\mathcal H_Q$，

$$
\int_0^T\|D_tu_t\|\,dt
\le
\left(\int_0^T\|K_t\|_F^2dt\right)^{1/2}
\left(\int_0^T u_t^\top Q_tu_tdt\right)^{1/2}<\infty
\quad\text{a.s.}
\tag{2}
$$

因此漂移积分具有连续的有限变差终端，噪声积分具有连续的平方可积终端。状态在整个 $[0,T]$ 上有连续版本，并属于 $S^2$。终端映射 $u\mapsto\int_0^TD_tu_tdt$ 是从 $\mathcal H_Q$ 到 $L^2(\Omega;\mathbb R^d)$ 的有界线性算子。

硬问题定义为

$$
J_*=\inf\{J(u):u\in\mathcal H_Q,\ Z_T=y\ \text{a.s.}\},
\tag{3}
$$

空可行集的下确界按 $+\infty$ 处理。

## 2. 硬终端定理

在假设 (A) 下，以下两项等价：

1. 存在 $u\in\mathcal H_Q$ 满足 $Z_T=y$ a.s.；
2. $I_1<\infty$。

若成立，唯一的最优控制（在 $\mathcal H_Q$ 的等价类意义下）为

$$
\boxed{u_t^*=Q_t^{-1}D_t^\top W_t^{-1}(y-Z_t^*)},\qquad t<T,
\tag{4}
$$

最优值为

$$
\boxed{
J_*=
\tfrac12(y-z_0)^\top W_0^{-1}(y-z_0)
+\tfrac12\int_0^T\operatorname{tr}(W_t^{-1}G_tG_t^\top)\,dt .
}
\tag{5}
$$

控制和反馈只需在 $t<T$ 定义；单个终点的控制取值不影响状态积分或代价。

若 $I_1=\infty$，不存在有限期望加权能量的硬终端控制。此结论不排除某些特殊模型可用无限能量的奇异漂移形成桥过程；它否定的是有限能量可达性。

## 3. 非交换矩阵下的局部构造

记 $e_t=y-Z_t$、$e_0=y-z_0$、$P_t=W_t^{-1}$。由矩阵逆求导公式，

$$
\dot P_t=-W_t^{-1}\dot W_tW_t^{-1}=P_tA_tP_t.
\tag{6}
$$

取反馈 (4)，在任意 $[0,r]$, $r<T$ 上，

$$
de_t=-A_tP_te_t\,dt-G_t\,d\mathcal W_t.
$$

于是

$$
d(P_te_t)=\dot P_te_t\,dt+P_tde_t=-P_tG_t\,d\mathcal W_t.
$$

因此局部解必为

$$
\boxed{
e_t=W_t\left[W_0^{-1}e_0-\int_0^tW_s^{-1}G_s\,d\mathcal W_s\right].
}
\tag{7}
$$

这里 $W_t$ 必须在方括号**左侧**。状态转移矩阵为 $W_tW_s^{-1}$，通常不能写成 $W_s^{-1}W_t$。证明没有假设不同时间的 Gramian、$A_t$ 或 $G_tG_t^\top$ 彼此可交换。

例如，纯解析地取 $T=1,Q=I,G=0$，并令

$$
A_t=
\begin{cases}
\begin{pmatrix}2&2\\2&3\end{pmatrix},&0\le t<1/2,\\
\begin{pmatrix}2&0\\0&1\end{pmatrix},&1/2\le t\le1.
\end{cases}
$$

可取 $D_t=A_t^{1/2}$。此时

$$
W_0=\begin{pmatrix}2&1\\1&2\end{pmatrix},
\quad W_{1/2}=\operatorname{diag}(1,1/2),
\quad W_0^{-1}=\tfrac13\begin{pmatrix}2&-1\\-1&2\end{pmatrix}.
$$

对 $e_0=(1,0)^\top$，正确的 $W_{1/2}W_0^{-1}e_0$ 是
$(2/3,-1/6)^\top$，交换次序则得到 $(2/3,-1/3)^\top$。这是符号反例，不是数值实验。

## 4. Itô 恒等式：一般控制必须保留平方项

对任意有限能量控制 $u$，在 $t<T$ 上应用 Itô 公式：

$$
\begin{aligned}
d(e_t^\top P_te_t)
={}&\bigl[e_t^\top P_tA_tP_te_t
       -2e_t^\top P_tD_tu_t
       +\operatorname{tr}(P_tG_tG_t^\top)\bigr]dt\\
 &-2e_t^\top P_tG_t\,d\mathcal W_t .
\end{aligned}
$$

完成平方后得到

$$
\begin{aligned}
&\mathbb E[e_t^\top P_te_t]
 +\mathbb E\int_0^t u_s^\top Q_su_s\,ds\\
={}&e_0^\top P_0e_0
 +\int_0^t\operatorname{tr}(P_sG_sG_s^\top)\,ds\\
 &+\mathbb E\int_0^t
   \|u_s-Q_s^{-1}D_s^\top P_se_s\|_{Q_s}^2\,ds .
\end{aligned}
\tag{8}
$$

在内部区间，$P$ 有界、状态平方可积，随机积分的期望为零。公式 (8) 对一般控制成立；删去最后一项，仅在控制确实等于该状态对应的反馈时才成立。

因此对局部反馈候选，

$$
R(t)+\mathbb E\int_0^t (u_s^*)^\top Q_su_s^*\,ds
=e_0^\top W_0^{-1}e_0
+\int_0^t\operatorname{tr}(W_s^{-1}G_sG_s^\top)\,ds,
\quad R(t):=\mathbb E[e_t^\top W_t^{-1}e_t].
\tag{9}
$$

不能仅从 $e_t\to0$ 推出 $R(t)\to0$，因为 $W_t^{-1}$ 在终端奇异。下一节单独证明该余项消失。

## 5. 终端余项、有限能量与真实连续终端

令 $a=W_0^{-1}e_0$。由 (7) 和 Itô 等距，

$$
R(t)=a^\top W_ta+
\int_0^t\operatorname{tr}
 \bigl(G_s^\top W_s^{-1}W_tW_s^{-1}G_s\bigr)\,ds.
\tag{10}
$$

当 $s\le t<T$ 时 $0\preceq W_t\preceq W_s$，故**通过合同变换**而非交换矩阵次序，有

$$
0\preceq W_s^{-1}W_tW_s^{-1}\preceq W_s^{-1}.
\tag{11}
$$

所以 (10) 的噪声被积函数由
$\operatorname{tr}(G_s^\top W_s^{-1}G_s)$ 支配；若 $I_1<\infty$，这是可积支配函数。对固定 $s<T$，$W_t\to0$ 导致被积函数趋零。将积分写在 $[0,T]$ 上并乘 $\mathbf1_{\{s\le t\}}$，支配收敛定理给出

$$
\boxed{R(t)\longrightarrow0.}
\tag{12}
$$

由 (9) 的非负性和单调收敛，

$$
\mathbb E\int_0^T(u_t^*)^\top Q_tu_t^*dt
=e_0^\top W_0^{-1}e_0+I_1<\infty.
\tag{13}
$$

因此此前仅在 $t<T$ 构造的反馈，实际属于 $\mathcal H_Q$。由 (2) 和噪声平方可积性，局部状态通过其积分方程延拓为真实的连续终端状态。又有

$$
\mathbb E\|e_t\|^2
\le \|W_t\|_{\mathrm{op}}\,R(t)\longrightarrow0.
\tag{14}
$$

连续终端极限与这一 $L^2$ 极限一致，故 $Z_T^*=y$ a.s.。这里没有把不存在的 $W_T^{-1}$ 代入公式。

### 独立能量核对

同一个结果还能不借助终端余项，直接用 Tonelli 定理核对。由
$u_t^*=Q_t^{-1}D_t^\top[a-\int_0^tW_s^{-1}G_s\,d\mathcal W_s]$，

$$
\begin{aligned}
\mathbb E\int_0^T(u_t^*)^\top Q_tu_t^*dt
={}&a^\top W_0a\\
 &+\int_0^T\int_s^T
 \operatorname{tr}(G_s^\top W_s^{-1}A_tW_s^{-1}G_s)\,dt\,ds\\
={}&e_0^\top W_0^{-1}e_0+
 \int_0^T\operatorname{tr}(G_s^\top W_s^{-1}W_sW_s^{-1}G_s)\,ds\\
={}&e_0^\top W_0^{-1}e_0+I_1.
\end{aligned}
\tag{15}
$$

双重积分的被积函数非负，所以 Tonelli 的换序合法，允许右侧为无穷。矩阵在换序过程中仍保持原顺序。

### 任意硬可行控制的余项

若任意 $u\in\mathcal H_Q$ 已满足 $Z_T=y$，则未来噪声条件均值为零，因而

$$
e_t=\mathbb E_t\left[\int_t^T D_su_sds\right].
$$

令 $v_s=Q_s^{1/2}u_s$。算子
$v\mapsto W_t^{-1/2}\int_t^T K_sv_sds$ 的范数至多为 1。
由条件 Jensen 不等式，

$$
\mathbb E[e_t^\top W_t^{-1}e_t]
\le\mathbb E\int_t^T u_s^\top Q_su_sds\longrightarrow0.
\tag{16}
$$

这也说明硬可行控制的奇异加权余项可以消失，但需要可行性与能量条件，不能仅凭普通终端误差断言。

## 6. 软终端问题：完整解与值函数

对每个 $\beta>0$，在同一个 $\mathcal H_Q$ 上定义

$$
F_\beta(u)=J(u)+\tfrac{\beta}{2}\mathbb E\|Z_T-y\|^2,\qquad
V_\beta=\inf_{u\in\mathcal H_Q}F_\beta(u).
\tag{17}
$$

记

$$
C_\beta(t)=\beta^{-1}I+W_t,\qquad
P_\beta(t)=C_\beta(t)^{-1}.
$$

则

$$
\dot P_\beta=P_\beta A P_\beta,\qquad P_\beta(T)=\beta I.
\tag{18}
$$

由于 $0\prec P_\beta(t)\preceq\beta I$，软反馈在全区间良定义：

$$
\boxed{
u_t^\beta=-Q_t^{-1}D_t^\top P_\beta(t)(Z_t^\beta-y)
=Q_t^{-1}D_t^\top P_\beta(t)e_t^\beta .
}
\tag{19}
$$

对应误差为

$$
e_t^\beta=C_\beta(t)
 \left[P_\beta(0)e_0-\int_0^tP_\beta(s)G_s\,d\mathcal W_s\right].
\tag{20}
$$

这个表示、$K\in L^2$ 和 $P_\beta G\in L^2$ 保证 $u^\beta\in\mathcal H_Q$。与 (8) 同样的完成平方给出，对任意 $u\in\mathcal H_Q$，

$$
\begin{aligned}
F_\beta(u)
={}&\tfrac12e_0^\top P_\beta(0)e_0
 +\tfrac12\int_0^T\operatorname{tr}(P_\beta(t)G_tG_t^\top)\,dt\\
 &+\tfrac12\mathbb E\int_0^T
 \|u_t-Q_t^{-1}D_t^\top P_\beta(t)e_t^u\|_{Q_t}^2dt.
\end{aligned}
\tag{21}
$$

因此

$$
\boxed{
V_\beta=\tfrac12e_0^\top P_\beta(0)e_0
+\tfrac12\int_0^T\operatorname{tr}(P_\beta(t)G_tG_t^\top)\,dt .
}
\tag{22}
$$

软问题严格凸，所以最优控制唯一。

定义软伴随过程

$$
Y_t^\beta=P_\beta(t)(Z_t^\beta-y).
$$

相应 FBSDE 关系为

$$
dZ_t^\beta=-A_tY_t^\beta dt+G_t\,d\mathcal W_t,\qquad
dY_t^\beta=P_\beta(t)G_t\,d\mathcal W_t,\qquad
Y_T^\beta=\beta(Z_T^\beta-y).
\tag{23}
$$

正负号来自 $e=y-Z$：$Y^\beta=-P_\beta e^\beta$，而不是 $+P_\beta e^\beta$。

## 7. 软值单调极限证明硬可达的必要性与最优性

对固定 $t<T$，随 $\beta\uparrow\infty$，

$$
P_\beta(t)\uparrow W_t^{-1}
$$

为 Loewner 单调收敛。因噪声迹项非负，单调收敛定理给出

$$
V_\beta\uparrow
\tfrac12e_0^\top W_0^{-1}e_0+\tfrac12I_1,
\tag{24}
$$

允许极限为 $+\infty$。

若存在有限能量硬可行 $u$，则对每个 $\beta$，

$$
V_\beta\le F_\beta(u)=J(u)<\infty.
$$

故 (24) 强制 $I_1<\infty$，并给出所有硬可行控制的代价下界。第 5 节已经构造达到该下界的硬可行控制，充要性与 (5) 因而成立。

硬可行集是 $\mathcal H_Q$ 中一个闭仿射集，因为终端映射有界线性。范数平方严格凸，故最小能量控制唯一。这个唯一性是“给定 $D,G,Q$ 和信息流后选取最优控制”的唯一性。

## 8. 硬伴随的平方可积终端：$I_2$ 条件

在 $I_1<\infty$ 的硬最优问题中，规范伴随为

$$
Y_t=W_t^{-1}(Z_t^*-y)
=W_0^{-1}(z_0-y)+\int_0^tW_s^{-1}G_s\,d\mathcal W_s,\quad t<T.
\tag{25}
$$

它在每个内部区间上是平方可积连续鞅，并满足
$u_t^*=-Q_t^{-1}D_t^\top Y_t$。Itô 等距给出

$$
\mathbb E\|Y_t\|^2
=\|W_0^{-1}(z_0-y)\|^2+\int_0^t\|W_s^{-1}G_s\|_F^2ds.
\tag{26}
$$

因此以下等价：

- $I_2<\infty$；
- $\sup_{t<T}\mathbb E\|Y_t\|^2<\infty$；
- 存在 $Y_T\in L^2$，使 $Y_t\to Y_T$ 于 $L^2$，且 $Y_t=\mathbb E_t[Y_T]$。

此处“有平方可积终端”明确指这种真正的 $L^2$ 鞅终端延拓，不是只给奇异表达式附上一个形式终值。

$I_2$ 蕴含 $I_1$，因为

$$
\operatorname{tr}(W_t^{-1}G_tG_t^\top)
=\operatorname{tr}(G_t^\top W_t^{-1}W_tW_t^{-1}G_t)
\le\|W_0\|_{\mathrm{op}}\|W_t^{-1}G_t\|_F^2.
\tag{27}
$$

反向一般不成立，见第 11 节。因此存在有限能量硬最优控制，但其规范伴随没有 $L^2$ 终端的情形。若强行把硬问题放入要求所有伴随均有 $L^2$ 终值的普通 BSDE 类，会排除这些合法的原问题解。

在 $I_2<\infty$ 时，

$$
Y_T=W_0^{-1}(z_0-y)+\int_0^T W_s^{-1}G_s\,d\mathcal W_s
$$

是由整条噪声和系数决定的随机终端；仅有 $Z_T=y$ 并不会额外给定一个任意可选的 $Y_T$。

## 9. 软终端 MSE 总趋零；有限 $I_1$ 时才有强控制极限

在 (20) 中令 $t=T$，得到

$$
\boxed{
e_T^\beta=(I+\beta W_0)^{-1}e_0
-\int_0^T(I+\beta W_s)^{-1}G_s\,d\mathcal W_s.
}
\tag{28}
$$

于是

$$
\mathbb E\|e_T^\beta\|^2
=\|(I+\beta W_0)^{-1}e_0\|^2
+\int_0^T\|(I+\beta W_s)^{-1}G_s\|_F^2ds.
\tag{29}
$$

对每个 $s<T$，剩余 Gramian 正定，故 resolvent 趋零；其算子范数始终不超过 1。以 $\|G_s\|_F^2$ 作支配函数可得

$$
\mathbb E\|Z_T^\beta-y\|^2\longrightarrow0
\quad\text{无须假定 }I_1<\infty.
\tag{30}
$$

单点 $s=T$ 不影响 Lebesgue 积分。这里的收敛结论是均方收敛，不声称对全部连续参数 $\beta$ 的逐路径收敛。

若 $I_1<\infty$，令 $d=u^*-u^\beta$。软目标在 Hilbert 空间中的一阶变分于 $u^\beta$ 处为零。展开其二次项，并用同一 Brownian 路径耦合两控制对应状态，得到

$$
\boxed{
J_*-V_\beta
=\tfrac12\mathbb E\int_0^T\|u_t^*-u_t^\beta\|_{Q_t}^2dt
+\tfrac{\beta}{2}\mathbb E\|Z_T^\beta-y\|^2.
}
\tag{31}
$$

这是**两个控制的真实差**的正交恒等式。它不同于 (21) 中“某个控制减去在它自身状态上计算的反馈”的完成平方，不能直接混用两者。

由 $V_\beta\uparrow J_*<\infty$，(31) 推出

$$
u^\beta\to u^*\text{ 于 }\mathcal H_Q,\qquad
\beta\mathbb E\|Z_T^\beta-y\|^2\to0,\qquad
J(u^\beta)\to J_*.
\tag{32}
$$

此外两状态共享相同加性噪声，故

$$
\mathbb E\sup_{t\le T}\|Z_t^\beta-Z_t^*\|^2
\le
\left(\int_0^T\|K_t\|_F^2dt\right)\|u^\beta-u^*\|_Q^2\to0.
\tag{33}
$$

这些控制和状态强收敛只需 $I_1$，不需要 $I_2$。

若 $I_1=\infty$，则 $V_\beta\to\infty$，即使 (30) 仍成立。控制能量也不能存在有界子序列：否则 $\mathcal H_Q$ 的弱紧性提供一个弱极限，终端映射的有界线性性与 (30) 共同使该极限成为有限能量硬可行控制，违反第 7 节的必要性。因此这种情形下软控制能量趋于无穷，而非收敛到有限能量硬解。

## 10. 标准噪声桥的解析核对

取标量 $D=Q=1$、$G=\sigma\ne0$，于是 $W_t=T-t$。此时

$$
I_1=\sigma^2\int_0^T\frac{dt}{T-t}=\infty.
$$

软问题却满足

$$
\mathbb E|e_T^\beta|^2
=\frac{e_0^2}{(1+\beta T)^2}
+\frac{\sigma^2T}{1+\beta T}\longrightarrow0,
$$

以及

$$
V_\beta=
\frac{\beta e_0^2}{2(1+\beta T)}
+\frac{\sigma^2}{2}\log(1+\beta T)\longrightarrow\infty.
$$

而且 $\beta\mathbb E|e_T^\beta|^2\to\sigma^2$，并不趋零。该例明确区分“软终端 MSE 趋零”和“有限能量硬可达”，也说明 (32) 的有限 $I_1$ 前提不可删除。这些等式由一维积分直接得到，没有执行数值计算。

## 11. 对角幂律例：两种条件的精确阈值

取 $m=k=d$、$Q=I$、$\tau=T-t$，并令

$$
D_t=\operatorname{diag}(\tau^{b_i}),\qquad
G_t=\operatorname{diag}(\sigma_i\tau^{a_i}),\qquad
b_i>-\tfrac12,\quad a_i>-\tfrac12.
$$

则

$$
(W_t)_{ii}=\frac{\tau^{2b_i+1}}{2b_i+1}.
$$

对每个 $\sigma_i\ne0$ 的活跃噪声坐标，

$$
(I_1)_i=\sigma_i^2(2b_i+1)
 \int_0^T\tau^{2a_i-2b_i-1}d\tau
$$

有限，当且仅当 $a_i>b_i$。有限时

$$
(I_1)_i=
\frac{\sigma_i^2(2b_i+1)}{2(a_i-b_i)}T^{2(a_i-b_i)}.
\tag{34}
$$

同理，

$$
(I_2)_i=\sigma_i^2(2b_i+1)^2
 \int_0^T\tau^{2a_i-4b_i-2}d\tau
$$

有限，当且仅当 $a_i>2b_i+\tfrac12$。有限时

$$
(I_2)_i=
\frac{\sigma_i^2(2b_i+1)^2}{2a_i-4b_i-1}
T^{2a_i-4b_i-1}.
\tag{35}
$$

| 性质 | 每个活跃噪声坐标所需条件 | 等号处 |
|---|---|---|
| 基础系数平方可积 | $b_i>-\tfrac12,\ a_i>-\tfrac12$ | 对非零系数会失去对应可积性 |
| 有限能量硬可达 | $a_i>b_i$ | $a_i=b_i$ 时 $I_1$ 对数发散 |
| 硬伴随有 $L^2$ 终端 | $a_i>2b_i+\tfrac12$ | 等号时 $I_2$ 对数发散 |

若 $\sigma_i=0$，该坐标对两个积分均贡献零，不应强加活跃噪声阈值。因为 $b_i>-\tfrac12$，有 $2b_i+\tfrac12>b_i$，后一条件严格更强。

例如 $b=0,a=\tfrac14,\sigma\ne0$ 时，
$I_1=2\sigma^2\sqrt T<\infty$，但 $I_2=\infty$。
硬最优能量是 $e_0^2/(2T)+\sigma^2\sqrt T$，状态确有连续硬终端，而规范伴随没有平方可积终端。

在所有活跃坐标满足 $a_i>b_i$ 时，

$$
J_*=\frac12\sum_i\frac{(2b_i+1)e_{0,i}^2}{T^{2b_i+1}}
+\frac12\sum_{i:\sigma_i\ne0}(I_1)_i.
\tag{36}
$$

## 12. 带漂移系统和部分终端输出约束

考虑确定性系数系统

$$
dX_t=(F_tX_t+B_tu_t)dt+\Sigma_t\,d\mathcal W_t,\qquad
CX_T=y,
\tag{37}
$$

其中 $C$ 为固定矩阵。一个充分的原系统适定性假设是

$$
F\in L^1,\qquad BQ^{-1/2}\in L^2,\qquad \Sigma\in L^2,
$$

并保持前述 $Q$ 正定、固定信息流和确定初始状态。只检查经过 $C$ 压缩后的系数，不能自动保证被丢弃状态分量的原 SDE 适定性。

令 $\Phi(t,s)$ 为 $F$ 的确定性状态转移矩阵，则

$$
\partial_t\Phi(T,t)=-\Phi(T,t)F_t.
$$

定义

$$
Z_t=C\Phi(T,t)X_t,\qquad
D_t=C\Phi(T,t)B_t,\qquad
G_t=C\Phi(T,t)\Sigma_t.
\tag{38}
$$

按此顺序计算确定性矩阵与半鞅的乘积，$F_tX_t$ 项恰好抵消，得到

$$
dZ_t=D_tu_tdt+G_t\,d\mathcal W_t,\quad
Z_0=C\Phi(T,0)x_0,\quad Z_T=CX_T.
\tag{39}
$$

若变换后的剩余 Gramian 对所有 $t<T$ 正定，则可直接应用前述定理，判据和代价均使用变换后的 $D,G,W$ 及
$e_0=y-C\Phi(T,0)x_0$。

这里证明的是**部分终端输出约束**。控制的信息流仍是原先固定的完整 Brownian 信息流。这不是“控制器只能看见 $CX_t$”的部分信息控制定理；后者必须另给观测方程、观测滤过及过滤/分离条件，不能直接套用 (38) 的反馈。

若剩余 Gramian 奇异，本文件不自动把逆矩阵替换为伪逆。初始目标和噪声的时变可达子空间兼容性需要另行陈述与证明。

## 13. 信息结构、历史不唯一与大模型范围限制

### 13.1 固定非预见信息流不可省略

若违规允许控制一开始知道全部未来噪声，可形式上取

$$
u_t^{\mathrm{anticipative}}
=Q_t^{-1}D_t^\top W_0^{-1}
 \left[e_0-\int_0^T G_s\,d\mathcal W_s\right].
\tag{40}
$$

它可以在纯路径代数上抵消终端噪声，且其期望能量有限，但通常不是规定滤过下的可预测控制，因此不属于本文可行集。这正说明不能把未来噪声或整条解轨迹偷偷作为初始已知量。

同样，本定理的目标 $y$ 是确定常量。如果改成与终端噪声相关的随机目标，判据须重新计算目标的鞅部分；例如目标本身就是无控制系统的随机终值时，零控制已可行，不能仍用原来的 $I_1$ 作必要条件。

### 13.2 唯一能量最优控制不等于唯一历史

确定性扰动 $v\in L^2([0,T];\mathbb R^m)$ 若满足

$$
\int_0^T K_tv_tdt=0,
$$

则 $h_t=Q_t^{-1/2}v_t$ 是有限能量可预测扰动。若 $u^*$ 硬可行，
$u^*+h$ 也具有完全相同的终端状态。有限维终端映射作用于无限维时间控制空间，具有非平凡乃至无限维的确定性零空间。因此终端约束一般允许多种控制历史。

二次度量 $Q$ 从这些历史中选出唯一最小能量代表；改变度量或动力学，选出的代表也可能改变。这个优化选择不构成对真实历史参数的识别证明。

### 13.3 不可越过的适用范围

上述闭式解要求 $D,G,Q$（以及第 12 节的 $F,B,\Sigma$）已知、确定。对随机系数，剩余积分 $W_t=\int_t^TA_sds$ 一般含未来信息，原反馈可能不适应；对非线性或由状态/权重共同决定的系数，矩阵解法也没有自动成立。

因此本文不推出：

- 从单次大模型初始 input 与最终 output 唯一恢复全部权重；
- 反向指定一个 FBSDE 边界即可识别真实训练历史；
- 全模型非线性训练拥有相同的闭式解、强凸性或可达性；
- Hepta 多所有者通信、异步协议、去中心化效率或 HIA 原生执行已被证明。

它提供的是一个可严格核对的线性随机边界原型，并明确划分有限能量原问题、奇异伴随终端和软惩罚近似各自的条件。

## 14. 独立条件核对结论

| 待核对命题 | 结论 | 必须保留的限定 |
|---|---|---|
| 硬可达当且仅当 $I_1<\infty$ | 成立 | 确定系数、确定目标、固定非预见滤过、剩余 Gramian 正定 |
| 反馈和硬最优值 | 成立 | 有限 $I_1$ 时才称为可容许最优控制 |
| $e_t=W_t[\cdots]$ | 成立 | 左乘顺序不可交换 |
| 不带平方项的 Itô 平衡 | 仅对反馈成立 | 一般控制使用 (8) |
| 加权终端余项为零 | 已单独证明 | 用 Loewner 合同界和 $I_1$ 支配收敛 |
| 真实连续终端存在 | 已证明 | 先证明有限能量，再延拓积分状态并核对 $L^2$ 极限 |
| 软反馈、软值、软伴随终值 | 成立 | $\beta>0$，两种状态误差符号保持一致 |
| $V_\beta$ 单调趋硬值 | 成立，可为无穷 | 无有限硬解时不得仍称有限 $J_*$ |
| 硬 $Y$ 有 $L^2$ 终端 iff $I_2<\infty$ | 成立 | 指规范鞅的 $L^2$ 延拓 |
| 软终端 MSE 总趋零 | 成立 | 不等于有限能量或伴随终端收敛 |
| 二次正交差值恒等式 | 成立 | 有限 $I_1$、同一噪声耦合、软目标的一阶变分为零 |
| 原 $FX+Bu$ 系统的 $C\Phi X$ 变换 | 成立 | 原 SDE 适定；部分终端输出不等于部分信息控制 |
| 历史权重唯一识别 | 不成立于本推导 | 最优控制唯一与历史可辨识性是不同问题 |

## 15. 一手文献背景与引用边界

以下均为作者论文或正式期刊记录。本文只用其已经核对的题名和摘要来定位问题类别，没有把不同假设下的论文结论直接替换成本文定理。

- **[R1]** Peter Bank, Moritz Voß, *Linear Quadratic Stochastic Control Problems with Stochastic Terminal Constraint*, SIAM Journal on Control and Optimization 56(2): 672–699, 2018, DOI 10.1137/16M1104597。[正式期刊记录](https://epubs.siam.org/doi/10.1137/16M1104597)。其研究包含随机系数和可能仅在部分事件上生效的终端约束；本文没有声称用确定系数 Gramian 公式覆盖这一更广问题。
- **[R2]** Xiuchun Bi, Jingrui Sun, Jie Xiong, *Optimal control for controllable stochastic linear systems*, ESAIM: COCV 26 (2020), article 98, DOI 10.1051/cocv/2020027。[正式期刊记录](https://www.numdam.org/item/COCV_2020__26_1_A98_0/)。该文讨论带终端状态约束的随机线性二次控制及可控性；本文对自身假设下的充要条件给出独立证明。
- **[R3]** Yongxin Chen, Tryphon Georgiou, Michele Pavon, *Optimal control of the state statistics for a linear stochastic system*, 54th IEEE Conference on Decision and Control, pp. 6508–6515, 2015, DOI 10.1109/CDC.2015.7403245。[作者所属大学出版存档](https://escholarship.org/uc/item/6v6816m5)。其主题是终端分布/状态统计量的最小能量控制；不能把分布引导与本文精确确定点终端的有限能量条件混为一谈。

所有模型调用、实际 solver 调用、数值或随机模拟次数均为 0。文件和条件核对 JSON 供独立复审；是否把该原型进一步联系到参数场、训练可达性或具体系统，需要另立明确模型与证明。

