# 有界周期 NDU 参数梯度制造例：固定数学与数值合同

**状态：仅源码与协议准备，尚未执行任何本片数值资格。** 本片引用参数切向理论 commit aff8358511f06df758b65dcf24e698bd4a74ec2d。它是该理论 \(\rho=\kappa=0\) 的有限制造例，不能为非零 cubic 信用质量、状态反馈策略、reset 或 full400 给出未做过的资格。

## 1. 六参数有界族

固定 \(T=1,A=1/4,\beta=2A=1/2\)，周期空间为 \(\mathbb R/(2\pi\mathbb Z)\)。参数顺序
\(\theta=(\theta_e,\theta_b,\theta_s,\theta_r,\theta_h,\theta_p)\)，完整准入盒为 \([-2,2]^6\)，可见输入 \(c\in[-2,2]\)。定义
\[
\begin{aligned}
a_p&=\tanh\theta_p, &x_0&=c+0.4\tanh\theta_e,\\
B&=0.15\tanh\theta_b+0.12a_p,&
S&=0.55+0.08\tanh\theta_s+0.06a_p,\\
r&=0.05\tanh\theta_r-0.02a_p^2.
\end{aligned}
\]
前向为 \(X_t=x_0+Bt+SW_t\pmod{2\pi}\)。策略 \(a_p\) 是一个常值 Markov 策略；它同时改变漂移、扩散及运行费。**这里没有状态依赖的 policy 输入链**，不会把该未覆盖链写成 PASS。

令
\[
a_h=0.15+0.04\tanh\theta_h,\quad
b_h=0.07-0.02\tanh\theta_h,\quad
\phi_\theta(x)=1+a_h\cos x+b_h\sin2x+0.03\cos3x.
\]
整个参数盒上，甚至所有有限实参数上，
\[
0.69\le\phi_\theta(x)\le1.31,\quad
g_\theta(x)=-\frac{\log\phi_\theta(x)}\beta
\]
光滑有界。因 \(|r|\le.07\)，本片落在前述有界终端/运行收益的 \(S^\infty\) 合同内。没有使用无界线性 Gaussian 终端冒充有界例。

令实际净回报 \(R=g_\theta(X_T)+rT\)。此处的运行费已在 \(r\) 中，属于数学制造 profile；不是 hepta-runtime 的硬件测时或旧 gate20/query37 费用。NDU 的 \(\rho=\kappa=0\) 特例为
\[
J_\beta=-\frac1\beta\log \mathbb E e^{-\beta R}.
\]
外部门另固定 \(\eta=2\beta=1\)：
\[
M_\eta=\mathbb E e^{-\eta R},\qquad C_\eta=-\log M_\eta/\eta.
\]
固定阈值为 \(M_\eta\le1\)，只记录是否满足，不优化参数、不因不可行换阈值。

两个终端指数函数可精确化简为 \(\phi\) 与 \(\phi^2\)。源码直接计算这个化简，不声称测试了一套通用 log-head/codec 软件。第二个目标保留同一个 g 和同一 r，仅风险幅度不同。

## 2. 连续解析参考：有限 Fourier，无截断

设 \(\phi(x)=\sum_{k=-3}^3 c_k e^{ikx}\)，其中
\[
c_0=1,\quad c_{\pm1}=a_h/2,\quad
c_2=-ib_h/2,\ c_{-2}=ib_h/2,\quad c_{\pm3}=.015.
\]
\(\phi^q\) 的系数 \(c_k^{(q)}\) 由有限卷积得到。对 \(q=1,2\)，分别对应 NDU 与外部矩：
\[
M_q=e^{-q\beta rT}
\sum_{k=-3q}^{3q}c_k^{(q)}
 \exp\{ik(x_0+BT)-\tfrac12k^2S^2T\}.
\tag{1}
\]
这是 Brownian 特征函数给出的精确实数公式，没有无限 Fourier 截断。参考实现独立重写参数映射和导数，不调用 primal profile、stencil 或 adjoint。

对任何参数方向，
\[
\begin{aligned}
dM_q={}&-q\beta T\,dr\,M_q\\
&+e^{-q\beta rT}\sum_k e^{ik(x_0+BT)-k^2S^2T/2}
\left[dc_k^{(q)}
+c_k^{(q)}\{ik(dx_0+T\,dB)-Tk^2S\,dS\}\right].
\end{aligned}
\tag{2}
\]
效用导数为 \(-dM_q/(q\beta M_q)\)。式 (2) 分别有 encoder、drift、Sigma、running reward、terminal head 和 policy 的明确作用点；policy 要将三条系数导数相加。

