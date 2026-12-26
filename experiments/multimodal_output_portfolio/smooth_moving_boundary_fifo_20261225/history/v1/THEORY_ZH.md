# 可见光滑移动边界、释放时刻 reset 与固定物理 FIFO：严格的一维桥接

## 1. 结论范围与真实源代码锚

本稿构造并证明一个明确的新连续 profile：有限时域内，一个长度固定、左右端点一起平移的区间；给定可见、光滑、有限变差的边界 \(b_\theta(t)\)；在左端吸收后等待固定物理时间 \(\tau>0\)，然后按**重新激活时刻**的物理位置 \(r_\theta(t)\) reset；右端吸收后永久 escape。参数 \(\theta\) 只用于微分，不是隐藏答案。结论包括坐标变换、通量、总质量、FIFO 延迟、非自治更新公式、参数切向方程和 reset 界面跳跃条件。

这不是冻结系数 Laplace 公式对任意移动边界的直接推广。它也不证明当前八单元、参数化闭环、有限格点 full400 的连续极限或训练收敛。本稿不运行新数值、模型、HIA 或旧资格矩阵。

实际读取使用固定 Git commit
\[
\texttt{bd714104183b16ba6d117dac911b0aaced50e9f1}.
\]
核心 \(\texttt{codex-rs/hepta-neuron/src/hcsn_qvi.rs}\) 的 Git blob 为
\(\texttt{bf8a50aa595d30513303ee744c6fcbcf6ecc2890}\)，与旧冻结资格的 \(\texttt{ff2a3a1c}\) source anchor 相同。其常数为
\[
D=\frac1{32},\quad \mu=-\frac12,\quad L=2,\quad r=\frac15,\quad
\tau=\frac1{10},\quad J=40,\quad N=8,\quad h=\frac1{80}.
\]
每单元保存边界、40 个 active、8 个 age 和一个永久 escape；八单元共 \(8(1+40+8+1)=400\) 个实数坐标。

实际 \(\texttt{law_step}\) 的顺序是：

1. 由旧状态和本拍速度 \(v_n\) 计算 \(b_{n+1}=b_n+h v_n\)，active 漂移使用 \(\nu_n=\mu-v_n\)。
2. 仅对旧 active 质量推进本拍 stencil；左端流失进入新的 age 队列最后一格，右端流失加入永久 escape。
3. 旧 \(\texttt{age[0]}\) 按 \(\texttt{deposit}(b_{n+1})\) 放回新的 active；沉积中心为 \(r-b_{n+1}\)。
4. 其余旧 age 向释放端移动一格。刚释放的质量不会在本拍再执行 active stencil。

因此，代码证明的是**释放时刻的新边界坐标**。由于代码中的物理 \(r\) 是常数，它没有已经实现任意移动 \(r(t)\)；后者是本稿显式新增的 profile，不能冒称原 API 已支持。\(L\) 固定说明物理区间是 \((b(t),b(t)+L)\)，不是只有左端移动而右端固定。逐文件身份和更完整执行层差异另见 SOURCE_SEMANTICS_ZH.md / SOURCE_BINDINGS.json。

## 2. 假设：先给可证明的窄问题

固定 \(T<\infty\)、\(D>0\)、\(L>0\)、\(\tau>0\)。\(\theta\) 位于一个紧参数区间内。作如下假设：

**A1（光滑性与统一界）。** \(b_\theta,r_\theta\in C^2([0,T])\)，关于 \(\theta\) 至少在 \(C^2\) 范数中连续可微；这些函数及参数导数在该紧参数集上一致有界。物理 active 漂移 \(\mu\) 和扩散 \(D\) 在主定理中固定。记
\[
z_\theta(t)=r_\theta(t)-b_\theta(t),\qquad
\nu_\theta(t)=\mu-\dot b_\theta(t).
\]
要求有固定 \(d>0\) 使
\[
d\le z_\theta(t)\le L-d.
\tag{1}
\]
它排除在吸收边界处重新注入，也给端点通量与其参数导数所需的分离。

**A2（可见性）。** 本定理先处理给定的可见边界和 reset 路径；它们不得依赖控制器未观察到的隐藏标签或隐藏真状态。可以在一个独立外部可见环境实现后固定这些路径，再条件于该环境应用定理。不能把与 active Brownian 运动相关的整个未来边界路径当成无害条件，再默认条件密度仍满足下面的确定性 PDE。一般可见反馈需要证明滤波或闭环方程；本稿不省略这一步。

