# 指数化现金流下的精确移动价格与首达算子

本附录是新的解析推导与资格检查设计，没有执行新实验。它给出一个真正移动、仍可使用原 He–Xiong 闭式价格的特殊合同，完整区分 absolute calendar time 与 remaining maturity。它不是原来固定名义 coupon/principal 合同，也不是任意时变边界的闭式解。

## 1. 完整合同

固定名义 risk-free rate r、asset payout rate δ、volatility σ、liquidity premium η、tax fraction π、recovery fraction α，以及债券 maturity m。设确定性 calendar index
\[
A_t=e^{ct},\qquad r_*=r-c>0.
\]
c 在整个 valuation horizon 上固定。物理资产仍满足
\[
dV_t/V_t=(r-\delta)dt+\sigma dW_t.
\]

以总量 C₀、P₀ 定义基准 aggregate coupon/principal，per-unit coupon 与 current principal 为
\[
c_0=C_0/m,\qquad p_0=P_0/m.
\]
任何时刻有 m units 债券，剩余期限均匀分布在 [0,m]；每 dt 有 dt units 到期并等量发行。

每一张债券，无论何时发行，都采用同一个 absolute-calendar index：

- 在 calendar time s 的每单位票息现金流为 \(c_0A_s\,ds\)。
- 在 calendar maturity T 的每单位本金为 \(p_0A_T\)。
- 在违约 calendar time s，按当前 indexed principal balance 分配 recovery。每单位回收 \(\alpha V_s/m\)，而不是按不同剩余期限的未来名义到期金额重新分配。
- 当前 aggregate indexed principal 为 \(P_0A_t\)。指数增长是 liability 的非现金 accretion；未来到期金额已包含它。合同不另支付一笔当期的 cP 现金，否则会重复计账。
- tax shield 对实际支付 coupon 取同一比例 π；dividend cash 为 δV；liquidity shock 强度/比例损失机制保持原比例合同，所以 η 不再额外指数化。
- 没有未指数化的固定美元手续费、额外现金成本或异质 recovery 排序。

新发行债券在 t 时的 per-unit market value 为 \(d(t,V_t,m)\)。到期付款为 \(p_0A_t\)，所以总展期 financing flow 恰为
\[
[d(t,V_t,m)-p_0A_t]dt.
\]
不是把每张债券的票息在发行时冻结为 \(c_0A_{\rm issue}\)，也不是只把新债指数化、旧债保持名义不变。后两种合同通常保留发行历史，不能作本附录的静态约化。

## 2. 精确变换

定义
\[
\widetilde V_t=A_t^{-1}V_t.
\]
其 drift 为
\[
d\widetilde V_t/\widetilde V_t=(r_*-\delta)dt+\sigma dW_t.
\]
从时刻 t 折现未来 indexed cash flow，有
\[
e^{-r(s-t)}A_s=A_t e^{-(r-c)(s-t)}.
\]
因此 rescaled 世界的 risk-free discount rate 与 risk-neutral asset drift 同时变成 r_*，其他比例参数不变。

令 \(d_*(v,\tau),E_*(v),b_*\) 是原 stationary He–Xiong 模型在参数 rate=r_*、coupon=C₀、principal=P₀ 下的债价、股权价与最优边界。则
\[
d(t,V,\tau)=A_t d_*(V/A_t,\tau),\qquad
E(t,V)=A_t E_*(V/A_t),
\]
\[
B(t)=A_t b_*.
\]

这不仅是 drift 类比。含 calendar time 与 remaining maturity 的债价 PDE 为
\[
d_t-d_\tau+(r-\delta)Vd_V+\tfrac12\sigma^2V^2d_{VV}
-(r+\eta)d+c_0A_t=0.
\]
代入变换后除以 A_t，恰为
\[
-\partial_\tau d_*+(r_*-\delta)v\partial_vd_*
+\tfrac12\sigma^2v^2\partial_{vv}d_*
-(r_*+\eta)d_*+c_0=0.
\]
terminal 与 recovery 条件分别成为
\[
d_*(v,0)=p_0,\qquad d_*(b_*,\tau)=\alpha b_*/m.
\]

equity 的全部 net financing cash flow 也能除以同一 A_t：
\[
\delta V-(1-\pi)C_0A_t+d(t,V,m)-p_0A_t
=A_t[\delta v-(1-\pi)C_0+d_*(v,m)-p_0].
\]
所以 equity continuation PDE 恰约化为原 stationary equity 方程。正的确定性尺度与相同 filtration 保持停止时刻集合；最大化 discounted cash flow 的停止问题也一一对应。因而最优 default boundary、value matching 与 equity smooth pasting 一起被传递，而非只是在边界处人为贴零。

原参考实现可使用 rate=r-c 重新构造 RolloverCell。不得沿用原 rate=r 的价格模板而仅平移 B。其原参数域、正边界、非退化条件继续适用。若还要求 normalized financing-loss 跨 liquidation 边界 C¹，则仍须保留原 smooth-contract 额外条件；equity 的 smooth pasting 不自动给债价同样的导数匹配。

## 3. 显式 finite-maturity 债价与独立积分核验

