# R357：STOP锚定NDU的连续时间控制极限

状态：本轮新推导，独立逐式复核已完成，已纳入近似递推域保持条件；没有运行PDE、SDE或神经模型。本定理固定一个可明确证明的连续扩散设置，说明Merton式受控forward与本项目离散NDU怎样接合。

## 1. 明确设置

空间为紧平坦环面，避免外部边界条件；有限动作集。时间区间 $[0,T]$。漂移 $b(t,x,a)$、扩散 $\sigma(t,x,a)$ 有界、连续，关于空间一致Lipschitz；$g(t,x)\in[-B,0]$ 和非负费用率 $c(t,x,a)$ 连续、关于空间一致Lipschitz。每个状态都有可交付incumbent。固定 $\rho>\lambda\ge0,\beta\ge0$，本收敛论证使用严格条件 $\beta B<1$。

从 $(t,x)$ 起把动作 $a$ 保持一个长度 $h$ 的时间段，forward满足
\[
dX_r=b(r,X_r,a)\,dr+\sigma(r,X_r,a)\,dW_r,\qquad X_t=x.
\]
encoder只决定合法初态；本节不证明一个学习到的encoder具备受控充分性。那一前件在M8–M9中单列。

记
\[
R_{h,P}(V)=E_PV-h\beta\left(\sqrt{1+\operatorname{Var}_P(V)/h}-1\right),\quad
H_h(A)=(1+h\rho)A+h\lambda\log\cosh A,\quad
\psi_h(s)=\max\{0,H_h^{-1}(s)\}.
\]
因 $\rho>\lambda\ge0$，$H_h$ 在实线上严格递增且满射；$\psi_h$ 表示STOP与继续优势的比较。

均匀时间网格 $Nh=T$，终端 $V_N^h=g(T,\cdot)$。递推采用原R356偏好，单步总费用为 $hc$：
\[
V_n^h(x)=g(t_n,x)+\max_a\psi_h\!\left(
R_{h,P_{t_n,x,a}^h}(V_{n+1}^h)-g(t_n,x)-hc(t_n,x,a)\right).
\]
$P^h$ 是这一个受控forward的完整条件律。以下理想算子使用精确期望和方差；神经近似、离散空间和Monte Carlo误差另行计入。

## 2. 一步矩与一致性

令 $\varphi$ 为有界 $C^{1,2}$ 测试函数，相关导数连续且有界。Itô公式、Itô等距及有界系数给出一致于有限动作的展开：
\[
E[\varphi(t+h,X_{t+h})]
=\varphi(t,x)+h(\varphi_t+\mathcal L^a\varphi)(t,x)+o(h),
\]
\[
\operatorname{Var}[\varphi(t+h,X_{t+h})]
=h\,q_a[\varphi](t,x)+o(h),\quad
q_a[\varphi]=|\sigma^\top\nabla\varphi|^2,
\]
其中 $\mathcal L^a\varphi=b\cdot\nabla\varphi+
\frac12\operatorname{tr}(\sigma\sigma^\top D^2\varphi)$。
第一式由对Itô漂移积分取期望得到。第二式的鞅项平方均值是 $h|\sigma^\top\nabla\varphi|^2+o(h)$，有界漂移积分的二阶量为 $O(h^2)$，交叉项由Cauchy–Schwarz为 $o(h)$。

代入scaled-sqrt风险，
\[
R_h(\varphi_{t+h})
=\varphi+h\left(\varphi_t+\mathcal L^a\varphi
-\beta(\sqrt{1+q_a[\varphi]}-1)\right)+o(h). \tag{C1}
\]
风险项保持一阶强度；不能把单步方差 $O(h)$ 直接丢掉，也不能把它除以错误的时间尺度。

