# 耦合 renewal / 自由边界速度系统的隐式 adjoint 理论补充

## 结论与范围

本文补充固定网格隐式微分、因果块结构和梯度收敛所需的条件，不报告新的科学执行。对应待冻结资格源码 Git blob 为 **0ea0857c2e2ff00e78c96fa4267826d798bf2bd5**，父求解器为 **50293bb0f14a134bb961617a7bedf84ccbce6df7**。修订源码已经过独立 AST、编译和 import 检查；这不等于数值资格通过。

主要结论如下：

1. 固定网格残差是有限维光滑映射。各因果二元对角块非奇异时，局部解与目标对控制参数可微，隐式 adjoint 给出该离散约束解的梯度。
2. 当前 gain 参数同时改变制造 forcing。零 offset 的连续制造解对 gain 不变，因此其连续 gain 梯度为零。新增非零 offset 工作点用来检验非平凡 gain 灵敏度。
3. 对连续梯度的逼近，必须同时控制原始状态误差、沿真实参数切向的导数离散误差，以及统一逆算子界。本文给出明确扰动不等式。有限个网格的良好 residual 或 condition number 不能取代这些条件。
4. 不要求、也不宣称节点插值或求积在整个 \(C^0\) 空间上以算子范数趋于恒等或连续积分。这里采用采样真实参数切向的相容性条件，避免这个不成立的前提。

隐式函数定理和 adjoint 是一般约束系统的方法，不是 HCSN 独有定理。当前代码的目标是验证这个特定 renewal / controller 离散系统的可微计算链路；它没有证明训练时间、泛化或全模态模型优势。

## 1. 状态、参数与残差

固定
\[
0=t_0<t_1<\cdots<t_N=T,\qquad h=\max_n(t_n-t_{n-1}),
\]
以及 diffusion \(\sigma>0\)、drift \(\mu\)、delay \(r>0\)、初始距离 \(x_0>0\)、reset gap \(x_r>0\)、初始边界 \(b_0\) 和 controller 的尺度参数。

待求导参数仅为
\[
\theta=(\eta,\beta_b,\beta_J)
=(\text{input offset},\text{boundary gain},\text{flux gain}).
\]
节点状态按
\[
z_h=(J_0,w_0,J_1,w_1,\ldots,J_N,w_N)
\]
排列。\(J\) 是概率流率，\(w=\dot b\) 是边界速度；它们不是单条随机轨迹的离散 spike。

用线性帽函数 \(\phi_i\) 插值 \(J_h,w_h\)，并精确积分速度：
\[
b_h(t)=b_0+\sum_i B_i(t)w_i,\qquad
B_i(t)=\int_0^t\phi_i(s)\,ds.
\]
在区间宽度 \(h_i=t_{i+1}-t_i\) 上，令
\(q=\min\{\max(t-t_i,0),h_i\}\)。该段对左右节点的贡献分别为
\(q-q^2/(2h_i)\) 和 \(q^2/(2h_i)\)。
因此 \(B(0)=0\)，且 \(B_n(t_n)=h_n/2\) 对 \(n\ge1\) 成立。

记父历史求积为 \(H_{h,n}(J,w)\)，控制函数为 \(C\)。残差为
\[
F_{h,J,0}=J_0,\qquad
F_{h,w,0}=w_0-C(0,b_0,J_0;\theta),
\]
以及对 \(n\ge1\)
\[
F_{h,J,n}=J_n-H_{h,n}(J,w),\qquad
F_{h,w,n}=w_n-C(t_n,b_0+B(t_n)w,J_n;\theta). \tag{1}
\]
固定 Gauss 节点、正权和所有时间切点后，历史项只依赖
\((J_0,w_0),\ldots,(J_n,w_n)\)。

这是对固定 Gauss collocation 映射的微分。delay、grid、diffusion、drift 或 reset gap 若成为参数，切点、核、边界出生时刻和初始条件都可能增加导数项；当前实现未处理这些扩展。

## 2. 制造 forcing 的参数定义不能省略

