# 归一化通量算子的动态实现与有界反馈适定性

日期：2026-12-04（America/New_York）。本附录依据根代理消息给出的完整参数和定义推导；独立审查者没有读取实际 normalized_flux/PROTOCOL.md。没有追加实验或改写既有数值。执行环境恢复后，本文件由已交付的三部分推导整理落盘；它不是此前冻结的 GPU 验收文件。

## 1. 模型契约与完整状态

固定
\[
M=1.3,\quad D=0.004,\quad h=0.05,\qquad
\kappa=0.25\delta_{0.15}+0.5\delta_{0.4}+0.25\delta_{0.65}.
\]

由价格算子形成固定空间函数
\[
H(x)=x+0.1A(x)+0.6\frac{L(x)^2}{L(x)^2+0.03^2},
\quad g_A(x)=\frac{A(x)}{1+A(x)},\quad
g_B(x)=\frac{L(x)^2}{L(x)^2+0.03^2}.
\]

理论采用真实 \(A\ge0\)，所以两个 reward 均属于 \([0,1]\)。数值负尾的记录和微裁剪须遵循另外的数值合同；实际构核是否裁剪不能在理论中暗改。无量纲输入 \(u(t)\) 对应物理 drive
\[
I(t)=0.48-\frac DM u(t).
\]
以下推导固定 \(H,D,M,h,\kappa,g_A,g_B\)。训练这些对象时须加入相应参数导数。

完整内部状态是 active density \(p(t,x)\)，\(x\in(0,M)\)，和 refractory age density \(a(t,s)\)，\(s\in(0,h)\)。定义 \(J=(I-H)p-D\partial_xp\)，守恒前向系统为
\[
\begin{aligned}
\partial_tp&=-\partial_xJ+\kappa(x)r(t),&
p(t,0)&=0,&J(t,M)&=0,\\
\lambda(t)&=-J(t,0)=D\partial_xp(t,0),\\
\partial_ta+\partial_sa&=0,&
a(t,0)&=\lambda(t),&r(t)&=a(t,h-).
\end{aligned}
\]

离散 reset 源按弱形式理解。\(\lambda\) 是有正则性时的 firing flux，\(r\) 是解除 refractory 后的 release rate。初态满足 \(p_0,a_0\ge0\) 和
\[
\int_0^Mp_0(x)\,dx+\int_0^ha_0(s)\,ds=1.
\]
经典解另需边界兼容条件；内部 Dirac 初态可采用弱解解释，吸收边界上的初始质量须有显式初始 spike 约定。

age 特征线给出
\[
a(t,s)=
\begin{cases}
\lambda(t-s),&s\le t,\\
a_0(s-t),&s>t.
\end{cases}
\]
因此 \(0<t<h\) 时 \(r(t)=a_0(h-t)\)，\(t>h\) 时 \(r(t)=\lambda(t-h)\)。若使用 past-history 表述，须满足 \(a_0(s)=\lambda_{\rm history}(-s)\)。已有 refractory mass 时，将负时刻 \(\lambda\) 全设为零会丢失 release。

## 2. 守恒、输出与真实 spike

积分两条前向方程，
\[
\frac d{dt}\int p=-\lambda+r,\qquad
\frac d{dt}\int a=\lambda-r.
\]
总质量保持为 1。数值方法还须保持非负性；总和为 1 本身不充分。

传给后续单元的有界输出为
\[
z(t)=\int_0^ha(t,s)\,ds,\qquad
y_j(t)=\int_0^Mg_j(x)p(t,x)\,dx,\quad j\in\{A,B\}.
\]
合法状态有 \(0\le z,y_j\le1\) 与 \(z+y_j\le1\)，三者之和不必等于 1。