定义 $A=\varphi(t,x)-g(t,x)$。Bellman方程等价于单调离散残差
\[
S_h[\varphi]=\min\left\{A,\;
\frac{H_h(A)-\max_a\{R_{h,P^h_a}(\varphi_{t+h})-g-hc_a\}}{h}\right\}=0.
\]
当 $A>0$，第二项为0；当 $A=0$，第二项非负，恰是合法STOP。由C1与 $H_h(A)=A+h\rho A+h\lambda\log\cosh A$，
\[
S_h[\varphi]\to
\min\left\{\varphi-g,\;
-\varphi_t-\max_a\left[
\mathcal L^a\varphi-\rho(\varphi-g)-\lambda\log\cosh(\varphi-g)
-\beta(\sqrt{1+q_a[\varphi]}-1)-c_a\right]\right\}. \tag{C2}
\]

## 3. 极限障碍HJB

因此候选极限方程是
\[
\min\left\{v-g,\;
-v_t-\max_a\left[
\mathcal L^av-\rho(v-g)-\lambda\log\cosh(v-g)
-\beta(\sqrt{1+|\sigma^\top\nabla v|^2}-1)-c_a\right]\right\}=0,
\quad v(T,x)=g(T,x). \tag{C3}
\]
它贴现当前可交付质量之外的优势。写成 $A=v-g$ 时会出现 $g_t$、$\nabla g$ 等项；当前直接使用 $v$ 的形式已包含实际质量演变，不应额外再扣一次 $g$。

这里 $a$ 可以是真正的计算分配或生成控制。若 $a$ 改变 $b,\sigma$ 或可用输出，完整Hamiltonian都会改变；R356固定协方差的15支撑公式不能直接替代它。



## 4. 比较原理

C3中PDE部分对值变量的单调斜率至少 $\rho-\lambda>0$；扩散项满足退化椭圆性。对两个空间点和相同梯度 $p$，
\[
\left|\sqrt{1+|\sigma(t,x,a)^\top p|^2}
-\sqrt{1+|\sigma(t,y,a)^\top p|^2}\right|
\le L_\sigma|x-y|\,|p|.
\]
这是欧氏范数 $(1,\sigma^\top p)$ 的反三角不等式。

用倒置时间 $\tau=T-t$，对有序初值的有界上半连续subsolution $u$ 与下半连续supersolution $v$ 作抛物doubling。若正差存在，在空间惩罚 $k|x-y|^2/2$ 的最大点取 $p=k(x-y)$。supersolution满足 $v\ge g$；正差和连续障碍使subsolution点最终处于继续区。抛物theorem of sums给相容jets，扩散差至多 $Ck|x-y|^2$。漂移差与上式风险差同样被 $Ck|x-y|^2$ 控制，费用/障碍的差被 $C|x-y|+o(1)$ 控制。

零阶项给至少 $(\rho-\lambda)(u-v)$ 的正贡献。加入严格时间惩罚后，两条粘性不等式相减得到
\[
(\rho-\lambda)(u-v)\le C\{k|x-y|^2+|x-y|\}+o(1).
\]
doubling极限中 $k|x-y|^2\to0$，与正差矛盾。有限动作使所有常数统一；环面上在相近点使用局部平坦坐标。由此得到C3的比较与唯一性。所用抛物jets引理属于标准粘性解工具；本节核的是本Hamiltonian的结构条件。[CIL]

## 5. 稳定、单调与理想时间网格收敛

**稳定。** R356区间保持给 $g(t_n,\cdot)\le V_n^h\le0$，一致于网格。

**单调。** 对值域宽度不超过 $B$ 的continuation，风险的方向导数权重非负且和为1；$H_h^{-1}$、STOP和有限max保持次序。为处理测试函数的小常数扰动，严格条件 $\beta B<1$ 允许选 $\eta>0$ 使 $\beta(B+2\eta)<1$。比较时可使用扩大的固定盒 $[-B-\eta,\eta]$，并保持单调性。此前有限状态收缩定理的 $\beta B\le1$ 无需改写；这里严格余量用于本连续极限证明。

