# 单事件 HCSN 有界执行器：可行风险、受限反馈与裁剪族的严格缺口

本增量固定审阅主仓 commit `7e675161a3c9c8c3b7985389c7c63d41de622323`，既有 ACTUATOR_CONSTRAINT_EXTENSION_ZH.md 的 Git blob 为 `5d2ac7aefaee114dbbc6e9dd402212be6e4c3954`。以下是该接口的一维单事件数学闭合，不替代此前的多 cell 完整计数接口。配套 independent_reference.py 的首版 Git blob 为 `51308117b799cd5f5491af6b4e99e4ed479f0116`；此文写作时，该新参考尚未完成独立运行。后续实际运行须以独立 SOURCE/RESULT 记录为准。

## 1. 物理域、目标与风险标志

从 active 状态的有限距离 \(x>0\) 出发，
\[
 dX_t=(u_t-\beta)\,dt+\sqrt{2D}\,dW_t,\quad
 \tau=\inf\{t:X_t=0\},\quad |u_t|\le U.
\]
这里 \(D>0,\lambda>0,0\le U<\infty\)，记 \(r=\lambda/(4D)\)。只在 active 段施加控制或累计能量。命中后进入确定性 refractory age，经过不应期 \(h>0\) 才从 reset 距离 \(a>0\) 释放。取 \(0\le T\le h\)，从 active \(x>0\) 出发，未来至多一次命中。

初态若为 refractory age \(z\in[0,h)\)，先等待 \(w=h-z\)，实际 active 窗口为 \(s=(T-w)_+\)，释放距离为 \(a\)。当 \(T<w\) 时终点是 age \(z+T\) 的确定原子；当 \(T=w\) 时终点是 active reset 原子且没有余时。释放不会重置原来的绝对终点。active \(x=0\) 不属于本入口：命中应先转换为 age=0 并更新事件计数和资源。

令 \(N=\mathbf1_{\{\tau\le T\}}\)。当前资源为 \(R\)，单事件非负增量为 \(w_R\)，阈值为 \(B\)，定义
\[
 a_0=\mathbf1_{\{R>B\}},\quad a_1=\mathbf1_{\{R+w_R>B\}},
 \quad A=a_0+(a_1-a_0)N.
\]
只可能出现 \((a_0,a_1)=(0,0),(0,1),(1,1)\)。以下主命题的非平凡风险情形是 \((0,1)\)。原目标和固定 dual 目标为
\[
 J(u)=\mathbb E^u[cN+\int_0^{\tau\wedge T}ru_t^2\,dt],\qquad
 C_\delta(u)=J(u)+\delta\,\mathbb Q^u(A)
 =\delta a_0+\mathbb E^u[kN+\int_0^{\tau\wedge T}ru_t^2\,dt],
 \quad k=c+\delta(a_1-a_0).
\]
主文取 \(c,\delta\ge0\)。独立参考允许有限 signed event_cost，但不据此扩展本次数值资格。已越界时 dual 是常数，反馈只依赖 \(c\)；零资源权重也不会制造事件风险。条件原目标必须从 \(J=V-\delta q\) 恢复，不能减去初始约束阈值 \(\delta\varepsilon\)。

## 2. 独立解析参考：常控制、首达及 active lifetime

常控制 \(u\) 对应朝边界漂移 \(d=\beta-u\)。记 \(\sigma_t=\sqrt{2Dt}\)、\(z=(dt-x)/\sigma_t\)，\(\Phi,\phi\) 分别为标准正态 CDF/PDF：
\[
 A_d=\Phi(z),\quad B_d=e^{dx/D}\Phi((-dt-x)/\sigma_t),\quad
 F_d(t,x)=A_d+B_d.
\]
这是常控制的首达 CDF。其密度与 killed 转移密度为
\[
 f_d(t,x)=\frac{x}{t\sigma_t}\phi(z),\qquad
 p_d(t;x,y)=\frac{e^{-(y-x+dt)^2/(4Dt)}}{\sqrt{4\pi Dt}}
             (1-e^{-xy/(Dt)}),\quad y>0.
\]
因此 \(\int_0^\infty p_d(t;x,y)\,dy+F_d(t,x)=1\)，且内部 killed 密度严格为正。边界、终点分别是 \(F_d(t,0)=1\)、\(F_d(0,x)=0\)（\(t,x>0\)）。

