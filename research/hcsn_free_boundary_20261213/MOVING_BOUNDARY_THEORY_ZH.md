# 输入依赖的移动边界：何时仍可复用 HX 定常算子

本文补充 [THEORY_AND_DECISION_ZH.md](THEORY_AND_DECISION_ZH.md) 第 5 节。固定提交 `1936e7e39c4f7ad82e2cb064086b5a04b290747d` 的 [DERIVATION.md 第 3 节](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/theory/DERIVATION.md) 已给出共同几何负荷的精确降维；本文不将它记作新发现。新增的是一般生成元闭合判据、冻结边界的解析反例，以及与完整边界 Jacobian 的连接。以下是数学推导，未扩大任何已验收数值参数域。

## 1. 先区分三个命题

He–Xiong 原模型采用常系数资产 GBM 和定常债务结构，违约边界为常数；债券满足有限剩余期限 PDE，权益满足带滚动现金流的定常 ODE。来源：[作者保存的最终论文](https://zhiguohe.net/wp-content/uploads/2023/12/The-Journal-of-Finance-2012-HE-Rollover-Risk-and-Credit-Risk.pdf)，Journal of Finance 67(2), 391–430 (2012)，第 394、397–400 页，式 (1)、(5)–(12)。

| 要保留的解释 | 必须检查的对象 |
|---|---|
| 可微静态特征 `f(theta, log(V/B))` | 输入域、函数光滑性、完整参数链式导数 |
| 真实未来首次击中概率 | 比值过程的条件动态、吸收边界与所用概率测度 |
| 完整 HX 债务/权益价值与内生停止边界 | 上一项之外，还包括支付结构、贴现、价值归一化、匹配条件和远端增长条件 |

第一行成立不蕴含后两行。对神经网络，第一行已足以定义合法可训练激活；后两行是更强的动态建模主张。

## 2. 对数比值与常系数闭合

在一个明确指定的测度下，设正过程满足

\[
d\log V_t=\mu_V\,dt+\sigma_V\,dW_t^V,\qquad
d\log B_t=\mu_B\,dt+\sigma_B\,dW_t^B,\qquad
d[W^V,W^B]_t=\rho\,dt.
\]

系数为常数，`|rho|<=1`。令 `X=log(V/B)`，则

\[
dX_t=b\,dt+\varsigma\,dW_t^X,\quad
b=\mu_V-\mu_B,\quad
\varsigma^2=\sigma_V^2+\sigma_B^2-2\rho\sigma_V\sigma_B>0.
\]

所以停止时刻 `tau=inf{t>=0:X_t<=0}` 的生成元是

\[
\mathcal L_X=b\partial_x+\tfrac12\varsigma^2\partial_{xx}.
\]

HX 的首达核可用 `mu=b, sigma=varsigma` 复用；这里复用的是函数族，并非沿用未变换的旧参数。例如，对 `x>0, zeta>=0`，

\[
\mathbb E_x[e^{-\zeta\tau}\mathbf1_{\{\tau<\infty\}}]
=\exp\!\left[-\frac{b+\sqrt{b^2+2\zeta\varsigma^2}}{\varsigma^2}x\right].
\]

它可直接代入 `(L_X-zeta)u=0, u(0)=1` 核对，取该停止期望对应的最小非负解；特别在 `zeta=0, b>0` 时还需远端条件，单凭有界性不足以选根。有限期限核仍有期限变量；“定常”指参数与生成元不依赖日历时间，不是删去债券的剩余期限。

这个条件可以写得更一般。设完整状态 `S` 是良定的连续 Itô 扩散，`X=h(t,S)` 足够光滑；记 `A=partial_t+L_S`，`Gamma(h,h)=grad(h)^T a_S grad(h)`，其中 `a_S` 为瞬时协方差矩阵。对任意光滑标量函数 `g`，

\[
\mathcal A[g(h)]
=(\mathcal A h)g'(h)+\tfrac12\Gamma(h,h)g''(h).
\]

因此，若整个相关状态域内 `A h=b`、`Gamma(h,h)=varsigma^2>0` 均为同一常数，就得到上述常系数比值过程。在要求**对所有测试函数保留同一个生成元**的意义下，这也是必要条件：分别代入 `g(x)=x` 和 `g(x)=x^2` 即得。若二者仅是 `X` 的函数，且约化扩散良定，可有一维状态闭合，但通常已经不是 HX 的常系数闭式核；若还依赖不能由 `X` 恢复的隐藏状态，单独的当前 margin 通常不足以决定未来首达分布。这里没有声称某一个偶然相同的首达数值也能反推整个生成元。

## 3. 复用完整价值方程，还需要支付的齐次结构

沿用已有共同负荷构造：全部存量债务和新发行债务的本金、票息及相关负担按同一 `Y_t>0` 同步指数化，归一化合约参数不随时间变化。在用于定价的风险中性测度 Q 下，设常系数过程为

\[
dV/V=(r-\delta)dt+\sigma dW,\qquad
dY/Y=\lambda dt+\nu dW',\qquad d[W,W']=\rho dt.
\]