这些实数公式由标准库 binary64/math 评价，**不声称其 libm 结果带有严格实数区间误差界**。数值容差是已固定资格门，不是外向区间定理。

## 3. 实际局部网格与完整参数盒的 CFL

固定
\[
M\in\{16,32,64,128\},\quad
\Delta x=2\pi/M,\quad N=M^2/16,\quad h=T/N.
\]
对从终端向初时推进的 \(\tau=T-t\)，定义
\[
v_j^{n+1}=f_\alpha
  (p_-v_{j-1}^n+p_0v_j^n+p_+v_{j+1}^n),
\quad f_\alpha=e^{-\alpha rh},
\]
\[
p_\pm=\frac{hS^2}{2\Delta x^2}\pm\frac{hB}{2\Delta x},
\qquad p_0=1-\frac{hS^2}{\Delta x^2}.
\tag{3}
\]
索引周期化；初值分别为 \(v_j^0=\phi(j\Delta x)\) 或其平方。

CFL 在完整参数盒内成立，不只在选定点成立。由
\[
|B|\le.27,\quad .41\le S\le.69,\quad M\ge16,\quad 3<\pi<4
\]
得 \(\Delta x<.5\)，所以
\[
S^2-|B|\Delta x>.1681-.135>0.
\]
因此 \(p_\pm>0\)。又
\[
hS^2/\Delta x^2=4S^2/\pi^2<4(.69)^2/9<1,
\]
故 \(p_0>0\)，且三者和为 1。所有预定 FD 两侧也在同一盒内。实际浮点程序仍保存并检查所算系数；这里的实数不等式不替代全 IEEE 舍入证明。

### 3.1 encoder 不使用 nearest-index

本片使用平移不变周期过程。连续终端 Fourier 模式从 \(x_0\) 出发时乘 \(e^{ikx_0}\)；因此可以先算整个周期网格的价值函数，再在 \(x_0\) 处读出。这等价于评价从该 encoder 初态出发的同一过程，不是把初态移到最近格点。

