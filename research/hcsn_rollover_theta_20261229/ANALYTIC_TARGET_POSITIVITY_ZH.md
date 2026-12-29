# 扰动目标的正 Laplace 谱、显式正权重及全时间 C0 界

本稿独立核对给定目标，不改变或重跑旧 selection 实验。唯一数值对象为

\[
f(t)=r_1(t)+\frac1{20}\frac{t(t-1/5)}{(1+t)^3},\qquad
r_1(t)=e^t\operatorname{erfc}(\sqrt t),\quad t\ge0.
\]

**该目标具有严格正的 Laplace 密度，因而完全单调。** 某次无约束 ridge 拟合出现负权重，不能据此判断该目标必须使用负谱。下面给出同一组 151 个 rate 上的正权重、锚点质量转移与全时间误差界。误差证明针对理想实数构造；F64 数字属于非区间算术验证，不是新候选搜索或新 benchmark。

## 1. 明确的正谱函数族

令

\[
f_{\alpha,\tau}(t)=r_1(t)+\alpha\frac{t(t-\tau)}{(1+t)^3},
\qquad\tau\ge0,\quad\alpha\ge0,
\]

\[
\mu_0(\lambda)=\frac1{\pi\sqrt\lambda(1+\lambda)},\qquad
P_\tau(\lambda)=1-(\tau+2)\lambda+\frac{\tau+1}{2}\lambda^2,
\]

\[
\mu_{\alpha,\tau}(\lambda)=\mu_0(\lambda)+\alpha e^{-\lambda}P_\tau(\lambda),
\qquad\lambda>0.
\]

### 1.1 Laplace 恒等式和总质量

代换 \(\lambda=u^2\)，再交换非负积分的次序，得

\[
\begin{aligned}
\int_0^\infty e^{-t\lambda}\mu_0(\lambda)d\lambda
&=\frac2\pi\int_0^\infty\frac{e^{-tu^2}}{1+u^2}du\\
&=\frac1{\sqrt\pi}\int_0^\infty\frac{e^{-s}}{\sqrt{t+s}}ds
=e^t\operatorname{erfc}(\sqrt t).
\end{aligned}
\]

令 \(b=1+t\)，直接积分得

\[
\int_0^\infty e^{-b\lambda}P_\tau(\lambda)d\lambda
=\frac1b-\frac{\tau+2}{b^2}+\frac{\tau+1}{b^3}
=\frac{t(t-\tau)}{(1+t)^3}.
\]

因此 \(f_{\alpha,\tau}(t)=\int_0^\infty e^{-t\lambda}\mu_{\alpha,\tau}(\lambda)d\lambda\)。修正密度的总质量为

\[
\alpha[1-(\tau+2)+(\tau+1)]=0.
\]

故 \(\int\mu_{\alpha,\tau}=1\)，且 \(f_{\alpha,\tau}(0)=1\)、\(f_{\alpha,\tau}(\tau)=r_1(\tau)\)。当 \(\tau=0\) 时，它们是同一个锚点，不能算作两个独立约束。

### 1.2 严格正性的显式充分域

配方给出

\[
\min_{\lambda\ge0}P_\tau(\lambda)=-M_\tau,
\qquad M_\tau=\frac{\tau^2+2\tau+2}{2(\tau+1)}.
\]

设 \(q(\lambda)=\sqrt\lambda(1+\lambda)e^{-\lambda}\)。由于

