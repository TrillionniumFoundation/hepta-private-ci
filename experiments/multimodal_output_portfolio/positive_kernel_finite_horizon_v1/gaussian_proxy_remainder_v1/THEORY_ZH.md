# 固定 Gaussian law 上的一般光滑 continuation：显式代理余项

本片补足已完整阅读的 repo_audit_entropic_proxy_bias_v1/THEORY_ZH.md §4–5 中尚未给常数的光滑余项。这里是新的实数数学证明及源码设计；没有运行积分、求根、采样、模型或新的数值案例，没有改旧八案、九案资格或任何生产算子。

主要结果有两层：一般 direct radial 与 entropic score 之间保留真实的一阶风险模型差，其余项有显式二阶界；另一份 POSITIVE_DRIFT_BRIDGE_ZH.md 独立证明正漂移 inf–sup 到 direct 的二阶桥，不借用仿射递归闭包。

## 1. 固定 law、维数与充分假设

固定有限正整数 d、m。整个比较使用同一个因子 Σ∈R^(d×m)、同一个 m 维标准 Gaussian ξ、同一个物理漂移 b、同一个起点 x：

\[
 X_h=x+hb+\sqrt h\,\Sigma\xi,\qquad
 C=\Sigma\Sigma^\top,\qquad h>0.
\tag{1}
\]

系数可以是当前物理 state/action 冻结下来的值；在这个局部比较中不随 Gaussian 样本、continuation、倾斜权重或新增博弈控制重新计算。若实际实现有这些依赖，须另列误差，不能套用本片固定系数半群。

设 u∈C_b^4(R^d)。给出全域导数包络

\[
 \|u\|_\infty\le M_0,\quad
 \sup_y\|D^ju(y)\|_{\rm op}\le M_j\quad(j=1,\ldots,4),
\]
\[
 |b|\le B,\qquad \|\Sigma\|_{\rm op}\le s,\qquad
 \operatorname{tr}C\le v.
\tag{2}
\]

多线性算子范数使用欧氏单位方向。所有 M_j、B、s、v 都是事先真实有效的有限非负上界，不是从有限训练点或一个梯度数组外推的估计。Σ 可以秩亏或为0；证明不取 C 的逆、不要求椭圆性。给定这些包络后，下文没有隐藏的维数乘子，但网格与求积分的实际成本仍可能随 d、m 增长。

固定 ν≥0、0<τ_min≤τ≤τ_max<∞。τ_max 只是允许的参数域，本片常数实际上不需要它。令

\[
 H(z)=-\nu\tanh^2\|z\|,\qquad
 L\ge\frac{4\nu}{3\sqrt3},\qquad R=sM_1.
\tag{3}
\]

由 max_{0≤t≤1} 2t(1−t²)=4/(3√3)，H 是全局 L-Lipschitz。可用全有理上界 L=4ν/5；非负有理 L 的充分且等价检查是 27L²≥16ν²。ν=0 的 H 恒0，不需要除以 ν。

记 P_t 为 (1) 的固定 Gaussian 半群，生成元

\[
 {\cal A}=b\cdot\nabla+\tfrac12 C:D^2.
\]

比较同一 u、law 上的三个 pre-root score 中的前两个：

\[
 Q_h=P_hu(x),\qquad
 Z_h=h^{-1/2}{\mathbb E}[u(X_h)\xi],\qquad
 S_D=Q_h+hH(Z_h),
\tag{4}
\]
\[
 S_E=-\tau\log P_h(e^{-u/\tau})(x).
\tag{5}
\]

一个共同的、固定的 running-payoff 加项可同时加到两 score 上，差值不变。这里不将 entropic 温度 τ 与网格算法的 softmax 温度混为一物。

## 2. 均值与实际 Gaussian moment 的显式余项

定义

\[
 K_Q=\frac12\left(B^2M_2+BvM_3+\frac{v^2}{4}M_4\right),
\qquad
 K_Z=s\left(BM_2+\frac v2M_3\right).
\tag{6}
\]

则对每个 h>0，

\[
 |Q_h-u(x)-h{\cal A}u(x)|\le K_Qh^2,
\tag{7}
\]
\[
 Z_h=\Sigma^\top P_h(\nabla u)(x),\quad
 z_0=\Sigma^\top\nabla u(x),\quad
 \|Z_h\|,\|z_0\|\le R,\quad
 \|Z_h-z_0\|\le K_Zh.
\tag{8}
\]