可直接微分核验
\[
 (F_d)_x=\frac dD B_d-\frac{2\phi(z)}{\sigma_t}<0,\quad
 \partial_dF_d=\frac xD B_d>0,
\]
\[
 (F_d)_{xx}=\frac{d^2}{D^2}B_d-\frac{d\phi(z)}{D\sigma_t}
                         -\frac{2z\phi(z)}{\sigma_t^2},
 \qquad \partial_tF_d=-d(F_d)_x+D(F_d)_{xx}.
\]
\(d\le0\) 时第一不等式直接成立；\(d>0\) 时由严格 Mills 比值界
\(B_d<\phi(z)\sigma_t/(x+dt)\) 得到，故所有有限 \(d,x,t>0\) 都严格成立。

令 \(I_d=\mathbb E[\tau\mathbf1_{\{\tau\le t\}}]\)，\(M_d=\mathbb E[\tau\wedge t]\)。有
\[
 I_d=\frac{x}{d}(A_d-B_d)\quad(d\ne0),\qquad
 I_0=\frac{2xt}{\sigma_t}\phi(-x/\sigma_t)-\frac{x^2}{D}\Phi(-x/\sigma_t),
\]
\[
 M_d=t(1-F_d)+I_d.
\]
推导可从首达密度求导：
\(\partial_dF_d=xF_d/(2D)-dI_d/(2D)=xB_d/D\)；零漂移式由密度积分或连续极限获得。常控制能量和成本因此为
\[
 E_u=ru^2M_{\beta-u}(T,x),\quad J_u=cF_{\beta-u}+E_u,\quad
 C_{\delta,u}=\delta a_0+kF_{\beta-u}+E_u.
\]
不能把能量改成 \(ru^2T\)，因为命中后 active 控制已经停止。以上公式为高精度数值参考，有限精度求值本身未给出严格舍入误差包络。

## 3. 可行风险下界、停止占用恒等式及 dual 上界

**命题 1（解析可行下界）。** 对任意有界渐进控制，在该控制概率律自己的 Brownian 空间上，以同一 Brownian 路径比较：
\[
 x+(-\beta-U)t+\sqrt{2D}W_t\le X_t^u
 \le x+(-\beta+U)t+\sqrt{2D}W_t.
\]
连续路径的首次下穿事件给出
\[
 q_{\min}:=F_{\beta-U}(T,x)\le q_u
 \le F_{\beta+U}(T,x).
\]
下界由常控制 \(+U\) 达到。对 \(D,T,x>0\) 和有限 \(U\)，\(0<q_{\min}<1\)。因此在 \((a_0,a_1)=(0,1)\) 时，\(\varepsilon<q_{\min}\) 严格不可行，\(\varepsilon\ge q_{\min}\) 可行。初态无 active 余时或结构风险为 0/1 时，应先按确定事件处理，而非套用非平凡下界。

**命题 2（风险差的精确占用表示）。** 记 \(g(s,x)=F_{\beta-U}(s,x)\)。任意有界策略 \(\pi\) 都满足
\[
 q_\pi-q_{\min}
 =\mathbb E^\pi\int_0^{\tau\wedge T}
       (\pi_t-U)\,g_x(T-t,X_t)\,dt\ge0. \tag{1}
\]
这也给出等号条件：当 \(D,T,x>0\) 时，等号成立当且仅当
\(\pi_t=U\) 对命中或终点前的 \(dt\times\mathbb Q^\pi\) 几乎处处成立。

