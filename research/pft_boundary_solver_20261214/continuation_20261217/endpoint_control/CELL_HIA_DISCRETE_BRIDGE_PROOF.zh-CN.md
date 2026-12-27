# 闭式参数场到离散 Cell/HIA 算子的误差桥接

## 结论与范围

本文只讨论已给出的两类最小能量控制场：齐次 rank-one 场 A(t)=w(t)u(t)ᵀ，以及共享标量仿射场的增广矩阵 K(t)。范数均为欧氏范数或其诱导的 operator 2-norm。设 T>0、均匀步数 N≥1、Δ=T/N。

提出的两个 midpoint 冻结界均正确：

\[
\|F(T)-P_N\|_2\le e^{vT}|b|v\,\frac{T^2}{4N}
\quad\text{（齐次场）},
\]

\[
\|F(T)-P_N\|_2\le e^{vT}v^2\,\frac{T^2}{4N}
\quad\text{（共享仿射场，}v=D/T\text{）}.
\]

这两个场还允许证明更强的 O(N⁻²) midpoint 界。若直接编译完整基本解或其精确格点转移，可以消除格点冻结误差，只留下系数计算、量化与执行误差。

本文提供数学误差证明及固定源码版本的语义核对；没有修改数值或原生程序，没有新增硬件执行回执，也没有声称 HIA 已完成端到端训练。

## 1. 精确导数与每步指数

### 1.1 齐次 rank-one 场

取常数 a,b，并在固定正交平面内令

\[
\dot u=bv_t,\quad \dot v_t=-bu,\quad
w=au+bv_t,\quad A=wu^\top,\quad v=\sqrt{a^2+b^2}.
\]

这里 v 是非负速度，v_t 是单位切向量，两者不同。由于 ||u||=||v_t||=1、uᵀv_t=0，

\[
u^\top w=a,\qquad A^2=aA,\qquad \|A\|_2=v.
\]

在当前基 (u,v_t) 中，

\[
A'=\begin{pmatrix}-b^2&ab\\ab&b^2\end{pmatrix},
\quad
A''=\begin{pmatrix}-2ab^2&-2b^3\\-2b^3&2ab^2\end{pmatrix}.
\]

故