证明：(7) 的精确积分余项是
\[
 P_hu-u-h{\cal A}u
 =\int_0^h(h-t)P_t{\cal A}^2u\,dt.
\]
因为系数固定，
\[
 {\cal A}^2u
 =D^2u[b,b]+\sum_j\lambda_jD^3u[b,e_j,e_j]
  +\frac14\sum_{j,k}\lambda_j\lambda_k
     D^4u[e_j,e_j,e_k,e_k],
\]
其中 C 的特征值 λ_j≥0、Σ_jλ_j=tr C。因此其绝对值不超过 (6) 括号中的量。此表示也解释了为何用 tr C 而非凭空省略维数。

对 Gaussian 每一坐标分部积分，
\[
 {\mathbb E}[u(X_h)\xi_j]
 =\sqrt h\,{\mathbb E}[\nabla u(X_h)\cdot\Sigma_{\cdot j}],
\]
给出 (8) 的 Stein 等式。由
\[
 P_h\nabla u-\nabla u=\int_0^hP_t{\cal A}\nabla u\,dt,\qquad
 \|{\cal A}\nabla u\|\le BM_2+\tfrac12vM_3
\]
得剩余界。对向量导数的范数可逐单位方向对偶化，再使用 (2) 的多线性范数，不另加 √d。

以上可由两次常系数 Itô/Dynkin 积分公式证明，所需导数有界，允许退化 Gaussian。没有假设生成的 max 函数本身光滑。

令

\[
 K_D=K_Q+LK_Z.
\tag{9}
\]

Lipschitz 性立即给出

\[
 S_D=u(x)+h[{\cal A}u(x)+H(z_0)]+R_D,\qquad
 |R_D|\le K_Dh^2.
\tag{10}
\]

这里控制的是实际 Z_h，而不是把它未经证明替成 z_0。

## 3. Entropic score 的二阶界：用正加权比值控制

令 f=e^{-u/τ}>0。由 u 有界，f 及其四阶以内导数有界，且 f≥e^{-M_0/τ}>0。定义

\[
 d_1=\frac{M_1}{\tau},\qquad
 d_2=\frac{M_2}{\tau}+\frac{M_1^2}{\tau^2},
\]
\[
 d_3=\frac{M_3}{\tau}+\frac{3M_1M_2}{\tau^2}
             +\frac{M_1^3}{\tau^3},
\]
\[
 d_4=\frac{M_4}{\tau}
 +\frac{4M_1M_3+3M_2^2}{\tau^2}
 +\frac{6M_1^2M_2}{\tau^3}
 +\frac{M_1^4}{\tau^4}.
\tag{11}
\]

逐项链式法则给出 ||D^jf(y)||_op≤d_j f(y)。例如四阶项的分割系数分别为1、4、3、6、1；该界适用于混合方向，不只是单一方向四次导数。

再令

\[
 a_1=Bd_1+\frac v2d_2,\qquad
 a_2=B^2d_2+Bvd_3+\frac{v^2}{4}d_4,
\qquad
 K_E(\tau)=\frac{\tau}{2}(a_2+a_1^2).
\tag{12}
\]

有逐点不等式 |Af|≤a_1f、|A²f|≤a_2f。正 Gaussian 核使

\[
 \left|\frac{P_t{\cal A}f}{P_tf}\right|\le a_1,\qquad
 \left|\frac{P_t{\cal A}^2f}{P_tf}\right|\le a_2.
\tag{13}
\]

设 E(t)=−τlog P_tf(x)。两次微分及 (13) 给出

\[
 E'(0)={\cal A}u(x)-\frac{\|\Sigma^\top\nabla u(x)\|^2}{2\tau},
\]
\[
 E''(t)=-\tau\left[
 \frac{P_t{\cal A}^2f}{P_tf}
 -\left(\frac{P_t{\cal A}f}{P_tf}\right)^2\right],
\qquad |E''(t)|\le\tau(a_2+a_1^2).
\tag{14}
\]

因此

\[
 \boxed{S_E=u(x)+h[{\cal A}u(x)-\|z_0\|^2/(2\tau)]+R_E,
 \qquad |R_E|\le K_E(\tau)h^2.}
\tag{15}
\]

证明只使用正核以及四阶导数。虽然 M_0 保证 f 有界且严格正，余项常数不必引入 e^{2M_0/τ}：分子分母保留同一正权，(13) 直接消去这一粗放大。这不是把 e^{-u/τ} 的期望当作1。

### 温度区间上的统一常数

