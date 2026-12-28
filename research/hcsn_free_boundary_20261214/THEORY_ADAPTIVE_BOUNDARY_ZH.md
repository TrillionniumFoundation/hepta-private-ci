# 独立阈值记忆驱动的 shape-dependent 边界

## 1. 定义与物理参数域

固定原盒的七个中心物理参数，仅令流动性参数变化：

\[
\ell(z)=.035+\varepsilon\tanh z,\quad
b(z)=\log\frac{B(\ell(z))}{B_0},\quad
B_0=B(.035),\quad a=\log(V/B_0),\quad x=a-b(z).
\]

B0 是固定参考，不随当前参数扰动重新定义。B(ell) 由已有双贴合闭式匹配给出，包含内生 recovery 与 alpha 的变化；C/P 不同比例缩放。这里是 [货币 gauge 图](THEORY_BOUNDARY_GRAPH_ZH.md) 之外的新候选设计，而不是原金融模型已有的神经定理。

基础振幅 epsilon=.0004 对所有有限实 z 给出 `ell∈(.0346,.0354)`。诊断允许 `epsilon∈[.0001,.00049]`，仍有 `ell∈(.03451,.03549)`，严格留在原 `[.0345,.0355]` 输入盒内；其余七维保持中心。这只保证物理输入范围，精确匹配的充分可行性不等式还须成立，数值入口继续检查。它也不证明 x 轨迹留在 degree16 的 `[-.08,.08]`。

神经动力学明确另行定义为

\[
\dot a=F=-(1+.25A/(1+A))(x-.05)-1.62R+h+u,\quad
\dot h=.03(1.62R-h),\quad
\dot z=Z=\eta(\chi x-z).
\]

当前两单元诊断取 chi=2，`u1=0,u2=w*b1/.001`。A/R 是当前 ell、当前 x 的静态特征；F、恢复方程和适应方程是新增建模假设。价值函数本身没有被证明等于生物力。

## 2. 可逆坐标与真正移动的阈值面

从 `(x,h,z)` 到 `(a,h,z)` 的 Jacobian 为

\[
DT=\begin{pmatrix}1&0&b_z\\0&1&0\\0&0&1\end{pmatrix},\qquad
b_z=\frac{B_\ell}{B}\,\varepsilon\operatorname{sech}^2z.
\]

只要 B>0 且分支光滑，行列式恒为 1，逆映射就是 `x=a-b(z)`；**不要求 B_ell 非零**。B_ell 为零影响消息灵敏度，不造成此三角坐标变换奇异。大 b_z 仍可能使数值条件变差；行列式为 1 不等于条件数为 1。

因此相对坐标的精确方程为

\[
\dot x=F-b_z Z,
\]

没有 gauge 图的 `1+kappa sech²x` 分母，因为 z 是独立状态。删除运输项通常改变模型。

这里的阈值集合为 `x=0`，即 `a=b(z)` 或 `V=B(ell(z))`。当 `B_ell*epsilon sech²z` 非零时，同一个 a 可因不同 z 处于阈值两侧；与固定 beta 的 gauge 图交点 `V*=B0 exp(beta)` 不同。真实阈值运动还需 `Z!=0`，仅 B_ell 非零而 z 静止并不会移动阈值。

若 eta>0 且已经另行保证 `|x|<=X`，则

\[
z(t)=e^{-\eta t}z_0+\eta\chi\int_0^t e^{-\eta(t-s)}x(s)\,ds,
\quad |z(t)|\le\max\{|z_0|,|\chi|X\}.
\]

这给出条件性的适应态界；它不能反过来当作尚未证明的 x 域不变性。tanh 在大 |z| 时仍可能造成消息梯度变小。

## 3. BP 与初值语义

在精确可行分支、B>0、紧致合法轨迹管状区域和 C1 驱动下，绝对坐标的整个向量场 C1，有限时解对初值/参数 C1。双贴合通道跨 x=0 的一阶匹配可以支持这一结论；它不提供双侧二阶导数或事件时刻导数。

固定绝对 a、z 时，对参数 theta 有 `partial_theta x=-partial_theta b`；固定 x、z 时则须令 `partial_theta a=partial_theta b`。在当前绝对坐标实现中，fixed_a 的初始状态 Jacobian 为零，fixed_x 的初始 a Jacobian 必须保留。基础时刻二者可以产生完全相同的轨迹，但参数梯度不同。

用绝对坐标训练只需 B 的一阶导数。若对相对向量场 `F-b_z Z` 求一阶 Jacobian，则会出现

\[
b_{zz}=\left(\frac{B_{\ell\ell}}B-\frac{B_\ell^2}{B^2}\right)\ell_z^2
+\frac{B_\ell}B\ell_{zz},\quad
\ell_{zz}=-2\varepsilon\operatorname{sech}^2z\tanh z.
\]

所以相对实现需要额外的 B_ell_ell；这与通道对 x 的二阶不可微是不同问题。不能把 `imag(B(ell+i*h))/h` 当作可继续复数步长求导的解析函数。当前参考只对绝对向量场作一次局部复数步长求导；相对求解器仅使用 B_ell 数值作独立轨迹对照。

## 4. B_ell 非零的条件与已有实测

为避免与绝对状态 a 混淆，下文把金融对数漂移记作 `a_f=(r-delta)/sigma²-1/2`。令 `q=r+ell,zeta=sqrt(a_f²+2r/sigma²),omega=sqrt(a_f²+2q/sigma²)`，以及