数值函数始终属于有限频带：NDU 为 \(|k|\le3\)，外部矩为 \(|k|\le6\)。局部平移算子 (3) 不产生新频率，且 \(M\ge16>12\) 不发生混叠。于是精确实数重构为
\[
v_h(x_0)=\sum_{j=0}^{M-1}w_j(x_0)v_j^N,\quad
w_j(x)=\frac{1+2\sum_{k=1}^{K}\cos(k(x-j\Delta x))}{M},
\]
\[
w_j'(x)=-\frac{2\sum_{k=1}^{K}k\sin(k(x-j\Delta x))}{M}.
\tag{4}
\]
encoder 导数显式含 \(\sum_jw'_jv_j^N\,dx_0\)。

\(w_j\) 可为负，因此不能把它们冒称物理终端概率。此处 (4) 对声明的有限频带函数精确；由于 (3) 是正的平移平均，该整条实数函数仍正。对任意网格噪声或任意不在频带内的函数，不能援引这个精确性。实际 computed moment 非正会失败，绝不 clamp 成一个假梯度。

## 4. 有限图的独立特征值参考

对 \(e^{ikx}\)，去掉运行因子的单步特征值为
\[
\lambda_k=
1+hS^2\frac{\cos(k\Delta x)-1}{\Delta x^2}
+i hB\frac{\sin(k\Delta x)}{\Delta x}.
\]
所以有限实数图的 root moment 为
\[
M_{q,h}=e^{-q\beta rT}\sum_kc_k^{(q)}\lambda_k^N e^{ikx_0}.
\tag{5}
\]
其导数直接由有限乘积法则：
\[
d(\lambda_k^N e^{ikx_0})
=e^{ikx_0}
\left(N\lambda_k^{N-1}d\lambda_k
+ik\lambda_k^Ndx_0\right),
\]
\[
d\lambda_k=
2hS\,dS\,\frac{\cos(k\Delta x)-1}{\Delta x^2}
+i h\,dB\,\frac{\sin(k\Delta x)}{\Delta x}.
\tag{6}
\]
这套参考不迭代局部网格。它与连续公式 (1) 的差是有限近似误差；它与实际数值步进的差主要检查有限图接线及数值误差。

参数盒内 \(\lambda_k=1+h(ikB-\frac12k^2S^2)+O(h\Delta x^2)\)，\(h\) 与 \(\Delta x^2\) 同阶，模式个数有限，所以在精确实数算术下，值及其光滑参数导数均具有 \(O(M^{-2})\) 误差。协议中的具体常数门属于预定数值验收，不将其说成已证明的全浮点上界。

## 5. 完整 tangent 与 transpose adjoint

grid_forward.py 对每个实际 stencil 求六参数切向，包括
\[
f_\alpha\,hS\,dS\,\frac{v_{j-1}-2v_j+v_{j+1}}{\Delta x^2},
\quad
f_\alpha\,h\,dB\,\frac{v_{j+1}-v_{j-1}}{2\Delta x},
\quad
-\alpha h\,dr\,v_j^{n+1}.
\]
terminal head tangent 在第 0 层，encoder tangent 在 (4) 的读出。不能只保留运行项或只保留 terminal 项。

grid_adjoint.py 另用实际算子的转置：
\[
\bar v_i^n=f_\alpha(p_0\bar v_i^{n+1}
+p_-\bar v_{i+1}^{n+1}+p_+\bar v_{i-1}^{n+1}).
\]
它保存每层 adjoint，分别累计 encoder、B、S、r、head cotangent，最后按 profile Jacobian 汇总 policy 的三条路。它从 moment seed=1 反向，再用 \(-1/(\alpha M)\) 得 utility 梯度。这样保留独立的外部 moment 梯度，而非仅有一份 CE 梯度数组。

| 层次 | 参考/实现 | 能证明或检查的范围 |
|---|---|---|
| 连续解析 | 有限 Fourier 热半群 (1)(2) | 指定有界连续制造族 |
| 有限解析 | 特征值幂 (5)(6) | 指定 stencil 与精确频带读出 |
| 实际算法 | 局部 primal+tangent、另写转置 adjoint | 冻结数值图的完整链 |
| 参数差分 | M32，六坐标、两步长、双侧 | 实际有限目标的独立方向对照 |

不能只因梯度非零或两种实现数组不同，就判导数正确。六个故意漏链版本必须逐项与已存 FD 见证比较；至少指定参数坐标上的一个误差超过 \(\max(10e_{\rm good},10^{-7})\)。不会为负例重新运行 FD。

## 6. 同参下 NDU 与外部 CE 的信用差异

本片 \(\rho=\kappa=0\)，两种终端权重都归一化。这不能为非零 cubic 的信用质量小于 1 结论提供数值资格。不过 \(\eta=2\beta\) 仍与 NDU 风险幅度不同。

取有界观测函数 \(\phi(X_T)\)。记 \(Q_q=P_T\phi^q(x_0)\)。两种 credit 对该函数的期望分别为
\[
Q_2/Q_1,\qquad Q_3/Q_2.
\tag{7}
\]
运行因子在归一化中抵消。\(Q_3\) 是 degree9 的有限 Fourier 卷积，另做一次纯解析参考评价，不增加第三个网格目标。

由 Cauchy–Schwarz，
\(Q_2^2\le Q_1Q_3\)。因 \(S>0,T>0\) 的 wrapped Brownian law 有正密度且 \(\phi\) 非常数，不等式严格，所以 (7) 两项确实不同。源码保存完整三阶 moment 与比值后才检查固定 \(10^{-8}\) 数值见证。实数严格性不被当作任何任意 precision 下自动可分辨的保证。

同样 \(C_{2\beta}\le C_\beta\)，本点数值门预定要求差超过 \(10^{-8}\)。若门未通过，按原失败保留，不改参数去制造差异。

## 7. 原件、费用与范围

协议固定 8 个 base 网格图、48 个 FD 网格 forward、8 个 good adjoint、12 个 omission adjoint、11 个解析 reference。记录算子调用、stencil/tangent/adjoint 单元进入和完成、特殊函数调用及归约数；这不是实际硬件 FLOPs。所有完整数值返回、梯度数组和 FD/遗漏比较先保存，再执行验收断言。

forward 逐层保存 little-endian F64；失败时只声明实际存在的完整前缀。完成计算与完成持久化分开，OS/磁盘失败不被隐去。若 archive 超过事先 32MiB transport 门，保留原 ZIP 和全部目录并报 transport 失败，不删原件来通过门。

本片只验证一个固定有界周期例。没有训练、没有自然媒体、没有新 target law、没有未知 posterior 学习、没有旧400/旧H1调用，也不声称已测试 state-dependent policy、非零 rho/kappa、随机费用或约束优化成功。

## 来源

参数切向主证明：
https://github.com/TrillionniumFoundation/hepta-private-ci/tree/aff8358511f06df758b65dcf24e698bd4a74ec2d/experiments/multimodal_output_portfolio/continuous_ndu_parameter_gradients_20261225 。

共同常数 A 连续时钟来源为 commit7375be7da782e54683699cd15f6cafb0871fef7d。本片独立设计，不重复其四网格制造解；上一片已发表结果0d3f251aa8340a10beed7e4c0424f1862586db37不会被重跑或算成本片证据。
