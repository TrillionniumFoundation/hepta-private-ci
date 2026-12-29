# HCSN 自由边界、连续事件流与训练的数学核查

本报告将三类对象分别定义：He–Xiong 原始金融模型、借用其解析场的神经动力学、当前可执行的两状态 renewal 干细胞。能够复用的是生成元、首次到达、价值匹配、光滑粘贴及其参数导数；神经元的恢复、再生、跨层通信和训练目标必须由新增模型明确给出。本文证明的是所列假设下的数学命题，数值观测单列于第 5 节。

仓库核查基线为 `6f9c1d5adba582098378573a56cee66a112c15ec`。原文为 He and Xiong (2012), *Rollover Risk and Credit Risk*, **Journal of Finance** 67(2), 391–430，DOI [10.1111/j.1540-6261.2012.01721.x](https://doi.org/10.1111/j.1540-6261.2012.01721.x)；公式位置以下述[作者正式版 PDF](https://www.princeton.edu/~wxiong/papers/rollover.pdf)为准。

## 1. 原模型及符号：Equity 与 Risk 并非对称 Call/Put

令原模型资产满足

\[
\frac{dV_t}{V_t}=(r-\delta)dt+\sigma dW_t,
\qquad \tau_b=\inf\{t:V_t\le b\}.
\]

本文使用参数向量
\(\theta=(r,\delta,\sigma,\alpha,\pi,\ell,m,C,P)\)，顺序与 [R11 kernel](../../tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py) 及新增 [oracle.py](../../tools/hcsn/rollover_oracle_20261228/oracle.py) 一致。\(\ell=\xi k\) 为流动性溢价，\(\alpha\) 为回收比例，\(\pi\) 为税率，\(C,P,m\) 为总票息、总本金及期限。本文的 \(q=r+\ell\) 是债券折现率，不能与其他研究目录中名为 `q` 的奖励参数混用。

原论文 Eq. (5)–(8)、(11)–(12) 对应

\[
\mathcal L=(r-\delta)V\partial_V+\tfrac12\sigma^2V^2\partial_{VV},
\quad \partial_\tau d=\mathcal Ld-qd+c,
\quad rE=\mathcal LE+\delta V-K+d(V,m;b)-p,
\]

其中 \(c=C/m,\ p=P/m,\ K=(1-\pi)C\)。债券条件是

\[
d(b,\tau;b)=\alpha b/m,\qquad d(V,0;b)=p\quad(V>b).
\]

股权在候选边界满足价值匹配 \(E(b;b)=0\)，最优边界还满足光滑粘贴 \(E_V(b;b)=0\)。债券没有同样的零斜率条件；终值与吸收边界在角点也不必相同。原文是终止于清算的模型，没有重复 reset 或 refractory 状态。称股权为 call-like continuation、首次到达风险为 put-like risk 是建模类比，不能由此添加原文不存在的第二组光滑粘贴条件。

## 2. 独立 killed-resolvent 边界公式及证明

### 2.1 假设与首次到达核

本节要求 \(r,\delta,\sigma,m,C,P>0\)、\(\ell\ge0\)、\(0\le\alpha\le1\)、\(0\le\pi<1\)。这是实数模型的结构域；它不意味着双精度程序在全部极端正参数上均达到所需精度。零率极限另见第 4 节。

令

\[
x=\log(V/b),\quad D=\sigma^2/2,\quad\mu=r-\delta-D,
\quad a=\mu/\sigma^2,
\]

\[
\eta=\frac{\sqrt{\mu^2+4Dr}-\mu}{2D},\qquad
\gamma=\frac{\sqrt{\mu^2+4Dr}+\mu}{2D}.
\]

由 \(D\eta\gamma=r\) 及 \(D(\gamma-\eta)=\mu\)，有
\(\delta=D(\eta-1)(\gamma+1)>0\)，所以 \(\eta>1,\gamma>0\)。对 \(X_t=x+\mu t+\sigma W_t\) 首次到零的时间 \(\tau_0\)，记

\[
F_m(x)=\Pr_x(\tau_0\le m),\qquad
G_{q,m}(x)=\mathbb E_x[e^{-q\tau_0};\tau_0\le m].
\]

用 \(s=\sigma\sqrt m\)、\(z_q=\sqrt{a^2+2q/\sigma^2}\)，原 Eq. (8)–(9) 的核写为

\[
F_m(x)=\Phi(-x/s-as)+e^{-2ax}\Phi(-x/s+as),
\]

\[
G_{q,m}(x)=e^{(-a+z_q)x}\Phi(-x/s-z_qs)
          +e^{(-a-z_q)x}\Phi(-x/s+z_qs).
\]

故 \(0\le G\le F\le1\)，且债券可写成

\[
d(be^x,m;b)=\frac cq+e^{-qm}\left(p-\frac cq\right)(1-F_m(x))
 +\left(\frac{\alpha b}{m}-\frac cq\right)G_{q,m}(x).
\tag{1}
\]

### 2.2 命题：边界由一个仿射方程确定

定义 \(g_b(x)=\delta b e^x-K+d(be^x,m;b)-p\)。对任意候选 \(b>0\)，考虑

\[
D E''+\mu E'-rE=-g_b,\qquad E(0;b)=0,
\tag{2}
\]

并排除比资产值增长更快的 \(e^{\eta x}\) 齐次分量。其 killed-resolvent 解满足

\[
E_x(0;b)=\frac1D\int_0^\infty e^{-\eta y}g_b(y)\,dy.
\tag{3}
\]

**证明。** 齐次解的根为 \(\eta,-\gamma\)。半轴 Green 核在 \(0\le x<y\) 上为
\[
\mathcal G(x,y)=
\frac{(e^{\eta x}-e^{-\gamma x})e^{-\eta y}}{D(\eta+\gamma)}.
\]
在 \(x>y\) 上连接为
\(e^{-\gamma x}(e^{\gamma y}-e^{-\eta y})/[D(\eta+\gamma)]\)。该核满足零边界、正确导数跳跃及排除增长模态的条件。因此 \(E(x;b)=\int\mathcal G(x,y)g_b(y)dy\)。\(g_b(y)=\delta b e^y+O(1)\)，而 \(\eta>1\)，允许在零点取右导数；\(\partial_x\mathcal G(0,y)=e^{-\eta y}/D\)，即得 (3)。这同时说明为什么远端增长条件不可省略。∎

令

\[
I_F=\int_0^\infty e^{-\eta x}F_m(x)dx,\qquad
I_G=\int_0^\infty e^{-\eta x}G_{q,m}(x)dx,
\]

\[
\mathcal N=\frac{K+(p-c/q)(1-e^{-qm})}{\eta}
 +(p-c/q)e^{-qm}I_F+(c/q)I_G,
\]

\[
\mathcal D=\frac{\delta}{\eta-1}+\frac\alpha m I_G
           =D(\gamma+1)+\frac\alpha m I_G>0.
\]

代入 (1) 后，(3) 化成 \(D E_x(0;b)=\mathcal D b-\mathcal N\)。所以光滑粘贴方程只有一个候选解：

\[
\boxed{b_*(\theta)=\mathcal N(\theta)/\mathcal D(\theta).}
\tag{4}
\]

这重新导出了原 Eq. (12)，但计算路径是首次到达积分，而不是原式的 divided differences。新增 oracle 就执行此式。\(b_*>0\) 与 \(g_{b_*}(0)<0\) 是当前额外检查；它们只保证候选边界及局部正股权形状。要将候选认定为全局最优停止边界，还须验证股权非负、停止区不等式及相应横截条件，不能由一个局部斜率方程替代这些条件。

### 2.3 命题：局部可微性及边界梯度

在上述正参数域的任意紧子集内，且远离退化参数端点，\(I_F,I_G,\mathcal N,\mathcal D\) 为光滑参数函数。因此满足严格可容许条件的候选边界分支局部光滑，且

\[
\partial_\theta b_*=
\frac{\partial_\theta\mathcal N-b_*\partial_\theta\mathcal D}{\mathcal D}.
\tag{5}
\]

**证明。** 正的 \(\sigma,m,q\) 使有限期限核的显式公式光滑。在紧参数集上，\(x\to\infty\) 时的核及任意固定阶参数导数由多项式乘统一高斯尾控制；\(e^{-\eta x}\) 的导数只增加多项式因子。因此可将参数求导移入 \(I_F,I_G\) 的积分。\(\mathcal D>0\)，商法则给出 (5)。等价地，对 \(R(b,\theta)=\mathcal D b-\mathcal N\) 应用隐函数定理，因 \(R_b=\mathcal D>0\) 得局部唯一分支。严格的 \(b>0,g_b(0)<0\) 在邻域内保持。物理域边缘如 \(\ell=0\) 取单侧导数；其数学表达可局部延拓至 \(q>0\) 以说明极限存在，但不赋予负流动性经济含义。∎

具体积分导数包含权重变化，例如

\[
\partial_\theta I_F=\int_0^\infty e^{-\eta x}
 (\partial_\theta F_m-xF_m\partial_\theta\eta)dx.
\]

由特征方程还有

\[
\partial_\theta\eta=
\frac{\partial_\theta r-\eta^2\partial_\theta D-\eta\partial_\theta\mu}
 {2D\eta+\mu},\quad
\partial_\theta\gamma=
\frac{\partial_\theta r-\gamma^2\partial_\theta D+\gamma\partial_\theta\mu}
 {2D\gamma-\mu}.
\]

两分母均等于 \(\sqrt{\mu^2+4Dr}>0\)。一般模型若使用 \(E_V(b;b,\theta)=0\)，其对 \(b\) 的导数包含 \(E_{VV}+E_{Vb}\)，后项来自候选边界改变时整个定价问题的变化。仅用固定边界的二阶空间导数可能漏项。\(E(b;b)=0\) 已由每个候选问题的边界条件强制满足，不能单独用于定位 \(b\)。

此外，固定物理资产 \(V\) 与固定对数距离 \(x\) 的参数梯度不同：
\(\partial_\theta x|_V=-\partial_\theta b/b\)。任一输出 \(Y(x,\theta)\) 应使用
\(\partial_\theta Y|_V=\partial_\theta Y|_x-Y_x\partial_\theta b/b\)。R11 的两种坐标入口正是需要区分的两种约定。

## 3. 阈值附近的通道行为

在根处由 (2) 得

\[
E(x)=-\frac{g_b(0)}{\sigma^2}x^2+O(x^3),\qquad
g_b(0)=(\delta+\alpha/m)b-K-p.
\]

因此 call-like 通道靠近边界时的一阶梯度趋零；这可以形成平滑起始，但不会自动产生强梯度。风险通道的右导数则为

\[
F_x(0)=-2\phi(as)/s-2a\Phi(as),
\]

\[
G_x(0)=(-a+z_q)\Phi(-z_qs)+(-a-z_q)\Phi(z_qs)-2\phi(z_qs)/s.
\]

它们通常非零。把风险在 \(x<0\) 延拓为吸收值 1 会产生导数接缝；股权延拓为零可为 \(C^1\)，但严格 \(g_b(0)<0\) 时一般不是 \(C^2\)。[boundary_channels 的推导](../../tools/hcsn/boundary_channels_20261221/DERIVATION.md) 已明确处理这些差别。

若为了相空间模型构造 \(P=Mh(2-h)\)，则 \(P_x=2M(1-h)h_x\) 可在 \(h=1\) 处为零。这是对风险场的重新定义；它不是保持原 \(F/G\) 概率意义的恒等变换。[fixed_upper_phase](../../tools/hcsn/fixed_upper_phase_20261222/THEORY.md) 已把这种新的平滑 Risk 场及新增恢复变量独立定义。

## 4. 数值实现的适用域与退化极限

| 情形 | 当前源码与数学含义 |
|---|---|
| \(\ell\downarrow0\)，其余基准参数固定 | 原商式存在可去奇点；R11/R20/R22 已用分子导数积分稳定求值。新 oracle 不使用该分母，并检查了该极限的数值值与参数导数。 |
| \(\delta>0\) 很小 | oracle 采用 \(\delta/(\eta-1)=D(\gamma+1)\) 避免消减；这只是稳定恒等式，不是零 payout 模型的完整证明。 |
| \(\delta=0\) | `Parameters` 明确拒绝；第 2 节证明也不覆盖。此时 \(\eta=1\)，零边界和线性增长上界不能排除额外 \(e^x\) 齐次项，远端条件需重新指定。 |
| \(q=r+\ell\downarrow0\) | 冻结 v1 表达含相消的 \(c/q\) 大项，其历史缺口见下表。新增 v2 已用有界现金流积分和明确误差准入覆盖其声明范围内的 \(r\ge10^{-16}\)；这没有改变 v1 或 R11 公开接口。 |
| \(r=0\) 或 \(q=0\) | `Parameters` 拒绝 \(r=0\)，且 \(\ell\ge0\) 时不会接受 \(q=0\)。 |
| \(\sigma\downarrow0\)、\(m\downarrow0\) 或巨大尺度 | 扩散及时间边界层退化；有限次采样未给出统一误差界。求积告警会失败，但没有告警也不是全参数精度证明。 |

### 4.1 零 payout 不能只在公式中代入零

当 \(\delta\downarrow0\) 且 \(r\) 固定，\(\eta\downarrow1\)，而 \(\delta/(\eta-1)\to r+D\)。源项中的 \(\delta e^x\) 逐点趋零，其加权积分却有非零极限；不能交换这个非一致极限和无穷区间积分。在 \(\delta=0\) 的停止收益表示中，还必须核查远期贴现资产价值的剩余项。因此 (4) 的连续极限与直接删除现金流后的零 payout 问题不能未经证明地视为同一对象。

### 4.2 零折现率有有限现金流极限，但当前商式不稳定

定义折现存活时间
\[
L_q(x)=\mathbb E_x\int_0^{\tau_0\wedge m}e^{-qt}dt.
\]
债券可等价写成 \(d=cL_q+p e^{-qm}(1-F_m)+(\alpha b/m)G_{q,m}\)。因积分长度至多 \(m\)，支配收敛给出 \(L_q\to\mathbb E[\tau_0\wedge m]\)，以及 \(G_q\to F_m\)。这个表示在数学上不含 \(c/q\) 的无穷相消。进一步令
\[
A_q=(1-e^{-qm})/\eta+e^{-qm}I_F,\qquad
I_{L_q}=\int_0^m e^{-qt}\left[1/\eta-I_{F_t}\right]dt,
\]
由非负积分的 Fubini 定理，(4) 的分子也可写成
\(\mathcal N=K/\eta+pA_q-cI_{L_q}\)。这成为下节新增 v2 的计算基础；冻结 `oracle.py` 继续保留原分组，其原始本地及 Colab 回执不变。

对基准 \((\delta,\sigma,\alpha,\pi,m,C,P)=(.02,.23,.6,.27,1,6.39,61.68)\)，令 \(\ell=0,r=q\)。冻结 v1 的历史域探查得到：

| \(q\) | 当前 oracle 返回的边界 | 返回的求积传播误差估计 |
|---:|---:|---:|
| \(10^{-4}\) | 78.53750407851052 | \(2.78\times10^{-8}\) |
| \(10^{-8}\) | 78.55789235986397 | \(2.61\times10^{-4}\) |
| \(10^{-12}\) | 78.55559396247189 | 2.61 |
| \(10^{-16}\) | 97.26835334693857 | 26114 |

独立使用上述零折现现金流极限得到 78.55789443966505。具体地，保持 \(\delta>0\) 并令 \(r=\ell\to0\) 或取本表的 \(\ell=0,r\to0\)，有 \(\mu_0=-\delta-D,\eta_0=-\mu_0/D>1\)。令 \(u=-\mu_0\sqrt t/\sigma\)，对两个正态分布项分部积分，且利用第二项的指数权重恰好抵消，得到
\[
I_{F_t}^{(0)}=\frac{2\Phi(u)-1}{\eta_0}
              +\mu_0t\Phi(-u)+\sigma\sqrt t\,\phi(u).
\]
再计算 \(I_{L_0}=m/\eta_0-\int_0^m I_{F_t}^{(0)}dt\)，用
\(\mathcal N_0=K/\eta_0+pI_{F_m}^{(0)}-cI_{L_0}\)、
\(\mathcal D_0=D+(\alpha/m)I_{F_m}^{(0)}\) 即可复现该极限。由于此处 \(\delta\) 固定正，\(\eta\) 一致远离 1，支配收敛可用于本段极限；这与上一小节的零 payout 情况不同。

表的后一列表明冻结 v1 的极小正率求值未解决；该旧函数返回误差估计而没有统一容差准入，调用者不能只读取其 `boundary`。这不影响第 5 节的 v1 限定参数实验，却阻止把 v1 宣称为所有正率上的已验证实现。复现旧函数时，从 `p=Parameters(.08,.02,.23,.6,.27,.01,1.,6.39,61.68)` 出发，用 `dataclasses.replace(p, r=q, liquidity=0.)` 生成表内参数，再调用 `oracle.boundary`。新增低率计算应使用下节独立的 `cashflow_oracle.boundary`。

### 4.3 已实现的 v2：正现金流积分及误差准入

新增 [cashflow_oracle.py](../../tools/hcsn/rollover_oracle_20261228/cashflow_oracle.py) 不计算 \(c/q\)。它使用加权首次到达密度
\[
k_\eta(t)=\int_0^\infty e^{-\eta x}
\frac{x\,e^{-(x+\mu t)^2/(2\sigma^2t)}}{\sigma\sqrt{2\pi t^3}}dx.
\]
对这个高斯积分配方并积分一次，得到
\[
k_\eta(t)=\frac\sigma{\sqrt t}\phi(a\sigma\sqrt t)
 M(z\sigma\sqrt t),\quad z=(\eta+\gamma)/2,
\]
\[
M(w)=1-w\sqrt{\pi/2}\operatorname{erfcx}(w/\sqrt2)
    =\int_0^\infty v e^{-v^2/2-wv}dv>0.
\]
最后一个恒等式由对 \(e^{-v^2/2-wv}\) 分部积分得到，也说明密度的正性。代换 \(t=mu^2\) 消除零点的 \(t^{-1/2}\) 奇性；指数关系 \(e^{rt}\phi(z\sigma\sqrt t)=\phi(a\sigma\sqrt t)\) 避免大指数和小尾概率相乘。

令 \(T_q(t)=-\operatorname{expm1}(-qt)/q\)，其值介于 0 和 \(t\) 之间。分别求正积分
\[
I_F=\int_0^m k_\eta(t)dt,\quad
I_G=\int_0^m e^{-qt}k_\eta(t)dt,\quad
I_S=\int_0^\infty e^{-\eta x}\Pr_x(\tau_0>m)dx.
\]
按首次到达发生在期限内或期限后分解，有
\[
\boxed{I_{L_q}=\int_0^m T_q(t)k_\eta(t)dt+T_q(m)I_S.}
\]
这是对 \(T_q(\tau_0\wedge m)\) 的非负积分分解，所以不含两个 \(1/q\) 大量相减。存活概率用两个正态尾的 `log_ndtr`/`expm1` 差求值；再用 \(\mathcal N=K/\eta+pA_q-cI_{L_q}\) 与原 \(\mathcal D\) 计算边界。

新接口声明的数值范围为：\(r\in[10^{-16},.15]\)、\(\ell\in[0,.1]\)，其余七个参数保持 R11 的原有限范围。它仍拒绝 \(r=0\)、\(\delta=0\) 和声明范围外的输入。误差准入包括两种求积容差的边界差、求积估计传播、浮点舍入余量、\(I_F+I_S=1/\eta\) 的质量恒等式，以及局部可容许边界的误差余量。默认要求
\[
\widehat e_b\le 10^{-9}+10^{-10}|b|.
\]
违反该预算、求积告警、概率恒等式失配或不能确定的局部边界均抛错；调用者可以要求更严格预算。这里的 \(\widehat e_b\) 是后验数值估计，不是严格区间包络，测试通过也不代表已证明整个连续参数盒的统一精度。

[qualify_cashflow.py](../../tools/hcsn/rollover_oracle_20261228/qualify_cashflow.py) 独立使用原 Eq. (12) 的 120 与 180 位高精度计算作参考，没有复用 v2 的密度/现金流积分。初始 90/130 位参考未达到预设的 \(10^{-60}\) 一致性门槛，因此提高参考精度后完整重跑。新[本地 v2 回执](../../tools/hcsn/rollover_oracle_20261228/RESULTS.cashflow_v2.local.json)记录：

| 项目 | 结果 |
|---|---:|
| 总参数组 | 413 |
| 原 R11 范围 | 399 组接受，2 组与高精度参考共同拒绝 |
| 低率基准／低率边缘组合 | 4／8 组，全部接受 |
| 最大缩放边界误差 | \(6.470059100406637\times10^{-16}\) |
| 实际误差／返回误差估计的最大比例 | 0.006230593069858933 |
| 120 与 180 位参考的最大缩放差异 | \(2.13887998408383\times10^{-90}\) |
| 本地 CPU 数值资格执行时间 | 4.1743 秒 |

四个目标低率点的实际结果是：

| \(q=r,\ell=0\) | v2 边界 | 对 180 位参考的绝对误差 |
|---:|---:|---:|
| \(10^{-4}\) | 78.53750407849382 | \(1.63\times10^{-15}\) |
| \(10^{-8}\) | 78.55789240089919 | \(3.58\times10^{-14}\) |
| \(10^{-12}\) | 78.55789443946117 | \(1.07\times10^{-14}\) |
| \(10^{-16}\) | 78.55789443966499 | \(1.92\times10^{-14}\) |

这些点返回的误差估计约 \(1.32\times10^{-11}\)，全部小于所请求预算。独立的 180 位零率极限为 78.5578944396650312342865708393852065。资格程序还真实验证了：要求 \(10^{-30}\) 绝对误差时拒绝、\(r=10^{-20}\) 域外输入拒绝、零率和零 payout 拒绝。所有 v1 源码摘要保持原值，新结果不冒充旧 Colab 作业的扩展。

复现命令为 `python tools/hcsn/rollover_oracle_20261228/qualify_cashflow.py --samples 400`。本轮闭合的是声明数值范围内的低正折现率计算缺口；精确 \(q=0\) API、零 payout 模型及全参数区间误差证明仍没有由此获得。

## 5. v1 原始验证记录：观察与证明分开

[本地结果](../../tools/hcsn/rollover_oracle_20261228/RESULTS.local.json)与[Colab CPU 结果](runtime/RESULTS.colab.json)记录相同源码摘要、随机种子 28122026 和全部门槛结果。401 组参数中 399 组被双方接受、2 组被双方拒绝；边界最大缩放误差为 \(4.260630473018152\times10^{-13}\)。六个流动性水平的全部九个参数导数与独立有限差分比较，最大缩放误差为 \(4.905451473578053\times10^{-10}\)，两步长差异为 \(6.005699343580683\times10^{-10}\)。

普通随机参数采用 R11 已登记范围，其中 \(r\in[.04,.15]\)、\(\delta\in[.01,.2]\)；零/极小流动性检查固定其他参数在基准值。本段结果不能外推到第 4 节的极小 \(r\)。`qualify.py` 比较的是现有 dual 实现与不同积分路径的参考，并非两个共享相同 divided-difference 代码的副本。

R11 的公开 `evaluate` 仍拒绝 \(\ell<10^{-4}\)；内部 `FullHX` 极限探查没有扩展公开接口。Colab 运行使用 CPU，数值计算 1.9656 秒，含模块导入的作业 2.4661 秒；这些时间是复现回执，不是与 GPU、Transformer 或 BP 的公平性能比较。QUADPACK 的误差估计及有限差分吻合也不是严格区间误差证明。

## 6. 当前两状态干细胞的真实方程

[direct_stem/upstream/model.py](../../tools/hcsn/direct_stem_20261227/upstream/model.py) 明确标为 input-conditioned phase-type renewal specialization。它保存 \((b_n,a_n)\)：\(a_n\) 是 ready 占有量，\(b_n\) 是归一化边界读出状态；二者之和不是概率质量。这里的 \(b_n\) 不能与原金融最优边界 \(b_*\) 混用。

当前 `channels` 使用 Erlang 型解析场，例如 \(P(y)=(1+3y)e^{-3y}\)，并非第 2 节的 Brownian \(G\)。输入生成单步常系数 \(c,p,h\in[0,1]\) 后，代码的数学流是

\[
\dot a=\tfrac12-(\tfrac12+h)a,\qquad
\dot b_n=\kappa\left[\frac{3c+9p}{16}+\frac h4a-b_n\right],
\quad\kappa=.75.
\tag{6}
\]

第一式是 ready 以速率 \(h\) 离开、非 ready 以速率 \(.5\) 恢复的占有量方程。其事件读出是 \(\int h a(t)dt\)，即期望事件数，不应一般性地解释为“至少发生一次”的伯努利概率。

**不变域与常输入稳定性。** 在正方形 \([0,1]^2\) 的四个边界上，(6) 的向量场均指向内部或切向：\(a=0\) 时为 \(.5\)，\(a=1\) 时为 \(-h\)；\(b_n\) 的目标值介于 0 与 1。由线性 ODE 的唯一性，该正方形不变。常输入下，系统为三角仿射系统，特征值为 \(-(.5+h)\) 和 \(-.75\)，均严格负，故唯一平衡点全局指数稳定。这个具体两状态干细胞不会仅因“有两个状态”就产生自治极限环。∎

令 \(\lambda=.5+h,\ a_*={.5}/{\lambda}\)，在时长 \(\Delta\) 上可精确写成

\[
\begin{pmatrix}b_n^+\\a^+\\1\end{pmatrix}
=\begin{pmatrix}d_b&g&r_b\\0&d_a&r_a\\0&0&1\end{pmatrix}
\begin{pmatrix}b_n\\a\\1\end{pmatrix},
\quad d_b=e^{-.75\Delta},\quad d_a=e^{-\lambda\Delta}.
\]

矩阵乘法的结合律证明了仿射 scan 的结合性。其前提是同层 rates 由输入决定，不依赖该层上一 \(b_n\)；恢复这种反馈后，不能继续把矩阵看成事先已知的序列。[原 scan](../../tools/hcsn/direct_stem_20261227/upstream/model.py)及[linear_work_scan](../../tools/hcsn/linear_work_scan_20261228/stem.py)是不同执行版本，应按实际使用版本讨论工作量。

代码对接近相同衰减率的指数商采用局部 Taylor 求值；数学上的精确冻结系数解与浮点/分段特殊函数实现仍有数值区别。[三状态 moving-phase](../../tools/hcsn/fixed_upper_moving_phase_20261222/THEORY.md)、[概率 transport/queue](../../tools/hcsn/fixed_upper_temporal_20261222/THEORY.md)及[两状态相位振子](../../tools/hcsn/fixed_upper_phase_20261222/THEORY.md)也是不同模型，不能把一条分支的定理移植成另一条的完成度。

## 7. 动边界、reset 与周期行为

### 7.1 动边界必须改变生成元

若 \(b(t)>0\) 为可微有限变差过程，直接对 \(x_t=\log V_t-\log b(t)\) 求微分得
\[
dx_t=\left(r-\delta-\tfrac12\sigma^2-\dot b(t)/b(t)\right)dt+\sigma dW_t.
\]
因此，将变化的 \(b(t)\) 代入 stationary \(F/G\) 不是一般动边界首次到达解。若 \(b\) 本身有扩散，必须同时计入其对数 Itô 漂移、噪声及相关性。在固定上壁、移动下壁的密度方法中还需要几何尺度和网格速度；[fixed_upper_temporal 的坐标推导](../../tools/hcsn/fixed_upper_temporal_20261222/THEORY.md)正是处理这类额外项的独立模型。

### 7.2 hard reset 的精确梯度需要事件导数

对分段 \(C^1\) 的确定性流，设事件 \(h(t,z,\theta)=0\)，跳跃 \(z^+=R(t,z^-,\theta)\)，并要求横截性 \(d=h_t+h_zf^-\ne0\)。固定名义事件时刻的前向灵敏度为 \(S^-\)。微分事件方程得到
\[
\tau_\theta=-\frac{h_zS^-+h_\theta}{d}.
\]
将事件前扰动先推进到实际事件、执行 reset、再退回名义时刻，得到
\[
S^+=R_zS^-+R_\theta+(R_zf^-+R_t-f^+)\tau_\theta.
\]
因此状态扰动的 saltation 矩阵是
\[
\Xi=R_z+\frac{(f^+-R_zf^--R_t)h_z}{h_t+h_zf^-}.
\]
这给出了公式的推导；\(d\to0\) 时不能许诺梯度良态。它适用于所述确定性横截事件，不能直接代替 Brownian 路径的随机事件微分定理。相关原始研究见 [EventProp](https://www.nature.com/articles/s41598-021-91786-z) 和 [NeurIPS 2024 Event SDE](https://proceedings.neurips.cc/paper_files/paper/2024/hash/3855b10f44494f5ba4c283a00079f1e2-Abstract-Conference.html)。

### 7.3 标量自治流不能产生非平凡周期轨道

**命题与证明。** 对局部 Lipschitz 的 \(\dot x=f(x)\)，若存在非恒定周期解，它在一周期内有最大值 \(x_M\)。最大值处 \(\dot x=0\)，故 \(f(x_M)=0\)。经过该状态的常值解与所谓周期解具有相同初值，唯一性迫使二者相同，矛盾。∎

因此，一个 scalar margin 加上解析阈值场仍不足以证明重复发放。外部驱动、恢复变量、延迟、概率分布状态或 reset 可以改变问题类别；它们的发放、稳定性及训练导数必须分别分析。仓库[周期轨道 continuation](../../tools/hcsn/oscillatory_continuation_20261228/THEORY.md)处理的是新增恢复动力学的条件性轨道分支，并非原始金融资产的周期性。

## 8. 最小可训练架构及权重编辑的数学位置

可以先明确实现一个 **由 HX 特征调制的 renewal 网络**：模态适配器产生输入表征；输入投影产生正的参考距离 \(x\ge\varepsilon\) 与有界时长；在经过资格检查的参数区域计算 \(b_*,E,F,G\)；将归一化股权及 \(F/G\) 调制 (6) 的输入系数；输出连续边界状态、ready 状态或期望事件流，经可训练投影传给下一层和 typed task heads。归一化股权可用 \(E/(E+s_E)\)，其中 \(s_E>0\)，但必须先保证使用域内 \(E\ge0\)。简单正参数化不能替代这个条件。

这一定义允许把原论文的精确静态特征与当前可训练状态更新连接起来，同时保持两者的物理语义清楚。若同层系数只由本层输入决定，保留仿射 scan；若需要边界状态反过来决定 rates，就明确改为非线性递推并重新分析。各组成映射在所声明开域内为 \(C^1\) 时，有限步复合仍为 \(C^1\)，BP 由链式法则成立，无需对 0/1 阈值指定 surrogate。此结论不保证深层或长时 Jacobian 乘积良态，也不证明相比现有 exact-gradient SNN 的训练优势。

闭式前向解没有给出闭式全网最优权重。固定特征 \(Z\) 与目标 \(Y\) 的 ridge 子问题确有正规方程
\((Z^TZ+\lambda I)W=Z^TY\)；\(\lambda>0\) 时严格凸，唯一解可由线性求解器取得。若 \(Z\) 依赖被修改的循环状态或其他权重，问题已不是这个固定设计矩阵的子问题；深层内部目标也不由外部标签自动给出。

[supervised_target_edit](../../tools/hcsn/supervised_target_edit_20261227/THEORY.md)证明的是固定线性任务头下内部目标的平方损失下降；[sequential_preserved_edit](../../tools/hcsn/sequential_preserved_edit_20261227/README.md)将有限保留约束、候选拟合和真实递推复演结合。实际接受的权重仍需通过前向任务与保留检查。解析局部目标与稀疏权重编辑可作为学习方法的一部分，但本报告没有从解析神经算子推出“取代全部 BP 预训练”的定理。

## 9. 尚未闭合的数学问题与可执行判据

| 问题 | 下一步应提供的具体结果 |
|---|---|
| 全局停止解释 | 在拟用的紧参数域验证完整障碍问题、股权非负和横截条件；明确哪些参数是参考特征、哪些是实际神经状态。 |
| 全参数数值稳定性 | v2 已实现声明范围内的低正率现金流积分与误差准入；继续处理精确 \(q=0\)、其他尺度及严格区间误差。若要支持 \(\delta=0\)，先定义远端条件并重新证明，再扩展 API。 |
| 全局双通道光滑性 | 明确采用原始 one-sided risk、经过变换的平滑风险、还是分布级 flux；不能同时保留彼此不相容的边界语义。 |
| 再生发放与动边界 | 选定 renewal、相位恢复或 hard reset 机制；证明对应的不变域/存在性，并验证 moving-boundary 或事件导数。 |
| 网络尺度稳定性 | 对多层耦合、参数化输入、长序列及 reset 邻域给出 Jacobian/能量界，区分固定系数稳定性与完整网络稳定性。 |
| 非 BP 学习 | 给出外部任务到内部可达目标的构造、编辑后的真实复演和跨任务保留结果，将目标生成、求解、重试及回放计入成本。 |
| 大模型与 HIA | 数学定义、浮点语义、低精度近似和原生执行逐项对应；需要同任务、同数据、相近参数/计算预算的质量与耗时证据。 |

本次独立 oracle 及 Colab 复现增加的是原始金融边界的独立计算依据；可训练 renewal 干细胞、连续相位振子和 moving-boundary 概率模型已有不同程度的实现，应沿其各自已定义方程推进，而不是将它们合称为一个已经完成的原模型重写。
