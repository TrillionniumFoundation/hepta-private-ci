# 由端点直接构造最小能量参数场：可达性、共享约束与实际数值验证

日期：2026-12-17（America/New_York）。这是原 PFT 反向权重问题的一个正面、可执行子问题：在明确动力学、可写参数和能量准则后，直接构造参数场。本文的全局最优来自解析证明；数值结果检验实现及独立前向积分，没有把离散测试当作证明。

## 数值参考版本 V2：修复与验收范围

当前 endpoint_controls.py 与 shared_affine/shared_affine_moments.py 使用稳定
数值实现 V2。原 V1 源码及当时参与的测试、qualifier 已完整归档到 [reference_v1/](reference_v1/)，
原 17 项与 6 项回执、失败边界记录保持原件。numeric_v2/ 保存新冻结 manifest、
39 项测试回执、完整日志和边界输出。旧回执仅支持它绑定的旧源，不作为 V2 验收。

V1 在纯收缩 M=1e-8 时曾返回负尺度；M=1e-10 时曾返回尺度
1.9073486328125e-6 和方向错误的控制 a=+24。V2 采用同一解析路径的非负和：

    u = t/T
    M(u) = sinh((1-u)D)/sinh(D) + M_final*sinh(uD)/sinh(D)
    c(u) = c_final*sinh(uD)/sinh(D)

比值使用 log、expm1 与小 D 的 sinhc 展开评价。对 c!=0，控制使用

    theta0 = asinh((M^2-1-c^2)/(2M|c|))
    a(t) = (D/T)tanh(theta0+uD)
    b(t) = sign(c)(D/T)sech(theta0+uD)

theta0 的比值在构造阶段从输入 binary64 的精确 Fraction 形成，避免浮点平方
溢出或小 c² 丢失；后续路径仍是 binary64。纯缩放 c=0 直接使用恒定控制
a=log(M)/T、b=0。完整流、导数和控制一起修复，不依赖仅在终点返回请求值。

能量改为以总路径长度计算 L²/(2T)，并用 frexp/ldexp 管理指数；时间先归一化为
t/T。单端点 affine 的完整流改用 logcosh 与带符号 logsinh/cosh 比值。
真实回执中，T=1e-308 和 T=1e308 的齐次 1→2 能量分别为
2.4022650695910073e307、2.402265069591006e-309；
1e200→-1e200 的完整流得到有限的
(1.0, -2.0000000000001617e200)，保留普通浮点舍入误差。

### 不可达与数值不支持分开

UnreachableEndpoints 表示声明动力学下的数学不可达。
NumericalRangeError 表示该 binary64 参考不能表示或区分所请求的量。
精确正斜率 1/10^400 与 10^400 不再被误判为数学不可达。
真实非零能量或控制溢出/下溢也明确报告数值范围错误。

不同端点若在 asinh 变换后舍入为同一值，或不同半径在 log 变换后舍入为同一值，
构造会拒绝。例如 1e200 与其 nextafter 邻居不能静默得到恒等流，同时由
state(T) 硬返回另一个端点。此范围限制独立于原有的角度约定：
齐次模型仍将 64 个 binary64 epsilon 以内的近同向/反向方向视为共线。
这不是任意有限输入的精确实数判定器，也不声称所有病态矩阵作用都能准确表示。

### 新实际验收

Mac Python 3.14.3 / NumPy 2.4.2 上首次执行 39/39 通过，失败、错误、跳过均为 0。
其中 23 项是逐字保留的原测试，16 项为新增边界测试；执行前后 7 个源文件摘要一致。
新增验收包括原反例、100 位 Decimal 能量对照、小距离/小时长组合、正有理参数
范围分类，以及 12,000 步独立 RK4 对完整 affine 流两个系数的积分。
这次 0.402542625 秒是测试耗时，不是训练加速测量。

- 源 manifest：4015b106d9e222a36d8af13586de8ab26f46258e
- 新回执：e671fed674099017f95754b12f36d8023ce3a8ec
- 完整 test.log：41733cd759b1c0781fe50ec36dc7446233b086e8
- 边界输出：91bcea52713ec502d95b734cb1a62ba96e6832f1
- 远程执行原件：dd0fd8f329d2b3d58b4df4a0251165301b8c20d1
- 修复说明与数学复核：836767fc9d3df6d3205e9a59738126302bf4999f

所有结论仍限定于声明的确定性控制模型和能量准则。未执行新的 LLM forward，
未恢复历史 checkpoint，未以此证明物理去中心化训练或同质量训练加速。