定义
\[
a_b=\tanh(b/s_b),\qquad a_J=\frac{J}{1+J},
\]
参考轨道 \(b_*(t)=b_0+v_*t\)，参考 flux \(J_*(t)\) 为独立 affine renewal 有限和。令
\(e_b=\tanh(b_*/s_b)\)、\(e_J=J_*/(1+J_*)\)。
当前 controller 是
\[
C=v_{\max}\tanh\!\left[
\operatorname{atanh}(v_*/v_{\max})
+\beta_b(a_b-e_b)+\beta_J(a_J-e_J)+\eta
\right]. \tag{2}
\]
取 \(J>-1/2\) 的开邻域，避开分母奇点。令
\(c_v=v_{\max}(1-\tanh^2(\text{drive}))\)，则
\[
C_b=c_v\beta_b(1-a_b^2)/s_b,\quad
C_J=c_v\beta_J/(1+J)^2,\quad
C_\theta=c_v(1,a_b-e_b,a_J-e_J). \tag{3}
\]

式 (3) 包含 forcing 随 gain 改变的导数。若生产模型固定外部 forcing，只改变两个反馈 gain，则对应直接偏导应使用 \(c_v(a_b,a_J)\)，不能继续使用减去参考量的式 (3)。两种参数族均可用同一隐式框架，但不能混淆其梯度含义。

当 \(\eta=0\) 时，连续制造轨道 \((J_*,v_*)\) 对所有允许的 \(\beta_b,\beta_J\) 都是同一解。若所考虑局部解分支唯一且可微，则
\[
\partial_{\beta_b}z=\partial_{\beta_J}z=0.
\]
因此沿该轨道的连续 loss gain 梯度严格为零。零 offset 离散结果中可能出现的非零 gain 导数会包含离散误差效应。修订资格预案加入两个固定 \(\eta=.03\) 工作点，而父 solver parity 只适用于 \(\eta=0\) 两例。

初始速度不是被固定掉的参数：
\[
w_0=C(0,b_0,0;\theta).
\]
零 offset 时
\(\partial_\eta w_0=v_{\max}[1-(v_*/v_{\max})^2]\)。
式 (1) 将这个导数保留在初始二元块中；\(J_0=0\) 的约束同时强制 \(\partial_\theta J_0=0\)。

## 3. 固定 cuts 的解析微分

写 \(c=(\sigma\sqrt{2\pi})^{-1}\)。
初始距离为
\(d_0=x_0-b_h(t)+b_0+\mu t\)，初始项
\[
g_0=c\,d_0 t^{-3/2}e^{-d_0^2/(2\sigma^2t)}.
\]
其速度节点导数为
\[
D_wg_0=
-c\,t^{-3/2}e^{-d_0^2/(2\sigma^2t)}
\left(1-\frac{d_0^2}{\sigma^2t}\right)B(t). \tag{4}
\]

对 shared history 项，令 \(a=u^2\)、\(s=t-u^2\)，
\(d=b_h(t)-b_h(s)-\mu a\)。变换后的 integrand 为
\[
2c\,d\,a^{-1}e^{-d^2/(2\sigma^2a)}J_h(s).
\]
其 flux 导数是该 Gaussian 系数乘线性插值权重，速度导数为
\[
2c\,a^{-1}e^{-d^2/(2\sigma^2a)}
\left(1-\frac{d^2}{\sigma^2a}\right)
J_h(s)[B(t)-B(s)]. \tag{5}
\]

Reset 项取 \(s=t-r-u^2\)，其出生边界在 \(s+r\)，不是 \(s\)：
\[
d_r=x_r-b_h(t)+b_h(s+r)+\mu u^2,\qquad
D_wd_r=B(s+r)-B(t). \tag{6}
\]
将这个方向代入与式 (5) 相同的 Gaussian 距离导数即可。Gauss 权重和 cuts 在当前三个参数下都固定。即使某个固定节点恰好 \(t_n=r\)，该 reset 项在这个参数族中始终缺席，微分不产生移动 support 项。

### 连续历史算子的局部可微范围

这些公式也解释了在有界候选邻域中使用连续历史导数的合理范围。设 \(J,w\) 连续且有界，\(x_0,x_r,\sigma\) 严格为正，所有固定参数位于紧集。

对 shared 项，
\[
|b(t)-b(s)-\mu(t-s)|\le M(t-s),\quad
|\delta b(t)-\delta b(s)|\le(t-s)\|\delta w\|_\infty.
\]
距离导数与后一因子相乘后，剩余弱奇性至多为
\(C(t-s)^{-1/2}\)，可积。第二个速度方向再次提供时间因子，Gaussian 多项式乘指数有全局有限极值。Reset 的正 gap 使年龄趋零时的源项及其距离导数超代数衰减；初始正距离对 \(t\downarrow0\) 有相同作用。