**A3（初态）。** active 初态为非负有限测度 \(u_{0,\theta}\)，age 初态为非负密度 \(\rho_{0,\theta}\) 于 \((0,\tau)\)，永久 escape 初值 \(E_{0,\theta}\ge0\)，且
\[
\int_0^L u_{0,\theta}(dy)+\int_0^\tau\rho_{0,\theta}(a)\,da+E_{0,\theta}=1.
\tag{2}
\]
为了给出经典端点通量和下文逐点界面式，可先取 \(u_0\) 为远离端点的光滑密度，或有限个同样分离的 Dirac 质量；\(\rho_0\) 分段 \(C^1\)，并在需要逐点公式的时刻满足角点兼容。允许的参数导数按弱测度/负 Sobolev 空间理解。若角点不兼容，仍使用弱解和几乎处处通量，不在角点声称经典导数。

**A4（状态语义）。** age 是退出 active 后的 elapsed age；等待期间不执行 active 扩散、不被移动边界再次吸收。达到 age \(\tau\) 时，释放到当时的 \(r_\theta(t)\)。右端 escape 永久不回流。所有左达事件都计入事件数，但累计左达事件数并非概率，可能超过一。

**A5（切向范围）。** 参数导数同时作用于给定路径、初态和通量。主定理不改变 \(D,L,\tau\)。特别是 \(\partial_\theta\tau=0\)；可变 delay 需要额外项和独立合同。本稿的切向结论不是仅改变 reset 沉积位置而把真实边界速度导数偷偷固定为零。

这些假设特意弱化研究结论的覆盖，而不是修改旧 full400 profile。真实 full400 的边界由状态依赖 sigmoid 驱动、输入分段更新、八单元耦合，必须单独检查上述光滑性和闭环可解性。


## 3. 坐标变换、吸收通量与固定 FIFO

### 3.1 平移坐标的漂移

在 active 时段，物理粒子满足
\[
dX_t=\mu\,dt+\sqrt{2D}\,dW_t,\qquad
b_\theta(t)<X_t<b_\theta(t)+L.
\]
令 \(Y_t=X_t-b_\theta(t)\)。由于 \(b_\theta\) 是光滑有限变差路径，
\[
dY_t=(\mu-\dot b_\theta(t))\,dt+\sqrt{2D}\,dW_t
=\nu_\theta(t)\,dt+\sqrt{2D}\,dW_t.
\tag{3}
\]
因此速度项的符号是 **\(-\dot b\)**。这不是把边界速度加到漂移上。若边界本身含 Brownian 部分，(3) 不再是完整方程：噪声和协方差都会变化，不能用本稿替代该随机边界问题。

写物理 active 密度为 \(p(t,x)\)，相对密度为
\(u(t,y)=p(t,b(t)+y)\)。固定区间 \((0,L)\) 上有
\[
\partial_tu=D\,\partial_{yy}u-\partial_y(\nu(t)u)
+I(t)\delta_{z(t)},\qquad
u(t,0)=u(t,L)=0.
\tag{4}
\]
其中 \(I(t)\ge0\) 是实际释放速率，\(z(t)=r(t)-b(t)\)。这是非归一化 active 次概率密度；等待和 escape 质量不应再归一化进 \(u\)。

定义相对概率流
\[
j(t,y)=\nu(t)u(t,y)-D u_y(t,y).
\]
左右向外吸收率分别为
\[
F_0(t)=-j(t,0)=D u_y(t,0),\qquad
F_L(t)=j(t,L)=-D u_y(t,L).
\tag{5}
\]
非负解下 \(F_0,F_L\ge0\)。在物理坐标，移动端点的相对流是
\(J_x-\dot b\,p\)，而不是只用实验室坐标的 \(J_x=\mu p-Dp_x\)。
Dirichlet 条件使端点的 \(p\dot b\) 项为零，但它不消除 (3) 的内部漂移修正。

### 3.2 age 输运与释放

采用 elapsed age \(a\in(0,\tau)\)：
\[
\partial_t\rho+\partial_a\rho=0,\qquad
\rho(t,0)=F_0(t),\qquad I(t)=\rho(t,\tau^-).
\tag{6}
\]
特征线给出
\[
\rho(t,a)=
\begin{cases}
\rho_0(a-t),&a>t,\\
F_0(t-a),&0<a<t,
\end{cases}
\qquad
I(t)=
\begin{cases}
\rho_0(\tau-t),&0<t<\tau,\\
F_0(t-\tau),&t>\tau.
\end{cases}
\tag{7}
\]
等号处按兼容条件或弱迹解释；不是多出或少掉一拍。

若改用 remaining age \(\xi=\tau-a\)，令 \(w(t,\xi)=\rho(t,\tau-\xi)\)，则
\[
w_t-w_\xi=0,\quad w(t,\tau)=F_0(t),\quad I(t)=w(t,0^+).
\tag{8}
\]
两种写法完全等价，但不能把 (6) 的输运符号和 (8) 的端点条件混用。

### 3.3 精确质量守恒