**一致。** C1–C2给平滑测试函数的一致性。常数扰动 $\xi\to0$ 不产生 $\xi/h$ 残项：风险平移等变中的 $\xi$ 与 $H_h(A+\xi)$ 的线性首项相消。测试函数可以在接触点邻域外作有界光滑修改；有界扩散系数的一步四阶矩为 $O(h^2)$，远离该邻域的贡献除以 $h$ 仍趋零。

**终端。** 因风险惩罚、成本非负且 $\psi_h(x)\le\max(0,x)$，
\[
T_hV\le\max\{g,\max_a E_aV\}.
\]
右侧是普通受控最优停止上界。离终端仅 $\tau$ 时间时，所有合法控制下
$E\sup_{r\le\tau}|X_{t+r}-x|\le C(\sqrt{\tau}+\tau)$。
结合 $g$ 的空间Lipschitz及时间连续模，
\[
0\le V_n^h(x)-g(t_n,x)
\le\omega_g(\tau)+C(\sqrt{\tau}+\tau).
\]
故终端条件在网格极限中一致达到。

**结论。** 取网格解的上/下半松弛极限。单调性和一致性在触碰测试函数处分别给C3的sub/supersolution；稳定给有界性，上一段给相同终端值。比较原理使两个极限相同，因而存在唯一连续粘性解，网格值在紧时间空间上一致收敛于它。这是将单调格式的一般收敛方法逐条件应用于本NDU残差；并非仅由形式Taylor展开宣称收敛。[BS]

该结论针对本节完整条件和精确转移算子；没有宣称一般HCSN重置网络、任意空间离散或非单调神经近似已获得同一结果。


## 6. 离散误差必须随时间步缩小

单步值算子的压缩系数为 $\alpha_h=(1+\rho h)^{-1}$；$N=T/h$ 步满足 $\alpha_h^N\to e^{-\rho T}$。因此不能在 $h\downarrow0$ 时把单步系数视为一个固定小于1的常数。

令 $\mathcal D_n=\{f:g(t_n,\cdot)\le f\le0\}$。要求近似算子把 $\mathcal D_{n+1}$ 映到 $\mathcal D_n$，且在整个 $\mathcal D_{n+1}$ 上与精确算子的单步值误差一致不超过 $\varepsilon_h$。同样终端条件下，反向递推给出
\[
\|\widetilde V_n^h-V_n^h\|_\infty
\le \varepsilon_h\frac{1-\alpha_h^{N-n}}{1-\alpha_h}.
\]
一个充分的域保持实现是将近似输出投影为 $\Pi_n f=\max\{g(t_n,\cdot),\min(0,f)\}$；该投影在sup范数下非扩张并固定精确输出，所以不增大原合法输入上的误差界。只有合法输入误差界而允许近似后继离域，不足以推出上述递推。
因此 $\varepsilon_h=o(h)$ 是使总实现误差消失的充分条件。若误差以Bellman残差单位给出，必须先换算为单步值误差。只报告固定一步近似误差，没有说明它相对 $h$ 的量级，不能推出连续极限。

R357的TV界适合完全离散的联合律。离散原子近似与具有密度的扩散转移之间，TV距离通常恒为1，因此不能直接将它用于空间网格一致性。若 $V\in[-B,0]$ 且空间Lipschitz常数不超过 $L$，则Kantorovich耦合界给出
\[
|E_PV-E_QV|\le L W_1(P,Q).
\]
利用 $\operatorname{Var}_P(V)=\min_{a\in[-B,0]}E_P(V-a)^2$，而 $(V-a)^2$ 的Lipschitz常数不超过 $2BL$，
\[
|\operatorname{Var}_P(V)-\operatorname{Var}_Q(V)|
\le2BL W_1(P,Q),
\qquad
|R_{h,P}(V)-R_{h,Q}(V)|
\le L(1+\beta B)W_1(P,Q).
\]
这里 $W_1$ 取环面上的度量；需要一个一致Lipschitz的continuation类。没有建立值函数或近似类的一致正则性时，不能把该界推广到整个有界盒。也可直接对平滑测试函数证明离散转移的一致性，再验证稳定和单调，而不要求TV收敛。