设归一化问题求得常边界 `B_*`，物理边界才是 `B_t=Y_t B_*`。取 `X=log(V/(Y B_*))` 和价值 `U(V,Y)=Y u(X)`。原定价测度 Q 下的比值漂移为

\[
b_Q=r-\delta-\lambda-\tfrac12(\sigma^2-\nu^2),\qquad
\varsigma^2=\sigma^2+\nu^2-2\rho\sigma\nu.
\]

但**价值按 Y 加权，定价方程中的漂移不是一般的 b_Q**。由 Itô 乘积公式，协变差额为

\[
c_{YX}=d[\log Y,X]/dt=\rho\sigma\nu-\nu^2,
\]

对任意贴现率 `q`，二维生成元满足

\[
\frac{(\mathcal L_{V,Y}-q)[Y u(X)]}{Y}
=\tfrac12\varsigma^2u''+(b_Q+c_{YX})u'-(q-\lambda)u,
\]

\[
b_Q+c_{YX}=r-\lambda-\delta-\tfrac12\varsigma^2.
\]

于是完整核的有效参数是 `r_*=r-lambda`、`q_*=r+liquidity-lambda`、`sigma_*=varsigma`，其余归一化参数保持原定义。债券期限 PDE 还保留 `-partial_tau u` 项，权益方程保留归一化滚动现金流。有限期限下也可用密度 `Z_t=e^{-lambda*t}Y_t/Y_0` 定义负荷加权测度；常系数 GBM 使 Z 为真鞅，这给出相同的漂移校正，不要求把 Y 宣称为可交易资产。这里的 Q 首达概率也不自动等于真实世界 P 测度的首达概率；后者需要另行指定风险溢价。

一组充分条件是：`varsigma^2>0`、`r-lambda>0`，维持原归一化合约、恢复率及停止问题的可行性，并满足价值有限性和远端增长/横截条件。无限期限价值还需相应可积性，不能只凭有限期限的换测度式推出。若采用双贴合分支，必须在变换后的参数上联立重解 `B_*` 与 alpha。清算额 `alpha*V` 本来已经一阶齐次，不应再额外乘一次 Y。

如果只令边界乘 Y，却保留未指数化的固定货币本金/票息；或者仅新债指数化、存量债不变，则上述支付齐次性不成立，不能直接宣称完整 HX 价格仍精确。首达核的可约化性与支付的可约化性是两个条件。Q 首达概率用 `b_Q`，负荷加权定价用 `b_Q+c_YX`；除非 `c_YX=0`，两者不可混用。

## 4. 确定性神经边界、反馈边界与一个反例

令 `B_theta(t)=exp(beta_theta(t))` 为正的可微确定性边界，资产的对数漂移为常数 mu，则

\[
dX=[\mu-\dot\beta_\theta(t)]dt+\sigma dW.
\]

若 `dot(beta)` 是常数，首达问题仍可按修正漂移复用常系数核；完整价值重用还需第 3 节的支付条件。若其随时间变化，需使用含日历时间的后向 PDE 或证明另一个变换，当前 `B(t)` 不能替代未来边界路径。训练时把参数 theta 固定，并不会使状态依赖的 `B_theta(t)` 自动成为时间常数。

**无需仿真的反例。** 取 `d log V=.05 dt+.2 dW`、`log(V_0/B_0)=1`，边界 `B_t=B_0 exp(.05t)`。真实 X 是零漂移 Brownian motion，故最终击中概率为 1。若在初始时刻冻结同一个 B_0，旧正漂移核却给出