对 (4) 在 \(y\) 上积分：
\[
\frac{d}{dt}M_A(t)=-F_0(t)-F_L(t)+I(t).
\]
对 (6) 在 age 上积分：
\[
\frac{d}{dt}M_R(t)=F_0(t)-I(t).
\]
令 \(E'(t)=F_L(t)\)，则
\[
M_A(t)+M_R(t)+E(t)=1.
\tag{9}
\]
这里没有额外 hazard 折叠，也没有在每步把 active 重新归一化。

更一般的弱式保留边界账本。对 \(\phi\in C^2([0,L])\)：
\[
\frac{d}{dt}\int_0^L u(t,y)\phi(y)\,dy
=\int_0^L u(D\phi''+\nu\phi')\,dy
-F_0\phi(0)-F_L\phi(L)+I\phi(z).
\tag{10}
\]
取 \(\phi=1\) 正好得到 active 质量式。将 endpoint flux 消去以后再说“弱质量守恒”，会遗漏永久 escape 或 refractory 流。

### 3.4 非爆炸

每次左达后，粒子至少等待 \(\tau>0\) 才能重新进入 active；reset 点按 (1) 留在内部。若 \(H_k\) 为连续左达时刻，则
\[
H_{k+1}\ge H_k+\tau.
\]
因此任意有限 \(T\) 内左达次数至多 \(1+\lfloor T/\tau\rfloor\)（这是安全的上界，不要求取等）。右达只会终止后续活动。给定光滑有限变差边界下的 killed diffusion 可逐段构造；等待时间正下界排除了无限次 reset 的有限时累积。该论证不需要假设每次 active 首达时间有正的确定下界。


## 4. 可构造的非自治更新，而不是一个 Laplace 商

### 4.1 killed evolution 的角色

令 \(K_\theta(t,s;y,x)\) 是在 \((0,L)\) 上、漂移 \(\nu_\theta(t)\)、扩散 \(D\)、两端吸收的转移密度。它是次 Markov 演化核，\(t\ge s\)，一般依赖两个日历时刻。将它作用于测度的演化写为 \(U_\theta(t,s)\)。

在给定释放 \(I\) 时，
\[
u(t)=U(t,0)u_0+
\int_0^t U(t,s)\delta_{z(s)}\,I(s)\,ds.
\tag{11}
\]
在端点正则成立的正时间范围，定义
\[
k_0(t,s;x)=D\,\partial_yK(t,s;0,x),\qquad
k_L(t,s;x)=-D\,\partial_yK(t,s;L,x).
\]
例如左吸收率满足
\[
F_0(t)=F_0^{\rm init}(t)+
\int_0^t k_0(t,s;z(s))I(s)\,ds.
\tag{12}
\]
(7) 与 (12) 是精确的 delayed nonautonomous 更新；释放位置是 \(z(s)\)，不能替成未来观察到的 \(z(t)\)。

对于本稿的时间光滑、空间常数漂移，可用一个固定区间构造解释 \(U\)。置
\[
a(t)=\frac{\nu(t)}{2D},\qquad u(t,y)=e^{a(t)y}\,w(t,y).
\]
直接微分得到
\[
w_t=Dw_{yy}-V(t,y)w+I(t)e^{-a(t)z(t)}\delta_{z(t)},\quad
V(t,y)=\frac{\nu(t)^2}{4D}+\frac{\nu'(t)y}{2D},
\tag{13}
\]
仍为零 Dirichlet 边界。由于 \(V\) 在紧时域有界，可从 Dirichlet 热演化和 bounded multiplication 的 Duhamel 级数构造解；第 \(n\) 项的算子范数由 \((\|V\|_\infty(t-s))^n/n!\) 控制。分段时间的正乘子/正热演化近似给出正性，Volterra 唯一性给出极限的唯一性。热核可写为
\[
G(t;y,x)=\frac2L\sum_{k\ge1}e^{-D(k\pi/L)^2t}
\sin(k\pi y/L)\sin(k\pi x/L).
\]
这给出内核存在的标准线性抛物型构造；本稿的新增 FIFO 推论并不要求求出 \(K\) 的闭式。

下文用到的端点迹/参数导数，是该线性 Dirichlet 演化的正时间正则性。严格使用它们时，初始源和 reset 源均需满足 (1) 的统一端点分离，或另行证明初始边界奇性可积。分离情况下，短时边界导数的高斯衰减克服其时间幂奇性；例如可用形如
\(C(t-s)^{-m}\exp[-d^2/(C(t-s))]\)
的可积界支配端点 kernel 及所需有限阶参数/源点导数。该性质也能从热核镜像式和 (13) 的 Duhamel 展开得到。若放弃分离/兼容假设，不能沿用这里的经典 flux 和逐点界面结论；必须重新指定弱迹空间。

### 4.2 method of steps 的唯一性与正性

在 \(0<t<\tau\)，释放 \(I(t)=\rho_0(\tau-t)\) 已知，(11) 唯一决定 active 解，再由其吸收率决定新 age。若解已确定至 \(k\tau\)，则在下一段
\([k\tau,(k+1)\tau]\) 上 \(I(t)=F_0(t-\tau)\) 只依赖此前已确定的一段，故 (11) 再次唯一决定新解。有限 \(T\) 只需有限次该构造。

每步的初态、释放和 killed kernel 非负，故 \(u,\rho,E\) 非负；(9) 排除总质量增长。两组同初态解在第一段相同，再按步归纳处处相同。这证明给定路径下的 FIFO 耦合可解/唯一性，不依赖把非线性 full400 闭环假设成收缩。

### 4.3 为什么冻结 Laplace 公式不能照搬

只有当相对漂移 \(\nu\) 和相对 reset \(z\) 为常数、每个周期使用同一首达 law 时，才存在按时间差卷积的 renewal kernel，才能使用旧
\[
S(s)=\frac{H_0(s;z,\nu)}{1-e^{-s\tau}H_0(s;z,\nu)}
\]
形式。这里的 \(H_0\) 是未条件化左达 Laplace 变换；右达永久 escape 仍在 law 内。

一般移动 \(b,r\) 下，\(K(t,s)\) 与 \(z(s)\) 依赖日历时间，(12) 不是平移不变卷积。把每一时刻的 \(b(t),\nu(t)\) 代进冻结商，只能定义一个局部特征或近似，不能宣称得到精确的非自治 renewal 后验。当前 Rust 的 phase 读出正是一个指定的 current-boundary 特征公式；它并未计算 (11)–(12) 的未来条件 law。

一个可严格回到旧问题的子例是
\(b(t)=b_0+vt,\ r(t)=r_0+vt\)。此时 \(\nu=\mu-v\)、\(z=r_0-b_0\) 固定。这是新移动物理 reset profile 的检验例；原代码只接受固定物理 \(r=1/5\)，所以不能声称原 API 已执行该子例。


## 5. 参数切向：移动 Dirac 的导数不能遗漏

### 5.1 固定参考区间中的切向方程

在参考参数处，记
\[
\beta=\partial_\theta b,\quad
\chi=\partial_\theta r,\quad
\zeta=\partial_\theta z=\chi-\beta,\quad
\nu_1=\partial_\theta\nu=-\dot\beta,
\]
以及
\[
v=\partial_\theta u,\quad k=\partial_\theta\rho,\quad
\gamma=\partial_\theta I,\quad e=\partial_\theta E.
\]
对 (4) 作分布微分，得到
\[
\boxed{\quad
v_t=Dv_{yy}-\partial_y(\nu v)-\partial_y(\nu_1u)
+\gamma\,\delta_z-I\zeta\,\delta'_z .
\quad}
\tag{14}
\]
这里 \(\delta'_z\) 表示对空间 \(y\) 的导数，所以
\(\langle\delta'_z,\phi\rangle=-\phi'(z)\)。
因此移动位置项的**弱作用**为 \(+I\zeta\phi'(z)\)。若把该项写为 \(+I\zeta\delta'_z\)，符号就错了。

固定区间的端点条件为
\[
v(t,0)=v(t,L)=0.
\tag{15}
\]
这不是实验室坐标下的 shape derivative 边界条件。若
\(p_1(t,x)=\partial_\theta p_\theta(t,x)\) 在固定物理 \(x\) 处微分，则
\[
v(t,y)=p_1(t,b(t)+y)+\beta(t)p_x(t,b(t)+y),
\]
从而在两端有
\[
p_1(t,b(t))=-\beta(t)p_x(t,b(t)),\qquad
p_1(t,b(t)+L)=-\beta(t)p_x(t,b(t)+L).
\tag{16}
\]
忽略坐标导数会把零 Dirichlet 条件错误地同时施加给 \(v\) 与 \(p_1\)。

固定物理 \(\mu\) 才给出 \(\nu_1=-\dot\beta\)。若未来允许
\(\mu_\theta(t,x)\)，在相对坐标应再出现
\(\partial_\theta\mu+\partial_x\mu\,\beta\)；若改变 \(D\)，还需 \(D_1u_{yy}\) 和通量导数。它们不在当前 profile 内。

### 5.2 合法的弱空间与可微性

可取明确空间
\[
X=(H_0^2(0,L))'.
\]
一维 Sobolev 嵌入使 \(H^2\) 的函数和一阶导数连续，因而内部
\(\delta_z,\delta'_z\in X\)。更一般地，\((H_0^s)'\) 的 \(s>3/2\) 足以容纳 \(\delta'_z\)。统一分离 (1) 使这些评价泛函及其在紧 reset 集上的范数控制一致。用于质量的常数测试函数不属于 \(H_0^2\)，所以质量结论另外使用有端点通量的 (10)，不从零迹测试空间偷推出。

映射 \(z\mapsto\delta_z\) 在 \(X\) 中可微：
\[
\frac{\delta_{z+\varepsilon\zeta}-\delta_z}{\varepsilon}
\longrightarrow-\zeta\delta'_z.
\tag{17}
\]
证明只需对单位 \(H^2\) 测试函数写
\[
\frac{\phi(z+\varepsilon\zeta)-\phi(z)}{\varepsilon}
-\zeta\phi'(z)
=\zeta\int_0^1[\phi'(z+t\varepsilon\zeta)-\phi'(z)]\,dt.
\]
一维 \(H^2\) 嵌入给右侧一致趋零。这里不是总变差可微性：不同点的两个 Dirac 的总变差距离不随间距趋零。

在 A1–A3 的兼容/分离范围，将 (11) 的差商写出，利用 (17)、线性 Dirichlet 演化对光滑系数的 Duhamel 差商及端点可积界，可在每个有限 delay 区间传递极限。首先 \(0<t<\tau\) 的 \(\gamma\) 由初始 age 切向给定；随后每段的 \(\gamma(t)\) 由已确定的上一段通量切向给定。于是 (14)–(15) 和下节 age 方程有唯一的分布切向解。该论证的结论是弱空间可微性和正时间、远离 reset 的经典正则性，**不是**全区间 \(H^1\) 可微性。

若初始 active 是 \(\delta_{z_\theta(0)}\)，初始切向就是
\(-\zeta(0)\delta'_{z(0)}\)，不是零；若初态来自固定实验室密度，还需与 (16) 一致的平移导数。真实 learned initial adapter 的参数切向也必须完整提供，不能用本稿一个 Dirac 初态替代。

### 5.3 age、flux 和总质量的切向

由于 \(\tau\) 固定，
\[
k_t+k_a=0,\qquad
k(t,0)=F_0^1(t),\qquad
\gamma(t)=k(t,\tau^-),\qquad
e'(t)=F_L^1(t),
\tag{18}
\]
其中在端点正则范围
\[
F_0^1=Dv_y(t,0),\qquad F_L^1=-Dv_y(t,L).
\]
特别地，\(t>\tau\) 时 \(\gamma(t)=F_0^1(t-\tau)\)。
如果 \(\tau\) 也有参数导数，则在光滑区至少增加
\(-\tau_\theta F_0'(t-\tau)\)，并涉及初始分段切换和 age 域变化；不能仅把 \(N\) 改一下而沿用 (18)。

切向的完整弱式为
\[
\begin{aligned}
\frac{d}{dt}\int v\phi
={}&\int v(D\phi''+\nu\phi')+\int u\nu_1\phi'
-F_0^1\phi(0)-F_L^1\phi(L)\\
&+\gamma\phi(z)+I\zeta\phi'(z).
\end{aligned}
\tag{19}
\]
取 \(\phi=1\)，并合并 age 与 escape，得到
\[
\frac{d}{dt}\left(\int v+\int k+e\right)=0.
\tag{20}
\]
若初始总质量恒为一，其参数导数为零，则整个时域总切向质量恒为零。移动源导数不创造净质量；它改变空间矩。


## 6. reset 界面：切向一般有跳跃

以下逐点式在 \(I,z\) 光滑、正时间且源点两侧的经典正则成立处使用；在角点或非光滑通量时回到 (14)、(19)。约定
\([f]=f(z(t)+)-f(z(t)-)\)。

primal 方程中的空间 \(\delta'\) 系数要求
\[
[u]=0,
\]
而 \(\delta\) 系数给
\[
D[u_y]=-I.
\tag{21}
\]
因此 \(u\) 连续，但有源造成斜率跳跃。参数微分时，连续性必须在移动界面取导数：
\[
[v]+\zeta[u_y]=0
\quad\Longrightarrow\quad
\boxed{[v]=\frac{I\zeta}{D}.}
\tag{22}
\]

这也可直接从 (14) 复核。对跨越 \(z(t)\) 的分段光滑 \(v\)，
\(v_t\) 的奇异项为 \(-z'[v]\delta_z\)，
\(Dv_{yy}-\nu v_y\) 的奇异项为
\(D[v]\delta'_z+(D[v_y]-\nu[v])\delta_z\)。
原 \(u\) 连续，故 \(-\partial_y(\nu_1u)\) 不产生额外 Dirac。
比较两边系数得到
\[
D[v]-I\zeta=0,\qquad
\boxed{D[v_y]+(z'-\nu)[v]=-\gamma.}
\tag{23}
\]
这与 (22) 一致，含实际 reset 界面速度 \(z'\)，不是只有物理边界速度。

只要 \(I\zeta\ne0\)，切向 \(v\) 就有跳跃，因而不能属于整个 \((0,L)\) 上的 \(H^1\)。直接在一个假设全局光滑的 tangent PDE 上做高阶误差估计，会漏掉 \(\delta'\) 和 (22)。但是 reset 统一离端点，故这不阻止在端点邻域定义 \(v_y(0),v_y(L)\)；端点正则和初值兼容仍需独立满足。

若漂移或扩散在空间上另有跳跃，或者 \(D\) 也有参数变化，(21)–(23) 要重新推导，不能直接复用。本稿的独立窄审确认的是这里固定 \(D\)、连续空间漂移、内部单源的分布符号，不是任意材料界面的通量定理。

## 7. 三种 reset 语义不能互换

### 7.1 本稿选择：release-time physical reset

在时刻 \(t\) 重新激活的所有质量注入
\[
r(t)\quad\text{或相对位置}\quad z_R(t)=r(t)-b(t).
\tag{24}
\]
(7) 仍只是计量何时释放；等待者不需要记住入队时的 reset 位置。当前 Rust 的固定 \(r=1/5\) 与 \(\texttt{deposit}(b_{n+1})\) 正好属于它的固定物理 reset 子例。

### 7.2 另一种 profile：entry-time absolute reset

若规则是“记住左达时刻的绝对 reset 位置，等待后再投放”，则在 \(t>\tau\)：
\[
z_H(t)=r(t-\tau)-b(t).
\tag{25}
\]
这与 (24) 是不同的物理 law。再把入队时的相对间距也冻结，则会使用
\(r(t-\tau)-b(t-\tau)\)；它又是第三种规则，通常不是 (25)。

取 \(r(t)=r_0+kt\)、\(k\ne0\)。在比较同一个指定释放速率 \(I(t)\) 的那一刻，
两种注入位置差为 \(k\tau\)。对线性测试函数 \(\phi(y)=y\)，源项差精确为
\[
I(t)\bigl[z_R(t)-z_H(t)\bigr]=I(t)k\tau.
\tag{26}
\]
这已经证明两个算子不相同，无需跑一个模型。完整闭环中的 \(I_R,I_H\) 以后也可能不同；(26) 是同源局部算子反例，不冒称整个解的差始终等于该值。

若 entry-time reset 还由该粒子的历史、事件标记或隐藏状态决定，scalar age 密度一般不足以保留信息，需要 age–mark 联合状态及其合法可见性合同。不能把这种标记从隐藏标签偷传给控制器。对于预先给定、只依时刻的 \(r(t)\)，(25) 可按日历时间延迟取值，但仍是新 profile，必须保留独立参数切向。

## 8. 离散队列与新帧沉积：能连接的精确部分

令 \(t_n=nh\)。对一个 cell，以 \(a_n\) 表示 active 质量向量、\(q_{n,k}\) 表示 remaining-age 队列，\(E_n\) 为 escape。将旧代码的一拍写为
\[
\begin{aligned}
b_{n+1}&=b_n+h v_n,\qquad \nu_n=\mu-v_n,\\
a_{n+1}&=P_h(\nu_n)a_n+q_{n,0}\,w_\delta(z_{n+1}),\\
q_{n+1,N-1}&=h k_\partial\,a_{n,0},\\
q_{n+1,k}&=q_{n,k+1}\quad(0\le k<N-1),\\
E_{n+1}&=E_n+h k_\partial\,a_{n,J-1},
\end{aligned}
\tag{27}
\]
其中 \(k_\partial=2D/\delta^2\)。原 profile 中
\(z_{n+1}=1/5-b_{n+1}\)；拟新增移动 reset 才改为
\(r(t_{n+1})-b_{n+1}\)。\(P_h\) 是 active 的 substochastic 列质量矩阵，端点流失已另记，不能用内部 stencil 延伸到边界来替换它。

把 \(n\to n+1\) 的新左达质量时间记为 \(t_{n+1}\)，它此时进入 index \(N-1\)，到 \(t_{n+1+N}\) 才释放，严格等待
\[
Nh=\tau.
\tag{28}
\]
在 \(t_n\) 保存的 index \(k\) 质量将于 \(t_n+(k+1)h\) 释放。若同时把入队时间错记为 \(t_n\)，就会人为制造 \(N+1\) 拍；若把新队尾当成本拍已移动过，又会少一拍。原代码两者都没有做。

原 phase readout 另使用 \((k+\tfrac12)h\) 的 cell-center 等待折现。它是明示的读出权重，不是 (28) 中队列原子的精确未来释放时刻。读出与物理队列时钟必须分开报告。

在实数算术、rate/stay 非负且 B3 完整支持时，(27) 每列质量为一。相应的参数切向是
\[
\begin{aligned}
\dot a_{n+1}
={}&P_h\dot a_n+(\partial_\nu P_h)a_n\,\dot\nu_n\\
&+\dot q_{n,0}w_\delta(z_{n+1})
+q_{n,0}\,\partial_z w_\delta(z_{n+1})\,\dot z_{n+1},\\
\dot b_{n+1}&=\dot b_n+h\dot v_n,\quad
\dot\nu_n=-\dot v_n,\quad
\dot z_{n+1}=\dot r(t_{n+1})-\dot b_{n+1}.
\end{aligned}
\tag{29}
\]
这里点号表示参数导数，仅在 (29) 使用；它不替代前文时间导数符号。队列和 escape 的切向直接取 (27) 的线性导数。B3 分片三次但整体 \(C^2\)，所以结点处一阶位置导数合法；四权重导数和为零，移动沉积项净质量为零。

原 Rust 在浮点求和后归一化沉积权重。上述恒等式与离散 Jacobian 是实数模型结论，不声称 IEEE 运算、rounding、类型转换具有相同的经典导数，也没有把最后输出的 token/像素取整拿来微分。


## 9. 细化、稳定性与尚未证明的部分

### 9.1 保持物理 FIFO，而不是保持数组长度

旧冻结资格的正确细化族为
\[
J_r=40r,\quad \delta_r=\frac1{20r},\quad
h_r=\frac1{80r^2}=5\delta_r^2,\quad N_r=8r^2.
\tag{30}
\]
所以 \(N_rh_r=1/10\)。状态维数随 \(r\) 为
\(8(1+40r+8r^2+1)\)，在 \(r=1,2,4,8\) 为
400、912、2320、6672。固定“400”同时令 \(r\to\infty\) 没有这样的物理含义。

若错误地固定 \(N=8\)，则等待 \(\tau_r=1/(10r^2)\to0\)。在固定系数子例中，它趋向零 refractory 时间的 renewal law，旧资格已专门保留该错误极限。移动边界下也不能把这个队列叫固定物理 \(\tau\)。若 \(\tau/h\) 不为整数，必须另定 fractional-delay 插值/队列 profile 和误差，不能隐式取整。

### 9.2 可立即证明的离散稳定性

给定同一 admissible 速度/reset 序列、同一网格，在实数算术下，把 (27) 的 active、age、escape 合成 \(T_n\)。若 rates/stay 非负且沉积权重非负、和为一，则每个 \(T_n\) 为列随机矩阵。故
\[
\|T_n x\|_1\le\|x\|_1,\qquad
\|T_{m-1}\cdots T_0x\|_1\le\|x\|_1.
\tag{31}
\]
同一离散空间上的残差误差满足
\(\|e_m\|_1\le\|e_0\|_1+\sum_{n<m}\|r_n\|_1\)。
这证明时变离散算子的正性、质量和同网格稳定性；它不自行给出连续解投影的残差阶。

B3 的完整支持还给出一致的弱源逼近。对固定光滑测试函数 \(\phi\)，
\[
\sum_jw_j(z)\phi(y_j)
=\phi(z)+\frac{\delta^2}{6}\phi''(z)+o(\delta^2),
\]
\[
\sum_jw'_j(z)\phi(y_j)
=\phi'(z)+\frac{\delta^2}{6}\phi'''(z)+o(\delta^2).
\tag{32}
\]
第二式要求至少统一的 \(C^3\) 正则/连续性，证明使用
\(\sum w'=0,\ \sum w'(y_j-z)=1,\ \sum w'(y_j-z)^2=0,\ 
\sum w'(y_j-z)^3=\delta^2\)。
其位置在固定内部紧集，禁止截断后再声称原矩恒等式仍然成立。(32) 是测试函数层面的源/源导数结论，不是完整 PDE 解的误差证书。

### 9.3 不从冻结端点证明跳到非自治全系统收敛

原冻结证明用特征根、两端 gamma 系数和 stationary resolvent 处理 cell-centered endpoint kill 的非一致生成元残差。现在系数随时间变，不能把那个两个常数系数的逆矩阵当成时变演化算子的误差界。

要证明移动 profile 的某一统一收敛阶，还需明确：

- 连续解及其初始/源界面奇性的可用正则，尤其 (22) 的切向跳跃；
- 连续解到网格质量的投影与端点局部残差，不能仅写内部二阶 stencil；
- 时间近似、延迟采样和新帧源的联合一致性；
- 在随 \(r\) 扩张的 age 空间内，误差传播和参数切向的统一稳定性；
- 初始 learned full-law、分段控制切换时刻及长期费用函数的边界兼容；
- 若 \(b\) 由同一个 law 反馈产生，需闭环存在/唯一性和线性化的稳定性，而不只是外生 \(b\) 的结果。

(31) 与 (32) 是可用的局部部件；本稿不把它们拼接成尚未证明的全局二阶定理。有限网格的精确质量/正性也不等于浮点逐字恒等。

## 10. 与 full400 的可连接接口及未覆盖合同

可安全连接的是：同一个 active–age–escape carry 的平移坐标解释、\(\mu-v\) 的漂移符号、左入 FIFO/右永久 escape、固定物理 \(\tau\)、释放时新帧 B3、完整切向源和可见输入约束。

当前原生执行层还实际保证：

- BoundaryCursor 初始化一次，持有完整 400 carry；每个 tick 调用真实 \(\texttt{model.step}\)；推进段成功后才提交 carry，失败实际调用账本另记。
- A/B driver 每段运行真实 16 ticks；静态或 sampled/greedy 只控制执行多少段，不改变 \(h\)、\(\tau\)。
- 最终 head 消费 carry 一次；其 softmax、sigmoid、像素量化、随机 token 与本稿连续扩散 PDE 是不同层。
- cap38 的原 actor、cap39 的 Prepared400 caller-declared tests，以及后续 cap40 HIA 费用合同必须分别保留；本稿没有给它们新的费用折扣或硬件性能结论。

当前边界由八单元状态依赖驱动形成：
\[
\dot b_i\ \text{的离散候选}
=\mathrm{RELAXATION}\,[\mathrm{target}_i(S,\mathrm{input})-b_i].
\]
其中 phase 观察和跨单元边界信号都取旧状态，target 经 sigmoid。把它放到连续模型时，至少要证明该非线性/延迟系统的适定性、所用可见信号的 provenance、输入正则与参数线性化。真实输入分段变化时，边界速度可跳，通常只能分段应用本稿的光滑推导并在切换时传递同一状态。边界若本身跳跃，则质量被移动边界扫过的处理又需新合同；本稿没有允许这种跳跃。

因此近期最小新实现应是**独立的 prescribed smooth-path reference profile**，显式接受 \(b(t),r(t)\) 及其切向、保留原 native profile。先通过减化子例/质量/FIFO/弱切向资格，再审一个与真实闭环相同的控制 law。无需也不应把旧冻结 Laplace 结果重新运行来替代这一步。


### 10.1 可以直接继承的边界不变量，以及仍欠缺的闭环定理

若拟议的连续闭环保持原形式
\[
b_i'(t)=\kappa\{\ell+s\,\sigma(g_i(t))-b_i(t)\},
\quad \ell=\mathrm{LOW},\ s=\mathrm{SPAN},\ \kappa>0,
\tag{33}
\]
且 \(g_i\) 有限，则 target 落在 \([\ell,\ell+s]\)。对任何已存在的解，变分常数公式给出
\[
b_i(t)=e^{-\kappa t}b_i(0)
+\int_0^t\kappa e^{-\kappa(t-r)}
[\ell+s\sigma(g_i(r))]\,dr.
\]
它是该区间内值的凸组合，所以边界区间不变、\(|b_i'|\le\kappa s\)。这是真正可从原 sigmoid/relaxation 结构继承的条件不变量，不需要知道 \(g_i\) 是否由 hidden state 给出。可见性仍须由输入合同另证；不变量本身不证明闭环解存在。

在 \(\ell,s,\kappa\) 固定时，若整个闭环对参数可微，其必要线性化是
\[
\beta_i'=\kappa\{s\sigma'(g_i)\,g_i^{(1)}-\beta_i\}.
\tag{34}
\]
其中 \(g_i^{(1)}\) 必须包括参数化权重/增益、输入控制、所有相邻边界以及 phase 观察的链式导数。举例，若一个可见内部特征为
\[
m_i=\int u_i f(y,b_i)\,dy+
\int\rho_i g(a,b_i)\,da+E_i h(b_i),
\]
则其导数含
\[
m_i^{(1)}
=\int v_i f+\beta_i\int u_i f_b
+\int k_i g+\beta_i\int\rho_i g_b
+e_i h+\beta_iE_i h_b.
\tag{35}
\]
不能只微分当前边界读出，而丢掉完整 active/age carry；也不能把 moving-reset 的 \(-I\zeta\delta'\) 从这些内部特征的导数中删去。真实 finite-grid 源中的 phase 有显式 b 依赖的幅度/reset-value 系数，因此 (35) 的显式 b 项确有对应对象。

(33)–(35) 给出接线目标和必要条件。要把它提升为八单元闭环定理，还须在选定状态拓扑证明 \(g_i\) 的局部 Lipschitz/可微性、parabolic–delay–ODE 联立适定性与 uniform tangent 稳定性。若观测或控制有离散切换，需分段/方向导数合同；本稿没有以 \(\sigma\) 光滑为由省略这些步骤。

## 11. 阅读和推导覆盖

本稿实际全文读取 10 件固定 Git 源/合同，包括原 law_step、独立 frozen column-mass/FIFO 实现、B3、连续参考、冻结协议、continuous-allocation admissibility、三件 native owner/route 接口。它们的独立 Git blob 和原 UTF-8 字节身份保存在 SOURCE_BINDINGS.json。对来源的解释没有修改原件。

另一代理仅对 (14)、(21)–(23) 及弱空间符号做了纯手推窄核，确认固定 \(D\)、空间连续漂移、内部 reset 下符号一致；它未阅读本稿全文，也没有给本稿的非自治演化或未来资格背书。该范围明确保留。

本交付只有数学证明、源语义审计与下一资格设计。新 moving-profile 模型调用、数值求解、原生 build/test、HIA、云资源、Git ref 更新均为零。
