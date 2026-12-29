# 固定系数 HCSN 首达、FIFO 等待与格点 resolvent 的严格桥接

## 0. 状态、来源与不覆盖范围

本文是纯数学与源码静态推导；没有运行新的数值、随机模拟、模型、编译或 HIA。它审查一个明确的自治子算子：冻结边界参数 b 与相对漂移 ν，只研究 active 区间上的漂移扩散、左端命中、等待 τ 后复位和右端永久逃逸。正文的二阶结论不是移动边界、反馈控制、完整 NDU/HJB、训练梯度或全模型收敛定理。

逐行对应的原核为 TrillionniumFoundation/hepta-private-ci，commit ff2a3a1c5882a8f931863ec4c6b67c8b066b6f0b 的 codex-rs/hepta-neuron/src/hcsn_qvi.rs，Git blob bf8a50aa595d30513303ee744c6fcbcf6ecc2890，SHA256 540d06d0bb38d1e5bf8ffcbdc10fadfcfbf7c782286b5c060a03290372f15d00。已读全文，特别是 deposit 与 law_step。原系数是 D=σ²/2=1/32、L=2、RESET=1/5、τ=1/10、J=40、δ=1/20、h=1/80、AGE=8。

原完整模型中 ν=MU−v 且 b_new=b+h v。因此，“同时固定 b 与任意 ν”应理解为冻结瞬时系数后形成的自治参数族；当 ν≠MU 时，它不是原闭环一条边界始终不动的真实轨迹。以下 ∂b 始终保持 ν、D、L、s、τ 固定。若 v 或 ν 随 b 变化，必须增加相应链式项；若 b 随时间移动，还须处理新坐标框架、时间非自治与重置分布变化，均未在本文证明。

全篇先在实数/精确算术中证明。Rust 的 F64 舍入、normalization 的有限精度、线性求解误差是另一层数值资格，不能用形式二阶阶数替代。

## 1. 连续过程与未条件化首达变换

固定 D>0、L>0、ν∈ℝ。令

\[
 dX_t=\nu\,dt+\sqrt{2D}\,dW_t,\qquad X_0=x\in(0,L),
 \quad T=\inf\{t\ge0:X_t\notin(0,L)\}.
\]

定义未条件化的两端首达 Laplace 变换

\[
 H_0(s,x;\nu)=\mathbb E_x[e^{-sT}\mathbf 1_{\{X_T=0\}}],
 \quad H_L(s,x;\nu)=\mathbb E_x[e^{-sT}\mathbf 1_{\{X_T=L\}}],
 \qquad s>0.                                                \tag{1}
\]

它们不是“已知命中该端之后”的条件时间变换；特别是不除以命中概率 H_0(0,x) 或 H_L(0,x)。有 H_0+H_L=\mathbb E[e^{-sT}]<1，且两项在内部均严格正。

由停时的带折扣生成元恒等式，H_0 是

\[
 Df''+\nu f'-sf=0,\qquad f(0)=1,\ f(L)=0                    \tag{2}
\]

的唯一解。唯一性可由最大值原理得到；反向验证时对有界的 e^{-s(t∧T)}f(X_{t∧T}) 使用 Itô 公式，再令 t→∞。有界区间、D>0 保证 T 几乎处处有限；有界收敛给出 (1)。H_L 的边界数据换成 (0,1)。

设

\[
 \omega=\sqrt{\nu^2+4Ds},\quad
 k=\frac{\omega}{2D},\quad
 \lambda_\pm=\frac{-\nu\pm\omega}{2D}.
\]

则 λ_-<0<λ_+，直接解二阶常系数方程得

\[
 H_0=e^{-\nu x/(2D)}
       \frac{\sinh(k(L-x))}{\sinh(kL)},\qquad
 H_L=e^{\nu(L-x)/(2D)}
       \frac{\sinh(kx)}{\sinh(kL)}.                          \tag{3}
\]

