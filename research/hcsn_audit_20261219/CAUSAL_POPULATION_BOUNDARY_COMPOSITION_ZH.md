# 有限概率流与连续过滤边界的因果组合

## 0. 结论与范围

在已静态审阅的 population core 上，可以增加两个明确的反馈分支：概率状态通过固定线性读出影响当前输入，边界过滤状态影响当前输入；概率状态还驱动下一步边界。这样形成有限维、可微、因果的联合网络。每个 cell 的非负性和质量守恒仍由原转移核逐步保证；联合状态 Jacobian 必须增加反馈链式项，通常不再是随机矩阵。

本稿是新推导和实现规格，0 新代码、0 科学函数调用、0 求解或资格运行。有限核数学规格为 Git blob 6489a510008f6c80a132e06690c19f2cca373d8f；四件静态身份见 POPULATION_STATIC_CROSS_REVIEW.json，blob a1809d12fa85f7eb214bf35d77bfceb3e52ad8f1。

边界 b 是这里人为设计的过滤状态，不是已经证明最优的时变 QVI 自由边界。固定 C/P 格点特征也未被重新证明为反馈过程的最优价值或真实风险。下面的结论属于有限离散模型。

## 1. 状态、尺寸和计算次序

有 c 个 cell。第 i 个的 active 质量为 p_i∈R^{N_i}，queue 质量为 q_i∈R^{R_i}，记 x_i=(p_i,q_i)，x=concat(x_i)∈R^d。每 cell 的总质量 M_i=1ᵀx_i 固定；允许一般 M_i>0，资格可取 M_i=1。

固定线性读出 L∈R^{k×d}：

\[
m_n=Lx_n,\qquad I_n=u_n+Wb_n+Zm_n.
\]

其中 b_n∈R^c，u_n∈R^c，W∈R^{c×c}，Z∈R^{c×k}。边界过滤器为

\[
t_n=\tanh(\eta_n),\quad \eta_n=\beta+Hm_n,\qquad
b_{n+1}=d_b b_n+\alpha B t_n,\quad d_b=1-\alpha.
\]

H∈R^{r×k}，β∈R^r，B∈R^{c×r}，0≤α≤1。常见 B=diag(B_i>0)、r=c；下面容许一般固定矩阵 B。

每个 cell 使用原核：

\[
x_{i,n+1}=T_i(I_{i,n},w_i)x_{i,n},\qquad
w_i=(w_{C,i},w_{P,i}).
\]

T_i 包括 active 跳转、吸收进入 queue、queue 左移与 reset 释放。固定格点、步长、扩散、速度上下界、queue 长度和相对 reset 分布均不依赖 x、b 或本次编辑参数。组合 T=diag(T_i)。

同一步的所有右端使用旧 x_n、b_n。先计算 m_n、I_n、η_n，再分别得到 x_{n+1}、b_{n+1}。不能让某个 cell 的新状态进入另一 cell 同一步输入，也不能把 m_n 静默换成 Lx_{n+1}；后两种规则需要不同 Jacobian。

事件 e_{i,n}=Δt d_{i,1,n}p_{i,1,n} 仍记在 t_{n+1}。它是吸收概率质量；e/Δt 是该步平均流率，并非个体 0/1 spike。

## 2. 移动边界的物理坐标解释

原核在相对安全距离 S 上定义固定格点 s_j=jh_i。定义绝对状态 V=b_i+S，则两 active 格点之间的离散转移满足

\[
V_{n+1}-V_n=(b_{n+1}-b_n)+(S_{n+1}-S_n).
\]

stay 转移也包含边界位移。release 时按当前边界重置为 V=b_{n+1}+S_reset；queue 期间不额外伪造一个尚未定义的 active V。

相应连续记号只能解释为所设计过程：

\[
dS=-v(I,S)\,dt+\sigma\,dW+\text{反射/吸收项},\qquad
dV=db-v(I,S)\,dt+\sigma\,dW+\text{反射/吸收项}.
\]

因此绝对 V 的漂移必须包含 db。采用此定义时，无需在每步对固定 S 网格做重映射；b 的移动与 V 共同平移，不会单独扫过固定绝对 V 分布而额外吸收。若另行规定绝对 V 的物理漂移，再改变 b，则 margin 漂移应减去 db；那将是另一模型，不能原样复用这里的 rates/CFL/导数。