完整修复审阅见 [NUMERICAL_REPAIR_V2.md](numeric_v2/NUMERICAL_REPAIR_V2.md)，原始[执行回执](numeric_v2/RECEIPT.json)、[边界输出](numeric_v2/BOUNDARY_RESULTS.json)和[日志](numeric_v2/test.log)保持原件。根审阅另作66项来源、字节、摘要和结果绑定核对，见[ROOT_INDEPENDENT_READBACK.json](numeric_v2/ROOT_INDEPENDENT_READBACK.json)。

当前V2复现命令（输出目录必须尚不存在）：

~~~bash
python3 qualify_stable_endpoint_v2.py --output /tmp/pft-endpoint-v2-recheck
~~~

原V1失败见[独立审阅](INDEPENDENT_IMPLEMENTATION_REVIEW.zh-CN.md)及[边界观察转录](NUMERICAL_BOUNDARY_FINDINGS_V1.json)，不会因修复而删除。

## 1. 先固定变量和待求对象

本节的状态 \(h(t)\) 是选定神经算子内的向量，参数场是随深度或时间变化的 \(A(t)\)，或标量仿射系数 \(a(t),b(t)\)。已知端点为该算子中的数值 \(h(0)=x,h(T)=y\)。

这与原 PFT 论文中的训练状态 \(X=(U,M,C)\)、效用 \(Y\)、鞅系数 \(Z\) 是不同的变量定义。要接入 PFT，必须显式给出参数状态和算子状态的联合动力学。prompt 只有在编码器已定义时才给出数值 \(x\)；答案文本也不会自行给出唯一的数值隐状态 \(y\)。以下构造选择指定模型和目标下的最优参数场，未假定能恢复历史 checkpoint。

本目录包含三个接口：

| 接口 | 已给约束 | 直接返回的对象 |
|---|---|---|
| HomogeneousPath.from_endpoints | \(\dot h=A(t)h,\ x,y,T\) | rank-one 最小能量矩阵场及其完整线性流 |
| AffineScalarPath.from_endpoints | \(\dot h=a(t)h+b(t),\ x,y,T\) | 最小能量标量仿射参数场及完整仿射流 |
| AffineSharedPath.from_flow | 所有样本共享终态 \(q\mapsto Mq+c,\ M>0\) | 满足整个共享映射的最小能量参数场 |

## 2. 齐次矩阵场：全局闭式解

考虑 \(A\in L^2([0,T];\mathbb R^{d\times d})\)，目标

\[
J(A)=\frac12\int_0^T\|A(t)\|_F^2\,dt,\qquad \dot h=A(t)h.
\]

设 \(d\ge2\)，\(x,y\ne0\)。令 \(r_0=\|x\|,r_1=\|y\|\)，\(u_0=x/r_0\)，\(\alpha\in[0,\pi]\) 是端点方向夹角。沿球面最短弧选单位切向量 \(v_0\)，定义

\[
a=\frac{\log(r_1/r_0)}{T},\qquad b=\frac{\alpha}{T},
\]
\[
u(t)=\cos(bt)u_0+\sin(bt)v_0,\quad
v(t)=-\sin(bt)u_0+\cos(bt)v_0,
\]
\[
h_*(t)=r_0e^{at}u(t),\qquad
A_*(t)=(a u(t)+b v(t))u(t)^\top.
\]

最小能量恰为

\[
\boxed{J_*=\frac{\log^2(r_1/r_0)+\alpha^2}{2T}}.
\]

**证明。** 对任意非零状态路径，满足 \(A h=\dot h\) 的最小 Frobenius 范数矩阵为
\(A_0=\dot h\,h^\top/\|h\|^2\)。任意其余可行矩阵写作 \(A_0+K\)，其中 \(Kh=0\)，且 \(\langle A_0,K\rangle_F=0\)。因此逐时消去 \(K\) 不改变该状态路径而降低能量。写 \(h=e^z u,\|u\|=1\)，则
\(\|A_0\|_F^2=\dot z^2+\|\dot u\|^2\)。Cauchy–Schwarz 分别给出径向下界 \((z_T-z_0)^2/T\) 和球面长度下界 \(\alpha^2/T\)。径向恒速与球面最短弧恒速同时达到等号，得到上述全局最优。

有限 \(L^2\) 齐次控制生成可逆流；单个零端点与非零端点不能互达。两个零端点以 \(A=0\) 达到零能量。在 \(d=1\) 时只允许同号非零端点；相反符号不可达。反向平行端点在 \(d\ge2\) 有多条最短球面弧，所以最优参数场可以不唯一。实现选择一个确定性切向量并明确返回 antipodal 标记。

### 前后向两点方程

取 Hamiltonian \(\mathcal H=\frac12\|A\|_F^2+p^\top Ah\)。对 \(A\) 极小化得 \(A=-ph^\top\)，从而

\[
\dot h=-\|h\|^2p,\qquad
\dot p=\|p\|^2h,\qquad h(0)=x,\ h(T)=y.
\]