因此在上述固定参数、有界开邻域和 \(J>-1/2\) 条件下，历史项与 controller 可作为连续状态空间上的局部 \(C^1\) 映射；同样的二阶核界给出局部导数 Lipschitz 性。这只处理 flux / velocity 与其历史积分。终端密度 reset 点的空间 cusp、非光滑投影或 clip 不在这里。

这项局部光滑性不单独证明解存在、参数分支唯一、状态始终留在候选邻域或逆算子有统一界。

## 4. 有限网格 IFT 与因果二元块

令 \(A_h=D_zF_h\)、\(B_h=D_\theta F_h\)。\(A_h\) 是 \(2\times2\) block 下三角矩阵。对 \(n\ge1\)，其对角块为
\[
D_n=
\begin{pmatrix}
1-\partial_{J_n}H_{h,n}&-\partial_{w_n}H_{h,n}\\
-C_{J,n}&1-C_{b,n}h_n/2
\end{pmatrix}. \tag{7}
\]
初始块为
\[
D_0=\begin{pmatrix}1&0\\-C_{J,0}&1\end{pmatrix},
\]
其行列式等于 1。有限维矩阵 \(A_h\) 可逆，当且仅当每个 \(D_n\) 可逆，即
\[
(1-\partial_{J_n}H_{h,n})(1-C_{b,n}h_n/2)
-(\partial_{w_n}H_{h,n})C_{J,n}\ne0. \tag{8}
\]

若 \(F_h(z_h^*,\theta^*)=0\)，且式 (8) 在该根成立，有限维隐式函数定理给出 \(\theta^*\) 邻域内唯一的局部可微解分支，并有
\[
S_h:=D_\theta z_h=-A_h^{-1}B_h. \tag{9}
\]
这是局部结论。小 residual 不能代替可逆性；浮点求根返回 success 也不是式 (8) 的解析证明。

### 因果求解形式

记 \(A_{nm}\) 为全 Jacobian 的二元块，\(B_n\) 为参数行块。前向灵敏度满足
\[
D_nS_n=-B_n-\sum_{m<n}A_{nm}S_m.
\]
对标量目标 \(\ell_h\)，adjoint 从终点向前满足
\[
D_n^\top\lambda_n
=(D_{z_n}\ell_h)^\top-\sum_{k>n}A_{kn}^\top\lambda_k,
\]
最后
\[
\nabla_\theta\ell_h
=\partial_\theta\ell_h-B_h^\top\lambda. \tag{10}
\]

当前资格实现使用 dense linear solve 验证这些关系，没有实现专门的二元块递推优化。块结构允许避免对求根迭代本身展开求导，但历史 Jacobian 的构建、保存和转置求解仍有成本；这里没有训练加速结论。

每个有限网格的对角块可逆，也不意味着 \(h\to0\) 时逆矩阵统一有界。例如下双对角矩阵 \(I-2L_N\) 的所有对角元都为 1，逆矩阵却含 \(2^k\) 项。对实际 Volterra 离散必须使用其时间权重和稳定性，不能仅检查各节点 determinant。

## 5. 采样真实参数切向的收敛定理

下面的定理不把不同维数的网格矩阵直接与连续算子相减，也不假定整个 \(C^0\) 空间上的插值算子范数收敛。

设连续解 \(z(\theta)\) 在所考虑参数点可微，
\(S=D_\theta z\) 存在。令 \(R_h\) 为节点采样，
\[
\bar z_h=R_hz,\qquad \bar S_h=R_hS,\qquad
e_h=\|z_h-\bar z_h\|_h.
\]
节点范数 \(\|\cdot\|_h\) 必须在所有网格上按同一规则定义；可用固定 Bielecki 权与固定分量尺度的 max norm。参数空间固定为三维，并固定其范数。

在当前计算状态和采样真解处分别定义
\[
A_h=D_zF_h(z_h,\theta),\quad B_h=D_\theta F_h(z_h,\theta),
\]
\[
A_h^0=D_zF_h(\bar z_h,\theta),\quad
B_h^0=D_\theta F_h(\bar z_h,\theta).
\]
要求以下条件：