s>0 避免了 ν=0、s=0 时的根重合。需要 s=0 结果时须另取连续极限，不能直接把 0/0 当公式值。

本任务起始和每次复位均为同一位置

\[
 x_*(b)=\frac15-b,\qquad H(s,b,\nu)=H_0(s,x_*(b);\nu).
\]

原 b∈[-9/20,-1/20] 对应 x_*∈[1/4,13/20]，远离两个端点。

## 2. 连续 reset 与等待的 renewal 恒等式

从 x_* 出发，命中左端时在该时刻计一次 spike，随后等待固定 τ>0，再复位到同一 x_*。若命中右端则永久 escape，不再有后续 spike。设 spike 时刻为 T_1,T_2,…，定义

\[
 S_\tau(s,b,\nu)
  =\mathbb E\!\left[\sum_{n\ge1}e^{-sT_n}\right].
\]

强 Markov 性与同一复位律给出第一项 H；每再出现一个 spike 需先经过 τ 等待和一段新的首达周期，其折扣乘子为 αH，α=e^{-sτ}。非负项允许单调收敛，且 αH<1，因此

\[
 \boxed{S_\tau=\frac{H}{1-\alpha H}},\qquad
 \partial_b S_\tau
       =\frac{\partial_bH}{(1-\alpha H)^2}.                 \tag{4}
\]

若初次起点分布与复位分布不同，正确式是 H_initial/(1−αH_reset)，不是把一个 H 同时用于两处。已有 age 初始质量也需额外的初始项，不能直接使用 (4)。

对任意 s≥s_min>0 有

\[
 1-\alpha H\ge 1-e^{-s_{\min}\tau}>0,                       \tag{5}
\]

因为 H≤1。这是后文等待反馈稳定性的统一下界。永久 escape 是本模型的一部分；不能把上端改成反射或将命中概率条件化以后继续沿用同一公式。

## 3. 精确对应原 law_step 的 active 矩阵

取 J≥2，δ=L/J，格点为 cell centres x_j=(j+1/2)δ，j=0,…,J−1。令

\[
 a_+=D/\delta^2+\nu/(2\delta),\quad
 a_-=D/\delta^2-\nu/(2\delta),\quad
 \kappa_\partial=2D/\delta^2 .
\]

m 为列质量向量。P 的非零元为

\[
\begin{aligned}
 P_{j+1,j}&=h a_+ &&(j<J-1),\\
 P_{j-1,j}&=h a_- &&(j>0),\\
 P_{0,0}&=1-h(a_++\kappa_\partial),\\
 P_{J-1,J-1}&=1-h(a_-+\kappa_\partial),\\
 P_{j,j}&=1-h(a_++a_-) &&(1\le j\le J-2).
\end{aligned}                                             \tag{6}
\]

左、右一步丢失概率列向量分别为

\[
 \ell_0=h\kappa_\partial e_0,\qquad
 \ell_L=h\kappa_\partial e_{J-1}.
\]

原代码确实在端点使用 κ∂=2D/δ²，而非把内部 a_- 或 a_+ 直接作为端点 kill。这一差别不可省略。

假设 a_±≥0 且两个端点和内部的 stay 都非负。于是 P 为列次随机矩阵，

\[
 \mathbf1^\top P+\ell_0^\top+\ell_L^\top=\mathbf1^\top.
                                                               \tag{7}
\]

令 d(b) 为和为1的 B3 复位质量，q=e^{-sh}∈(0,1)。第一次左命中若发生在第 n+1 步，其概率为 ℓ_0^T P^n d，时间为 (n+1)h；因此

\[
 \boxed{H_h=q\,\ell_0^\top(I-qP)^{-1}d}.                    \tag{8}
\]

(I−qP) 可逆，因为其 Neumann 级数绝对收敛。这里的前置 q 不能省：初次 possible hit 在第一步结束时，而不是 t=0。

相应 backward 节点值 u=q(I−qP^T)^{-1}ℓ_0 满足