这里没有连续时间极限结论。若未来细化 Δt 并希望固定边界松弛时间，需同时规定 α 的缩放，例如 α=1−exp(−κ_b Δt)；不能固定 α 后宣称过滤器的连续动力学不变。

## 3. 完整联合 Jacobian

令 G_n∈R^{d×c} 的第 i 列仅在 cell i 的状态块非零，并在那里等于

\[
g_{i,n}=\left(\frac{\partial T_i}{\partial I_i}\right)x_{i,n}.
\]

令 K_{w,n}∈R^{d×2c} 收集两个局部通道权重的状态导数。T 和 G 的偏导均保持当前 x、I 的另一变量固定。记 D_n=diag(1−tanh²η_n)。固定全部参数和 u 时，

\[
\boxed{J_n=
\begin{pmatrix}
T_n+G_nZL&G_nW\\
\alpha BD_nHL&d_b I
\end{pmatrix}.}
\]

四块分别为原状态转移加概率反馈、边界反馈、概率驱动过滤器，以及边界自身衰减。遗漏 GZL 或 GW 会给出错误的端到端梯度；J 左上块也不能继续套用 T 的随机矩阵范数界。

完整一阶扰动为

\[
dx^+=T\,dx+G\,dI+K_w\,dw,\quad
dI=du+W\,db+ZL\,dx+(dW)b+(dZ)m,
\]

\[
db^+=d_b\,db+\alpha BDH L\,dx+
\alpha(dB)t+\alpha BD[d\beta+(dH)m]+(-b+Bt)d\alpha.
\]

L 当前固定；如果放开 L，还须在两个 m 分支加入 dL·x。

### 3.1 事件输出的额外链式

定义 E_n∈R^{c×d}，第 i 行在该 cell active 首格为 Δt d_{i,1}，其他为 0；定义 k_i=Δt p_{i,1}∂d_{i,1}/∂I_i，K_e=diag(k_i)。以 K_{e,w} 表示保持 x、I 固定的通道权重事件导数，则

\[
de=(E+K_eZL)\,dx+K_eW\,db+
K_e[du+(dW)b+(dZ)m]+K_{e,w}\,dw.
\]

事件损失也需要反馈链式。下面的局部 reverse 先合并事件伴随，可以避免手工重复计数。


## 4. 可直接复用原 core 的完整 VJP

考虑
\[
J=\Phi(x_N,b_N)+\sum_{n=0}^{N-1}\ell_n(x_n,b_n,e_n).
\]
反向第 n 步已知下一步伴随 \bar x^+、\bar b^+，以及事件直接伴随 \bar e=∂ℓ_n/∂e_n。

### 4.1 每 cell 的原核 reverse

冻结当前 I_i，以原 one-step trace 调用现有 reverse，得到：

- \widetilde{\bar x}_i：保持 I 独立时，对当前 x_i 的伴随，已包含事件损失；
- \bar I_i：当前输入的局部伴随；
- \bar w_{C,i},\bar w_{P,i}：两个通道权重的局部伴随。

核心公式仍是

\[
\zeta_i=\bar q^+_{i,R_i-1}+\bar e_i,\qquad
a_{i,j}=\Delta t\,p_{i,j}
(\bar x_{i,\mathrm{destination}(j)}-\bar p^+_{i,j}),
\]

j=1 的 destination 伴随为 ζ_i，j>1 为左邻 active 伴随。设

\[
r_{i,j}=\partial_{I_i}d_{i,j}
=\frac{\Delta v_i}{h_i}\ell'(I_i+w_{P,i}P_{i,j}-w_{C,i}C_{i,j}),
\]

则

\[
\bar I_i=\sum_j a_{i,j}r_{i,j},\quad
\bar w_{C,i}=-\sum_j a_{i,j}r_{i,j}C_{i,j},\quad
\bar w_{P,i}=\sum_j a_{i,j}r_{i,j}P_{i,j}.
\]

原 reverse 的 active/queue 回传不变，尤其不能删去 ζ 中的 queue 伴随。features 依赖固定 margin 格点；若改为依赖绝对 V 或 b，还需要新的 feature 导数，当前规格不包含这种改动。

### 4.2 过滤器与反馈链式

拼接局部 \bar I 和 \widetilde{\bar x}，计算

\[
\bar\eta=D_n(\alpha B^\top\bar b^+),\qquad
\bar m=Z^\top\bar I+H^\top\bar\eta.
\]

完整当前状态伴随为