`p=P/m,w=C/(mq),D=exp(-qm)(p-w),L_M=C+(1-exp(-qm))(p-w),L_E=L_M-tax*C`。

用 [已核验 tail 函数](TAYLOR_REMAINDER_ZH.md) 定义 `Uq=tail(omega,a_f),Tq=tail(omega,omega),Ur=tail(zeta,a_f),Tr=tail(zeta,omega)`。匹配式为

\[
N=\frac{L_M}{\omega-a_f}+DU_q+wT_q,\quad
K=\tfrac12\sigma^2(1+\omega+a_f)+T_q/m,\quad s=N/K,
\]
\[
B=c_E\left[\frac{L_E}{\zeta-a_f}+DU_r+(w-s/m)T_r\right],\qquad
c_E=\frac2{\sigma^2(\zeta+a_f+1)}.
\]

七个基础物理参数固定时 c_E、Ur、zeta 都不随 ell 变化。于是

\[
B_\ell=c_E\left[\frac{L_E'}{\zeta-a_f}+D'U_r+(w'-s'/m)T_r+(w-s/m)T_r'\right],\quad
s'=(N'K-NK')/K^2.
\]

其中 `omega'=1/(sigma² omega),w'=-w/q,D'=-mD+exp(-qm)w/q`，`L_E'=L_M'=mD+(1-exp(-qm))w/q`；N'/K' 按普通乘除链计算，Tq 必须沿两个参数同时变化的对角线求导。**非零条件**就是上述方括号不为零；仅凭流动性风险直觉不能忽略内生 s/alpha 的变化而断言其符号。

若用经过验证的解析/区间界证明该括号在区间上一致正，则 B_ell>0，且有限 z 上 epsilon>0 时 b_z>0。若只知道单点 B_ell 确实非零，连续性给出某个邻域，但不给可声明的区间宽度。浮点采样不能替代这两个前提的严格验证。

当前 `adaptive_boundary_reference_v1.json` 以 65 位 mpmath **连续 tail 积分**独立对照闭式复数步长，在五个 ell 点得到以下代表值：

| ell | B | B_ell |
|---:|---:|---:|
| .0346 | 57.62641476357434 | 498.1815159696125 |
| .0350 | 57.82564706133400 | 497.9799872074700 |
| .0354 | 58.02479876484065 | 497.7785446978251 |

五点最大导数差为 `5.18e-12`，它支持此局部设计中的非退化性，但**不是整个 [.03451,.03549] 上单调性或可行性的证明**。该区间认证可以另作独立版本，不能由这张表推出。

## 5. 闭式实现为何允许局部复数步长

在实正 q、正方差及可行匹配分支附近，根号取正实根的连续主支，B>0 后 log 亦有局部解析支。`omega-a_f>0`；`zeta-omega` 因 ell>0 不为零；s 的分母 K 为正。`tail(omega,omega)` 的表面 0/0 必须使用其解析对角极限，而不是让浮点等值判断决定公式。

CDF 用支持复数的 `scipy.special.erfc/ndtr`。数值主体不能用 float 转换、绝对值或裁剪抹掉虚部；入口的 real-side guard 只选择同一已准许的局部分支。通道按实部 x 的符号选择该侧解析延拓，复数输入只是求导探针，不是复杂值神经状态，也没有让跨零整体变成全纯函数。

当前实现满足这些结构条件；局部步长为 `1e-28`。一次复数步长只是导数算法，仍需数值对照，不能作为误差定理。其接受范围由冻结协议和实际回执定义。

## 6. 已执行的有限证据与剩余问题

`adaptive_boundary_reference.py` 在两单元、6 状态、64 个 RK4 步、T=.2 上执行了三参数 `(w,eta,epsilon)` 的离散反向伴随；协议、全部扰动损失、轨迹与边界消息已保存。11 项检查通过，首个环境中断没有数值结果，同一源码恢复执行的身份另存。

- reverse adjoint 与全轨迹重积分中心差分最大差 `4.76e-10`；原坐标与带完整运输项的独立相对 DOP853 端点差 `6.80e-12`。
- 删除运输项的反例差 `1.25885e-4`，不能当成同一网络的等价实现。
- 两个边界消息的实际变化约 `1.209e-4`、`8.133e-5`；固定 x=.02 而改变 ell 的归一化 A/R 最大变化 `7.205e-5`，此变化区别于共同货币 gauge。
- 两种初值政策的基础轨迹逐位相同，epsilon 梯度却相差约 `.109904`；分别保留初值链是必要的。

这些都是有限 FP64 参考证据。DOP853 不是严格连续流 oracle，节点 guard 不是整条路径的域不变性证明；没有把旧周期、GPU精度、FP32、HIA原生算术或任务表现转移到本图。

因为 ell、h、z 和驱动随状态共同演化，真正的金融价值问题通常是包含额外状态的 PDE/停止问题，不能把冻结 ell 的价函数直接当作该问题的解。原论文及定常复用条件见 [移动边界理论](../hcsn_free_boundary_20261213/MOVING_BOUNDARY_THEORY_ZH.md)。本设计已经增加独立阈值记忆和真实边界通信；自主尖峰、稳定周期、全模态任务质量、训练/能耗优势仍须分别建立。