**动态过程中通常 \(\lambda(t)\ne z(t)/h\)。** 对 \(t\ge h\)，
\[
z(t)=\int_{t-h}^t\lambda(v)\,dv.
\]
对 \(0<t<h\)，
\[
z(t)=\int_0^t\lambda(v)\,dv+\int_0^{h-t}a_0(s)\,ds.
\]
\(z/h\) 是窗口平均 firing rate；只有 stationary 状态才等于瞬时 \(\lambda\)。

单条轨迹仍是带事件的 hybrid process：反射扩散触及 0 时计数 \(N\) 增加 1，进入 refractory，经过确定的 \(h\) 后按 \(\kappa\) 抽取 reset 位置。\(N_t\) 仍为整数值阶梯过程。固定 \(h\) 给出有限时间新增事件数的上界，例如 \(N_T\le1+\lfloor T/h\rfloor\)；它不单独给出群体瞬时通量上界，也不能单凭这个计数界排除一次宏观同步。

在相应绝对连续性成立时，\(\lambda=d\mathbb E[N]/dt\)。它不是无条件的、给定完整膜电位历史后的 Poisson 强度。按 \(\lambda\) 重新生成独立 Poisson spikes 一般会改变 refractory、ISI 和相关结构。

三个输出不是完整动态状态。例如同一 \(p\) 和同一 refractory 总质量，age density 分别集中在较年轻和较接近 \(h\) 的小区间，当前 \(z,y_A,y_B\) 完全相同，但近期 release 不同。保留真实时域响应需要内部 age/history 和 active law，或指定范围内有证明的低维近似。

## 3. 固定输入下的 stationary 正核等价

令 \(I\) 固定，定义
\[
\Psi_I(x)=\frac1D\int_0^x[I-H(v)]\,dv.
\]
对有界非负 reward \(g\)，
\[
T_g(r)=\mathbb E_r\int_0^{\tau_0}g(X_t)\,dt
\]
满足
\[
DT_g''+(I-H)T_g'=-g,\qquad T_g(0)=0,\quad T_g'(M)=0.
\]
积分因子给出
\[
T_g(r)=\frac1D\int_0^r\int_x^M
g(y)\exp[\Psi_I(y)-\Psi_I(x)]\,dy\,dx.
\]
\(g=1\) 给 mean first-passage time。对 reset law 加权，
\[
\tau=\sum_kw_kT_1(r_k),\qquad R_j=\sum_kw_kT_{g_j}(r_k).
\]
代入 \(I(u)=0.48-Du/M\)，
\[
\exp[\Psi_I(y)-\Psi_I(x)]
=\exp\!\left(\frac{0.48(y-x)-\int_x^yH(v)\,dv}{D}\right)e^{-uq},
\qquad q=\frac{y-x}{M}\in[0,1].
\]
这产生消息定义的正指数倾斜核。将 reward 积分分组为固定 inner averages 不改变精确积分；实际求积仍有离散误差。添加权重 \(h\)、\(q=0\)、feature \((1,0,0)\) 的 refractory 原子后，分母恰为 \(h+\tau\)。

前向侧也可验证。设 \(K_{\rm tail}(x)=\kappa([x,M])\)，单周期 killed occupation density 为
\[
m_\kappa(x)=\frac1D e^{\Psi_I(x)}
\int_0^x e^{-\Psi_I(v)}K_{\rm tail}(v)\,dv.
\]
它满足 \(L_I^*m_\kappa=-\kappa\) 及吸收/反射边界，且
\[
\int m_\kappa=\tau,\qquad \int g_jm_\kappa=R_j.
\]
stationary 解为
\[
\rho^*=\frac1{h+\tau},\qquad p^*=\rho^*m_\kappa,\qquad a^*(s)=\rho^*.
\]
所以
\[
z^*=\frac h{h+\tau},\qquad
y_j^*=\frac{R_j}{h+\tau},\qquad
\lambda^*=\rho^*=\frac{z^*}{h}.
\]
这是 renewal-reward 与 Green occupation 的等价描述，不是新的通用 renewal 定理。有限区间、\(D>0\)、有限固定 drift 和内部 reset 下首达均值有限；相应再生过程可在通常的非格点与初态条件下趋于此 stationary law。