## 7. 跳跃与HCSN重置的接口

若forward还含有与Brownian运动独立、强度有界的有限活动跳跃，跳跃幅度有界，并使用不补偿的有限活动形式，则对光滑测试函数的一步矩展开改为
\[
\mathcal L^a v=b\cdot\nabla v+\tfrac12\operatorname{tr}(\sigma\sigma^\top D^2v)
+\int[v(x+\gamma_a(x,z))-v(x)]\,\nu_a(x,dz),
\]
\[
q_a[v]=|\sigma^\top\nabla v|^2+
\int[v(x+\gamma_a(x,z))-v(x)]^2\,\nu_a(x,dz).
\]
在相应系数连续、生成元定义良好等条件下，一次跳跃概率为 $O(h)$、至少两次为 $O(h^2)$，故该修改给出风险项的形式一致性。本节只说明矩与候选非局部Hamiltonian；没有将第4–5节的局部比较证明直接当成一般非局部收敛证明。

HCSN的first-passage阈值触发reset不是一个可任意替换的独立Poisson时钟。必须先明确：边界处能否STOP、reset映射、reset费用、reset是否耗时、reset后incumbent的合法性，以及有限时间内不会发生无穷次触发。举例，若边界允许在交付 $g$ 与立即执行确定性reset $R$、支付费用 $k$ 两者中选择，则候选边界关系是
\[
v(t,x)=\max\{g(t,x),\,v(t,Rx)-k(t,x)\}.
\]
若reset是强制机制，边界关系不同。若还可连续选择干预时刻，则需要冲动控制的干预算子与相应QVI。以上关系均需独立验证与原离散NDU费用定义一致；本扩散定理尚未覆盖一般阈值重置网络。

## 8. 对训练、推理与HIA实现的含义

本推导给出的实现接口是：encoder产生合法完整初态；forward模型定义受控转移；外部可核验评价器产生可交付incumbent与实际计算费用；critic近似 $v$；actor选择改变forward或计算分配的动作，并与STOP比较。需要同时保留动作对漂移、扩散、输出质量和费用的影响。critic的PDE残差只是一项数值误差，不能替代评价器校准，也不能证明非凸参数训练达到了全局最优。

HIA适合实现已经固定语义的状态更新、联合律矩、风险函数与反解、受约束动作和独立检查接口。连续极限定理不自动赋予某个HIA二进制同样性质。实际实现还须保持state布局、13原子离散联合律、tape/参数顺序、时间与费用单位、STOP规则和预算上界的一致性；并对机器浮点、原生执行和模型误差分别验证。已有R355的211项联合律实际检查可作为离散核的一部分，不能被当成完整扩散求解器的实验。

## 参考与使用范围

[CIL] M. G. Crandall, H. Ishii, P.-L. Lions, “User's Guide to Viscosity Solutions of Second Order Partial Differential Equations,” *Bulletin of the American Mathematical Society* 27(1), 1–67 (1992). DOI: https://doi.org/10.1090/S0273-0979-1992-00266-5 。原文：https://www.math.stonybrook.edu/~blaine/UsersGuide.pdf 。

[BS] G. Barles, P. E. Souganidis, “Convergence of approximation schemes for fully nonlinear second order equations,” *Asymptotic Analysis* 4(3), 271–283 (1991). DOI: https://doi.org/10.3233/ASY-1991-4305 。出版页：https://journals.sagepub.com/doi/10.3233/ASY-1991-4305 ；原文副本：https://benjaminmoll.com/wp-content/uploads/2021/04/barles-souganidis.pdf 。

Root已检索上述原始来源，读到BS第2节的假设、Theorem 2.1及证明。这里的风险一致性、障碍Hamiltonian、受限值域单调性、误差缩放和encoder接口是针对本项目的推导；文献提供比较和单调格式收敛的一般方法。本稿仍需独立逐式复核。