令
\[
 A_1=BM_1+\tfrac12vM_2,\quad D_1=\tfrac12vM_1^2,
\]
\[
 c_0=B^2M_2+BvM_3+\tfrac14v^2M_4,
\]
\[
 c_1=B^2M_1^2+3BvM_1M_2
       +\tfrac14v^2(4M_1M_3+3M_2^2),
\]
\[
 c_2=BvM_1^3+\tfrac32v^2M_1^2M_2,\qquad
 c_3=\tfrac14v^2M_1^4.
\]
则
\[
 K_E(\tau)=\tfrac12\left[
 c_0+\frac{c_1+A_1^2}{\tau}
 +\frac{c_2+2A_1D_1}{\tau^2}
 +\frac{c_3+D_1^2}{\tau^3}\right].
\tag{16}
\]
全部系数非负，所以对 τ≥τ_min，可用 K_E(τ_min)。不需要额外的 τ_max 放大因子。τ→0 时该界一般增大，不能声称低温下同一个常数仍有效。

## 4. Direct 与 entropic 的一般桥：主项不能删

合并 (10)、(15)，令 K_DE=K_D+K_E(τ)，得到

\[
 \boxed{
 S_D-S_E=h\left[\frac{r_0^2}{2\tau}
                    -\nu\tanh^2r_0\right]+R_{DE},
 \quad |R_{DE}|\le K_{DE}h^2,\quad r_0=\|z_0\|.}
\tag{17}
\]

如果 ν>0 且 τ=1/(2ν)，主项是
\[
 \nu h(r_0^2-\tanh^2r_0).
\]
这是一般 C_b^4 上所需的显式二阶余项，但**两种模型的总差通常仍为一阶 h**。校准 ν=0 应另取风险关闭的 τ→∞ 极限；不能在有限 τ 下称两风险都关闭。

已有精确不等式
\[
 0\le r^2-\tanh^2r\le\min\{r^2,\tfrac23r^4\}
\]
给出全域绝对主项包络
\[
 M_{\tau,\nu}(R)
 =\left|\frac1{2\tau}-\nu\right|R^2
  +\nu\min\{R^2,\tfrac23R^4\}.
\tag{18}
\]
于是
\[
 |S_D-S_E|\le hM_{\tau,\nu}(R)+h^2K_{DE}.
\tag{19}
\]

若 τ 在区间内变化，可把 (18) 第一项替成两个端点差的最大值；二阶常数用 τ_min。固定 ν、τ 的源码接口返回固定温度式，不擅自把真实参数换成端点。

(17) 的余项符号不受控制。不能由仿射主项非负推断所有一般光滑函数的有限 h 单侧顺序，也不能据此使原 direct Gaussian 径向算子获得全函数单调性。

## 5. 一个精确的曲率核对：零 z 并不使代理差为零

取标量 b=0、Σ=1、x=0，
\[
 u(y)=A(1-\cos y),\qquad A>0.
\]
这是有界 C∞ 函数。偶对称使每个 h 的 Z_h=0，故 S_D=Q_h；同时 u(X_h) 非常数，Jensen 给 S_E<Q_h。

还能不用积分数值算出二阶系数。u''(0)=A、u''''(0)=−A，故 Q''(0)=−A/4。f=e^{-u/τ} 满足
\[
 f(0)=1,\quad f''(0)=-A/\tau,\quad
 f''''(0)=A/\tau+3A^2/\tau^2.
\]
代入 (14) 得 E''(0)=−A/4−A²/(2τ)。因此
\[
 \boxed{\lim_{h\downarrow0}\frac{S_D-S_E}{h^2}
          =\frac{A^2}{4\tau}>0.}
\tag{20}
\]
这是解析恒等式核对，不是新实验。它说明在一般函数类上即使实际 z 恒0，仍必须保留二阶曲率余项。非恒定仿射函数不属于 C_b^4；对仿射 Gaussian 的精确公式可以另由指数可积性证明，但不能用它宣称本函数类在递归反解或 max 下闭合。

## 6. 适用范围

本片不认证实际神经网络的 M_j，不证明硬 codec 光滑，不给任何共享参数全局优化结论。全部期望是完整 Gaussian 积分，不能把固定 Monte Carlo 或轴向求积词直接当作本式中的 P_h。固定样本的误差另见 POSITIVE_DRIFT_BRIDGE_ZH.md。

Σ 的 d×m 形状和噪声坐标控制域保持固定。一般维数的解析界不等于已经做了多维数值资格。现有正漂移 actual 仍是其原标量范围；同维正交变换、有限网格和不同因子分解的边界另在桥接稿逐项说明。

来源与阅读范围在 SOURCE_PINS.json；接口如何只乘一次外层逆灵敏度、如何保留后置费用位置，在 FINITE_HORIZON_INTERFACE_ZH.md。