完整局部化如下。取足够大的整数 \(n\)，使初值落在 \((1/n,n)\)，且
\[
 \theta_n=(T-1/n)\wedge\inf\{t:X_t\notin(1/n,n)\}.
\]
紧子域内 \(g\) 光滑，Itô 公式及 \(g_s=(-\beta+U)g_x+Dg_{xx}\) 给出
\[
 \mathbb E^\pi g(T-\theta_n,X_{\theta_n})-g(T,x)
 =\mathbb E^\pi\int_0^{\theta_n}(\pi_t-U)g_x(T-t,X_t)\,dt.
\]
被停止的随机积分是零均值鞅。有限时间有界漂移不爆炸，\(\theta_n\uparrow T\wedge\tau\)。由于有界 Girsanov 密度与被动路径律等价，而被动首达分布连续，\(\mathbb Q^\pi(\tau=T)=0\)。左侧的有界函数 \(0\le g\le1\) 在命中路径收敛到 1、在终点仍未命中路径收敛到 0，故有界收敛适用。右侧被积函数非负，可用单调收敛。于是得到 (1)，并同时证明该非负积分可积，无需先假设边界导数一致有界。

**可执行 dual 上界。** 令 \(e_U=rU^2M_{\beta-U}(T,x)\)。若 \(u_k^*\) 最小化固定 \(k>0\) 的目标，则
\[
 kq_k^*\le C_k(u_k^*)\le C_k(U)=kq_{\min}+e_U,\qquad
 0\le q_k^*-q_{\min}\le e_U/k. \tag{2}
\]
因此对 \(\varepsilon>q_{\min}\)，取 \(k\ge e_U/(\varepsilon-q_{\min})\) 即得到连续问题中的可行候选尺度；非平凡风险情况下可取
\(\delta=\max\{0,e_U/(\varepsilon-q_{\min})-c\}\)（若 \(U=0\) 或分子为零，直接用唯一/零能量控制处理）。这不是离散网格误差界。对 \(\varepsilon=q_{\min}\)，直接使用 \(+U\) 已经可行，不能把 (2) 的无限乘子极限说成有限 dual 拟合成功。

固定 \(k\) 的最优值是 \(k\) 的凹、1-Lipschitz 函数，因为它是斜率 \(q_u\in[0,1]\) 的仿射函数下确界。比较两个最优策略的目标不等式，得到最优风险随 \(k\) 非增。第 6 节还将证明：在非退化域中，有限 \(k\) 的最优风险严格大于 \(q_{\min}\)。

## 4. 受限 Hamiltonian 与有限时域 Lipschitz BSDE

扣除常数 \(\delta a_0\)，以剩余时间 \(s\) 表示的 active 值满足受限 HJB：
\[
 V_s=-\beta V_x+DV_{xx}+H_U(V_x),\quad V(0,x)=0,\quad V(s,0)=k,
\]
\[
 H_U(p)=\min_{|u|\le U}(up+ru^2)
 =\begin{cases}-Dp^2/\lambda,&|p|\le\lambda U/(2D),\\
               rU^2-U|p|,&|p|>\lambda U/(2D),\end{cases}
 \quad u^*=\operatorname{clip}_{[-U,U]}(-2DV_x/\lambda).
\]
这才是幅度受限问题；对自由值的梯度事后裁剪并不解这个 HJB。\(k\ne0\) 时边界与终点在角点 \((0,0)\) 不相容，不能宣称全闭域导数一致有界。HJB 可按动态规划的值/黏性表述理解；下述 BSDE 构造不依赖先行假设一个全域光滑解。

在被动 canonical Brownian 空间上，令 \(dX=-\beta\,dt+\sigma\,dW\)、\(\sigma=\sqrt{2D}\)、\(\theta=T\wedge\tau\)、\(\xi=k\mathbf1_{\{\tau\le T\}}\)。考虑
\[
 \bar Y_t=\xi+\int_t^T\mathbf1_{\{s<\theta\}}f_U(Z_s)\,ds-\int_t^TZ_s\,dW_s,
\]
\[
 f_U(z)=\min_{|u|\le U}\{ru^2+(u/\sigma)z\}
 =\begin{cases}-z^2/(2\lambda),&|z|\le\lambda U/\sigma,\\
               rU^2-(U/\sigma)|z|,&\text{其他}.\end{cases}
\]
\(f_U\) 对 \(z\) 全局 Lipschitz，常数为 \(U/\sigma\)，且 \(f_U(0)=0\)。停止指示是有界可预见过程，\(\xi\) 有界。标准 Lipschitz BSDE 存在唯一性定理因此给出唯一 \(S^2\times H^2\) 解；由与常数终端 \(\min(0,k),\max(0,k)\) 的比较，\(\bar Y\) 有界。停止后 \(\bar Y=\xi,Z=0\)。