\[
\boxed{\|A'\|_2=|b|v,\qquad \|A''\|_2=2b^2v.}
\]

平面正交补上的作用为零。b=0 时场为常数，冻结误差为零。

对任一冻结时刻 τ，

\[
\boxed{
e^{\Delta A(\tau)}
=I+\Delta\operatorname{exprel}(a\Delta)\,
w(\tau)u(\tau)^\top.
}
\]

其中 exprel(z)=(e^z−1)/z、exprel(0)=1。这是精确指数；a=0 时 A²=0，精确退化为 I+ΔA。

### 1.2 共享标量仿射场

令

\[
\dot h=a(t)h+b(t),\qquad
K(t)=\begin{pmatrix}a(t)&b(t)\\0&0\end{pmatrix},\qquad z=(h,1)^\top.
\]

已证明的共享最小能量场满足

\[
a^2+b^2=v^2,\quad a'=b^2,\quad b'=-ab,\quad v=D/T.
\]

因此

\[
\|K\|_2=v,\quad
\|K'\|_2=|b(t)|v\le v^2,\quad
\|K''\|_2=|b(t)|v^2\le v^3.
\]

K'' 的第一行是 (−2ab²,b(a²−b²))，平方范数恰为 b²v⁴。若 B=supₜ|b(t)|，可使用更紧常数 L=vB、M₂=v²B。纯伸缩 b≡0 时冻结误差为零。

取 τ_j=(j+1/2)Δ、a_j=a(τ_j)、b_j=b(τ_j)，则

\[
\boxed{
e^{\Delta K_j}=
\begin{pmatrix}
e^{a_j\Delta}&b_j\Delta\operatorname{exprel}(a_j\Delta)\\
0&1
\end{pmatrix}.
}
\]

即

\[
h_{j+1}=e^{a_j\Delta}h_j+
b_j\Delta\operatorname{exprel}(a_j\Delta).
\]

增广坐标严格保持 1；a_j=0 时使用整个函数的极限，不能执行 0/0。

## 2. 通用 midpoint 冻结界

设 ||G(t)||₂≤v、||G'(t)||₂≤L。G_N 在每个区间取 midpoint 值，P_N 是按时间顺序相乘的精确冻结指数。变常数公式给出

\[
F(T)-P_N
=\int_0^T F(T,s)[G(s)-G_N(s)]F_N(s,0)\,ds.
\]

基本解范数分别不超过 e^{v(T−s)} 与 e^{vs}，乘积只需 e^{vT}。又有

\[
\|G(s)-G(\tau_j)\|_2\le L|s-\tau_j|,
\quad
\int_{j\Delta}^{(j+1)\Delta}|s-\tau_j|\,ds=\Delta^2/4.
\]

所以

\[
\boxed{\|F(T)-P_N\|_2\le e^{vT}L\,\frac{T^2}{4N}.}
\]

代入 L=|b|v 或 L≤v² 即得两个待审界。证明不要求不同时间的矩阵可交换。它约束整个 operator，状态误差另乘初态范数。每个格点前缀 t_m=mΔ 同样满足

\[
\|F(t_m)-P_m\|_2\le e^{vt_m}L\,t_m\Delta/4.
\]

## 3. 更紧的 O(N⁻²) 界

若 ||G''(t)||₂≤M₂，则

\[
\boxed{
\|F(T)-P_N\|_2
\le e^{vT}\left(\frac{M_2}{24}+\frac{vL}{6}\right)
\frac{T^3}{N^2}.
}
\]

证明在单区间 midpoint m 处写

\[
G(s)-G(m)=(s-m)G'(m)+R(s),\quad
\|R(s)\|_2\le M_2(s-m)^2/2.
\]

余项贡献至多 e^{vΔ}M₂Δ³/24。线性项是 ∫(s−m)P(s)ds，其中

\[
P(s)=F(t_{j+1},s)G'(m)e^{(s-t_j)G(m)}.
\]

利用 ∫(s−m)ds=0，将 P(s) 换成 P(s)−P(m)。求导得到 ||P'(s)||₂≤2vL e^{vΔ}，故线性项贡献至多 e^{vΔ}vLΔ³/6。对区间乘积作 telescoping，其余区间范数贡献为 e^{v(T−Δ)}，得到全程界。

两个具体场因此满足

\[
B_{2,\rm hom}
=e^{vT}\left(\frac{b^2v}{12}+\frac{|b|v^2}{6}\right)
\frac{T^3}{N^2},
\]

\[
B_{2,\rm aff}
\le\frac5{24}e^{vT}\frac{v^3T^3}{N^2}
=\frac5{24}e^D\frac{D^3}{N^2}.
\]

更紧仿射版本把 v³ 换为 v²B。可取两个已证明冻结界的最小值。二阶证明针对原来的光滑场；量化扰动由后文处理，不假设量化后的场仍光滑。

## 4. 已知完整基本解时，可以直接编译精确转移

如果只需要终态，直接应用已证明的 F(T) 即可，没有 ODE 冻结误差。需要中间格点时，也可以编译

\[
E_j^*=F(t_{j+1})F(t_j)^{-1},
\]

其乘积严格 telescopes 为 F(T)。这并不要求用 midpoint 近似。

### 4.1 齐次场的精确格点步

记

\[
R(s)=\begin{pmatrix}\cos s&-\sin s\\\sin s&\cos s\end{pmatrix},\quad
S(\Delta)=\begin{pmatrix}
e^{a\Delta}&b\Delta\operatorname{exprel}(a\Delta)\\0&1
\end{pmatrix}.
\]

令 U_j=(u(t_j),v_{t_j}) 为 d×2 正交基矩阵，则

\[
\boxed{
E_j^*=I+U_j\,[R(b\Delta)S(\Delta)-I_2]\,U_j^\top.
}
\]

证明利用完整平面基本解 R(bt)S(t)，以及 S(t+Δ)S(t)⁻¹=S(Δ)。这个格点转移是至多 rank-two 的更新，可由两个投影、一个 2×2 线性算子和回写组成。b=0 时退化为 rank-one 常系数步；d=1 不需要构造额外平面。

### 4.2 共享仿射场的精确格点步

由于 a'=b²、b'=−ab，任意由该共享场生成的标量轨迹都满足

\[
h''=(a'+a^2)h+(ab+b')=v^2h.
\]

记 a_L=a(t_j)、b_L=b(t_j)，并定义 sinhc(z)=sinh(z)/z、sinhc(0)=1。精确转移为

\[
\boxed{
h_{j+1}=m_j^*h_j+c_j^*,\quad
m_j^*=\cosh(v\Delta)+a_L\Delta\operatorname{sinhc}(v\Delta),\quad
c_j^*=b_L\Delta\operatorname{sinhc}(v\Delta).
}
\]

因为 |a_L|≤v，m_j^*≥e^{−vΔ}>0。也可直接用
m_j^*=M(t_{j+1})/M(t_j)、
c_j^*=c(t_{j+1})−m_j^*c(t_j)。

上述公式是精确实数恒等式；当 a_L 接近 −v 时，直接用浮点 cosh 加负项仍可能相消。实际系数生成应使用与 V2 一致的稳定指数/对数比值或带误差界的评价，并将其误差记入后文 δ_j；本文没有新增该编译器实现。

此公式使用左端场值；第一节的冻结指数使用 midpoint 场值。二者是不同的离散算子，不能混用。精确格点转移消除格点上的冻结误差，不表示硬件在格点之间已经实现同一条连续轨迹。若中间时间有额外约束，还需相应的区间状态界或执行模型。

## 5. 系数量化与逐步执行误差的确定性传播

以下区分“冻结误差”“generator 系数误差”“已编译 step operator 误差”和“执行误差”。同一次舍入不应重复记账。

先以 midpoint 路线为例，理想冻结 generator 为 G_j。若量化为 \(\bar G_j\)，满足
\(\|\bar G_j-G_j\|_2\le\eta_j\)，记

\[
\Gamma=\Delta\sum_j\eta_j,\qquad
g_j=e^{(v+\eta_j)\Delta}.
\]

精确扰动指数 \(\bar E_j=e^{\Delta\bar G_j}\) 满足 ||bar E_j||≤g_j。再次使用变常数公式可得整个 generator 扰动的界

\[
\|\bar P_N-P_N\|_2
\le e^{vT}(e^\Gamma-1).
\]

这个界没有概率或误差相消假设。

再设实际存储的线性 step 为 \(\widetilde E_j\)，满足

\[
\|\widetilde E_j-\bar E_j\|_2\le\delta_j.
\]

实际执行模型写成

\[
\widehat x_{j+1}=\widetilde E_j\widehat x_j+r_j,\qquad
\|r_j\|_2\le\rho_j,\qquad
\|\widehat x_0-x_0\|_2\le\varepsilon_0.
\]

ρ_j 可以包含按指定次序执行 MAC、截断或其他已界定原语产生的误差，且必须在真实执行的状态域内成立。令

\[
\mathcal M_N=\prod_{j=0}^{N-1}(g_j+\delta_j),\qquad R_0=\|x_0\|_2.
\]

乘积 telescoping 给出

\[
\|\widetilde P_N-\bar P_N\|_2
\le\prod_j(g_j+\delta_j)-\prod_jg_j.
\]

结合任一已证明的冻结界 B_disc(N)，得到

\[
\boxed{
\begin{aligned}
\|\widehat x_N-F(T)x_0\|_2
\le{}&
\left[B_{\rm disc}(N)+\mathcal M_N-e^{vT}\right]R_0\\
&+\mathcal M_N\varepsilon_0
+\sum_{j=0}^{N-1}
\left[\prod_{k=j+1}^{N-1}(g_k+\delta_k)\right]\rho_j.
\end{aligned}}
\]

空乘积为 1。证明中的初态误差由完整实际乘积传播，而每次执行误差只由其后各步传播。该界允许误差随状态变化、完全相关或有偏；不能擅自把确定性和式换成 √N 型随机界。

当 η_j≤η、δ_j≤δ、ρ_j≤ρ 时，令
\(\mu=e^{(v+\eta)\Delta}+\delta\)，可用

\[
\|\widehat x_N-F(T)x_0\|_2
\le[B_{\rm disc}(N)+\mu^N-e^{vT}]R_0+
\mu^N\varepsilon_0+\rho\sum_{k=0}^{N-1}\mu^k.
\]

μ=1 时末项为 Nρ，否则为 ρ(μᴺ−1)/(μ−1)。

精确格点路线以 E_j^* 为理想 operator，设置 B_disc=0；若没有定义一个实际扰动 generator，就设置 η_j=0，并将编译出的转移系数误差计入 δ_j。直接终态路线只需一次算子：

\[
\boxed{
\|\widehat y-F(T)x_0\|_2
\le\delta_T R_0+(\|F(T)\|_2+\delta_T)\varepsilon_0+\rho_T.
}
\]

这些表达式还可以逐前缀使用，以检查每个中间状态的误差和范围余量。

## 6. 把标量/因子误差换成 operator 误差

若 d×d 矩阵每个元素的绝对误差不超过 ε，则
\(\|\Delta E\|_2\le\|\Delta E\|_F\le d\varepsilon\)。

对仿射 step，若底行 (0,1) 保持精确，只量化 m,c，则

\[
\delta_j\le\sqrt{(\delta m_j)^2+(\delta c_j)^2}.
\]

对 rank-one step \(E=I+\alpha u^\top\)，其中
\(\alpha=\Delta\operatorname{exprel}(a\Delta)w\)，若
||hat α−α||≤ε_α、||hat u−u||≤ε_u，则

\[
\delta_j\le
\varepsilon_\alpha+\|\alpha\|_2\varepsilon_u+
\varepsilon_\alpha\varepsilon_u,
\qquad
\|\alpha\|_2\le e^{v\Delta}-1.
\]

若量化的是 generator 因子 w,u，则同理

\[
\eta_j\le\varepsilon_w+v\varepsilon_u+
\varepsilon_w\varepsilon_u.
\]

保留 rank-one 因子时，量化后精确指数必须使用
\(\bar a=\bar u^\top\bar w\)；不能把原 a 或另行舍入而不一致的 a 代入“精确”公式。若逐元素量化整矩阵，rank-one 性质可能消失，此时原 rank-one 指数式也可能失效。

解析反例：令 q>0，

\[
A=q\begin{pmatrix}0.4&0.6\\0.6&0.9\end{pmatrix}.
\]

A 为 rank one；按步距 q 舍入最近值得到
\(\bar A=q\begin{pmatrix}0&1\\1&1\end{pmatrix}\)，其行列式为 −q²，且
\(\bar A^2-(\operatorname{tr}\bar A)\bar A=q^2I\ne0\)。
所以不能在逐元素舍入后继续假设同一个 rank-one 代数恒等式。

系数中的整个函数也可以给出确定性编译误差。例如

\[
\operatorname{exprel}(z)=\sum_{k=0}^{m}\frac{z^k}{(k+1)!}+R_m(z),
\qquad
|R_m(z)|\le
e^{|z|}\frac{|z|^{m+1}}{(m+2)!}.
\]

这是将 exp(sz) 的 Taylor 余项在 s∈[0,1] 上积分得到的界。它可用于有认证区间的系数生成；仅声明使用某个浮点函数，并不自动提供其误差界。

## 7. 与已核读 Q24 Cell 数值语义的连接

本次实际读取的固定版本为 hepta-private-ci commit
5390d01b0c923d4013cc1472cc56680242a974d5：

| 源文件 | Git blob |
|---|---|
| codex-rs/hepta-neuron/src/cell_head.rs | 43e2259fd71a000c953cad69b85f024e506de1e3 |
| codex-rs/hepta-neuron/src/shared_encoder.rs | de693d7e60bbee25ce132f63c6c93d643e65f5a7 |
| codex-rs/hepta-neuron/src/head_learning_contract.rs | 953f7185668b9d669e24e1f1ea8102303a208619 |

这些是明确的源码快照，不代表已执行新的控制图。

### 7.1 Q24 编码不等于“每处误差都是半个 LSB”

令 Q=2²⁴、q=Q⁻¹。整数词 z 表示实数 z/Q。如果一个系数生成器明确采用无饱和的最近值舍入，其每个系数误差至多 q/2。因此稠密 d×d step 的 δ≤dq/2；只量化仿射上行 m,c 时 δ≤q/√2。若生成器使用截断，则应使用严格小于 q 的逐元素界，而不是 q/2。

已核读的 CellHeadV1::evaluate 使用 i128 完成整行乘加，再 checked_div(Q)，最后转为输出词。Rust 整数除法向零截断。因此对已存储系数和已编码输入，该 kernel 每个成功输出行的实数执行误差为

\[
\boxed{|\varepsilon_{\rm MAC}|<q,}
\]

不是 q/2，也不是每个乘法各舍入一次。若一个实现把 d 个状态坐标分别作为此类 MAC 输出，则单步向量执行误差可取 ρ≤√d q。标量仿射输出只需 ρ≤q，增广常数 1 可以保持逻辑上精确。

来源：固定版本 CellHead 的实际实现，以及 Rust Reference 对整数除法向零截断的定义：

- [CellHead 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5390d01b0c923d4013cc1472cc56680242a974d5/codex-rs/hepta-neuron/src/cell_head.rs)
- [Rust operator expressions](https://doc.rust-lang.org/reference/expressions/operator-expr.html)

### 7.2 实际范围约束

上述版本限制已接收的 Q24 feature、head 参数和输出的实数绝对值不超过 8；uncertainty 行还要求非负，不能把它当作任意有符号状态通道。Cell head 输入宽度上限为 4096，action width 上限为 16，另有 value 与 uncertainty 行。研究 head-learning 合同另将训练 feature width 限为 64；两个上限不能混称。

在成功准入的 4096 项最坏 MAC 中，每项整数乘积绝对值不超过 2⁵⁴，bias 缩放项不超过 2⁵¹，所以 accumulator 绝对值小于 2⁶⁷，远小于 i128 容量。实现仍使用 checked 运算；输出超过范围时返回错误，没有通过饱和来维持这个线性模型。

因此误差定理适用于成功完成并满足这些条件的步骤。若某一步范围门拒绝，结果应是执行/准入失败，不能继续把后续未执行状态当作已认证近似轨迹。

理想冻结或精确转移都满足

\[
\|E_j\|_2\le e^{v\Delta},\qquad
\|E_j-I\|_2\le e^{v\Delta}-1.
\]

所以 e^{vΔ}≤8 是所有实数矩阵系数处于 ±8 内的一个充分条件；它不保证中间状态、因子化中间标量或所有语义门也通过。

若 rank-one step 写为 E=I+αuᵀ，直接计算 uᵀh 可能超过 ±8。可选择内部比例 κ≥||u||₁，写

\[
E=I+r p^\top,\qquad p=u/\kappa,\quad r=\kappa\alpha.
\]

对 ||h||∞≤8 有 |pᵀh|≤8。再要求 κ(e^{vΔ}−1)≤8，可保证 r 的系数也在范围内。这只是一个数学因子化方案，仍须匹配真实 operator ABI 和舍入次序。

若用一次 dot MAC 得到标量，再用各行 MAC 做 residual 更新，在已存储 p,r 精确固定的前提下，两层截断可用

\[
\rho_j\le q\|r\|_2+\sqrt d\,q
\]

界定。系数量化已另记 δ_j；不能遗漏中间 dot 的误差经 r 放大这一项。

### 7.3 端点有界不保证齐次最优轨迹有界

在二维取 x=(8,8)、y=(8,−8)。最小能量齐次场具有 a=0、θ=π/2、恒定半径 8√2，轨迹中点为 (8√2,0)，超过已有的逐坐标 ±8 范围。两端合法、连续最优路径中间仍可能越界。增加步数不能消除真实轨迹的这个越界。

共享仿射最优场具有更好的可证性质。因 h''=v²h，对任意由同一场连接的 x,y，v>0 时

\[
h(t)=
\frac{\sinh(v(T-t))}{\sinh(vT)}x+
\frac{\sinh(vt)}{\sinh(vT)}y.
\]

两个系数非负，其和不超过 1，所以 h(t) 位于 {0,x,y} 的凸包；若 |x|,|y|≤8，则精确连续轨迹也在 ±8 内。v=0 是恒等流。量化执行仍需留出前缀误差余量，或对实际整数输出逐步验证范围；连续界不能抵消执行误差。

### 7.4 固定精度下，N 越大不一定越准确

即使冻结误差已经为零，系数量化也可能破坏细分收敛。考虑共享仿射纯伸缩 M_*=2,c_*=0。最优场是常数 a=log2/T、b=0；每步精确权重为 2^{1/N}。

若

\[
2^{1/N}-1<q/2,
\]

将每步权重舍入最近的 Q24 值就得到 1。全部 N 步成为恒等映射，输入 1 输出 1，目标却是 2。直接编译终态权重 2 在 Q24 上反而精确可表示。这个反例的系数与状态均可在 ±8 内，问题不来自范围越界。

因此选择 N 必须同时考虑 B_disc(N)、δ_j 和执行误差累计；不能只把 O(N⁻¹) 或 O(N⁻²) 冻结项降小。

还有一个不同层面的边界：若 δ_j<e^{−(v+η_j)Δ}，则存储的实数线性 step 在扰动同伦下仍保持正行列式。然而带 Q24 输出截断的离散函数未必是一一映射，例如正系数 1/2 可把输入 0 与 q 都截断到 0。连续 GL⁺ 可达性不能自动解释为整数格点上的可逆性。

## 8. 多样本预算、HIA 的作用与未证明事项

对真实同坐标输入矩阵 X，如果已证明整个 operator 误差不超过 β，则

\[
\|(\widehat F-F)X\|_F^2
\le\beta^2\|X\|_F^2
=\beta^2\operatorname{tr}(XX^\top).
\]

这里的 S=XXᵀ 可按数据分片精确合并。它提供共享 Cell 控制的整体端点数值预算；逐样本执行误差和初态量化必须另加，统计量的真实性前提也保持不变。

这些推导给 HIA 或其他算子表示一个具体任务：将时间网格、坐标、系数、Q 格式、舍入语义、原语次序和误差预算绑定到实际执行对象。已有 CellHead 的 digest/generation 绑定与有界整数 MAC 是相关基础；本说明没有验证新的 HIA lowering、状态回写循环或多 Cell 组装已经实现这些数学算子。

如果只关心终态，直接编译 F(T)；如果关心中间格点，可编译解析精确转移；如果采用统一 midpoint 冻结 ABI，则使用本文的一阶/二阶界，并加入量化与执行预算。三者都只是这两类明确控制模型中的实现桥接，不等于从 prompt/answer 恢复一般 LLM 历史权重，也不等于已有端到端训练或硬件部署证据。

本文件属于解析证明及固定源码语义审阅。没有把任何未执行的数值验证记为成功。