\[
\boxed{\bar x=\widetilde{\bar x}+L^\top\bar m+\ell_{x,n},\qquad
\bar b=d_b\bar b^++W^\top\bar I+\ell_{b,n}.}
\]

参数/输入贡献为

\[
\bar u=\bar I,\quad
\bar W=\bar I\,b^\top,\quad
\bar Z=\bar I\,m^\top,\quad
\bar H=\bar\eta\,m^\top,\quad
\bar\beta=\bar\eta,
\]

\[
\bar B=\alpha\bar b^+t^\top,\qquad
\bar\alpha=(\bar b^+)^\top(-b+Bt).
\]

共享参数贡献按时间求和，并加直接损失的参数偏导。B、α 若在协议中固定，不把它们列作训练变量。损失若直接依赖 m 或 I，应先将相应直接伴随加到 \bar m 或 \bar I，再经过反馈分支。

复用方式：外层按联合时间反向遍历；每个时间点调用每个 cell 的 one-step reverse，再累加反馈项。不能把已经生成的 I 序列当常数，对整个单 cell trace 独立反传一次，然后称为耦合网络梯度。

## 5. 非负、质量和边界幅度

对所有有限 I，sigmoid 使 v_i∈[v_min,i,v_max,i]。原统一 CFL

\[
\Delta t\left(\frac{\sigma_i^2}{h_i^2}+
\frac{v_{\max,i}}{h_i}\right)\le1
\]

与 I、W、Z、b 无关。故每步实际 T_i 非负、列和为 1。由归纳法，x_i≥0 且 1ᵀx_i=M_i 永远保持；内生 I 不改变此逐步代数结论。数值实现仍须报告舍入质量误差，禁止用归一化掩盖漂移。

设 s_iᵀ 是抽取第 i 个 cell 总质量的行向量，则

\[
s_i^\top G=0,\quad s_i^\top K_w=0,\quad
s_i^\top(T+GZL)=s_i^\top,\quad s_i^\top GW=0.
\]

反馈导数不会创造质量，但其矩阵元素可以为负，不能推出联合 Jacobian 非负或范数≤1。总质量终端损失应给出概率初态伴随 1，边界初态/所有输入/所有模型参数梯度 0；这是耦合后的强制控制。

因为 |tanh|≤1，

\[
\|b_n\|_\infty\le
d_b^n\|b_0\|_\infty+(1-d_b^n)\|B\|_\infty
\quad(0\le\alpha\le1).
\]

B=diag(B_i) 时得到每个坐标的对应盒界。固定质量和 L 给出有界 m；有界 u、有限 W/Z 再给出有界 I。这里“b 有界”不能替代“联合状态差异收缩”。

## 6. 有限时间梯度界

以下使用向量 1 范数和相应矩阵诱导范数。每个 downward rate 导数满足

\[
0\le\partial_Id_{i,j}\le\frac{\Delta v_i}{4h_i}.
\]

一次 downward 流改变源格与目的格两个位置，因此

\[
\|g_i\|_1\le
2\Delta t\sum_j p_{i,j}|\partial_Id_{i,j}|
\le\frac{\Delta t\,\Delta v_i M_i}{2h_i}.
\]

G 的各列属于互不重叠的 cell 块，故

\[
\|G\|_1\le g:=
\max_i\frac{\Delta t\,\Delta v_i M_i}{2h_i}.
\]

通道权重状态导数有同型界：第 i 个 Call 列乘以 max_j|C_ij|，Risk 列乘以 max_j|P_ij|。固定有限格点保证这些常数有限。

定义

\[
a_f=g\|ZL\|_1,\quad b_f=g\|W\|_1,\quad
c_f=\alpha\|B\|_1\|HL\|_1,\quad d_b=1-\alpha,
\quad
\mathcal M=\begin{pmatrix}1+a_f&b_f\\c_f&d_b\end{pmatrix}.
\]

任一状态线性扰动满足

\[
\binom{\|\delta x_{n+1}\|_1}{\|\delta b_{n+1}\|_1}
\le\mathcal M
\binom{\|\delta x_n\|_1}{\|\delta b_n\|_1}.
\]

取加权范数 \|(\delta x,\delta b)\|_t=\|\delta x\|_1+t\|\delta b\|_1，t>0，则一步增长因子可取

\[
\Gamma_t=\max\{1+a_f+t c_f,\ d_b+b_f/t\}.
\]