- \(\|A_h^{-1}\|\le K\)，其中 \(K\) 不随网格变化。
- 在连接 \(z_h\) 与 \(\bar z_h\) 的邻域上，
  \(\|D_zF_h(u)-D_zF_h(v)\|\le L_A\|u-v\|_h\)，
  \(\|D_\theta F_h(u)-D_\theta F_h(v)\|\le L_B\|u-v\|_h\)，常数统一。
- \(\|\bar S_h\|\le M_S\)。
- 沿真实参数切向的残差导数缺陷
\[
\eta_h=\|A_h^0\bar S_h+B_h^0\|\longrightarrow0. \tag{11}
\]
- 原始状态误差 \(e_h\to0\)。

定义离散线性化灵敏度 \(S_h=-A_h^{-1}B_h\)。则有明确不等式
\[
\boxed{\quad
\|S_h-\bar S_h\|
\le K\left[\eta_h+(L_AM_S+L_B)e_h\right].
\quad} \tag{12}
\]

**证明。** 直接写
\[
A_h(S_h-\bar S_h)=-(A_h\bar S_h+B_h)
\]
并插入 \(A_h^0\bar S_h+B_h^0\)，再分别用式 (11)、两个 Lipschitz 界和逆算子界即可。这里没有省略维数随网格变化的问题：所有相减项都处于同一离散节点空间。

式 (12) 本身是代数扰动界，即使 \(z_h\) 只是近似根也成立；但此时 \(S_h\) 是该点的线性化灵敏度。只有根条件和局部 IFT 成立，才能将其严格称为离散解映射的导数。近似求根误差必须包含在 \(e_h\) 中，不能仅凭 residual 小而忽略。

### 目标梯度界

写
\[
C_h=D_z\ell_h(z_h,\theta),\quad d_h=\partial_\theta\ell_h(z_h,\theta),
\]
并以 \(C_h^0,d_h^0\) 表示采样真解处的值。假设
\(\|C_h\|\le M_C\)，且 \(C_h,d_h\) 的状态 Lipschitz 常数为 \(L_C,L_d\)。
记连续目标总梯度为 \(g=D_\theta\ell(z(\theta),\theta)\)，目标的方向一致性缺陷为
\[
\eta_{\ell,h}
=\|d_h^0+C_h^0\bar S_h-g\|. \tag{13}
\]
那么 \(g_h=d_h+C_hS_h\) 满足
\[
\boxed{
\|g_h-g\|\le
M_CK\eta_h+
\left[M_CK(L_AM_S+L_B)+L_CM_S+L_d\right]e_h+
\eta_{\ell,h}.
} \tag{14}
\]
证明是将
\(C_h(S_h-\bar S_h)+(C_h-C_h^0)\bar S_h+(d_h-d_h^0)\)
与式 (13) 相加。

若 \(e_h=O(h^p)\)、\(\eta_h=O(h^q)\)、\(\eta_{\ell,h}=O(h^s)\)，所有常数统一，则梯度误差至多为
\(O(h^{\min\{p,q,s\}})\)。
原始状态二阶收敛本身不能推出梯度二阶收敛。

## 6. 为什么采用方向一致性

任何正权、总权重为 \(T\) 的有限节点求积 \(Q_h\)，作为 \(C^0[0,T]\to\mathbb R\) 的泛函，都满足
\[
\left\|Q_h-\int_0^T\right\|_{(C^0)^*}=2T.
\]
可取依赖于网格的连续函数：在所有节点值为 \(-1\)，在极窄邻域之外接近 \(+1\)，sup norm 为 1。求积为 \(-T\)，积分可以任意接近 \(T\)。因此该对偶算子范数不趋零。类似地，节点插值 \(P_h\) 在整个 \(C^0\) 单位球上也不以算子范数趋于恒等。

这不妨碍对有统一正则性的真实轨道及其有限个参数切向收敛。式 (11)、(13) 正是对这些方向提出相容性，不对所有可随网格任意振荡的连续函数提出错误要求。

### 当前二次目标的方向求积误差