\[
 s_h=\frac{q^{-1}-1}{h}=\frac{e^{sh}-1}{h},                 \tag{9}
\]

\[
 a_+(u_{j+1}-u_j)+a_-(u_{j-1}-u_j)=s_hu_j                 \tag{10}
\]

（内部），以及

\[
 a_+(u_1-u_0)+\kappa_\partial(1-u_0)=s_hu_0,\qquad
 a_-(u_{J-2}-u_{J-1})-\kappa_\partial u_{J-1}
       =s_hu_{J-1}.                                       \tag{11}
\]

不能把 s_h 替换成 s 后再声称得到原显式 Euler 离散过程的精确 resolvent。右首达节点值满足相同内部方程、端点 payoff (0,1)。

## 4. FIFO 时间索引：恰好 q^N

设 age 向量 a_n=(a_{n,0},…,a_{n,N-1}) 记录时刻 nh 的等待质量。源码对应的更新为

\[
\begin{aligned}
 e_{n+1}&=\ell_0^\top m_n,\\
 m_{n+1}&=Pm_n+d\,a_{n,0},\\
 a_{n+1,N-1}&=e_{n+1},\\
 a_{n+1,j}&=a_{n,j+1}\quad(0\le j<N-1).
\end{aligned}                                             \tag{12}
\]

若 spike 在时刻 (n+1)h 发生，它在同一时刻写入 index N−1。N−1 次后移之后，到时刻 (n+N)h 才位于 index0；下一步在时刻 (n+N+1)h 进入 active。故 spike→reset 恰好 Nh，首次可能再命中则在 (n+N+2)h。

设 f_k 是从复位 active 分布出发、第一次左命中在第 k 步的概率，f_k=0 当 k<1。下一周期的等待与命中卷积正是 N+k 步。离散 spike 变换因此为

\[
 \boxed{S_{h,N}=\frac{H_h}{1-q^N H_h}}.                    \tag{13}
\]

这既排除了 q^(N−1) 的提前释放，也排除了 q^(N+1) 的多等一步。队列只是确定等待的精确格点表示；不能用独立指数 hazard 取代它并沿用 (13)。

## 5. 端点为何不能靠“内部二阶”带过

若将连续光滑解 f 的节点值直接代入未经归一的左端生成元，则

\[
 a_+[f(3\delta/2)-f(\delta/2)]
  +\kappa_\partial[f(0)-f(\delta/2)]
  =\tfrac34D f''(0)+\tfrac12\nu f'(0)+O(\delta).
\]