## 4. 输入 step 与静态代入

有限 input step 没有向前向方程加入时间 Dirac 外力。对有 \(L^1\) 密度、没有恰在该时刻释放的初始 age 原子的状态，\(p,a\) 在 \(L^1\) 中连续，因此固定有界 reward 和 occupancy 输出连续。若初态是旧 stationary law，step 后瞬时仍为 \(F(u_-)\)，静态替换却立刻给 \(F(u_+)\)。

这个差别可严格证出：正核中 \(q>0\) 的部分有正质量，故
\[
\tau'(u)=-\int q e^{-uq}\,d\mu(q)<0,\qquad
(z^*)'(u)=-\frac{h\tau'(u)}{(h+\tau(u))^2}>0.
\]
任意非零有限 input step 都改变 stationary \(z^*\)，真实连续密度状态却不会瞬间跳到新平衡。

必须保留以下限定：

- 初始 age 原子在确定时刻释放，可以令 mode occupancy/reward 跳跃，这是同步初始质量的传播。
- \(L^1\) 状态连续本身不能推出 \(\partial_xp(t,0)\) 连续。声称 \(\lambda\) 连续，须有兼容数据、系数与局部抛物正则性，足以使吸收边界附近 \(p\) 对时间连续进入 \(C^1\)。
- 反射边界的 Robin 条件系数随 \(I\) 改变，状态连续不等于所有空间导数连续。
- 有限网格的 killing rate 若依赖输入，离散 flux \(k(I)^\top m\) 可能在 input step 有小跳跃；此类 flux 离散效应须检查收敛。

instantaneous stationary 层可以作为独立静态 activation；作为慢输入近似则须额外控制真实动态松弛。

## 5. 有界期望反馈的条件适定性

考虑有限个单元 \(i=1,\ldots,N\)。每个单元有固定 \(D_i>0,M_i>0,h_i>0\)、内部 reset probability law \(\kappa_i\)，以及 \([0,M_i]\) 上有界 Lipschitz 的 \(H_i\)。完整初始 active/refractory law 给定；reset 标记、未来 Brownian driver 与初态按既定独立构造。吸收边界初始质量须有显式事件约定。

三个固定状态函数 \(f_{i,c}\in[0,1]\) 分别为 refractory 指示、active \(g_A\)、active \(g_B\)。令
\[
m_{i,c}(t)=\mathbb E[f_{i,c}(X_i(t))],
\]
\[
u_i(t)=b_i(t)+\sum_{j,c}W_{i,jc}m_{j,c}(t),\qquad
I_i(t)=I_{0,i}-\beta_i u_i(t),\quad \beta_i=\frac{D_i}{M_i}.
\]
\(W\) 为有限实矩阵，外驱 \(b_i\) 在每个有限时间区间有界可测。反馈进入普通 \(dt\) drift，没有使用 instantaneous \(\lambda\) 或 \(dN/dL\) 奇异反馈。

**命题。** 此合同在任意有限时域存在唯一的自洽 expectation trajectory（按 a.e. 识别），并唯一确定相应单元的边缘 path laws。连续密度、连续 reward 轨迹、连续 firing flux 分别需要额外正则性；本命题是 law-level 结论。

**证明。** 在长度 \(\Delta\) 的区间上，对候选
\[
m\in L^\infty([0,\Delta];[0,1]^{3N})
\]
形成确定性输入 \(I_i^m\)。给定输入，先解上端反射、下端吸收扩散，再接确定 age 段与 reset。Lipschitz \(H_i\) 与 \(D_i>0\) 保证 active 段的通常路径构造；\(h_i>0\) 保证有限时域只有有限个再生段。记其 path law 为 \(P_i^m\)，取 expectation 得自映射 \(\mathcal F(m)\)。