因此任意有限 N 的状态敏感度由 Γ_t^N 控制。相应对偶范数为 max(\|\bar x\|∞,\|\bar b\|∞/t)。有直接状态损失源项 h_n 时，

\[
\|\lambda_n\|_*\le
\Gamma_t^{N-n}\|\lambda_N\|_*+
\sum_{k=n}^{N-1}\Gamma_t^{k-n}\|h_k\|_*.
\]

共享参数梯度再按
\[
\|\nabla_\theta J\|\le
\sum_n\|J_{\theta,n}\|_{\theta\to t}\|\lambda_{n+1}\|_*+
\text{直接参数损失项}
\]
界定；事件源项可以通过第 3.1 节作为 h_n 和直接参数项计算，或由第 4 节合并回传。

这个粗界一般 Γ_t≥1，只保证有限时间有显式界，不保证长时间无指数增长。不能因为 d_b<1 就宣布网络稳定，也不能把上界大于 1 当成实际不稳定的证明。


## 7. 可以证明的多步稳定条件

### 7.1 为什么必须限定质量切空间

完整概率状态保留每 cell 总质量。若两条轨迹初始 M_i 不同，这个差异不会衰减，所以不能在整个状态空间宣称严格收缩。以下限定

\[
\mathcal T=\{\delta x:\ 1^\top\delta x_i=0,\ \forall i\}.
\]

边界扰动不受此约束。权重、W/Z/H/β/B/α/u 产生的状态扰动属于该质量切空间，因为这些参数不改变归一化 reset 或 cell 质量。

确定性 queue 会使一步 T 的零质量限制范数仍为 1；通常不能假设一步混合。需要多步论证。

### 7.2 严格 CFL 下的共同原子下界

另加以下明确假设：每 cell σ_i>0；CFL 有严格裕量

\[
s_{*,i}=1-\Delta t(\sigma_i^2/h_i^2+v_{\max,i}/h_i)>0;
\]

固定 reset 分布至少在一个 active 节点 j_i^* 具有正质量 v_{i,j_i^*}>0。取共同整数

\[
K\ge\max_i\{N_i-1,R_i,1\}.
\]

定义

\[
\eta_i=\min\left\{
s_{*,i},\
\Delta t\,\frac{\sigma_i^2}{2h_i^2},\
\Delta t\left(\frac{\sigma_i^2}{2h_i^2}+\frac{v_{\min,i}}{h_i}\right),\
v_{i,j_i^*}
\right\}>0.
\]

各项都是相应转移概率的下界，且 η_i≤1。从任一 active 节点沿相邻格点最多 N_i−1 步可达 j_i^*，再用 stay 补足 K 步；从任一 queue 槽最多 R_i 步释放到 j_i^*，再补 stay。每条路径长度 K，每步因子至少 η_i（确定性 queue 移动因子为 1）。

因此，无论给定的 K 步 I 序列怎样变化，冻结输入的转移乘积 P_i 都满足

\[
(P_i)_{j_i^*,j}\ge\epsilon_i:=\eta_i^K\quad\text{对所有起始列 }j.
\]

可写 P_i=ε_i e_{j_i^*}1ᵀ+(1−ε_i)\widetilde P_i，后者列随机。故在每 cell 零质量切空间上

\[
\|P_i\delta x_i\|_1\le(1-\epsilon_i)\|\delta x_i\|_1.
\]

记 κ_0=max_i(1−ε_i)<1，则 block-diagonal P 在 \mathcal T 上的范数≤κ_0。这是有限核精确算术论证；η_i^K 可能极小，不承诺给出实用的反馈容许幅度，也不把浮点下溢后的 0 当成证明失败。

### 7.3 把反馈加入 K 步比较

沿联合轨迹线性化，用 variation of constants：

\[
\delta x_{n+K}
=P_{n+K:n}\delta x_n+
\sum_{j=0}^{K-1}P_{n+K:n+j+1}G_{n+j}
[ZL\delta x_{n+j}+W\delta b_{n+j}].
\]

第一项在 \mathcal T 上用 κ_0，其余转移乘积可保守用范数≤1；反馈源本身仍是逐 cell 零质量。中间状态由第 6 节 \mathcal M^j 控制。故 K 步联合扰动由以下非负 2×2 矩阵 \mathcal C_K 控制：

\[
(\mathcal C_K)_{1,:}
=(\kappa_0,0)+(a_f,b_f)\sum_{j=0}^{K-1}\mathcal M^j,
\]