定义 \(u_t^*=\operatorname{clip}_{[-U,U]}(-\sigma Z_t/\lambda)\)，在停止后取 0。由于有界漂移，Novikov 条件自动满足，指数密度
\[
 \Lambda_T^*=\exp\left\{\int_0^T(u_t^*/\sigma)dW_t
                -\frac12\int_0^T(u_t^*/\sigma)^2dt\right\}
\]
是严格正的真鞅。相应等价概率律下，停止前
\[
 dX=(-\beta+u^*)dt+\sigma dW^*,\qquad
 d\bar Y=-r(u^*)^2dt+Z\,dW^*.
\]
对任意其他有界渐进控制 \(u\)，在其等价律下
\(\bar Y_t+\int_0^{t\wedge\theta}ru_s^2ds\) 是局部次鞅，因为
\(ru^2+(u/\sigma)Z-f_U(Z)\ge0\)。该过程有界，故局部化后可取期望并通过极限；对 \(u^*\) 它是有界鞅。因此
\[
 \bar Y_0\le \mathbb E^u[\xi+\int_0^\theta ru_t^2dt],
\]
且 \(u^*\) 取等号。这构造了本单 cell、全观测、有限时域、有界控制类的弱最优控制。它不是任意高维耦合 FBSDE 的强解存在性定理；此构造的解唯一性首先指被动基准下 Lipschitz BSDE 的解。若内部 Markov 解耦场为经典解，则 \(Z=\sigma V_x\)，与 HJB 反馈一致。

单次命中的 stopped terminal \(\xi=(c+\delta)N_T\) 是预支付费用评价的等价缩减。记 \(N_t=\mathbf1_{\{\tau\le t\}}\)：停止 BSDE 的预支付过程 \(\bar Y\) 在命中后保持 \(c+\delta\)。物理费用已支付后的过程应另记为
\[
 Y_t=\bar Y_t-cN_t.
\]
其命中现金流拼接是 \(\Delta Y=-c\)，命中后剩余 \(Y=\delta\)，终值为 \(Y_T=\delta N_T\)；原目标的剩余费用为 0。物理过程仍应保存 age/count/resource。初态 refractory 的确定等待和 terminal release 按第 1 节处理。这一区别避免把停止 BSDE 的预支付值与已支付后的物理继续值混为同一过程。

对同一个已选策略 \(\pi\)，风险与能量分别满足
\[
 q_s=(-\beta+\pi)q_x+Dq_{xx},\quad q(0,x)=0,\ q(s,0)=1,
\]
\[
 E_s=(-\beta+\pi)E_x+DE_{xx}+r\pi^2,\quad E(0,x)=E(s,0)=0.
\]
必须用同一策略评价，才有 \(V^\pi=kq^\pi+E^\pi\) 和 \(J^\pi=cq^\pi+E^\pi\)。

## 5. 裁剪自由解析策略的整族可达风险严格缺口

令 \(F_0(s,x)=F_\beta(s,x)\)、\(S_0=1-F_0>0\)。自由匹配控制的解析值及反馈为
\[
 V_k^{\mathrm{free}}=-\lambda\log H_k,\quad
 H_k=S_0+e^{-k/\lambda}F_0,\quad
 u_k^{\mathrm{free}}=2D(e^{-k/\lambda}-1)(F_0)_x/H_k.
\]
固定自由值再裁剪得到
\[
 \pi_k=\operatorname{clip}_{[-U,U]}u_k^{\mathrm{free}},
 \qquad
 \pi_\infty=\lim_{k\to\infty}\pi_k
   =\min\{U,\,2D(S_0)_x/S_0\}.
\]
这些是内部确定性 Markov 函数，均有界；在任意远离边界及终点的紧集上局部 Lipschitz。令 \(b=-(F_0)_x>0,\rho=e^{-k/\lambda}\)，则
\(\partial_\rho[2Db(1-\rho)/(S_0+\rho F_0)]=-2Db/H_k^2<0\)，所以 \(\pi_k\) 随 \(k\) 非减。