闭式 costate 为 \(p_*(t)=-(a u(t)+b v(t))/(r_0e^{at})\)。这是真正由两个端点构造的确定性前后向边值系统。这里的 \(p\) 是 PMP costate；硬末端约束的乘子并不等于已经给定的 BSDE utility 终端函数。若嵌入零扩散前后向随机系统，必须另外声明 \(\Sigma=0,Z=0\) 的定义，不能把本结果替换成原论文未给出的随机 FBSDE 解。

### 对其他输入的完整作用

同一场对任意另一个输入都有作用。在平面基 \([u_0,v_0]\) 中，其基本解为

\[
F(t)=R(bt)
\begin{pmatrix}
e^{at} & bt\,\operatorname{exprel}(at)\\
0&1
\end{pmatrix},\qquad
\operatorname{exprel}(z)=\frac{e^z-1}{z},\
\operatorname{exprel}(0)=1.
\]

在该平面的正交补上为恒等。仅拟合 \(x\mapsto y\) 不会自动保护平面内的其他输入；本实现返回完整 \(F\) 以便真实检查这一影响。

## 3. 标量仿射场：任意实端点可达

考虑

\[
\dot h=a(t)h+b(t),\qquad
J=\frac12\int_0^T(a^2+b^2)\,dt.
\]

对指定 \(h,\dot h\)，逐时最小范数控制为

\[
(a,b)=\frac{\dot h}{1+h^2}(h,1).
\]

于是能量化为 \(\frac12\int \dot h^2/(1+h^2)\,dt\)。作 \(z=\operatorname{asinh}h\)，该目标恰为 \(\frac12\int\dot z^2dt\)。因此令

\[
z_0=\operatorname{asinh}x,\quad
v=\frac{\operatorname{asinh}y-\operatorname{asinh}x}{T},
\]
\[
h_*(t)=\sinh(z_0+vt),\quad
a_*(t)=v\tanh(z_0+vt),\quad
b_*(t)=v\,\operatorname{sech}(z_0+vt)
\]

即得任意实端点的全局最优场，且

\[
\boxed{J_*=\frac{(\operatorname{asinh}y-\operatorname{asinh}x)^2}{2T}}.
\]

对应 \(p=-v\operatorname{sech}(z_0+vt)\) 满足
\(\dot h=-(1+h^2)p,\ \dot p=h p^2\)。
完整共享仿射流为

\[
q\longmapsto M(t)q+c(t),\quad
M(t)=\frac{\cosh(z_0+vt)}{\cosh z_0},\quad
c(t)=\frac{\sinh(vt)}{\cosh z_0}.
\]

## 4. 多样本共享仿射场：双曲距离给出全局最优能量

若多个端点要求同一控制，则必须存在 \(M>0,c\)，使每个样本满足 \(y_i=Mx_i+c\)。至少两个不同 \(x_i\) 确定唯一 \(M,c\)；其余样本要满足同一映射。两点排序被翻转、或者多个不同输入被精确合并，都不属于本类可逆标量流。只观测同一个 \(x\) 时退回上一节的一对端点选择问题。

对整个流有 \(M'=aM,\ c'=ac+b\)。令

\[
r=1/M,\qquad q=c/M.
\]

则 \(r'=-ar,\ q'=br\)，因此

\[
a^2+b^2=\frac{r'^2+q'^2}{r^2}.
\]

能量正是上半平面的双曲路径能量，端点为 \((q,r)=(0,1)\) 和 \((c/M,1/M)\)。其距离是

\[
D=\operatorname{acosh}\frac{M^2+c^2+1}{2M}
=2\operatorname{asinh}\frac{\sqrt{(M-1)^2+c^2}}{2\sqrt M}.
\]

代码使用右侧数值更稳定的距离表达式。Cauchy–Schwarz 与最短路径长度给出 \(J\ge D^2/(2T)\)，恒速双曲测地线达到等号。

令 \(s=t/T,\ \gamma=(1+c^2-M^2)/(2M)\)，当 \(D>0\) 时，