\[
(\mathcal C_K)_{2,:}
=(0,d_b^K)+c_f\sum_{j=0}^{K-1}
d_b^{K-1-j}(1,0)\mathcal M^j.
\]

其中 d_b^0=1。第二行来自 b 递推的精确衰减卷积，而非把 b 当成独立系统。

**明确的充分条件是**

\[
\boxed{\rho(\mathcal C_K)<1.}
\]

对非负 2×2 矩阵，它等价于两对角项小于 1 且

\[
[1-(\mathcal C_K)_{11}]
[1-(\mathcal C_K)_{22}]
>
(\mathcal C_K)_{12}(\mathcal C_K)_{21}.
\]

于是存在加权范数和 θ<1，使每 K 步在 \mathcal T×R^c 上收缩；不足 K 步的剩余区间由有限的 \mathcal M^j 界控制。同一有界外生输入下的两条轨迹因此逐渐接近；若输入恒定、模型参数固定，在不变的固定质量域和边界盒内还得到唯一吸引固定点。这里的固定点属于非线性 population 递推，不应直接称为一个预先固定 Markov 核的平稳分布。

当 W=Z=0、0<α≤1 时，\mathcal C_K 是下三角，特征值为 κ_0 与 d_b^K，均小于 1。矩阵条目连续依赖反馈范数，所以存在足够小但非零的 W/Z 邻域满足充分条件。H 和 B 可固定为有限值；它们会影响容许反馈大小。

这一条件较保守。未通过它不证明网络不稳定；通过某一条有限轨迹的数值范数检查，也不能替代对整个声明参数/状态域的统一证明。

### 7.4 对梯度的准确含义

上述多步收缩可控制质量保持扰动的长时间传播。若每步参数强迫有统一界，终端状态对共享参数的导数可用几何级数界定。但：

- 未归一化的逐步损失和含 N 项，参数梯度一般仍可能随 N 线性增长；
- 严格收缩也会使远期终端损失对初态的梯度衰减，不能同时自动宣称长记忆优势；
- 非负质量、有界状态与可训练性是不同结论；
- 一步/多步推导只针对当前有限格点、固定 queue、固定相对 reset，不包含连续梯度收敛。



## 8. 最小两 cell 实现规格候选

本节是待独立静态审阅与冻结的实现规格，尚无新代码或科学执行。目的仅是核对组合的有限映射和全部反馈链式，不训练模型。

### 8.1 固定结构与具体候选

复用获准冻结的 population core 原字节，不改 rates、queue、reverse 或旧资格结果。两个 cell 共用 Δt，分别采用 N_i=8、h_i=1/8、σ_i=1/2、v_min=0.2、v_max=0.8、feature_decay=2、feature_gain=1、w_C=0.4、w_P=0.7，Δt=1/256。reset 均为第四个 active 节点；R_1=1、R_2=3。仅取 16 个网络时间步。

取线性读出

\[
m=(\sum_j s_jp_{1,j},\ \sum_jq_{1,j},\
\sum_j s_jp_{2,j},\ \sum_jq_{2,j})^\top.
\]

第一、第三项是未除 active 总质量的矩，不是条件均值，故 L 确为固定线性映射。一个预设反馈候选为

\[
W=\begin{pmatrix}0&1/8\\-1/16&0\end{pmatrix},\quad
Z=\begin{pmatrix}1/8&-1/16&1/16&0\\-1/16&0&1/8&1/16\end{pmatrix},
\]

\[
H=\begin{pmatrix}1/4&-1/8&1/8&0\\-1/8&1/16&1/4&-1/8\end{pmatrix},
\quad B=\tfrac14 I_2,\quad\alpha=\tfrac18,\quad
\beta=(1/16,-1/16)^\top.
\]

b_0=(1/16,−1/16)ᵀ。两个 active 初态分别为
(0.1,0,0,0.35,0,0,0,0.25) 和
(0.15,0.05,0,0.3,0,0,0,0.2)，queue 初始总质量均为 0.3，均匀分配在各自槽中。外生输入为

\[
u_n=\tfrac18(\sin(2\pi n/17),\cos(2\pi n/19))^\top.
\]

以上数字仅给出有限反馈的具体候选；未计算它们是否满足第 7 节保守的全域收缩条件，也不把资格通过等同于该条件成立。

### 8.2 组合接口