**命题 3（严格缺口）。** 对任意
\[
 D>0,\ U>0,\ 0<T\le h,\ 0<x<\infty,
\]
有限 \(\beta\) 及 active 初态，有
\[
 \inf_{\delta\ge0}q_{\pi_{c+\delta}}
 =q_{\pi_\infty}>F_{\beta-U}(T,x)=q_{\min}. \tag{3}
\]

严格性的完整证明：在任何紧的正剩余时间带上，\((S_0)_x/S_0\to0\) 当 \(x\to\infty\)，且该收敛一致。取足够大的 \(R\)，使在
\(K=[T/3,2T/3]\times[R,R+1]\)（第一坐标为真实时间）上
\(\pi_\infty(T-t,y)\le U/2\)。
函数 \(-g_x(T-t,y)\) 在该紧矩形连续严格为正，因此有最小值 \(\eta>0\)。第 2 节的被动 killed 密度对任意 \(t,y>0\) 严格为正，故被动律下对每个 \(t\in[T/3,2T/3]\) 都有
\[
 \mathbb P(\tau>t,\ X_t\in(R,R+1))>0.
\]
有界 \(\pi_\infty\) 的 Girsanov 密度严格正，所以同一事件在 \(\mathbb Q^{\pi_\infty}\) 下也有正概率。Tonelli 定理给出正的预期占用时间。代入已完成停止局部化的 (1)：
\[
 q_{\pi_\infty}-q_{\min}
 \ge (U\eta/2)\,
 \mathbb E^{\pi_\infty}\int_{T/3}^{2T/3}
       \mathbf1_{\{\tau>t,\ X_t\in(R,R+1)\}}dt>0.
\]
这是严格正缺口的证明；这里没有给该占用概率的定量下界，故不能从此论证推出某个特定小数阈值（例如 0.29）已经获得连续模型的严格数值包络。

还需证明左侧确为整族的下确界，不能仅由点态反馈极限推断命中概率极限。局部化的一维同扩散系数路径比较给出 \(q_{\pi_k}\ge q_{\pi_\infty}\)。另一方面，在同一被动路径上定义停止的
\(\nu_k(t)=\sigma^{-1}\pi_k(T-t,X_t)\mathbf1_{\{t<\tau\}}\)。
它们 \(dt\times\mathbb P\) 几乎处处收敛且一致有界，故随机积分和二次变差项收敛，指数密度 \(\Lambda_k\) 依概率收敛到 \(\Lambda_\infty\)。对任意 \(p>1\)，
\[
 \mathbb E[\Lambda_k^p]
 \le\exp\{p(p-1)U^2T/(2\sigma^2)\},
\]
由有界被积函数的指数鞅得到。因此密度一致可积并在 \(L^1\) 收敛，概率律全变差收敛，特别是命中事件概率收敛。结合有序比较即得 (3)。

由此存在一个非空区间 \([q_{\min},q_{\pi_\infty})\)：其中每个风险约束都可以由真正的幅度受限控制满足，却无法由任何有限 dual 或其极限的“自由解后裁剪”族满足。\(U=0,T=0\)、无 active 余时、结构风险确定时不适用严格缺口。多 cell、多次 reset、共同预算及部分观测不能继承该一维首次命中结论。

## 6. 政策改进、有限 dual 端点与原目标差

设有界 Markov 策略 \(\pi\) 的费用值 \(W^\pi\) 在内部为经典解，边界/终点按前文拼接。令
\(\pi^+=\operatorname{clip}_{[-U,U]}(-2DW_x^\pi/\lambda)\)。
区间投影与二次函数的强凸性给出
\[
 (\pi^+-\pi)W_x^\pi+r((\pi^+)^2-\pi^2)\le-r(\pi^+-\pi)^2.
\]
沿新策略的停止路径使用 Itô 公式：
\[
 C_k(\pi^+)-C_k(\pi)
 =\mathbb E^{\pi^+}\int_0^{\tau\wedge T}
 [(\pi^+-\pi)W_x^\pi+r((\pi^+)^2-\pi^2)]dt
 \le-r\mathbb E^{\pi^+}\int_0^{\tau\wedge T}(\pi^+-\pi)^2dt\le0. \tag{4}
\]
局部化与第 3 节相同：左侧边界费用及累计能量有界，右侧非正，可以取单调极限。不能把积分期望换成旧策略的路径律。