\[
\Pr(\tau_{\rm frozen}<\infty)=\exp[-2(.05)(1)/(.2)^2]
=e^{-2.5}\approx0.082085.
\]

两个问题在初始时刻的资产、边界和 margin 完全相同，未来首达概率却不同；差异来自被忽略的 `d log B`。这是解析反例，不是某个数值实现误差，也未调用当前有限参数盒内的 kernel。

对更一般的神经反馈，设 `dZ=b_Z dt+Sigma_Z dW`、`d log V=mu_V dt+s_V^T dW`、`beta(t,Z)=log B(t,Z)` 足够光滑，则

\[
dX=\left[\mu_V-\partial_t\beta-\nabla\beta^T b_Z
-\tfrac12\operatorname{tr}(\Sigma_Z\Sigma_Z^T D^2\beta)\right]dt
+(s_V-\Sigma_Z^T\nabla\beta)^T dW.
\]

这明确包含输入导数、Itô 曲率及交叉噪声。若系数依赖其他神经元、恢复态、控制状态或记忆，须增广这些状态，再检查第 2 节的闭合条件。确定性耦合取 `Sigma_Z=0`，仍保留 `grad(beta)^T b_Z`。不光滑边界需另行使用适当的广义 Itô/事件规则；静态自动微分不会补出这些动态项。

因此，逐时计算 `f(theta(t),log(V_t/B(theta(t))))` 可以明确称为当前参数下的解析特征或冻结参数报价。其 BP 正确性只要求该计算图正确；除非另证闭合与支付条件，不将它解释为已经计入整个未来耦合轨迹的精确定价。

## 5. 静态导数与完整向量隐函数条件

设 `f(theta,x)` 包含内生 alpha 和所有归一化量的真实参数依赖，`x=log(V/B(theta,u))`。在固定 V、固定外部 u 下，

\[
D_\theta f\big|_{V,u}
=\partial_\theta f\big|_x-f_xD_\theta\log B,
\qquad f_V=f_x/V
\]

其中第二式要求 B 不再直接依赖 V。若 theta 或 u 自身依赖上游参数，还要继续链式传播。若 B 本身由资产反馈决定，则标量式改为 `f_V=f_x(1/V-B_V/B)`，另外保留任何显式 V 依赖；向量状态对应 `D_V x=diag(1/V)-diag(1/B)D_V B`。在双贴合 C1 接合点可用共同一阶导数；原始首达风险若只规定右导数，则不能冒充双侧光滑函数。

令完整待解向量 `w` 包含全部未知边界、回收率和必要匹配系数，满足方阵残差系统

\[
H(w,z,\theta)=0,\qquad H:\mathbb R^n\times\mathbb R^k\times\mathbb R^p\to\mathbb R^n.
\]

若 H 为 C1、所选根存在，且 `J=partial_w H` 非奇异，则隐函数定理只在该根邻域内给出唯一可微分支，

\[
D_\theta w=-J^{-1}H_\theta,\qquad
D_z w=-J^{-1}H_z.
\]

若 `z=z(theta)`，总导数是 `-J^{-1}(H_theta+H_z D_theta z)`。实际反向传播应解线性系统；对固定 z 下的损失 L，解 `J^T lambda=grad_w L`，贡献为 `-lambda^T H_theta`，再加 L 的显式参数导数。小的最小奇异值会放大敏感度；局部可逆不保证全局唯一，也不保证采用的迭代必然收敛。对固定点系统 `w=T(w,z,theta)`，需检查完整的 `I-T_w`；邻域内一致的收缩界是一个充分条件，逐个标量对角项非零并不够。

smooth pasting 恰使 `E_V(B)=0`，所以不能用 `-E_theta/E_V` 求边界梯度。若使用残差 `H(B,theta)=E_V(V=B;B,theta)`，其 B 导数是 `E_VV+E_VB`，包括状态评价点与边界参数两条路径；若还有未知 alpha 或跨单元反馈，就必须使用完整向量系统。以上代数保证静态反向传播的条件，与移动边界未来首达分布是否仍属于 HX 核，是两个独立的验收问题。