外层 forward 保存每步旧 x/b、m/I/η/t、两个 core one-step trace、e、b^+、边界位移和绝对 active 网格 b_i+s。两个 cell 的 one-step forward 使用同一份旧状态计算的输入。

外层 reverse 逐时间调用两个原 one-step reverse，再按第 4 节累加 L/Z/W/H/β 分支。输出对四个通道权重、W/Z/H/β、整段 u、概率初态与边界初态的 VJP；B/α 首版固定，其通用公式保留供后续单独扩展。

改变 b_0 的导数保持 margin 初态 p/q 固定，因此绝对初态 V 随之变化。若任务要求保持绝对 V 分布固定，必须另定义初始重映射及其导数，不能沿用本规格的 b_0 梯度。

所有失败保存；不截断梯度、不 clip 状态、不强制归一化。一个 cell 失败时整个联合轨迹失败，不能跳过该 cell 继续生成貌似完整结果。

### 8.3 最小资格内容

1. 联合非平凡轨迹：检查各 cell 质量误差、非负性、CFL、boundary 盒及事件/释放语义；保存实际反馈和局部输入伴随，确认 W/Z/H 三条新增路径参与计算。
2. 完整耦合 VJP：对四通道权重向量、W、Z、H、β、整段 u、固定质量概率初态方向、b_0 方向分别使用预设方向；两步长比较同一个终端加事件损失的中心 FD。扰动必须重新计算整个因果轨迹，不能冻结原 I/m/b。另用第 3 节 JVP 与 VJP 做内积比较。
3. 质量控制：仅用最终 active+queue 总质量作损失，边界终端伴随与事件源为 0；对反馈参数、u 和 b_0 的梯度应为 0，概率初态伴随应为 1。
4. 冻结输入负对照：故意忽略 GZL/GW/过滤器反馈链，报告错误 VJP 与完整 FD 的差异。它不能替换正式结果；若预设方向未显示差异，保留为负对照未起作用。
5. 退化一致性：W=Z=H=0 时，联合 flow 退化到两个原核的独立外生输入调用；比对概率轨迹和 VJP，不能用退化例替代真正耦合例。
6. 因果性控制：改变未来 u_k 不应改变 x_n/b_n（n≤k）；交换每步两个 cell 的计算顺序不得改变同步规则结果。不得暗改为顺序更新或即时反馈。

每项容差、方向和错误控制在发布前单独冻结。本稿未运行新结果来选择它们，也不为获得非零梯度或负对照差异而事后调整矩阵、损失或方向。


### 8.4 原始保存与成本

每个完整或 FD 轨迹保存全部 x/b/m/I/η/t、事件、release、rates、原 one-step trace、反馈参数、初态、固定 L、损失参数、所有 VJP/JVP 及输入身份。每次扰动输入先保存；出错立即保存当时路径和原因，不覆盖成功分片。

原核调用、反馈代数、reverse、FD、JVP/VJP 比较、I/O 和控制器成本分别记账。所有结果是实现资格，不是训练或性能基准。

本稿的解析导数是实数算术下所定义离散映射的导数。浮点实现还需单独核验饱和、下溢及缩放；不能把中等数值范围的资格继承为整个浮点域的保证。root 正在独立准备的 population-tail-v2 对原 sigmoid 导数尾部和扩散下溢的修订，不改变这里的链式推导，但应在组合实现冻结时明确选择并绑定其最终获准核心身份。

## 9. 尚未被此组合闭合的事项

- b 是所设计的过滤边界；未解决内生时变最优停止/QVI 边界。
- V 的坐标平移包含 db，因此 b 的几何移动不会单独扫过一个固定 V 分布而立即产生额外吸收；当前 b 通过 I 改变 margin 流。需要扫过效应时须另建模型和质量通量。
- 反馈依赖 population 概率质量的读出，不自动等价于个体随机 spike 反馈网络的联合分布，也未刻画跨 cell 的个体事件相关性。
- 固定格点 C/P 是设计特征；输入与反馈改变 drift 后，它们不自动成为该过程的 Bellman 解。
- 有限离散 VJP 仍是反向时间链式求导。解析局部 rates 不等于无需 BP，也不提供闭式端到端权重解。
- 本稿不声称连续极限、连续梯度收敛、全模态训练、速度或能耗优势；这些需要另有理论与匹配实验。

本稿分别给出可构造的因果网络、质量保持与完整离散梯度，以及额外稳定条件。最优自由边界和训练优势仍须独立论证。