\[
\frac{q'(\lambda)}{q(\lambda)}
=\frac{(1-\lambda)(2\lambda+1)}{2\lambda(1+\lambda)},
\]

且两端趋零，故 \(\max q=2/e\)，在 \(\lambda=1\) 取得。于是

\[
\frac{\mu_{\alpha,\tau}(\lambda)}{\mu_0(\lambda)}
=1+\alpha\pi q(\lambda)P_\tau(\lambda)
\ge1-\frac{\alpha\pi}{e}\frac{\tau^2+2\tau+2}{\tau+1}=:c_{\alpha,\tau}.
\]

下面是一个**充分条件，未宣称必要**：

\[
\boxed{\quad0\le\alpha<\frac{e(\tau+1)}{\pi(\tau^2+2\tau+2)}
\quad\Longrightarrow\quad\mu_{\alpha,\tau}>0.\quad}
\]

对唯一数值目标 \(\alpha=1/20,\tau=1/5\)，

\[
P(\lambda)=1-\frac{11}{5}\lambda+\frac35\lambda^2,
\quad\min P=-\frac{61}{60},
\quad\frac\mu{\mu_0}\ge1-\frac{61\pi}{600e}=:c_0>0.
\]

最后的下界约为 \(0.8825010528\)。正性来自实数不等式，不依赖有限节点扫描。

## 2. 完全单调与零时刻导数奇性

在正性域内，对任意整数 \(n\ge0\)、\(t>0\)，可在积分号下求导：任意紧的正时间区间上，高频端受指数控制，低频的 \(\lambda^{-1/2}\) 奇性可积。故

\[
(-1)^n f_{\alpha,\tau}^{(n)}(t)
=\int_0^\infty\lambda^n e^{-t\lambda}\mu_{\alpha,\tau}(\lambda)d\lambda>0.
\]

这给出 \((0,\infty)\) 上的严格完全单调性；函数在 \(t=0\) 连续，值为 1，但在起点没有有限的一阶时间导数。

对 \(n\ge1\)，代换 \(u=t\lambda\)，得

\[
t^{n-1/2}(-1)^n r_1^{(n)}(t)
=\frac1\pi\int_0^\infty\frac{u^{n-1/2}}{t+u}e^{-u}du
\longrightarrow\frac{\Gamma(n-1/2)}\pi.
\]

被积函数由可积的 \(u^{n-3/2}e^{-u}\) 控制。修正密度的各阶矩有限，其贡献乘上 \(t^{n-1/2}\) 后趋零。因此

\[
\boxed{\quad(-1)^n f_{\alpha,\tau}^{(n)}(t)
\sim\frac{\Gamma(n-1/2)}\pi t^{1/2-n},\quad t\downarrow0,\ n\ge1.\quad}
\]

特别地，\(r_1'(t)=r_1(t)-(\pi t)^{-1/2}\)，故

\[
f_{\alpha,\tau}'(t)=-\frac1{\sqrt{\pi t}}+(1-\alpha\tau)+O(\sqrt t)
\longrightarrow-\infty.
\]

本目标的常数项为 \(0.99\)。有限 rate、有限权重指数库在零时刻的各阶导数有限；下面的全时间 **C0 绝对误差界不能升级成全时间 C1 或更高阶导数界**，也不是全时间相对误差界。

## 3. 固定 log-grid 上的显式正权重

固定 \(\rho=1\)，取 \(\lambda_j=e^{2jh}\)，\(j=-N,\ldots,N\)。令

\[
b_j=\frac{h}{\pi\cosh(jh)},\qquad
d_j=1+\frac\pi{20}\sqrt{\lambda_j}(1+\lambda_j)e^{-\lambda_j}P(\lambda_j).
\]

有 \(b_j>0\)、\(d_j\ge c_0>0\)。定义

\[
q_j=b_jd_j,\qquad S=\sum_{j=-N}^Nq_j>0,\qquad v_j=q_j/S.
\]

若已有旧归一权重 \(w_j^0=b_j/\sum b_j\)，先计算 \(w_j^0d_j\) 再归一化，在理想实数中恰好得到相同 \(v_j\)。该构造只使用给定密度，不解 ridge 问题，也没有从未知语义自动推断目标。浮点计算中的代数恒等式不保证跨求和次序逐位一致。

## 4. 直接针对新密度的全时间求积界

不能仅用密度比有界和原 \(r_1\) 的 C0 误差，推导新目标的加权误差。以下直接估计新谱积分。

设 \(z=x+iy\)、\(A=\pi/6\)。以 \(\lambda=e^{2x}\) 变换积分，令

\[
F_t(z)=e^{-t e^{2z}}
\left[\frac1{\pi\cosh z}
+\frac1{10}e^{2z}e^{-e^{2z}}P(e^{2z})\right],
\qquad f(t)=\int_{\mathbb R}F_t(x)dx.
\]

### 4.1 无限梯形求积

闭条带 \(|y|\le A\) 内，\(\Re e^{2z}\ge e^{2x}/2\)，且 \(\cosh z\) 没有零点。所有 \(t\ge0\) 具有共同的可积边界控制。基项每边满足

\[
\int_{\mathbb R}\frac{dx}{\pi|\cosh(x\pm iA)|}
\le\sec A,
\]

这里用了 \(|\cosh(x\pm iA)|\ge\cos A\cosh x\)。修正项令 \(u=e^{2x}\)，每边满足

\[
\begin{aligned}
\int_{\mathbb R}|F_{t,\mathrm{extra}}(x\pm iA)|dx
&\le\frac1{20}\int_0^\infty e^{-u/2}
\left(1+\frac{11}{5}u+\frac35u^2\right)du\\
&=\frac1{20}\left(2+\frac{11}{5}\,4+\frac65\,8\right)=1.02.
\end{aligned}
\]

所以双边 L1 范数之和不超过 \(B=2\sec A+2.04\)。将 Fourier 积分分别移到条带上下边界，得到正、负频率的 \(e^{-A|\xi|}\) 衰减。对 Poisson 求和公式中 \(\xi=2\pi k/h\)、\(k\ne0\) 的项求几何级数，得

\[
\sup_{t\ge0}\left|f(t)-h\sum_{j\in\mathbb Z}F_t(jh)\right|
\le T:=\frac{2\sec A+2.04}{e^{2\pi A/h}-1}.
\]

双边积分已包括两个方向，不再另乘 2。可积边界控制、实轴两端衰减和解析性使上述移线与求和适用，包括 \(t=0\)。

### 4.2 有限窗口截断

基项使用 \(\operatorname{sech}x\le2e^{-|x|}\)，两尾相加得

\[
D_{\mathrm{base}}
=\frac{4h}{\pi}\frac{e^{-(N+1)h}}{1-e^{-h}}.
\]

修正项的实轴绝对值由

\[
\frac1{10}u e^{-u}\left(1+\frac{11}{5}u+\frac35u^2\right)
\]

控制。左尾 \(x\le0\)、\(u\le1\) 时，它不超过 \(0.38e^{2x}\)。右尾 \(x\ge0\) 时，把它再乘 \(u\)，逐项使用 \(\sup_{u\ge0}u^k e^{-u}=(k/e)^k\)，得上界 \(C_R e^{-2x}\)，其中

\[
C_R=\frac1{10}\left[
\left(\frac2e\right)^2+
\frac{11}{5}\left(\frac3e\right)^3+
\frac35\left(\frac4e\right)^4\right].
\]

由于 \(N\ge0\)，两条尾界使用的区域均满足；几何求和给出

\[
D_{\mathrm{extra}}
=h(0.38+C_R)\frac{e^{-2(N+1)h}}{1-e^{-2h}}.
\]

这些界对 \(t\ge0\) 一致，因为实轴 \(e^{-t\lambda}\le1\)。令

\[
E=T+D_{\mathrm{base}}+D_{\mathrm{extra}},\qquad
Q(t)=\sum_{j=-N}^Nq_j e^{-\lambda_jt},
\]

则 \(\sup_{t\ge0}|f(t)-Q(t)|\le E\)。

### 4.3 归一化的误差因子

有 \(|1-S|=|f(0)-Q(0)|\le E\)，正权重保证 \(0\le Q(t)/S\le1\)。所以

\[
\left|f(t)-\frac{Q(t)}S\right|
\le|f(t)-Q(t)|+|1-S|\frac{Q(t)}S\le2E.
\]

因此

\[
\boxed{\quad\sup_{t\ge0}\left|f(t)-\sum_jv_je^{-\lambda_jt}\right|
\le2(T+D_{\mathrm{base}}+D_{\mathrm{extra}}).\quad}
\]

这里不需要额外的 \((1-E)^{-1}\) 因子；关键是独立证明了 \(S>0\) 和归一后的输出属于 \([0,1]\)。

## 5. 两个预定近邻 rate 的锚点质量转移

预先指定零起始数组索引

\[
L=\arg\min_j|\lambda_j-0.1|,\qquad H=\arg\min_j|\lambda_j-10|.
\]

本配置中两者不同且 \(\lambda_L<\lambda_H\)；它们不是整个库的最低和最高 rate。目标是保持总质量及**旧有限库**在 \(t_*=0.2\) 的读数

\[
y_*^0=\sum_jw_j^0e^{-t_*\lambda_j}.
\]

定义

\[
D_*=e^{-t_*\lambda_L}-e^{-t_*\lambda_H}>0,\qquad
\eta=\frac{y_*^0-\sum_jv_je^{-t_*\lambda_j}}{D_*},
\quad\widetilde v=v+\eta\mathbf e_L-\eta\mathbf e_H.
\]

理想实数中，该转移保持 \(\sum\widetilde v=1\)，使新读数等于 \(y_*^0\)。对指定的两项转移，严格正性的充分且必要条件为

\[
\boxed{\qquad-v_L<\eta<v_H.\qquad}
\]

连续目标完全单调，不能代替容量检查。新增全时间绝对误差满足

\[
\sup_{t\ge0}\left|\eta(e^{-t\lambda_L}-e^{-t\lambda_H})\right|\le|\eta|,
\]

故最终实数界为 \(2E+|\eta|\)。保持旧库锚点不等于强制达到精确 \(r_1(0.2)\)；旧库的近似误差仍存在。

### 5.1 不依赖实测残差的容量充分条件

若旧归一核已有全时间误差界 \(\epsilon_0\)，因为 \(f(t_*)=r_1(t_*)\)，则

\[
|\eta|\le\frac{\epsilon_0+2E}{D_*}.
\]

又由 \(q_i\ge c_0b_i\)、\(S\le1+E\)，有

\[
v_i\ge\frac{c_0h}{\pi\cosh(x_i)(1+E)},\qquad x_i=\tfrac12\log\lambda_i.
\]

因此以下是可检验的严格保正充分条件：

\[
\boxed{\quad\frac{\epsilon_0+2E}{D_*}
<\min_{i\in\{L,H\}}\frac{c_0h}{\pi\cosh(x_i)(1+E)}.\quad}
\]

对本配置，可用很宽的实数界证明容量充足。原选格公式给 \(\epsilon_0=\epsilon=10^{-6}\)、\(1/5<h<21/100\)、\(N=75\)，选中的网格编号为 \(-6,+6\)。由选格公式，基项无限求积误差等于 \(\epsilon/4\)，且 \(D_{\mathrm{base}}\le\epsilon/4\)。新 \(T=(1/4+0.255\cos A)\epsilon<0.505\epsilon\)。原尾窗条件还给

\[
D_{\mathrm{extra}}
\le\frac{(0.38+C_R)\pi^2\epsilon^2}{256h}\tanh(h/2)
\le\frac{(0.38+C_R)\pi^2\epsilon^2}{512}<0.027\epsilon^2,
\]

其中 \(C_R<1\)。因此 \(E<\epsilon\)。选中 rate 满足 \(\lambda_L<0.1\)、\(\lambda_H>10\)，从而

\[
D_*>1-0.02-e^{-2}>0.8,\qquad |\eta|<3.75\times10^{-6}.
\]

另一方面，\(c_0>0.8\)、\(\pi<4\)、\(1+E<2\)，且 \(\cosh(6h)<e^2<9\)，所以两个被选权重均大于

\[
\frac{0.8\cdot0.2}{4\cdot9\cdot2}>\frac1{500}.
\]

这严格超过保守转移上界，故指定的理想实数转移保正，无需依赖小残差的偶然数值抵消。该证明针对理想选格；实际 F64 算术链另记为非区间算术验证。

## 6. 唯一数值配置的独立 F64 核对

沿用旧库 \(\epsilon=10^{-6}\) 的选格公式，\(A=\pi/6\)，

\[
h=\frac{2\pi A}{\log(1+8/(\cos A\,\epsilon))},\qquad
N=\left\lceil\frac1h\log\frac{16h}{\pi\epsilon(1-e^{-h})}\right\rceil-1.
\]

该配置给 \(h\approx0.20511943034753594\)、\(N=75\)，共 151 个 rate。本独立核对只重建并计算新解析公式，没有执行旧 ridge/selection 拟合。下表使用单行一维 dot 计算锚点；正式新资格脚本沿用旧两行 \(K(0,0.2)\) 矩阵口径，末位可能差 1 ulp，二者不能混作逐位身份。

| 数量 | 独立 F64 估计 |
|---|---:|
| 预定近邻数组索引 \(L,H\) | 69，81（网格编号 \(-6,+6\)） |
| \(\lambda_L\) | 0.08531259635475832 |
| \(\lambda_H\) | 11.721598482850826 |
| 所有节点最小 \(d_j\) | 0.8979417011701626 |
| 以旧归一权重为起点的再归一化质量 | 1.0000000027773295 |
| 一维口径旧锚点 \(y_*^0\) | 0.6437883065021562 |
| 新未转移锚点 | 0.6437883023151242 |
| 精确函数锚点的 F64 求值 | 0.6437882721321624 |
| \(\eta\) | \(4.719538575237421\times10^{-9}\) |
| 转移前 \(v_L,v_H\) | 0.03645525710660401，0.03525549830049163 |
| 转移后 \(\widetilde v_L,\widetilde v_H\) | 0.03645526182614258，0.035255493580953055 |
| 全部转移后权重最小值 | \(2.7209419252881693\times10^{-8}\) |
| 转移后权重和 | 1.0000000000000002 |
| 一维口径锚点残差 | 0.0 |
| \(C_R\) | 0.631197512730714 |
| \(B=2\sec A+2.04\) | 4.349401076758503 |
| \(T\) | \(4.7083647796503203\times10^{-7}\) |
| \(D_{\mathrm{base}}\) | \(2.390232560145907\times10^{-7}\) |
| \(D_{\mathrm{extra}}\) | \(1.7756080041317086\times10^{-14}\) |
| \(2E\) | \(1.4197195034714057\times10^{-6}\) |
| \(2E+|\eta|\) | \(1.4244390420466432\times10^{-6}\) |
| 容量充分条件左侧 \((\epsilon_0+2E)/D_*\) | \(2.727459305184259\times10^{-6}\) |
| 两个被选权重的共同解析下界的 F64 求值 | 0.031013700217491724 |

以上是非区间算术验证：实数证明没有包入 exp/cosh、rate、归一化和求和的完整浮点误差。新目标的保守实数界约为 \(1.42444\times10^{-6}\)，大于旧核构造参数 \(10^{-6}\)，不能沿用旧核的同一 tolerance 结论。

正式新资格脚本使用旧两行 \(K(0,0.2)\) 口径，结果在 `tools/hcsn/analytic_target_20261229/RESULTS.json`。其旧锚点为 `[1, 0.6437883065021563]`，转移量为 `4.719538700379534e-09`；转移后的两项权重为 `0.036455261826142706`、`0.03525549358095293`。保留读数为 `[1.0000000000000004, 0.6437883065021563]`，最大漂移约 \(4.44\times10^{-16}\)。末位差异源于求和口径，不能替换上表独立一维计算的身份。

## 7. 已闭合的范围

本稿给出目标正谱、严格完全单调、正权重构造、有限窗口误差及锚点转移容量条件。旧候选、保留集和留出结果保留原身份，新候选由独立新资格记录评价。

这里处理指定标量核与冻结 rate 的权重构造，没有生成未知语义目标，也没有证明基础模型训练优势。原核的 \(t^{-1/2}\) 尾部仍使连续驱动卷积没有有限的无限时域 L1 增益；单位 DC 增益低通仍需按独立动力学定义。有限状态逼近、起点导数奇性和长尾须分别保留在后续 HCSN 合同中。