比较从同一完整初态出发的 \(m,n\)。令 \(\delta I_i=I_i^m-I_i^n\)。对整个区间的 Brownian driver 做确定性漂移变换
\[
\theta_i(t)=\frac{\delta I_i(t)}{\sqrt{2D_i}},
\]
包括 refractory 时没有被状态使用的 Brownian 增量。该变换不改变独立初态和 reset 标记的 law；bounded \(\theta\) 保证指数鞅条件。对 hybrid 路径用 data processing，
\[
\mathrm{KL}(P_i^m\|P_i^n)
\le \frac1{4D_i}\int_0^\Delta|\delta I_i(t)|^2dt.
\]
这里只使用上界，没有把一般 hybrid path KL 写成带 active indicator 的等式。

令 \(g_i=\beta_i\sum_{j,c}|W_{i,jc}|\)，则
\(|\delta I_i|\le g_i\|m-n\|_\infty\)。
采用 \(\mathrm{TV}(P,Q)=\sup_A|P(A)-Q(A)|\) 的约定，由 Pinsker 与 \(0\le f\le1\)，
\[
|\mathbb E_Pf-\mathbb E_Qf|
\le\mathrm{TV}(P,Q)\le\sqrt{\mathrm{KL}(P\|Q)/2}.
\]
因此
\[
\|\mathcal F(m)-\mathcal F(n)\|_\infty
\le\kappa_\Delta\|m-n\|_\infty,
\]
\[
\kappa_\Delta
=\sqrt\Delta\max_i\frac{g_i}{\sqrt{8D_i}}
=\sqrt\Delta\max_i\left[
\frac{\sqrt{D_i}}{\sqrt8\,M_i}\sum_{j,c}|W_{i,jc}|
\right].
\]
取 \(\Delta\) 使 \(\kappa_\Delta<1\)。上述闭的 \(L^\infty\) 值域完备，\(\mathcal F\) 各坐标仍在 \([0,1]\)，Banach fixed-point 给唯一短时间解。以区间末端完整 active/age law 作为下一段共同初态；常数不依赖这份初态。有限次拼接覆盖任意固定 \(T\)。证毕。

Brownian 变换、relative entropy、Pinsker 和 fixed-point 都是标准工具。本附录把条件与常数落实到当前合同，不声称提出新的普遍随机过程定理。

该命题允许任意有限 \(W\)，因为总能缩短 \(\Delta\)。它不说明大 \(W\) 下训练条件良好，不保证所有初态趋于同一 equilibrium，也不排除多个 stationary fixed points。若 \(D,h,\kappa\)、边界或 reward 随候选 \(m\) 改变，Brownian-only 变换及收缩式须重推。common noise、有限网络 spike correlations、随机 conditional-law feedback 不在此证明范围内。

## 6. 与 singular flux coupling 的区别及已有研究