连续目标与离散目标分别为
\[
\ell=\tfrac12\int J^2+0.1\int w^2+\tfrac12 b(T)^2,
\]
\[
\ell_h=\tfrac12Q_h(J_h^2)+0.1Q_h(w_h^2)
+\tfrac12[b_0+Q_hw_h]^2,
\]
其中 \(Q_h\) 是梯形公式，节点 \(J_h,w_h\) 代入公式；这里参数没有显式目标项。离散梯度为
\[
(D_J\ell_h)_i=q_iJ_i,\qquad
(D_w\ell_h)_i=0.2q_iw_i+b_h(T)B_i(T).
\]

对任意单位参数方向的连续切向 \(s=(s_J,s_w)\)，采样目标导数与连续目标导数之差等于
\[
[Q_h-I](Js_J)+0.2[Q_h-I](ws_w)
+[b_0+Q_hw]Q_hs_w-b(T)Is_w.
\]
若这些函数具有统一 \(C^2\) 界，非均匀梯形公式给出
\[
\eta_{\ell,h}\le\frac{Th^2}{12}
\sup_{\|v\|=1}\left[
\|(Js_J)''\|_\infty+0.2\|(ws_w)''\|_\infty
+T\|w''\|_\infty\|s_w\|_\infty
+|b(T)|\|s_w''\|_\infty
\right]. \tag{15}
\]
式 (15) 使用同一真实切向，不是整个 \(C^0\) 对偶空间上的结论。

在普通分量 max norm 的有界状态盒内，离散目标导数有网格无关界，例如
\[
M_C\le TM_J+0.2TM_w+T(|b_0|+TM_w),
\qquad L_C\le1.2T+T^2,\quad L_d=0.
\]
固定加权范数只引入与权和 \(T\) 有关的转换常数，不应引入随节点数增长的任意欧氏范数转换。

## 7. 导数求积一致性的条件与保守界

