# R15 五矩状态时钟：独立纯理论审阅

审阅来源是 936c275c7b67e9dc7c82545a7b80c44858ad0b97 中的 THEORY_ZH.md，Git blob a20b3a40d7082f842f66eca72b585758df1ff596，UTF-8 6,992 B，SHA-256 f52353d6ecc050238c31cb6c3bb7beb085d2380ffe688baff3dd0d162cd5d6fa。全文已读。此审阅没有执行五矩、ODE、积分、字段构造、训练或新实验；仅为来源身份做标准库字节摘要。没有更改原理论或 STATE。

**结论：在原文声明的固定操作漂移、独立重置周期、有界严格正状态时钟及自然无穷端条件下，时间变换、五矩 Green 表达、协方差源项、二次反演、Jacobian 及常漂移指数控制的五个闭式均未发现数学阻挡。** 这不是 theta-theory 机械时钟的证明，也没有验证真实金融场上的五矩值、实际编码或新数据结果。

## 1. 时间变换与周期矩条件

令 \(T(u)=s\int_0^u(1+\vartheta f(X_v))\,dv\)。因
\[
s(1-\bar\vartheta)\le T'(u)\le s(1+\bar\vartheta),
\]
逆时钟严格存在。对紧支撑光滑 \(\phi\) 的停止鞅作逆时钟代换，漂移积分的 \(du\) 同时变成 \(dt/\kappa\)，二次变差也除以 \(\kappa\)。故
\[
\mathcal L_{\rm phys}=(b\partial_x+D\partial_{xx})/\kappa,\quad
dY_t=\frac{b(Y_t)}{\kappa(Y_t)}dt+
\sqrt{\frac{2D}{\kappa(Y_t)}}\,dW_t .
\]
只缩漂移或只缩噪声均不等价。\(f\) 连续有界足以使此加性时间变换及相应局部化有意义；任意另有隐藏随机状态的 theta-process 不能直接替入。

同 Brownian 路径下，固定 \(-\beta\) 漂移过程给首达时间上界。其正指数矩在 \(0\le q<\beta^2/(4D)\) 有限，因此本文的 \(\tau\) 及有界正时钟周期具有所需矩。每次重置须真正重启独立周期；仅重置可见状态而保留环境、耦合层或随机时钟记忆，不满足该 renewal 前提。固定物理 \(h\) 不乘 \(s\) 的约定在全文一致。

## 2. Green 系数和中心化协方差

设 \(f_0=1,f_1=f\)，\(m_i(x)=E_xA_i\)。由
\[
Dm_i''+bm_i'=-f_i
\]
及有界增长的停止问题解，令 \(R_i=m_i'\) 后得到原文 Green 式，因子确为 \(1/D\)。其核在 \(y\ge x\) 被 \(\exp[-\beta(y-x)/D]\) 控制。

令 \(H_{ij}=E_x[A_iA_j]\)。乘积公式给
\[
\mathcal LH_{ij}=-f_im_j-f_jm_i,\qquad
\mathcal L(m_im_j)=-f_im_j-f_jm_i+2D R_iR_j.
\]
因此 \(V_{ij}=H_{ij}-m_im_j\) 的源项是
\[
\mathcal LV_{ij}=-2D R_iR_j.
\]
对导数解再除以 \(D\)，恰得到 \(W_{ij}=2\int_x^\infty K(x,y)R_i(y)R_j(y)\,dy\)。这里没有遗漏额外 \(D\)，也不能把未中心化二阶矩塞进该方程。

五个数实际是两均值和三协方差。对任意向量 \(\xi\)，\(W\) 的二次型是非负核乘 \((\xi_0R_0+\xi_1R_1)^2\) 的积分，故 \(V\succeq0\)。由 \(0\le R_1\le R_0\)：
\[
(1-\bar\vartheta)m_0\le m(\vartheta)\le(1+\bar\vartheta)m_0,
\]
\[
(1-\bar\vartheta)^2V_{00}\le v(\vartheta)
 \le(1+\bar\vartheta)^2V_{00}.
\]
在 \(D,a>0\) 下 \(V_{00}>0\)，所以准入域的均值分母和活动方差均严格正。原文的常尾初值
\(R_i(L)=f_i^\infty/(-c)\)、
\(W_{ij}(L)=2D f_i^\infty f_j^\infty/(-c)^3\)
也正确；它要求漂移和各 \(f_i\) 在该尾上确实恒定。指数 \(f\) 的全球闭式控制不应被误用成有限 \(L\) 的常尾截断。

## 3. Renewal 输出和显式反演

每个完整周期 \(H=h+s(A_0+\vartheta A_1)\)，因此
\[
EH=h+sm,\quad \operatorname{Var}H=s^2v,\quad
r=(EH)^{-1},\quad F_\infty=\operatorname{Var}H/(EH)^2.
\]
原文条件保证 renewal 长期计数方差比使用的矩条件，故消去 \(s\) 后
\(F_\infty=(1-hr)^2v/m^2\) 正确。二次式的三个系数和随后
\(s=(1/r_*-h)/m(\vartheta)\) 没有符号或次数错误。

实现准入应显式要求 \(0<r_*<1/h\)、\(F_*>0\)、预登记的 \(\vartheta\) 分支及 \(s>0\)。负 Fano 或零 Fano 不是本族的可达目标。二次首项为零的线性情况、全部系数为零的无穷多解、区间首项尚不能判零的情况都必须分别处理；不能把它们硬套普通二次求根。两个实根并不代表可事后选择更优根。矩的误差、求根舍入和最终 F64/F32 字段仍是后续资格范围，而不是这份证明已执行的结果。

## 4. 唯一性和 Jacobian

直接微分可得
\[
C'=\frac{v'm-2m_1v}{m^3}
=\frac{2[(m_0V_{01}-m_1V_{00})+
\vartheta(m_0V_{11}-m_1V_{01})]}{m^3}.
\]
故 \(A+B\vartheta\) 的严格端点同号检查足以控制预先固定区间的整个符号。若矩为区间，需包围完整乘积差，不能单凭中点的 \(A,B\) 宣称严格单调。