达到精确风险下界的策略必须在停止前几乎处处取 \(+U\)。该常策略的显式费用值是
\(W^U=kF_{\beta-U}+rU^2M_{\beta-U}\)。
当 \(x\to\infty\) 时，其梯度在紧正时间带上一致趋于 0。因此 \(U>0\) 时贪心改进在某个远场开矩形上严格不同于 \(U\)。新有界策略在此矩形有正预期占用时间，由 (4) 得严格成本改进。所以在非退化域中，任何有限 \(k\) 的最优风险都严格大于 \(q_{\min}\)；端点 \(\varepsilon=q_{\min}\) 应直接使用常 \(+U\)，不能称为有限 dual 精确拟合。

政策改进不自动保证风险下降。若旧策略风险解足够光滑并满足所需可积性，
\[
 q_{\pi^+}-q_\pi
 =\mathbb E^{\pi^+}\int_0^{\tau\wedge T}(\pi^+-\pi)(q^\pi)_xdt.
\]
未证明绝对可积性时只能使用对应停止域等式及其极限。始终成立的原目标关系是
\[
 J(\pi^+)-J(\pi)
 =[C_\delta(\pi^+)-C_\delta(\pi)]
 -\delta[q_{\pi^+}-q_\pi].
\]
因此惩罚目标改善、原目标改善、风险变化必须分别报告。

自由解析值给出另一比较式。对任意有界策略 \(\pi\)，配方和停止 Itô 公式得到
\[
 C_k(\pi)-V_k^{\rm free}(T,x)
 =r\,\mathbb E^\pi\int_0^{\tau\wedge T}
       (\pi-u_k^{\rm free})^2dt\ge0. \tag{5}
\]
非负积分的有限性由有界费用/值的停止极限得到，不要求自由反馈全闭域有统一幅度界。若换成原目标，还须减去 \(\delta\) 倍风险差。受限最优与任意策略的差是受限 Hamiltonian advantage；一般不能省略投影法锥项而直接写成一个平方。

## 7. 远场截断与独立数值协议

截断区间 \(0<x<L\) 在上界赋零继续费用。任意有界策略在命中 0 前碰到 \(L\) 的概率至多为
\(p_{\rm far}=F_{U-\beta}(T,L-x)\)，因为上穿由最大向上漂移支配。到达 \(L\) 后的命中概率至多为
\(r_{\rm far}=F_{\beta+U}(T,L)\)。因此，对内部策略相同且延拓明确的两个模型，
\[
 0\le q_{\rm full}-q_L\le p_{\rm far}r_{\rm far}.
\]
任意有界延拓的绝对费用尾部不超过
\(p_{\rm far}[rU^2T+|k|r_{\rm far}]\)。
若 \(k\ge0\)，半直线最优值与有限区间零上界最优值满足
\[
 0\le V_\infty(k)-V_L(k)
 \le k\,p_{\rm far}F_\beta(T,L)
 \le k\,p_{\rm far}r_{\rm far}. \tag{6}
\]
左边是截断删去非负成本；右边把有限区间近最优策略延拓为首次碰到 \(L\) 后取 0，没有后续能量费用。对于 signed \(k<0\)，被动延拓与所有延拓的费用下界同样给出
\(|V_\infty-V_L|\le|k|p_{\rm far}r_{\rm far}\)，参考模块返回此保守绝对界。

这些是连续模型截断界，不包括空间/时间离散、Howard 停止或浮点误差。最优值误差界不能直接转换成不同优化器的风险误差界。裁剪策略在 \(L\) 外继续动作时，不能漏计能量尾部。

