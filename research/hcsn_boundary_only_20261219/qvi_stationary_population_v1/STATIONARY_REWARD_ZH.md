# 固定边界、负漂移的精确再生稳态

本稿为真实固定绝对 reset 模型的解析补充，不修改已冻结的 meanfield v1/v2，也不把稳态矩代替瞬态历史积分。物理过程与 [QVI_MEANFIELD_RESET_ZH.md](../theory_dynamic_v1/QVI_MEANFIELD_RESET_ZH.md) 相同；这里额外要求边界 b 为常数，漂移 μ=−v<0。令

\[
D=\sigma^2/2>0,\quad d=H-b>0,\quad r>0,\quad
C(x)=\frac g\lambda(e^{-\lambda x}-1+\lambda x),\quad
P(x)=(1+\lambda x)e^{-\lambda x}.
\]

活动期间的 gap 满足 `dX=−v dt+sqrt(2D)dW`，从 d 出发，首次命中0时进入长度 r 的不应期，再从 d 释放。两个通道在不应期取0。下面的均值包含活动概率，绝不是“给定仍活动”的条件均值。对原 QVI 参数，`g=a/ρ`、`λ(v+Dλ)=ρ`；分析允许任意正 λ、g。

## 1. Green 占据核与归一化

单次活动片段的期望占据密度是

\[
G_d(x)=\begin{cases}
v^{-1}(1-e^{-vx/D}),&0<x\le d,\\
v^{-1}(1-e^{-vd/D})e^{-v(x-d)/D},&x\ge d.
\end{cases}\tag{1}
\]

可直接检验：G 在 d 连续，`G(0)=0`，无穷处可积；d 处的导数跳跃为 `−1/D`，因此分布意义下

\[
D\partial_{xx}G+v\partial_xG=-\delta_d.
\]

这也是 killed diffusion 的 Green 核。等价地，对非负可积奖励 φ，`F_φ(d)=∫φ(x)G_d(x)dx` 满足 backward Poisson 方程

\[
DF_\phi''(d)-vF_\phi'(d)=-\phi(d),\qquad F_\phi(0)=0,
\tag{2}
\]

排除无穷处的爆炸齐次项 `exp(vd/D)`。下述解至多二次增长；(1) 也直接给出其积分识别，避免只凭 ODE 猜解。

活动时间 T 与周期长度 Z 为

\[
T=\int G_d(x)dx=\frac d v,\qquad Z=r+T.
\]

再生稳态的活动密度、等待年龄密度和事件率分别为

\[
p_\infty(x)=j_0G_d(x),\qquad q_\infty(a)=j_0\ (0<a<r),
\qquad \boxed{j_0=Z^{-1}=\frac v{d+vr}.}\tag{3}
\]

两部分总质量为1；活动质量 `d/(d+vr)`，等待质量 `vr/(d+vr)`。等待态必须保留年龄才能描述时间演化，这里均匀年龄密度只属于稳态。`C(x)<=gx`、`0<P(x)<=1`，而 (1) 的一阶矩有限，因此下面的 renewal-reward 均值均存在。

## 2. 四个闭式占据矩

记 `E=exp(−λd)`、`N=1−E`、`A=v+Dλ`。常数、位置与指数奖励的 Poisson 解为

\[
T=\frac d v,\qquad
F_x=\frac{d^2}{2v}+\frac{Dd}{v^2},\qquad
F_e=\frac{1-e^{-\lambda d}}{\lambda(v+D\lambda)}.
\tag{4}
\]

由奖励的线性性，

\[
\boxed{F_C=\frac g\lambda(F_e-T+\lambda F_x),}\tag{5}
\]
\[
\boxed{F_P=F_e-\lambda\partial_\lambda F_e
=\frac{(2v+3D\lambda)N}{\lambda(v+D\lambda)^2}
-\frac{dE}{v+D\lambda}.}\tag{6}
\]

式 (6) 的 λ 导数把 v、D 固定：这是对被积奖励 `e^(−λx)` 的参数求导。即便物理参数满足 `λ(v+Dλ)=ρ`，也不能先写 `F_e=N/ρ`，再在保持 ρ 不变时求同一个 λ 导数；那会漏项。