在 rescaled 模型中令
\[
\mu=r_*-\delta-\sigma^2/2,\qquad q_*=r_*+\eta,
\]
\(F(x,t)=P_x(\tau_0\le t)\)，
\(G(x,t)=E_x[e^{-q_*\tau_0};\tau_0\le t]\)。
对 arbitrary remaining maturity τ≤m，
\[
d_*(x,\tau)=
\frac{c_0}{q_*}
+\left(p_0-\frac{c_0}{q_*}\right)e^{-q_*\tau}[1-F(x,\tau)]
+\left(\frac{\alpha b_*}{m}-\frac{c_0}{q_*}\right)G(x,\tau).
\]

独立的现金流表达为
\[
d_*(x,\tau)=
\int_0^\tau c_0e^{-q_*s}[1-F(x,s)]ds
+p_0e^{-q_*\tau}[1-F(x,\tau)]
+\int_0^\tau\frac{\alpha b_*}{m}e^{-q_*s} f(x,s)ds.
\]
三个部分分别是实际支付的 indexed coupon、到期本金、违约 recovery。它们可用于资格检查，避免只重复同一 algebraic price expression。

## 4. 精确 moving-boundary 首达子例

先固定初始 relative margin x>0 和 physical log drift ν。若
\[
B(t)=B_0e^{ct},
\]
且无上反射、无额外 nonlinear force，则 relative process 是
\[
X_t=x+(\nu-c)t+\sigma W_t.
\]
记 μ=ν−c，则
\[
F_c(T)=
\Phi\!\left(\frac{-x-\mu T}{\sigma\sqrt T}\right)
+e^{-2\mu x/\sigma^2}
\Phi\!\left(\frac{-x+\mu T}{\sigma\sqrt T}\right).
\]

设 a、b 分别为两个 Φ 的参数。恒等式
\(e^{-2\mu x/\sigma^2}\varphi(b)=\varphi(a)\)
令直接微分中的两个 Gaussian-density 项抵消，得到
\[
\left.\partial_cF_c(T)\right|_x
=\frac{2x}{\sigma^2}e^{-2\mu x/\sigma^2}
\Phi\!\left(\frac{-x+\mu T}{\sigma\sqrt T}\right)>0.
\]
它是概率事件算子的导数，不需要逐路径首达时刻导数。Girsanov score 与 Bernoulli variance bound 还给
\[
|\partial_cF_c(T)|\le\frac{\sqrt T}{2\sigma}.
\]
因此这里的 sensitivity 尺度依赖 horizon 与 volatility，不能直接套静态正核的 1/4。

在完整 indexed financial family 中，初始最优边界 \(b_*(c)\) 本身随 c 变。若 physical V₀ 固定，则
\[
x(c)=\log V_0-\log b_*(c),
\]
总导数必须为
\[
\frac{dF}{dc}
=\left.\partial_cF\right|_x
-\frac{b_*'(c)}{b_*(c)}\,\partial_xF.
\]
前述“速度增大则命中概率增大”是 fixed-margin 偏导结论，不是对这个总导数的无条件符号结论。

若固定 relative reset r>0、hard refractory h>0、constant relative coefficients 并在每次 reset 后继续同一 moving-boundary 合同，则
\[
E[N_T]=\sum_{k=0}^{\lfloor T/h\rfloor}
F_{x+kr}(T-kh;\mu,\sigma).
\]
初态为 active，首次 event 前没有 refractory。这里 k 是此前已经插入的 reset/refractory 次数，故第 k+1 次 event 的可用 active 总时长是 T−kh。约定 F(z,0)=0（z>0），因此 T−kh=0 的末项无须代入含 √T 的表达式。

这是固定点 reset 的 renewal 子例；reset-mixture 需要对随机 reset-distance 累积或相应 renewal kernel 积分。它不是当前有限上反射且带 nonlinear H 的桥模型闭式解。

## 5. 条件与范围

- 需要所有 indexed coupon/principal 都使用 absolute calendar time，recovery 分配按当前 indexed balances，原融资流各项齐全。
- c 必须在整个估值 horizon 中固定，且 r-c 位于原参考模型的合法非退化域。逐 token 改 c 会使未来 cash-flow law、边界与价格依赖未来政策；不能沿用本静态约化。
- 若随机 B 与 V 都是常系数 correlated GBM，relative drift/variance 为常数且 variance>0，也可对事件首达使用同一 Brownian kernel；一般金融价格仍涉及 joint state。解析有限时点概率可对 volatility 微分，不等于路径 law 在 total variation 中对 diffusion 可微。
- 此子族在数学上是确定性缩放后的原模型。它给出可用的 moving-price operator 与资格 oracle，没有自动增加架构表达力、消除深层 target assignment 或证明训练速度优势。
- 当前计划用 frozen 原源码、closed-form FPT、独立 inverse-Gaussian CDF/密度及现金流 quadrature 核验这些等式；在 protocol/source 封存之前不执行。资格检查不会训练模型，也不会被计作新 GPU 观测。

原模型来源：[He–Xiong 2012 正式作者 PDF](https://www.princeton.edu/~wxiong/papers/rollover.pdf)，[Journal of Finance DOI](https://doi.org/10.1111/j.1540-6261.2012.01721.x)。指数化合同与上述变换为此处显式构造，不声称是原文固定名义合同的结论，也没有完成该构造的文献优先权论证。