而连续生成元在 δ/2 处趋于 Df''(0)+νf'(0)。一般差为 O(1)，并不逐点消失。对满足 Df''+νf'=sf 的函数，端点方程的 leading residual 为 −[s f(0)+ν f'(0)]/4。由此直接声称整块生成元在 sup norm 二阶一致，是错误的。

但首达边值问题的端点条件经 κ∂ 归一后具有不同尺度。定义

\[
\begin{aligned}
 B_{0,\delta}f&=
 \left(1+\frac{a_++s_h}{\kappa_\partial}\right)f(\delta/2)
       -\frac{a_+}{\kappa_\partial}f(3\delta/2),\\
 B_{L,\delta}f&=
 \left(1+\frac{a_-+s_h}{\kappa_\partial}\right)f(L-\delta/2)
       -\frac{a_-}{\kappa_\partial}f(L-3\delta/2).
\end{aligned}                                             \tag{14}
\]

左首达要求 B0=1、BL=0。对任一满足离散内部特征方程

\[
 a_+e^{\lambda\delta}+a_-e^{-\lambda\delta}
                 -a_+-a_-=s_h                            \tag{15}
\]

的 λ，使用 (15) 精确化简可得

\[
\begin{aligned}
 B_{0,\delta}e^{\lambda x}
   &=\gamma_\delta(\lambda),\\
 B_{L,\delta}e^{\lambda x}
   &=e^{\lambda L}\gamma_\delta(\lambda),\\
 \gamma_\delta(\lambda)
   &=\cosh(\lambda\delta/2)
       +\frac{\nu\delta}{2D}\sinh(\lambda\delta/2).
\end{aligned}                                             \tag{16}
\]

例如左端先写成
e^(λδ/2)[1+(a_-/κ∂)(e^(−λδ)−1)]，
再代入 a_-/κ∂=1/2−νδ/(4D)，立即得到 (16)。右端同理。其展开为

\[
 \gamma_\delta(\lambda)
 =1+\delta^2\left(\lambda^2/8+\nu\lambda/(4D)\right)
        +O(\delta^4).                                     \tag{17}
\]

没有一阶项。这一精确端点恒等式，而非错误的全域生成元一致性，是本证明的关键。

## 6. 内部特征根与端点系数的一致二阶展开

以下取 h=cδ²、c>0，并固定紧集

\[
 \mathcal K=\{b\in B,\ \nu\in V,\ s\in[s_{\min},s_{\max}]\},
 \quad 0<s_{\min}\le s_{\max}<\infty,
\]

其中 B、V 为有界闭区间，且 x_*(B)⊂[η,L−η]，η>0。要求 3cD<1；取足够小 δ 使 a_±>0、所有 stay 非负、2δ<η。原取值 c=5、D=1/32 满足 3cD=15/32<1。原 ν∈[−11/10,1/10]、r≥1 时所有系数都非负，最小内部率仍严格正；最大端点出流概率为 0.60625<1。

将 (15) 写为

\[
 F_\delta(\lambda)=
  \frac{2D}{\delta^2}[\cosh(\lambda\delta)-1]
       +\frac{\nu}{\delta}\sinh(\lambda\delta)-s_h=0.
\]

在有界 λ 上一致展开为

\[
 F_\delta(\lambda)=
 D\lambda^2+\nu\lambda-s+
 \delta^2\left(\frac{D\lambda^4}{12}
       +\frac{\nu\lambda^3}{6}-\frac{cs^2}{2}\right)
 +O(\delta^4).                                            \tag{18}
\]

δ=0 的两个根 λ_± 满足
2Dλ_±+ν=±√(ν²+4Ds)，其绝对值至少 2√(Ds_min)>0。F 是 δ²、λ、ν、s 的局部实解析函数。隐函数定理与紧集有限覆盖给出两个一致分离的实根

\[
 \lambda_{\pm,\delta}
   =\lambda_\pm+\delta^2\rho_\pm+O_{\mathcal K}(\delta^4),
\quad
 \rho_\pm=
 -\frac{D\lambda_\pm^4/12+\nu\lambda_\pm^3/6-cs^2/2}
        {2D\lambda_\pm+\nu}.                              \tag{19}
\]

也可从 z=e^(λδ) 的二次方程
a_+z²−(a_++a_-+s_h)z+a_-=0
直接识别两根：a_±>0、s_h>0 保证 0<z_-<1<z_+，因此没有隐藏的复根分支。

设 E_±=e^(λ_{±,δ} L)、Δδ=E_+−E_->0、γ_±=γδ(λ_{±,δ})。因为 |νδ/(2D)|<1，

\[
 \gamma_\delta(\lambda)
    =\cosh t+a\sinh t>0\quad(|a|<1).
\]

端点系数矩阵为

\[
 \begin{pmatrix}\gamma_+&\gamma_-\\
                  E_+\gamma_+&E_-\gamma_-\end{pmatrix}.
\]

其行列式是 −γ_+γ_-Δδ，不为零。在紧集上 δ→0 时 γ_±→1、Δδ→e^(λ_+L)−e^(λ_-L)>0，故矩阵逆一致有界。连续 Δ 的一个正下界为
2e^(−V_*L/(2D))sinh(L√(s_min/D))，V_*=sup|ν|；不需要给它虚构良好的数值条件数，只需它在固定紧集上为正。

定义光滑插值函数

\[
 U_{0,\delta}(x)=
 \frac{-E_-e^{\lambda_{+,\delta}x}/\gamma_+
           +E_+e^{\lambda_{-,\delta}x}/\gamma_-}{\Delta_\delta},
\]

\[
 U_{L,\delta}(x)=
 \frac{e^{\lambda_{+,\delta}x}/\gamma_+
           -e^{\lambda_{-,\delta}x}/\gamma_-}{\Delta_\delta}.
                                                               \tag{20}
\]

其 cell-centre 值恰好满足 (10)–(11)，由 resolvent 唯一性即为实际 backward 节点解。它们不是强行满足端点值的插值，而是满足原离散端点算子。

(19)、(17)、矩阵逆的统一有界性及有限指数和的光滑性给出：对任何预先固定的非负整数 m，

\[
 \max_{\mathcal K}\|U_{0,\delta}-H_0\|_{C^m([0,L])}
 +\max_{\mathcal K}\|U_{L,\delta}-H_L\|_{C^m([0,L])}
 \le C_{m,\mathcal K}\delta^2.                            \tag{21}
\]

该结论包含空间一阶导数，不只是节点值 sup 误差。这正是处理 deposition 导数所需的额外性质。

## 7. B3 沉积及 b 导数

原 deposit 使用无限均匀网格的 cardinal cubic B-spline 的四个非零权重。令
ξ=x/δ−1/2=j0+t，0≤t<1，则 index j0−1,j0,j0+1,j0+2 的权重依次为

\[
 \frac{(1-t)^3}{6},\quad
 \frac{3t^3-6t^2+4}{6},\quad
 \frac{-3t^3+3t^2+3t+1}{6},\quad
 \frac{t^3}{6}.                                           \tag{22}
\]

本定理的 2δ<η 使整个支持位于域内，不截断、不重新定义边界形状。在精确算术中总和恰为1；原 F64 对总和做 normalization 仅属于数值实现层。任何实际自动微分/有限精度比较应包含该 normalization，而不是把其舍入当成精确恒等式。

写 w_j(x) 为权重、r_j=x_j−x。四个多项式直接展开给出

\[
 \sum w_j=1,\quad \sum w_jr_j=0,\quad
 \sum w_jr_j^2=\delta^2/3,\quad \sum w_jr_j^3=0.             \tag{23}
\]

B3 至少 C²，knot 处的一阶导数存在且相邻分段相合。对 x 微分得到

\[
 \sum w'_j=0,\quad \sum w'_jr_j=1,\quad
 \sum w'_jr_j^2=0,\quad \sum w'_jr_j^3=\delta^2.             \tag{24}
\]

注意 w' 的大小为 O(δ^−1)。仅有节点误差 O(δ²)，直接乘 w' 一般只能得到 O(δ)；不能跳过这一障碍。一个明确反例是节点扰动 e_j=δ²(−1)^j：其 sup 为 δ²，但在 j0 为偶数、t=1/4 时，Σw'_j e_j=−3δ/4，仅一阶。因此仅报 nodal sup 二阶确实不足。我们已在 (21) 得到 C¹ 二阶误差：利用 Σw'=0，可将节点误差减去 x 处常数，故

\[
 \left|\sum_jw'_j[U_\delta-H_0](x_j)\right|
 \le \|(U_\delta-H_0)'\|_\infty
            \sum_j|w'_j||x_j-x|=O(\delta^2).              \tag{25}
\]

对于任一具有一致有界三阶导数的 F，Taylor 公式与 (23)–(24) 给出

\[
 \sum_j w_jF(x_j)=F(x)+O(\delta^2),\qquad
 \sum_j w'_jF(x_j)=F'(x)+O(\delta^2).                       \tag{26}
\]

更具体地，F∈C⁴ 时，值为 F+δ²F''/6+O(δ⁴)，导数为 F'+δ²F'''/6+O(δ³)。后一个余项一般不能不加证明写成 O(δ⁴)，因为四阶离散矩随 cell phase 变化，其导数会损失一个 δ。

因此，d_j(b)=w_j(x_*(b)) 且 x_*'(b)=−1 时，

\[
 H_h=\sum_jd_j(b)U_{0,\delta}(x_j),\qquad
 \partial_bH_h=-\sum_jw'_j(x_*)U_{0,\delta}(x_j).
\]

联合 (21)、(26) 得到主结论

\[
 \boxed{
 \sup_{\mathcal K}\bigl(
 |H_h-H|+|\partial_bH_h-\partial_bH|
 \bigr)\le C_{\mathcal K}\delta^2.}                        \tag{27}
\]

右命中 H_L 及其 b 导数完全相同。这里 ∂bP=0 是固定 ν 与平移坐标后算子的条件，不是对一般状态依赖控制的结论。若 ν=ν(b)，则必须对 P 及连续首达函数的 ν 参数求导，(27) 不能自动覆盖那些新项。

作为导数符号检查，

\[
 \partial_bH=
 \frac{e^{-\nu x_*/(2D)}}{\sinh(kL)}
 \left[\frac{\nu}{2D}\sinh(k(L-x_*))
                 +k\cosh(k(L-x_*))\right]>0,             \tag{28}
\]

因为 k>|ν|/(2D)。此式不需要有限差分来定义导数。

## 8. 正确细化与完整等待的二阶结论

取整数 r→∞，

\[
 J_r=40r,\quad
 \delta_r=\frac1{20r},\quad
 h_r=\frac1{80r^2}=5\delta_r^2,\quad
 N_r=8r^2.
\]

于是 N_r h_r=1/10=τ 精确成立，q_r^(N_r)=e^(−sτ)。由 (13) 得

\[
 S_r=\frac{H_{h_r}}{1-e^{-s\tau}H_{h_r}}.
\]

由于 H、H_h∈[0,1]，两分母同时受 (5) 下界控制。值误差的精确恒等式是

\[
 S_r-S_\tau=
 \frac{H_{h_r}-H}
 {(1-\alpha H_{h_r})(1-\alpha H)}.                         \tag{29}
\]

导数使用 S_b=H_b/(1−αH)²，并对两者相减即可。因此

\[
 \boxed{\sup_{\mathcal K}
 (|S_r-S_\tau|+|\partial_bS_r-\partial_bS_\tau|)
     \le C_{\mathcal K,\tau}\,r^{-2}.}                    \tag{30}
\]

若跟踪最终永久 escape 的折扣时间，它的变换为 H_L/(1−αH_0)，离散为 H_{L,h}/(1−q^N H_h)，同样得到二阶结论；不能将这一个 escape 事件与可重复 spike 的计数混为一个概率。

八个 cell 加上冻结边界、active、age、escape 后的状态维数为

\[
 8(2+J_r+N_r)=16+320r+64r^2.
\]

| r | active/cell | age/cell | h | 总状态维数 |
|---:|---:|---:|---:|---:|
|1|40|8|1/80|400|
|2|80|32|1/320|912|
|4|160|128|1/1280|2320|
|8|320|512|1/5120|6672|

这些是新参数化研究子算子的维数。原 HCSNQ001 binary/profile 的40/8固定shape并不会自动允许这些维数；不得在旧magic或旧资格下改shape。

## 9. 固定 AGE=8 的严格错误极限

若仍取 h_r=1/(80r²)，却固定 N=8，则真实等待为

\[
 \tau_r=8h_r=\frac{\tau}{r^2}\longrightarrow0.
\]

它计算的是

\[
 S_r^{\rm bad}=\frac{H_{h_r}}{1-e^{-s\tau/r^2}H_{h_r}},
\]

而不是 S_τ。固定紧集上，H 在内部连续且严格小于1，所以存在 κ_K>0 使 H≤1−κ_K。结合 H_h→H，得到一致极限

\[
 S_r^{\rm bad}\longrightarrow S_0=\frac{H}{1-H}.
\]

并且，因为 e^(−sτ/r²)=1+O(r^−2)，这个错误模型本身也可以二阶收敛到 S0。观察到“误差每细化约缩小四倍”不能证明逼近了正确等待模型。

对 s>0、τ>0、x_*∈(0,L)，

\[
 \boxed{
 S_0-S_\tau=
 \frac{H^2(1-e^{-s\tau})}
 {(1-H)(1-e^{-s\tau}H)}>0.}                               \tag{31}
\]

这是一项不随 r 消失的严格偏差；若在上述固定紧集上同时下界 s≥s_min>0，则由连续性其最小值也严格正。s=0 时 α=1，式(31)的严格正结论不适用；不能把正 s 的折扣计数结论误说成所有 s 都有严格差距。

## 10. 可核对的渐近系数与数值解误差

阶数证明不依赖拟合四个点的斜率。若需要独立核对数值阶，可使用 (19) 的显式根修正和 (17) 的
g_±=λ_±²/8+νλ_±/(4D)。

记连续左首达 F(α,β,x)=[e^(αL)e^(βx)−e^(βL)e^(αx)]/[e^(αL)−e^(βL)]；
A=−e^(λ_-L)/(e^(λ_+L)−e^(λ_-L))，B=e^(λ_+L)/(e^(λ_+L)−e^(λ_-L))。则

\[
 V=\rho_+\partial_\alpha F+
   \rho_-\partial_\beta F
       -g_+ A e^{\lambda_+x}-g_- B e^{\lambda_-x},
\]

参数导数在 (α,β)=(λ_+,λ_-) 处取值。令 G=V+H_0''/6，则

\[
 H_h=H+\delta^2G(x_*)+O(\delta^4),\quad
 \partial_bH_h=\partial_bH-\delta^2G'(x_*)+O(\delta^3).
                                                               \tag{32}
\]

这使 leading coefficient 为零的情况可以被正确解释；不能要求每个 case 都有严格单调误差或恰为4的比例。

线性解的残差也需正确缩放。若 A_q=I−qP^T，因 P^T 为行次随机，

\[
 \|A_q^{-1}\|_\infty\le(1-q)^{-1}.
\]

所以只有在真实残差 r=A_q\hat u−qℓ 的可信上界已知时，才能用
‖u−û‖∞≤‖r‖∞/(1−q) 作为解误差界。q→1 时不能只报一个固定小残差就声称固定精度；浮点计算出来的残差也不自动是严格区间上界。数学二阶误差、线性求解误差、函数求值舍入和微分误差必须分开记。

## 11. 文献归属与剩余门

连续双吸收端点的未条件化首达变换是既有概率结果。Corral、Garcia-Millan、Moloney、Font-Clos 的 Phys. Rev. E 97, 062156 (2018)，arXiv:1804.02300，式(16)、(42)及Appendix B明确区分边界流的变换与除以splitting probability后的条件分布。本文使用前者，且自行给出 backward ODE 验证。
来源：https://arxiv.org/abs/1804.02300 ，https://arxiv.org/pdf/1804.02300 。

Brunel, J. Comput. Neurosci. 8,183–208 (2000)，DOI10.1023/A:1008925309027，给出 spike 后 refractory 等待与延迟 reset flux 的经典模型背景。它不直接证明本文特定有限体积端点、B3沉积或非线性HCSN全模型的收敛。
作者原文：https://webhome.phy.duke.edu/~nb170/pdfs/brunel00JCNS.pdf 。

本文新增的工作范围是对指定代码子算子作精确对应、端点γ恒等式、C¹控制下的B3导数桥接以及AGE细化错误的明确反例；不主张首达、refractory或renewal公式的新颖性。移动边界、状态依赖漂移、一般初始age分布、非线性phase观测、NDU最优控制、参数训练和全模型质量仍需各自理论与实际资格，均未由本证明代替。