按列顺序 \((\vartheta,s)\)、行顺序 \((r,F_\infty)\)，
\(r_s=-mr^2\)，而 \(F_\infty=(1-hr)^2C(\vartheta)\)。消去两项关于 \(r_\vartheta\) 的交叉项后，
\[
\det J=-r_s(1-hr)^2C'
=mr^2(1-hr)^2C'.
\]
原文符号正确。非零导数给正则局部反演；同号分支加目标落在端点像内给该分支全局唯一。不得扩成整个参数盒或全部网络的可辨识性。

\(f\equiv q\) 时 \(A_1=qA_0\) 为逐路径恒等式，五矩对应关系、\(A=B=0\) 和只剩 \(s(1+\vartheta q)\) 的精确退化都成立；这不是数值病态制造出的假零方向。再释放漂移而只保留两个输出，通常还需第三个独立约束。

## 5. 指数时钟控制的五个闭式

对 \(b=-\beta\)、\(f=e^{-\alpha x}\)，直接对 Green 核积分：
\[
R_0=\frac1\beta,\qquad
R_1=\frac{e^{-\alpha x}}{\beta+D\alpha},
\]
\[
W_{00}=\frac{2D}{\beta^3},\qquad
W_{01}=\frac{2De^{-\alpha x}}{\beta(\beta+D\alpha)^2},\qquad
W_{11}=\frac{2De^{-2\alpha x}}{(\beta+D\alpha)^2(\beta+2D\alpha)}.
\]
再从 \(0\) 积到 \(a\)，逐项正好得到式(4)，包含 \(V_{11}\) 中因积分 \(e^{-2\alpha x}\) 抵消的因子 2。五式的量纲一致：\(m_i\) 为操作时间，\(V_{ij}\) 为其平方；\(s\) 才把它们变成物理时间。

还能从原闭式直接核出
\[
A=-\frac{2D^2a(1-e^{-\alpha a})}
{\beta^3(\beta+D\alpha)^2}<0.
\]
所以此常漂移控制在 \(\vartheta=0\) 确有非退化的局部两参数反演；若预先固定的范围满足
\(\bar\vartheta |B|<-A\)，整个该范围上 \(C'<0\)。这只是一个解析充分条件，不证明任意原定 \(\bar\vartheta<1\) 都单调；\(B\) 的符号并非由原假设固定。

指数贴现首达通道的对应关系也可明确为
\(\lambda=D\alpha^2+\beta\alpha\)，因为
\((D\partial_{xx}-\beta\partial_x)e^{-\alpha x}=\lambda e^{-\alpha x}\)。
这说明指数形式的联系，尚不把原金融场或其单位自动等同于常漂移控制。实现极小 \(\alpha a\) 时应避免直接以浮点 \(1-\exp(-\alpha a)\) 相减损失精度；严格区间或稳定等价表达及其误差仍须资格，不属于本次执行。

## 6. 本次结论的边界

正有界时钟不改操作过程是否最终命中0的事件集合，但会改变完整首达分布以及与别的物理时间状态的相互作用。Laplace 方程
\(\mathcal L u_\lambda=\lambda\kappa u_\lambda,\ u_\lambda(0)=1\)
的符号正确，并需相应无穷端条件。非恒定 \(\kappa\) 不能把旧常时钟 CDF 乘一个时间尺度便得到。

五矩共享是在固定 \(b,f,a\) 和独立周期族内的数学事实；真实金融场五矩尚须构造，持续耦合网络、机械 theta 时钟、有限时间通量和多模态任务均未因此闭合。该理论给出可核验的解析候选路线，不构成神经网络训练优势或已完成新实际字段的证据。