最终的精确总体均值是

\[
\boxed{\overline C=F_C/Z,\qquad \overline P=F_P/Z.}\tag{7}
\]

`F_P/T` 是另一种条件均值，不能替换当前控制器中的 `F_P/Z`。这些表达式要求每个神经元已经处于其对应常边界的再生稳态；仅仅把瞬时 b(t) 代入 (7)，不会得到真实动态通道。

## 3. 边界导数及形状

所有 d 导数固定 v、D、λ、g、r。固定 H 后，`∂_b=−∂_d`。

\[
F_C'=\frac g\lambda\left(\frac E A-\frac1v+
\frac{\lambda d}v+\frac{\lambda D}{v^2}\right),\quad
F_C''=g\left(\frac1v-\frac E A\right)>0,
\tag{8}
\]
\[
F_P'=E\left(\frac{v+2D\lambda}{A^2}+\frac{\lambda d}A\right)>0,
\quad F_P''=-\lambda^2 E\left(\frac D{A^2}+\frac d A\right)<0.
\tag{9}
\]

任一稳态奖励 M=F/Z 满足

\[
M_d=\frac{F'Z-F/v}{Z^2},\qquad M_b=-M_d,\qquad
\boxed{(j_0)_b=\frac v{(d+vr)^2}=\frac{j_0^2}v.}\tag{10}
\]

令 `L_F=F'Z−F/v`，则 `L_F'=F''Z`。由于 `F_C(0)=0`、`F_C'(0)>0`，L_C 从正值严格增加，故 `Cbar_d>0` 对所有 d>0 成立。对于 Risk，L_P 从 `rF_P'(0)>0` 严格下降；当 d→∞ 时趋于 `−F_P(∞)/v<0`。因此

\[
\boxed{\overline C(d)\text{ 严格递增；}\quad
\overline P(d)\text{ 有且仅有一个内点最大值。}}\tag{11}
\]

`Pbar(0+)=Pbar(∞)=0`：小 gap 时几乎所有质量都在等待，大 gap 时周期很长且大多数活动时间远离风险区。这是固定不应期导致的总体通道形状，不能从单个电位的 `P'(x)<=0` 推断相反结论。

## 4. 稳定计算：避免小 λ 或小 gap 的抵消

直接计算 (5) 会从三个相近数相减。设 `z=λd`、`α=Dλ/v`、`ℓ=D/v`、`L=d+vr`，引入非负余项

\[
R_2=z-N,\quad H_3=N-z+z^2/2,\quad Q_2=N-zE,
\]
\[
K_3=z^2/2-Q_2=\int_0^z t(1-e^{-t})dt,\quad
K_{P3}=2Q_2-z^2E=\int_0^z t^2e^{-t}dt.
\]

定义 `n1=N/z`、`r2=R2/z²`、`h3=H3/z³`、`q2=Q2/z²`、`k3=K3/z³`、`kp3=KP3/z³`，则

\[
B_C=d^3h_3+\tfrac12\ell d^2+\ell^2d,\qquad
B_C'=d^2r_2+\ell d+\ell^2,
\]
\[
F_C=\frac{g\lambda B_C}{v(1+\alpha)},\qquad
F_C'=\frac{g\lambda B_C'}{v(1+\alpha)},\qquad
F_C''=\frac{g\lambda(d n_1+\ell)}{v(1+\alpha)},
\tag{12}
\]
\[
\overline C=\frac{g\lambda B_C}{(1+\alpha)L},\quad
\overline C_d=\frac{g\lambda}{(1+\alpha)L^2}
\left[d^3k_3+\tfrac12\ell d^2+vrB_C'\right].\tag{13}
\]

全部括号内都是非负项。Risk 的稳定表达式为

\[
B_P=(1+2\alpha)d n_1+(1+\alpha)\lambda d^2q_2,\quad
F_P=\frac{B_P}{v(1+\alpha)^2},\quad
\overline P=\frac{B_P}{(1+\alpha)^2L},
\]
\[
\overline P_d=\frac{
vrE[1+2\alpha+(1+\alpha)z]
-\alpha\lambda d^2q_2-(1+\alpha)\lambda^2d^3k_{P3}
}{(1+\alpha)^2L^2}.\tag{14}
\]

Risk 导数在真实峰值附近必须相消；此处应检查绝对或缩放误差，不能要求相对零导数的有限相对误差。

极小 λ 时，直接计算 B_P 的分子和分母可能把接近1的条件 Risk 舍入到略大于1。另设非负余项 `M3=R2−Q2=∫_0^z[1−(1+t)e^{-t}]dt`、`m3=M3/z³`，则条件风险缺口有全正表达式

\[
\delta_P=1-\frac{F_P}{T}
=\frac{\alpha^2+\alpha z r_2+(1+\alpha)z^2m_3}{(1+\alpha)^2}.
\tag{14a}
\]

当计算所得缺口在 [0,1/2] 内，代码使用 `F_P=T(1−δ_P)`、`Pbar=active_mass(1−δ_P)`；否则使用原正值公式。它们是同一实数函数的两个表达式，没有 clip。前一分支的浮点乘法单调性也保证输出不超过相应 T 或 active_mass。第一轮开发中的三个超界末位原样保留，再用同一门槛复核这个修复。

`stationary.py` 在 z≤1/2 用26项交错幂级数直接计算归一化余项；七个级数中最宽的首个省略项界为 `0.5^26/27! < 1.4e−36`。新增 `m3=Σ_{k>=0}(−z)^k(k+1)/(k+3)!`。该界只控制实数截断误差，不包含浮点舍入。z>1/2 使用 expm1 与补偿求和；物理 λ 使用 `2ρ/(v+sqrt(v²+4Dρ))`，避免两个相近正数相减。

代码拒绝非正参数和非有限或已经下溢为0的关键缩放量；某些极端可表示参数仍可能因中间乘方溢出被拒绝。这里没有宣称全浮点输入的误差包络或完整区间算术证明。主接口直接接受 d，避免替调用者猜测 H−b 的输入相消误差。局部 QVI 中心梯度可进一步乘 `B'(c)`，但它仍是固定边界稳态函数的链式导数。

## 5. 精确稳态编辑接口及其边界

在固定输入 u、常边界向量 b 下，原控制器的一个内点平衡必须满足

\[
F_i=\beta_i-w_{Ci}\overline C_i(H_i-b_i)
+w_{Pi}\overline P_i(H_i-b_i)+\sum_jW_{ij}b_j+(Uu)_i=0.
\tag{15}
\]

还需取 `c_i=C_QVI,i(b_i)`，并令总体分布等于 (3)。给定目标 b、u 和固定物理参数，(15) 对 β、wC、wP、W、U 是精确线性约束。多个目标情境与需保留的旧平衡分别增加行；符号、稀疏性约束仍为线性约束，因此可构造最小改动凸编辑问题。是否可行取决于这些行与允许参数域，不能保证任意目标都能实现。

静态边界 Jacobian 的对角贡献为

\[
\partial_{b_i}F_i=w_{Ci}\overline C_{i,d}
-w_{Pi}\overline P_{i,d}+W_{ii};\qquad
\partial_{b_j}F_i=W_{ij}\ (j\ne i).\tag{16}
\]

特别是正 wC 给出正的静态 Call 贡献，仅凭“恢复力”这个名称不能证明闭环稳定。若 F_b 可逆，可得到局部平衡灵敏度 `db/dθ=−F_b^{-1}F_θ`；这不等于全历史过程的时间稳定性。动态稳定性还包含 killed law 与延迟释放的响应核。

本接口不声称保留动态轨迹、保证从冷启动收敛、直接学习任意监督标签、替代一般 BP，或获得 Transformer/SNN 训练速度优势。它提供可精确审计的稳态校准与编辑原语，并把长期持续事件流的适用条件明确限制为 μ<0。