\[
k(s)=\frac{\sinh(sD)}{\sinh D},\quad
M(t)=\cosh(sD)-\gamma k(s),\quad c(t)=c\,k(s),
\]
\[
a(t)=\frac{M'(t)}{M(t)},\qquad
b(t)=\frac{cD}{T\sinh D\,M(t)},\qquad
\boxed{J_*=\frac{D^2}{2T}}.
\]

在 hyperboloid 坐标中，该路径为
\((\cosh(sD),c k(s),\gamma k(s))\)，直接验证位于单位双曲面且速度恒为 \(D/T\)。其上半平面对应 \(r>0\)，故整个 \(M(t)>0\)。\(D=0\) 是恒等流与零控制。

单对端点允许优化 \(M\)。在 \(c=y-Mx\) 下，\(\cosh D\) 的唯一最小点为
\(M_*=\sqrt{(1+y^2)/(1+x^2)}\)，从而 \(D=|\operatorname{asinh}y-\operatorname{asinh}x|\)，精确恢复上一节。两种推导相互一致。

双曲距离是标准几何量，本工作没有将该公式宣称为新发现；相关标准定义也见 [Mathlib 上半平面度量](https://leanprover-community.github.io/mathlib4_docs/Mathlib/Analysis/Complex/UpperHalfPlane/Metric.html)。本目录提供的是与所声明控制能量、共享样本约束及可执行参数场之间的完整推导。引用 Mathlib 不表示本 Python 实现或本整篇推导已经由 Lean 形式化验证。

上述“能量”是所声明的参数控制平方范数目标，不是设备耗电、GPU运行时间或大模型的泛化误差。

## 5. V1 历史冻结数值结果

[冻结回执](frozen_run_v1/ENDPOINT_CONTROL_RECEIPT.json) 绑定四个源文件的执行前后 SHA-256。共 **17/17 tests**，涵盖随机端点、rank-one、PMP 符号、完整流的独立 RK4、扰动路径能量、零端点、反向端点、共享约束与无效输入。不是把早先12项与最终17项加成29项独立覆盖。

| 实际计算 | 结果 |
|---|---:|
| 齐次 \((1,0,0)\to(0,2,0),T=1.7\) | 最小能量 0.8670159159383943；RK4端点误差 \(3.56\times10^{-13}\) 以下 |
| 齐次 \((1,0)\to(-1,0),T=1\) | 最小能量 \(\pi^2/2\)；保留反向端点多解；RK4端点误差 \(9.77\times10^{-12}\) 以下 |
| 四个输入共享平移 \(q\mapsto q+2\) | 最小能量 1.553638799791392，常数平移控制能量2；端点误差 \(8.75\times10^{-14}\) 以下 |
| 只拟合 \(0\to2\) 后作用于 \([-1,0,1,2]\) | 输出约 \([-0.2361,2,4.2361,6.4721]\)，不能满足共同平移目标 \([1,2,3,4]\) |
| 共享线性流终态 \(\operatorname{diag}(-1,-2)\) | 给定时变构造的RK4误差 \(2.59\times10^{-12}\) 以下；不声称该构造能量最优 |

最后一个终态虽行列式为正、可由时变 \(A(t)\) 达到，却不存在实常数生成元：任何 \(A\) 与 \(e^A\) 交换；互异负对角元素迫使实 \(A\) 对角，而实对角指数不能为负。可达性与存在常数权重矩阵对数不同。

V1复现方式：进入reference_v1目录后执行
    python3 qualify_endpoint_controls.py --output /tmp/pft-endpoint-controls-v1-recheck

依赖 NumPy；冻结环境为 Python3.12.16、NumPy2.3.5。实现是 binary64 参考，接近共线方向使用公开的64eps阈值，极大指数、有限精度消去和下溢不被包装成全实数范围的数值保证。没有模型checkpoint、训练优化器、新LLM forward或分布式提速测量。

## 6. 对 Hepta Neuron、去中心化与 HIA 的直接含义

这些构造可作为具有明确动力学的 Cell 算子：模型编译器输入端点、允许的参数通道和能量度量，输出候选场、完整共享流与最小能量。shared flow 是可并行检查的对象；逐输入独立求场不能代替共享控制一致性。

与既有 ridge 路线不同，以上正面构造直接选择连续参数场。它们还需要真实 encoder/decoder、保护任务、离散执行误差、可写权重布局和实际效用验证，才能成为模型编辑结果。对一般 Transformer 的全参数控制还需要额外的架构可达性与计算条件。

HIA 可以承载固定布局的场系数、可重放的离散算子及版本绑定；它不能替代缺失的端点信息或把不一致的共享目标变成可达。闭式解的计算收益首先是这些已声明算子内部无需迭代优化，不能直接换算成同质量大模型训练的总体加速。

分片直接求解见 [共享端点统计量](shared_affine/README.zh-CN.md)。完整独立推导审阅见 [单端点审阅](ENDPOINT_MINIMUM_ENERGY_REVIEW.zh-CN.md) 与[共享控制证明](SHARED_ENDPOINT_CONTROL_PROOF.zh-CN.md)。未解决的全模型质量和完整去中心化成本仍由上层 BLOCKERS.json 跟踪。

共享矩阵的精确诊断与12项实际测试另见[shared_homogeneous](shared_homogeneous/SHARED_MOMENT_REFERENCE.zh-CN.md)，其中可达性与一般最小能量求解分别标明。