Hambly、Ledger 与 Søjmark 的 *A McKean–Vlasov equation with positive feedback and blow-ups*，*Annals of Applied Probability* 29(4):2338–2373 (2019)，[DOI:10.1214/18-AAP1455](https://doi.org/10.1214/18-AAP1455)，讨论金融违约传染、神经元阈值反馈及 supercooled Stefan 问题。其核心模型 \(X_t=X_0+B_t-\alpha L_t\)、\(L_t=P(\tau\le t)\) 含 \(dL\) 型正反馈；连续 Brownian 噪声不能排除 \(L\) 跳跃。核心 killed-particle 模型没有本附录的固定 refractory/reset，不能直接称为当前 \(h=0.05\) 模型的反例。

Cáceres、Carrillo 与 Perthame 的 *Analysis of nonlinear noisy integrate & fire neuron models: blow-up and steady states*，*Journal of Mathematical Neuroscience* 1:7，2011-07-18，[DOI:10.1186/2190-8567-1-7](https://doi.org/10.1186/2190-8567-1-7)，在其 excitatory NNLIF 的具体 drift/diffusion 条件和足够近阈值的初态下，证明不存在全局通常弱解。它不否定本附录的 bounded-expectation feedback。

这些来源说明，单单元 stationary 导数有界或噪声连续，不能推出原始 firing-flux 互耦全局连续。固定 \(h\) 的事件数上界也不单独排除一次宏观同步。第 5 节可延伸至所有有限时域，是因为固定 \([0,1]\) 状态函数的期望进入有界 \(dt\) drift；对瞬时 \(\lambda\) 这个边界导数泛函，TV 的 bounded-test-function 估计不适用。

Primary 核验入口：[Oxford 正式文献记录](https://ora.ox.ac.uk/objects/uuid%3Aeedfaf14-a671-40d5-9bd6-7225d604866f)、[作者预印本](https://arxiv.org/abs/1801.07703)、[2011 正式全文](https://link.springer.com/article/10.1186/2190-8567-1-7)。独立审查者读到了作者 PDF 的模型与 theorem 段落；正式 Oxford PDF 下载入口没有由工具成功打开，不据此声称逐字核对正式版所有页。

## 7. 静态与动态稳定界不能互换

stationary 的
\[
\partial_uF=-\mathrm{Cov}(f,q)
\]
给各分量 \(|\partial_uF_c|\le1/4\)，单个标量输入的 local Jacobian rank 至多 1。这约束无量纲输入 \(u\) 的静态响应；对 physical \(I\) 要乘 \(M/D\)。整个动态轨迹 \(u(\cdot)\) 的映射不能沿用 rank 至多 1 的限制。

同初态、同固定参数与确定性外源 \(u,v\) 的 path-law 推导还给出
\[
\mathrm{KL}(P^u\|P^v)
\le\frac D{4M^2}\|u-v\|_{L^2(0,T)}^2,
\]
\[
\|Y^u(T)-Y^v(T)\|_2
\le\frac{\sqrt{3D}}{2\sqrt2\,M}\|u-v\|_{L^2(0,T)},\qquad
Y=(z,y_A,y_B).
\]
每分量差另有上界 1。此界不针对瞬时 \(\lambda\)，也没有保证长序列梯度不衰减或放大。

对**外源输入下的线性前向演化**，若真实非自治 propagator 在零质量差上满足
\[
\|U(t,s)v\|\le Ce^{-\gamma(t-s)}\|v\|,
\qquad\|\partial_uX_u^*\|\le K,
\]
则对可微慢输入，由 variation-of-constants，
\[
\|X(t)-X_{u(t)}^*\|
\le Ce^{-\gamma(t-t_0)}\|X(t_0)-X_{u(t_0)}^*\|
+\frac{CK}{\gamma}\sup|u'|.
\]
这是 instantaneous stationary 近似的一个可检查充分框架，要求实际 time-varying evolution 统一收缩。仅各 frozen generator 的稳定 eigenvalues 不充分；stationary covariance 界没有提供隐藏状态 \(K\) 或松弛 \(\gamma\)。input step 不满足慢输入前提；非线性闭环也不能直接套此线性公式。

## 8. 可微离散实现与 hard refractory

空间离散后，令 \(Q\) 为 active killed generator（行约定），非对角元非负，\(Q\mathbf1=-k\)，\(k\ge0\)。active 列质量满足
\[
m'=Q^\top m+\kappa r,\qquad\lambda=k^\top m.
\]
固定输入的 \(e^{tQ^\top}\) 对这个有限空间离散的 killed dynamics 精确，不等于原连续扩散的精确解。确定 hard \(h\) 在连续时间仍需 age/history，不能由任意有限 CTMC matrix exponential 精确替代。

一种实现保留确定 delay：固定 \(h=L\Delta t\)，维护 release queue，active 部分用正性保持的隐式传播。此前 transient queue 的约定是先 active step，再端点 release。设 \(R=(\mathrm{Id}-\Delta tQ^\top)^{-1}\)，\(e_j\) 为第 \(j\) 步吸收质量，无初始 refractory mass 时
\[
m_n=R^nm_0+\sum_{j\le n-L}e_jR^{n-j-L}\kappa.
\]
端点 \(j+L\) 注入后，下一 active step 才可能再 firing，所以延迟 renewal kernel 从 \(L+1\) 步起有支持。交换 update/release 顺序改变一个 \(\Delta t\) 的约定。非零初始 age 要加入对应 release queue；该 recurrence 仍有连续离散误差。

另一种实现用 \(m\) 个 Erlang phases 近似 refractory，\(\gamma=m/h\)：
\[
\begin{aligned}
m_{\rm active}'&=Q^\top m_{\rm active}+\kappa\gamma a_m,\\
a_1'&=k^\top m_{\rm active}-\gamma a_1,\\
a_j'&=\gamma a_{j-1}-\gamma a_j.
\end{aligned}
\]
block generator \(B\) 为 Metzler 且列和为零，所以 \(e^{\Delta tB}\) 非负、保质量。hold-time 均值为 \(h\)、方差为 \(h^2/m\)；有限 \(m\) 不是确定 \(h\)，也没有同一个硬最短间隔。

分段固定输入下
\[
X_{n+1}=P_nX_n,\qquad P_n=e^{\Delta_nB(u_n,\theta)}.
\]
时变输入通常需要有序乘积，只有相应矩阵可交换时才能写成 \(e^{\int Bdt}\)。连续 recurrent feedback \(u=u(X(t))\) 使系统非线性；每段冻结 \(u\) 是数值近似。

## 9. BP 与 adjoint 的具体形式

固定 \(\Delta\) 时，
\[
\partial_\theta e^{\Delta B}
=\int_0^\Delta e^{(\Delta-s)B}(\partial_\theta B)e^{sB}\,ds.
\]
对 \(J=\Phi(X_N)+\sum_n\ell_n(X_n,\theta)\)，在外源输入且 \(P_n\) 不依赖当前 state 的写法下，
\[
q_N=\partial_X\Phi,\qquad
q_n=\partial_X\ell_n+P_n^\top q_{n+1},
\]
\[
\partial_\theta J
=\partial_\theta\Phi+q_0^\top\partial_\theta X_0+
\sum_n\left[\partial_\theta\ell_n+
q_{n+1}^\top(\partial_\theta P_n)X_n\right].
\]
若 \(u\) 依赖当前 state 或可训练 \(W\)，必须用完整 Jacobian/chain rule。这仍是 BP/adjoint；解析 operator 可以改善导数实现或误差，没有取消 downstream credit assignment。

连续 PDE 也有明确的形式 adjoint。设 \(\phi(t,x)\) 是 active costate、\(\psi(t,s)\) 是 refractory costate，running loss 泛函导数为 \(\ell_p,\ell_a\)。固定输入与固定 reset/delay 下，
\[
-\partial_t\phi=(I-H)\partial_x\phi+D\partial_{xx}\phi+\ell_p,\qquad
-\partial_t\psi=\partial_s\psi+\ell_a.
\]
边界耦合为
\[
\partial_x\phi(t,M)=0,\qquad
\phi(t,0)=\psi(t,0),\qquad
\psi(t,h)=\int\phi(t,x)\kappa(dx).
\]
这些条件依次消去 reflecting、firing 与 reset 边界项。terminal 条件由最终 loss 给出；terminal test 不兼容边界时需 mild/weak adjoint。在允许积分分部和求导交换的正则条件下，固定初态有
\[
\frac{\delta J}{\delta u(t)}
=-\frac DM\int_0^Mp(t,x)\partial_x\phi(t,x)\,dx
+\text{显式 loss 导数}.
\]
对 \(\kappa=\sum_kw_k\delta_{r_k}\)，simplex 切向 reset-weight 方向导数为
\[
\delta J=\sum_k\delta w_kG_k,\qquad
G_k=\int_0^Tr(t)\phi(t,r_k)\,dt,\qquad
\sum_k\delta w_k=0,
\]
再加显式 loss、reward 或 initial-state 参数项。它不证明耦合 downstream loss 对 \(w\) convex；此前 fixed observed-interval mixture MLE 的凸性依赖已冻结的 likelihood kernels。

对第 5 节 recurrent feedback，令
\[
s_i(t)=\int p_i(t,x)\partial_x\phi_i(t,x)\,dx,\qquad
\chi_{j,c}(t)=-\sum_i\beta_iW_{i,jc}s_i(t).
\]
完整 adjoint 还须在单元 \(j\) 的 active/refractory 方程分别加
\(\sum_c\chi_{j,c}f^{\rm active}_{j,c}\) 与
\(\sum_c\chi_{j,c}f^{\rm ref}_{j,c}\)。
直接权重项为
\[
\frac{\partial J}{\partial W_{i,jc}}
=-\beta_i\int_0^Ts_i(t)m_{j,c}(t)\,dt,
\]
再加显式与初始化项。遗漏反馈项会变成 stop-feedback surrogate。这里没有仅由 law-level 唯一性就宣称所有 rough-law 情况均 Fréchet 可微。

可微实现需固定 \(D>0\)、参数到 rates/rewards 的光滑映射、边界与 grid topology 及 delay 合同。用 \(L=\operatorname{round}(h/\Delta t)\) 改 queue 长度，不是对 \(h\) 的一般正确梯度。固定 age 区间的变换
\[
\xi=s/h,\qquad b(t,\xi)=h\,a(t,h\xi)
\]
给 transport speed \(1/h\)，入流 \(b(t,0)/h=\lambda\)，出流 \(b(t,1)/h\)；参数导数须经过这些项。随时间改变 \(h\) 还需重定个体等待规则。

正性不能由默认差分保证。例如常系数 centered rates
\(D/\Delta x^2\pm b/(2\Delta x)\) 仅在 \(|b|\Delta x\le2D\) 时非负；max/upwind 修补可能在分支处不可微。参数依赖的 stationary 初始化必须计入 \(\partial_\theta X_0\)。学习移动 free boundary、price 参数或 reset support 时，亦需真实导数及非退化条件。价格闭式没有使整个 PDE、边界变化和监督 loss 同时闭式。

## 10. 当前关闭范围与剩余条件

本附录得到守恒动态模型的定义、stationary kernel 等价关系，以及第 5 节给定合同下 bounded-expectation feedback 的 law-level 存在唯一性。它没有关闭以下应用问题。

1. **动态保真。** input step、变化刺激和 initial age 下的 count/ISI、bounded rewards 仍须验证。stationary 拟合或相邻 grid 差小不等于连续模型总误差小；空间、时间、age approximation、反射截断和 reset 模型误差须分别报告。
2. **训练正确性。** 梯度须匹配同一离散 forward，包括 positivity、boundary、delay ordering 和 initial-state 参数项。law-level 唯一性不提供 gradient conditioning 或无饱和保证。
3. **统计目标。** population expectation feedback 不等于有限网络 spike correlations，\(L(\mathbb E[Y])\) 通常不等于 \(\mathbb E[L(Y)]\)。任务须声明训练哪个目标。
4. **规模成本。** 每单元状态通常为 \(O(n_{\rm active}+n_{\rm age})\)，不是三个输出数。BPTT 存储随 batch、time、cells 和 state-size 的乘积增长；对不同输入做 dense matrix exponential 可能有平方存储与立方级算法成本。稀疏或带状结构可以利用，但总成本必须实测。
5. **优势证据。** 须在相同数据、预算、目标质量和真实端到端计时下比较静态、动态与必要基线。既有局部 operator 加速、frozen-readout 解、正核导数界，都不能替代 encoder 或多模态大模型优势证据。

这些是具体剩余条件，没有在本附录中冒充为已完成实验。