令 \(P_hR_hz,P_hR_hS\) 为真状态及真切向的线性插值。若它们有统一 \(C^2\) 来源，则插值误差是 \(O(h^2)\)。历史导数局部 Lipschitz 界和 controller 的光滑性给出
\[
\eta_h\le C h^2+\varepsilon'_{Q,h}, \tag{16}
\]
其中 \(\varepsilon'_{Q,h}\) 是对插值真状态、沿插值真切向的 **导数 integrand** 求积误差。只检查未微分 integrand 的求积精度不能替代这一项。

可以在更弱的统一 Lipschitz 正则性下给出一个保守一致性论证。Shared 项令
\[
A(u)=\frac{b(t)-b(t-u^2)}{u^2}-\mu,\qquad
A_s(u)=\frac{\delta b(t)-\delta b(t-u^2)}{u^2}.
\]
它们分别是速度与速度切向的局部平均。若 \(w,s_w\) 的 Lipschitz 常数统一，则它们在 \(u=0\) 延拓后有统一 Lipschitz 界；例如
\(|A'(u)|\le \operatorname{Lip}(w)u\) 在几乎处处成立。
Shared 导数变换后的 integrand 是
\[
2c\,A e^{-u^2A^2/(2\sigma^2)}s_J(t-u^2)
+2c\,e^{-u^2A^2/(2\sigma^2)}
\left(1-\frac{u^2A^2}{\sigma^2}\right)
A_sJ(t-u^2),
\]
因而在有界且统一 Lipschitz 的状态和切向族上有统一 Lipschitz 常数。

Reset 项中距离为 \(x_r-u^2A(u)\)。当 \(u\downarrow0\) 时，正 \(x_r\) 使指数压过所有负幂；同样的状态与切向正则性给出其导数 integrand 的统一 Lipschitz 延拓。时间切点最大间隔不超过 \(h\)，变换后的 \(u\) 切点最大间隔不超过 \(\sqrt h\)。

正权且精确积分常数的分段 Gauss 规则，对 Lipschitz integrand \(f\) 满足
\[
|Qf-If|
\le \operatorname{Lip}(f)\sum_k |I_k|^2
\le \operatorname{Lip}(f)\sqrt T\,\max_k|I_k|.
\]
于是上述条件给出保守的
\[
\varepsilon'_{Q,h}\le C_Q\sqrt h\longrightarrow0. \tag{17}
\]
这不是对 24 点 Gauss 实际高阶精度的否定，而是只使用正权、固定节点和统一 Lipschitz 信息可获得的弱保证。要宣称整体梯度二阶，仍需证明更强的 \(\varepsilon'_{Q,h}=O(h^2)\) 或另一个足够强的导数求积界，并验证真灵敏度族的相应正则性。

Gaussian 导数和 integrated interpolation 的有界性可以在有界状态盒上给出网格无关的 \(L_A,L_B\)：节点插值不放大 max norm，边界增量方向不超过年龄乘速度方向范数，正 Gauss 权重对变换后的 \(2u\) 精确积分。这些局部常数存在并不证明实际解和参数邻域始终进入同一个盒；后者仍依赖原始状态适定性与稳定性。

## 8. 统一逆界与线性计算误差

若连续固定点映射为 \(\mathcal T\)，在固定加权范数和整个候选邻域满足
\[
\|D_z\mathcal T\|\le q<1,
\]
则
\[
\|(I-D_z\mathcal T)^{-1}\|\le(1-q)^{-1}.
\]
离散映射若也有与网格无关的 \(q_h\le\bar q<1\)，就得到式 (12) 所需
\(K\le(1-\bar q)^{-1}\)。
已有 Bielecki 稳定性理论提供寻找这类界的路径，但必须明确适用域、映射不变性、正则性及 quadrature 导数界。不得把一个轨迹上的数值观察或两个有限网格的 condition number 升格成整个网格族的统一证明。加权范数回到普通 sup norm 还可能带来很大的 \(e^{\lambda T}\) 因子。

若计算得到近似 adjoint \(\widetilde\lambda\)，令
\[
r_{\rm adj}=A_h^\top\widetilde\lambda-C_h^\top,
\qquad \widetilde g_h=d_h-B_h^\top\widetilde\lambda.
\]
使用与状态范数匹配的对偶范数，
\[
\|\widetilde g_h-g_h\|
\le \|B_h\|\,\|A_h^{-1}\|\,\|r_{\rm adj}\|_* . \tag{18}
\]
近似前向灵敏度的线性 residual \(r_S=A_h\widetilde S_h+B_h\) 则贡献
\(M_CK\|r_S\|\)。
这些误差应与式 (14) 相加。

修订代码新增 normalized backward residual 门，能检验线性求解的一致性；它不在缺少 \(K\) 时保证同等量级的 forward / gradient 误差。当前有限差分使用绝对加相对容差，gain 非零门又小于绝对容差，因此很小的 gain 梯度通过门时不能被描述为获得同样的相对精度。

## 9. 目前证据状态

| 项目 | 本文与当前源码支持的范围 | 尚未闭合的部分 |
| --- | --- | --- |
| 固定网格解析 Jacobian | 式 (1)–(8) 与源码一致，固定 cuts 下可微 | 浮点实际值需独立资格结果 |
| 有限网格 adjoint | 非奇异条件下的局部 IFT 与式 (9)–(10) 已给出 | 不是全局唯一性或任意参数范围可训练性 |
| 初始条件和制造 forcing | offset 初始导数与 gain 参考项均已包括 | 生产固定外部 forcing 需要使用对应不同偏导 |
| 非平凡 gain 检验 | 修订预案含两个固定非零 offset 工作点 | 本文不含这些面板的执行或通过声明 |
| 原始状态收敛 | 可接既有 collocation 误差与稳定性理论 | 实际参数邻域的统一域条件及误差常数不能由少数网格代替 |
| 连续状态的参数可微性 | 有界光滑候选邻域内历史映射可微；IFT 条件明确 | 连续解分支存在、唯一与统一逆界需相应适定性条件 |
| 灵敏度与目标梯度收敛 | 式 (12)、(14) 是明确条件扰动定理 | 真灵敏度族的统一正则性、实际网格族统一逆界仍需验证或证明 |
| 导数求积 | 正权加统一 Lipschitz 条件给出保守 \(O(\sqrt h)\) 一致性 | 24 点规则的二阶或更高梯度收敛率尚不能由 primal 阶数推断 |
| 训练与方法优势 | 约束系统允许隐式求导，不必展开求根迭代 | 未给出训练实验、成本优势、BP-free 表示学习或全模态泛化结论 |

本文提供的是可以逐项验证的理论连接条件；没有把通用 IFT、有限网格正确梯度或单次资格面板当作连续 PDE、任务学习和训练优势的全部证明。