根实现的 upwind 链应使用
\[
 a_-=\frac D{\Delta x^2}+\frac{\max(\beta-u,0)}{\Delta x},\quad
 a_+=\frac D{\Delta x^2}+\frac{\max(u-\beta,0)}{\Delta x}.
\]
离散 Hamiltonian 必须分别在
\([-U,U]\cap(-\infty,\beta]\) 和 \([-U,U]\cap[\beta,\infty)\)
求投影二次最小点：前支用后向梯度、后支用前向梯度，再比较费用；空分支跳过。中心梯度求控制再套 upwind 速率，一般并非该离散问题的最优策略。

有限资格协议需要在实际运行前冻结数量、网格和阈值，并至少分开下列语义：

1. 常控制 \(-U,0,+U\) 及允许的 \(u=\beta\)，对比独立 CDF、首达密度、active lifetime、能量；包含零漂移分支。
2. 受限策略、自由解后裁剪、直接 \(\pi_\infty\) 分别评价同一已选政策的 \(q,E,J,C_\delta\)，核验 \(C_\delta=kq+E\)。
3. 网格、远场升级分别报告；有限网格收敛观察不是全参数严格误差包络。
4. 只在根初态拟合一次离散 dual，后续保持；有限网格政策切换可能造成风险跳变，二分停止不能代替连续等式约束证明。
5. 单列 \(U=0,T=0\)、refractory 等待/恰好释放、已越界、零权重、结构安全。拒绝非法/非有限参数和 \(T>h\)，不静默改写物理状态。
6. 不可行筛选用解析 \(q_{\min}\)，不拿离散最小风险替代；\(\varepsilon>q_{\min}\) 使用 (2) 的 dual 尺度，等号端点直接比较 \(+U\)。

独立参考只依赖 Python 标准库及 mpmath，不导入候选 PDE 或物理 helper。constant_reference 输出 probability、active_time、energy、original_value、penalized_value 及高精度 decimal_strings/导数字段。physical_window、killed_density、clip_limit_action、risk_floor、far_field_reference 分开实现物理与解析参考。高精度数值不是 interval arithmetic 误差包络。

参考自核拟以正、零、负有效漂移比较解析公式与直接首达密度积分，并核验 killed 质量加首达概率；实际执行结果必须读取独立 SOURCE/RESULT 和失败记录。本稿的理论成立与否不由有限数值自核替代；参考自核也不等于候选控制器资格。

## 8. 来源与结论范围

固定来源：AGENTS.md blob `faa57cc0db48123e1011f1eb47692cd3bbbcfc3a` 已全文读取；工具祖先及新子目录没有额外 AGENTS。既有 ACTUATOR 文档保留原范围。本增量证明单事件族的 (1)–(6)，并明确 Lipschitz BSDE 的适用构造和物理边界，不声称任意非线性 FBSDE 存在解析解。

- Pardoux、Peng (1990), Adapted solution of a backward stochastic differential equation, [DOI 10.1016/0167-6911(90)90082-6](https://doi.org/10.1016/0167-6911(90)90082-6)。核对出版记录与摘要，未把摘要读据写成全文证明审阅。
- El Karoui、Peng、Quenez (1997), Backward Stochastic Differential Equations in Finance，[原论文](https://idengyf.github.io/teaching/KPQ.pdf)。实际查阅第 2 节标准参数、定理 2.1、加权范数固定点证明、线性 BSDE 与比较定理，用于第 4 节标准工具，不声称全文逐证审阅。
- Grasselli、Hurd，[作者讲义 Appendix A.10](https://www.fields.utoronto.ca/programs/scientific/09-10/finance/courses/hurdnotes.pdf)，核对漂移 Brownian reflection/Girsanov 的首达公式与推导。本稿导数、截断寿命和控制结论另给可直接核验的公式或证明。

未证明：多 cell 交互、多个 reset 周期、共享预算的连续有界控制全域存在性及同样严格缺口；部分观测或递归效用的对应解耦；任意神经网络表示/训练全局收敛；全域网格严格误差界；生产消费者迁移与端到端应用收益。观察到的小成本改善必须照实保留，不能推广为全方位能力提升。
