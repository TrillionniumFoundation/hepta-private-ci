# 八单元完整概率律反馈、固定物理 FIFO 与连续初态编码：构造性适定性及切向合同

状态：独立纯数学候选；没有运行模型、数值求解、资格、HIA 或 ROG。本文不改 moving FIFO v2，也不改任何已经冻结的 400 坐标程序。本文主定理给出一个新的、明确受限的连续人口律 profile 的存在唯一性；参数切向的必要方程与尚需补齐的可微算子引理另列，不把前向通量有界误写成通量导数已经有界。

## 1. 对象、来源与要解决的具体缺口

已审 moving FIFO v2 的不可变全文为 Git blob
\[
\texttt{05ea84565053c8cccd6bf518282fcc4e195c1a14}.
\]
其 §10.1 对“已经存在”的反馈解证明边界区间不变，并列出必要线性化；它没有证明八单元闭环存在。本文把这一缺口单独处理。

本文另只读核了同一原生源 blob
\[
\texttt{bf8a50aa595d30513303ee744c6fcbcf6ecc2890},
\]
即固定 commit \(\texttt{bd714104183b16ba6d117dac911b0aaced50e9f1}\) 的
\(\texttt{codex-rs/hepta-neuron/src/hcsn_qvi.rs}\)。相关真实语义是：所有 cell 从旧 carry 读 phase/boundary/input，target 经 sigmoid；速度为 RELAXATION 乘 target 减当前 boundary；相对 active 漂移为 \(\mu-v\)；旧 active 左端损失进入 FIFO，右端损失永久 escape；旧 age[0] 最后沉积到 **新** boundary 对应的 \(r-b_{\rm new}\)，没有在本拍再次推进新释放质量。

以下人口律反馈是确定性的分布状态方程。它不是让控制器读取一个粒子的隐藏微观位置，也不是把与粒子噪声相关的未来边界路径条件化后，再假称噪声仍独立。输入为事先给定的可见时间函数；若使用随机外部环境，须另证明条件化后符合本合同。

本稿用 TV 指的是概率测度距离
\[
d_{\rm TV}(\lambda,\widetilde\lambda)=
\sup_A|\lambda(A)-\widetilde\lambda(A)|
=\tfrac12|\lambda-\widetilde\lambda|(\mathsf E).
\tag{1}
\]
不要把它与 signed-measure 总变差范数的二倍关系混用。

## 2. 一个可实现的充分 profile

固定有限 \(T>0\)，八个 cell \(i=1,\ldots,8\)，以及
\[
D,L,\tau,\kappa,s>0,\quad \ell\in\mathbb R,\quad \mu,r\in\mathbb R .
\]
这里 \(s=\mathrm{SPAN}\)、\(\ell=\mathrm{LOW}\)，boundary 区间是 \([\ell,\ell+s]\)。\(r\) 是固定的物理释放位置。要求
\[
d_0:=\min\{r-(\ell+s),\ell+L-r\}>0.
\tag{2}
\]
所以只要 boundary 留在该区间，所有释放位置 \(z_i=r-b_i\) 都在 \([d_0,L-d_0]\)。\(D,L,\tau,\kappa,\ell,s,\mu,r\) 在本主定理及主切向合同中不随参数改变。

### 2.1 完整单 cell carry 与初态

每个 cell 的 law 是以下不交并上的概率：
\[
\mathsf E=((0,L)\times\{\mathsf A\})
\sqcup((0,\tau)\times\{\mathsf W\})
\sqcup\{\mathsf E_{\rm escape}\},
\]
\[
\lambda_i=u_i(y)\,dy+\rho_i(a)\,da+E_i\delta_{\mathsf E_{\rm escape}}.
\tag{3}
\]
\(a\) 是 elapsed age；等待者不执行 active 扩散，也不因 boundary 移动而再次被吸收。所有三部分不单独归一化。

给定非负初态
\[
u_{i0}\in W^{1,\infty}_0(0,L),\qquad
\rho_{i0}\in L^\infty(0,\tau),\qquad E_{i0}\ge0,
\]
\[
\int u_{i0}+\int\rho_{i0}+E_{i0}=1,\quad
b_{i0}\in[\ell,\ell+s].
\tag{4}
\]
这里 \(W^{1,\infty}_0\) 只表示 Lipschitz 函数具有零端点值，不使用“光滑函数在 \(W^{1,\infty}\) 中闭包”的歧义定义。

以下有限 encoder 是 (4) 的具体实现。事先固定有限组非负、积分一的
\(\varphi_k\in C_c^\infty(0,L)\)，其支撑在共同内部紧集；另固定非负、积分一的有界 age 基 \(\psi_j\in L^\infty(0,\tau)\)。对同一可见输入 \(x_0\)，有限网络产生 logits，再在全部 active/age/escape 质量槽上做 softmax：
\[
u_{i0}=\sum_k\pi^A_{ik}\varphi_k,\quad
\rho_{i0}=\sum_j\pi^W_{ij}\psi_j,\quad E_{i0}=\pi^E_i,\quad
b_{i0}=\ell+s\,\sigma(a_i(x_0,\theta)).
\tag{5}
\]
固定紧参数集上，若网络 \(C^1\)，则初态在
\(W^{1,\infty}\times L^\infty\times\mathbb R\) 中 \(C^1\)，各范数统一有界。需要经典分段时间切向时，可进一步固定 \(\psi_j\in C^1\)；前向主定理本身只用有界 age 基。

(5) 是一个合法人口初态 profile，不声称每个 warm population 都能由一次物理 reset 到达。它也不是原生固定 boundary→B3 的 cold initial_state 的原样连续化。固定基、固定支撑和固定维数是本合同的一部分；没有悄悄把基函数也设成可移动 Dirac。

### 2.2 可见反馈

令可见输入 \(x(t)\) 有界、分段 \(W^{1,\infty}\)，切换时刻有限且固定。反馈只通过完整 carry 的有限有界观测及 boundary/input 产生：
\[
g_i=g_i(b_1,\ldots,b_8,\lambda_1,\ldots,\lambda_8,x(t);\theta).
\]
例如，每个观测可为
\[
O_\alpha=
\int f_\alpha(y,b)u_j(y)\,dy+
\int q_\alpha(a,b)\rho_j(a)\,da+
E_j h_\alpha(b).
\tag{6}
\]
在下文扩大的紧 boundary 区间中，\(f,q,h\) 及其 \(b\) 一阶导数统一有界。若需要时间正则，另取 \(f\) 对 \(y\) 为 \(C^2\)、\(q\) 对 age 为 \(C^1\)，相应导数有界。有限 \(C^1\) 神经组合在紧观测域上给出一个已指定常数 \(L_g<\infty\)，使同输入、同参数下
\[
\max_i|g_i(b,\lambda,x)-g_i(\widetilde b,\widetilde\lambda,x)|
\le L_g\,\max_j\{|b_j-\widetilde b_j|+
d_{\rm TV}(\lambda_j,\widetilde\lambda_j)\}.
\tag{7}
\]
例如 \(|\int f\,d(\lambda-\widetilde\lambda)|\le
\operatorname{osc}(f)d_{\rm TV}\le2\|f\|_\infty d_{\rm TV}\)；
加上显式 \(b\) 导数和网络各层算子范数即可给出保守 \(L_g\)。

需要将 \(g\) 定义在
\([\ell-d_0/2,\ell+s+d_0/2]^8\) 的一个邻域，以容纳固定点迭代的候选路径；固定点本身最终留在原区间。这里不允许用瞬时首达 flux 作一个未经证明的 TV 连续观测，也不允许离散 argmax、隐藏目标或未来观测进入 \(g\)。这些是不同的反馈合同。

### 2.3 联立方程

记
\[
z_i(t)=r-b_i(t),\qquad \nu_i(t)=\mu-b_i'(t).
\]
方程为
\[
b_i'=\kappa\{\ell+s\sigma(g_i)-b_i\},
\tag{8}
\]
\[
\partial_tu_i=D\partial_{yy}u_i-\nu_i(t)\partial_yu_i
+I_i(t)\delta_{z_i(t)},\quad u_i(t,0)=u_i(t,L)=0,
\tag{9}
\]
\[
\partial_t\rho_i+\partial_a\rho_i=0,\quad
\rho_i(t,0)=F_{i0}(t),\quad I_i(t)=\rho_i(t,\tau^-),
\tag{10}
\]
\[
F_{i0}=D\,u_{iy}(t,0),\quad
F_{iL}=-D\,u_{iy}(t,L),\quad E_i'=F_{iL}.
\tag{11}
\]
Flux 在下文构造出的端点迹及几乎处处时间意义下定义。输入切换不让 \(b,u,\rho,E\) 跳到新的状态。

## 3. 主定理

**定理 A（构造性前向适定性）。** 在 §2 的假设下，任意有限 \(T\) 上存在唯一一个由其自身 boundary 驱动的 killed-law/FIFO 解。它满足：

1. \(b_i\in W^{1,\infty}\)、\(b_i(t)\in[\ell,\ell+s]\)、
   \(|b_i'|\le V:=\kappa s\)；
2. \(u_i\ge0,\rho_i\ge0,E_i\ge0\)，每个 cell 的完整质量恒为一；
3. active 密度在每个有限时域中有统一有限空间 Lipschitz 界，端点 flux 与 age/release 密度属于 \(L^\infty\)；
4. 解可由有限个小时间段上的 Banach 迭代构造。§7 给出显式的允许步长和几何收敛常数；
5. 唯一性针对完整人口律，不仅是 boundary 标量；没有把“先假设解存在”的不变量当作存在性证明。

本结论不包括：任意瞬时 flux 反馈、随机跳动 boundary、零等待时间、碰到吸收端点的 reset、参数变化的 \(D/L/\tau\)、一般带相关噪声的条件滤波或原 400 网格的连续极限。§9 的参数切向提升有单独条件。

证明分为：给定有界速度的线性构造和 flux 界；完整 carry 的小时间 TV 响应；保持速度球的反馈固定点；有限延迟延拓。

## 4. 给定速度时的 killed law、源梯度与 flux 上界

以下先做一个 cell。令候选 \(v\) 可测，\(\|v\|_\infty\le V\)，则
\(|\nu|\le N:=|\mu|+V\)，且 \(z=r-b\) 是 \(V\)-Lipschitz。给定
\(I\ge0\)、\(\|I\|_\infty\le J\)。

### 4.1 区间热核和两个基本算子界

令
\[
G_D(t,\xi)=(4\pi Dt)^{-1/2}e^{-\xi^2/(4Dt)},\qquad
p_D(t;y,z)=\sum_{k\in\mathbb Z}
[G_D(t,y-z+2kL)-G_D(t,y+z+2kL)].
\tag{12}
\]
这是零 Dirichlet 热核。图像级数与奇 \(2L\)-周期延拓直接验证热方程、零边界和初值。标准出处见文末 [P2]；下面所用常数另外推导，不把讲义当作本反馈定理。

若 \(P_t\) 为该热演化，奇周期延拓与
\(\int_{\mathbb R}|G_D'(t,\xi)|d\xi=(\pi Dt)^{-1/2}\) 给
\[
\|\partial_yP_t f\|_\infty\le
\frac{\|f\|_\infty}{\sqrt{\pi Dt}},\qquad
\|\partial_yP_t f_0\|_\infty\le\|f_0'\|_\infty
\quad(f_0\in W^{1,\infty}_0).
\tag{13}
\]
第二式用奇延拓仍是 Lipschitz 且其弱导数界不增。它不是对任意非零端点初态的声明。

### 4.2 移动内部点源的空间梯度：显式可积界

设
\[
S(t,y)=\int_0^t I(s)p_D(t-s;y,z(s))\,ds.
\]
对任意固定 \(T>0\)，定义
\[
C_{\rm src}(T)=
e^{V^2T/(4D)}
\left(2+\frac{8\sqrt{\pi DT}}{L}\right)
\left(\frac1D+\frac{V\sqrt T}{2\sqrt\pi D^{3/2}}\right).
\tag{14}
\]
则
\[
\sup_{0<t\le T}\|\partial_y S(t,\cdot)\|_\infty
\le J\,C_{\rm src}(T).
\tag{15}
\]
导数为弱导数；reset 点可有斜率跳跃。

**证明。** 固定 \(t,y\)，置 \(q=t-s\)。每个图像的参数可写为
\(a+e(q)\)，其中 \(a=y\mp z(t)+2kL\)，\(|e(q)|\le Vq\)。
由
\((a+e)^2\ge a^2/2-e^2\)，
\[
|G_D'(q,a+e(q))|
\le e^{V^2T/(4D)}
\frac{|a|+Vq}{4\sqrt\pi D^{3/2}q^{3/2}}
e^{-a^2/(8Dq)}.
\]
把最后指数拆成两个 \(e^{-a^2/(16Dq)}\)，其中一个用 \(q\le T\) 提出来。另一个满足
\[
|a|\int_0^\infty q^{-3/2}e^{-a^2/(16Dq)}dq
=4\sqrt{\pi D}
\]
（\(a=0\) 时左边原项是零），且
\(\int_0^Tq^{-1/2}dq=2\sqrt T\)。所以单个图像的时间积分不超过
\[
e^{V^2T/(4D)}e^{-a^2/(16DT)}
\left(\frac1D+\frac{V\sqrt T}{2\sqrt\pi D^{3/2}}\right).
\]
对间距 \(2L\) 的任意平移格点，选最近的一点后，
\[
\sum_k e^{-(a+2kL)^2/(16DT)}
\le1+2\sum_{j\ge1}e^{-(jL)^2/(16DT)}
\le1+\frac{4\sqrt{\pi DT}}L.
\]
两个图像族相加即得 (14)–(15)。这是使用 \(z\) 的 Lipschitz 性处理源位置变化；若对每个时刻粗用
\(\sup_{y,z}|\partial_y p_D(q;y,z)|=O(q^{-1})\) 再积分，会错误得到不可积估计。证毕。

### 4.3 线性解不先假设存在

置 \(w=u_y\)，在有界可测函数空间中解 Volterra 方程
\[
w(t)=\partial_yP_tu_0
-\int_0^t\nu(s)\partial_yP_{t-s}w(s)\,ds
+\partial_yS(t).
\tag{16}
\]
其积分算子范数在长度 \(h\) 上不超过
\(2N\sqrt{h/(\pi D)}\)，所以足够小的段上为压缩。也可直接用 Volterra 级数：第 \(n\) 次迭代的范数上界为
\[
\frac{(N\sqrt{t/D})^n}{\Gamma(1+n/2)}.
\]
级数在有限 \(T\) 上收敛。令
\[
\mathcal E_T=\sum_{n=0}^\infty
\frac{(N\sqrt{T/D})^n}{\Gamma(1+n/2)}
=e^{N^2T/D}\{1+\operatorname{erf}(N\sqrt{T/D})\}
\le2e^{N^2T/D}.
\]
于是可以直接使用较粗的显式常数 \(E_T:=2e^{N^2T/D}\)，得到
\[
\sup_{t\le T}\|u_y(t)\|_\infty
\le E_T\{\|u_0'\|_\infty+C_{\rm src}(T)J\}.
\tag{17}
\]
级数恒等式由偶/奇项或该级数的一阶常微分方程验证；上界不需要计算误差函数。

再定义
\[
u(t)=P_tu_0-\int_0^t\nu(s)P_{t-s}w(s)\,ds+S(t).
\tag{18}
\]
(13)–(16) 保证其弱空间导数为 \(w\)，它满足 (9) 与零边界。这个构造先解线性 Volterra 方程，再得到 PDE 解，不把一个尚不存在的 \(u_y\) 放到估计右边当作前提。

该解与显式过程
\(Y_t=y+\int\nu+\sqrt{2D}\,W_t\) 在 \(0,L\) 首达时 killed 后的 law 加上各释放源相同。理由是 stopped Itô 对零边界热测试函数给出同一 mild 方程；图像核的源坐标导数有 \(L^1\) 算子界 \(2/\sqrt{\pi Dt}\)，其 Volterra 级数给该有限测度 mild 方程唯一性。非负性亦可由非负光滑源逼近及最大值原理得到。因此不是通过符号相同就跳过 law/PDE 的识别。

### 4.4 端点迹、首达率与后续 age 的真实有界性

端点附近与所有 reset 点至少相隔固定正距离。在这个邻域内，(12) 的源梯度项具有高斯短时衰减，故时间积分连续到端点。漂移项的端点连续性来自 (13) 的可积 \(q^{-1/2}\) 界和正时间热核连续性。初始项对 \(t>0\) 也连续到端点。故 \(w(t,0)\)、\(w(t,L)\) 存在（按有界时间代表解释），并满足 (17)。

这一步的 law/flux 识别可以明确写出。对任意时间依赖的 \(C^{1,2}\) 测试函数 \(\phi(s,y)\)，stopped Itô 对旧 active 和每个释放时刻分别积分，给出
\[
\begin{aligned}
\int u(t)\phi(t)-\int u_0\phi(0)
={}&\int_0^t\!\int u(\phi_s+D\phi_{yy}+\nu\phi_y)
+\int_0^t I(s)\phi(s,z(s))ds\\
&-\int_{[0,t]}\phi(s,0)\,d\mathsf H_0(s)
-\int_{[0,t]}\phi(s,L)\,d\mathsf H_L(s),
\end{aligned}
\]
其中 \(\mathsf H_0,\mathsf H_L\) 为真实首达时间测度。对已构造的 PDE 弱式作空间 Green 积分，得到同一恒等式，唯独最后两个测度分别替换为 \(D w(s,0)ds\) 和 \(-D w(s,L)ds\)。可独立指定测试函数在两个端点的任意光滑时间边值，故两对有限测度相等；再由光滑测试的稠密性覆盖连续时间测试。于是首达端点的时间测度恰好为
\(D w(t,0)dt\) 和 \(-D w(t,L)dt\)。因此
\[
0\le F_0,F_L\le
D E_T\{\|u_0'\|_\infty+C_{\rm src}(T)J\}
\quad\text{a.e.}
\tag{19}
\]
这同时证明首达时间测度无原子且有有界密度；没有先把这件事作为闭环假设。一般内部 reset 使 \(u_y\) 在源点有跳跃，不妨碍与源分离的端点迹。

将 active 方程积分并保留两端流，配合 age 特征线和 \(E'=F_L\)，得到
\[
\frac d{dt}\int u=-F_0-F_L+I,\quad
\frac d{dt}\int\rho=F_0-I,\quad
\frac d{dt}E=F_L.
\tag{20}
\]
于是完整质量守恒。端点值、时间导数或输入有角点时，本节只要求几乎处处/弱时间等式，不宣称所有时刻经典光滑。

## 5. 两个 TV 引理：适用对象与不能省掉的小时间条件

### 5.1 同初态、不同有界漂移

给定相同起点和 \(D\)，两条确定性漂移为 \(\nu,\widetilde\nu\)。在长度 \(h\) 的自由路径空间上，Girsanov 密度满足 Novikov 条件，且相对熵为
\[
\operatorname{KL}(P_\nu\Vert P_{\widetilde\nu})
=\frac1{4D}\int_0^h|\nu-\widetilde\nu|^2dt.
\]
Pinsker 和任何可测记录映射的 TV 收缩给
\[
d_{\rm TV}(\mathcal R_\nu,\mathcal R_{\widetilde\nu})
\le\left(\frac1{8D}\int_0^h|\nu-\widetilde\nu|^2dt\right)^{1/2}
\le\frac{\sqrt h}{\sqrt{8D}}\|\nu-\widetilde\nu\|_\infty .
\tag{21}
\]
这里 \(\mathcal R\) 可以记录在 \(0,L\) killed 后的 alive 末位置、首达时间与侧别；记录不是另一个改变 Girsanov 方差的过程。公式只比较同一固定 \(D\)，没有用漂移 score 代替变化扩散的导数。

可直接从指数 Radon–Nikodym 密度取 \(P_\nu\) 期望得到上述 KL。Pinsker 在本约定下为 \(d_{\rm TV}\le\sqrt{\mathrm{KL}/2}\)：将产生 TV 的事件二分压缩到 Bernoulli 分布，再对其二元相对熵用二阶导数下界即可。它不要求两分布的首达事件独立。

### 5.2 同漂移、不同内部起点：请求中的界有条件地成立

给定 \(|\nu|\le N\)，起点 \(z,\widetilde z\in[d,L-d]\)。定义记录空间
\[
\Xi_h=\{(\mathsf A,Y_h):H>h\}
\sqcup\{(\mathsf L,H):H\le h,\ Y_H=0\}
\sqcup\{(\mathsf R,H):H\le h,\ Y_H=L\}.
\]
其中 \(H\) 是首次离开 active 的时间。它保留精确首达时间，因而足以生成长度不超过 \(\tau\) 的新 age 与 escape carry。

**引理。** 若 \(Nh\le d/2\)，则
\[
d_{\rm TV}(\mathcal L_z(\Xi_h),\mathcal L_{\widetilde z}(\Xi_h))
\le
\min\left\{1,\frac{|z-\widetilde z|}{d}
+\frac{|z-\widetilde z|}{2\sqrt{\pi Dh}}\right\}.
\tag{22}
\]
不能删除内部间隔和小时间条件，并将此式写成任意大 drift/time 的无条件界。

**证明。** 令 \(\delta=\widetilde z-z>0\)，镜像耦合至相遇后同步：
\[
X_t=z+\int_0^t\nu+\sqrt{2D}W_t,\quad
\widetilde X_t=\widetilde z+\int_0^t\nu-\sqrt{2D}W_t
\quad(t<T_c).
\]
共同中心为 \(c(t)=(z+\widetilde z)/2+\int_0^t\nu\)，所以在 \([0,h]\) 内离两端至少 \(d/2\)。半间距
\(R_t=\delta/2-\sqrt{2D}W_t\) 是在零相遇的漂移零 Brownian 运动。
若在相遇前有一条先碰边界，必先有 \(R_t\ge d/2\)。当 \(\delta<d\)，赌徒破产/有界停止鞅公式给该事件概率不超过 \(\delta/d\)；\(\delta\ge d\) 时右边本来至少为一，直接用 TV≤1。

反射原理给
\[
P(T_c>h)=2\Phi\!\left(\frac{\delta}{2\sqrt{2Dh}}\right)-1
\le\frac{\delta}{2\sqrt{\pi Dh}}.
\]
在相遇且尚未首达以后，两条路径同步，因此记录的末位置或首达时间/侧别完全相同。耦合失败概率至多为上述两项之和，得到 (22)。镜像耦合及其 Gaussian tail 是标准工具 [P1]；这里对 killed record 的边界失败项是另行给出的推导。证毕。

**重要区别。** 从不同确定初值出发的整条路径律在包含时刻零的路径空间上相互奇异，TV=1；(22) 从未声称这些整条路径律接近。它比较的是 \(\Xi_h\) 这个压缩记录。同样，两个 reset Dirac 本身的 TV 不小；只有经过正时间 killed 演化后的记录才有 (22)。

## 6. 完整 carry 映射的显式小时间响应

在时刻 \(a\) 固定同一个完整状态，取 \(0<h\le\tau\)。
本段释放率完全由当前旧 age 决定：
\[
I_i(a+s)=\rho_i(a,\tau-s),\qquad 0<s<h.
\tag{23}
\]
本段新左达质量尚不能在本段内再释放。旧 active 质量加本段释放质量至多为一：
\[
M^A_i(a)+\int_0^h I_i(a+s)ds\le1.
\tag{24}
\]
尚未释放的旧 age 和旧 escape 在两候选中同样输运。

对两个速度候选 \(v,\widetilde v\)，令
\[
b_i^v(a+t)=b_i(a)+\int_0^t v_i(a+s)ds,\quad
z_i^v=r-b_i^v,\quad \nu_i^v=\mu-v_i.
\tag{25}
\]
设 \(\Delta=\max_i\|v_i-\widetilde v_i\|_\infty\)、
\(\|I_i\|_\infty\le I_*\)，且各候选 reset 均在 \([d,L-d]\)、\(Nh\le d/2\)。

旧 active 部分应用 (21)。在每个释放时刻 \(s\)，先比较同起点不同 drift，再用 (22) 比较两个 reset 起点。此时
\[
|z_i^v(a+s)-z_i^{\widetilde v}(a+s)|\le s\Delta .
\]
将 first-hit record 推送成当前 age/escape 不增加 TV。按混合质量积分并使用 (24)，得到
\[
\sup_{t\le h}\max_i
d_{\rm TV}(\lambda_i^v(a+t),\lambda_i^{\widetilde v}(a+t))
\le K(h)\Delta,
\tag{26}
\]
其中
\[
\boxed{
K(h)=\sqrt{\frac h{8D}}+
I_*\left\{\frac{h^2}{2d}
+\frac{2h^{3/2}}{3\sqrt{\pi D}}\right\}.
}
\tag{27}
\]
两个源位置项来自
\(\int_0^t s\,ds=t^2/2\) 和
\(\int_0^t s(t-s)^{-1/2}ds=4t^{3/2}/3\)。
漂移项没有重复乘上“旧 active + 所有新来源”大于一的假质量；在此不超过一次释放的段内，(24) 正好使其系数至多为一。

这同时比较了 active、全部 age 和 escape。不能只比较 active 后把未对齐的首达时间当作同一 FIFO 状态，也不能在每次释放时用 \(\|\delta_z-\delta_{\widetilde z}\|_{\rm TV}=1\) 的粗界丢掉收缩性。

## 7. 真正自映射的反馈固定点

### 7.1 候选路径、reset margin 与指数松弛滤波

在 \(L^\infty([a,a+h];\mathbb R^8)\) 的闭球
\[
\mathcal V=\{v:\max_i\|v_i\|_\infty\le V\}
\]
上工作；它完备，元素按几乎处处相等识别。令
\[
d=d_0/2,\qquad h\le d/(2N).
\tag{28}
\]
由于 \(V\le N\)，候选 \(b^v\) 离初始区间最多 \(Vh\le d_0/4\)，因此仍在反馈的扩展定义域中，而且 \(z^v\in[d,L-d]\)。这验证的是**每个候选**的 reset margin，不是先用固定点不变量循环论证。

用给定 \(v\) 构造完整 law \(\lambda^v\)，再定义
\[
A_i^v(t)=\ell+s\sigma(g_i(b^v(t),\lambda^v(t),x(t);\theta)),
\]
\[
B_i^v(a+t)=e^{-\kappa t}b_i(a)
+\kappa\int_0^t e^{-\kappa(t-s)}A_i^v(a+s)\,ds,
\tag{29}
\]
\[
\Phi_i(v)(a+t)=\kappa\{A_i^v(a+t)-B_i^v(a+t)\}.
\tag{30}
\]
\(B_i^v\) 是初始 boundary 与 \([\ell,\ell+s]\) 内目标的凸组合，所以
\(|\Phi_i(v)|\le\kappa s=V\)：\(\Phi\) 确实把 \(\mathcal V\) 映回自身。

一般候选下，\(B^v\) 与 \(b^v\) **不是同一路径**；killed law 始终使用 (25) 的 \(b^v\)，不能偷换为尚未匹配的 \(B^v\)。只有在固定点 \(v=\Phi(v)\) 时，
\[
(B^v)'=\Phi(v)=v=(b^v)',\qquad B^v(a)=b^v(a),
\]
故 \(B^v=b^v\)，(30) 才成为所需的原反馈方程 (8)。这避免了直接写
\(\kappa(A^v-b^v)\) 后错误声称速度球自映射的问题。

### 7.2 可计算的收缩常数

置 \(L_A=sL_g/4\)。由 sigmoid 的全局导数界、(7)、(25)、(26)，
\[
\|A^v-A^{\widetilde v}\|_\infty
\le L_A\{h+K(h)\}\Delta .
\]
进一步
\[
\|B^v-B^{\widetilde v}\|_\infty
\le(1-e^{-\kappa h})L_A\{h+K(h)\}\Delta.
\]
因此
\[
\boxed{
\|\Phi(v)-\Phi(\widetilde v)\|_\infty
\le q(h)\Delta,\qquad
q(h)=\kappa(2-e^{-\kappa h})L_A\{h+K(h)\}.
}
\tag{31}
\]
\(q(h)\to0\)；这里有真实的 reset 位置项，不是只保留漂移的形式估计。

还可不用求解任何非线性步长方程。定义
\[
H=\min\{\tau,d/(2N)\},\quad
C_H=\sqrt H+\frac1{\sqrt{8D}}
+I_*\left\{\frac{H^{3/2}}{2d}
+\frac{2H}{3\sqrt{\pi D}}\right\}.
\]
当 \(L_A>0\)，取
\[
h_*\le
\min\left\{H,\frac1{16\kappa^2L_A^2C_H^2}\right\};
\tag{32}
\]
则 \(h+K(h)\le C_H\sqrt h\)、\(2-e^{-\kappa h}\le2\)，从而
\(q(h_*)\le1/2\)。若 \(L_A=0\)，该状态反馈部分的收缩常数为零，只需 (28) 与 \(h\le\tau\)。

Banach 定理给唯一固定点，且 Picard 误差满足
\[
\|v^{(n)}-v^*\|_\infty
\le\frac{q^n}{1-q}\|v^{(1)}-v^{(0)}\|_\infty.
\tag{33}
\]
这是数学构造与理想算子误差界，不是某个尚未实现的 PDE 数值器的 IEEE 误差保证，也不保证粗常数带来实用运行时间。


### 7.3 初态 encoder 改变时的完整状态稳定界

为了区分同初态收缩与 encoder 初值变化，令两初始状态的最大 boundary 差为
\(B_0\)，最大完整 law TV 差为 \(P_0\)。给定同一速度和 boundary 路径时，
active/等待/escape 的转移是同一个 Markov 核，故初始完整 law 的 TV 不放大。
仅改变初始 boundary 时，已给定的相对 active 初始 law 不被重新平移；本段 reset 位置相差常数至多 \(B_0\)。对旧 age 释放用 (22) 积分，给
\[
K_b(h)=I_*\left\{\frac h d+\frac{\sqrt h}{\sqrt{\pi D}}\right\},\qquad
d_{\rm TV}(\lambda_t,\widetilde\lambda_t)
\le P_0+K_b(h)B_0+K(h)\Delta .
\tag{33a}
\]
这里两边仍都满足同一个内部 margin；比较的是 (5) 定义的相对坐标 encoder。
网络/输入相同下，两个固定点速度因此满足
\[
\Delta\le
\frac{\kappa B_0+
\kappa(2-e^{-\kappa h})L_A\{(1+K_b(h))B_0+P_0\}}
{1-q(h)}.
\tag{33b}
\]
证明只是在 (29) 中另保留初值项
\(e^{-\kappa t}(b(a)-\widetilde b(a))\)，再使用 (33a) 和 (7)；
不是把两组初态设成相同以后仍声称覆盖 encoder。
段末 boundary 差不超过 \(B_0+h\Delta\)，完整 law 差由 (33a) 给出。
这些显式有限常数可逐段相乘形成有限时域连续依赖界；它们不是原 400 网格的误差率，也不是参数可微性的替代证明。

## 8. 不把后续 flux 有界当作前提：有限 method of steps

令
\[
W_0=\max_i\|u_{i0}'\|_\infty,\qquad
J_0=\max_i\|\rho_{i0}\|_\infty,\qquad
K_T=\lceil T/\tau\rceil .
\]
取 §4 的 \(C_{\rm src}(T)\) 与 \(E_T\)，从已知初态常数递推
\[
J_{m+1}=
\max\{J_m,\ D E_T[W_0+C_{\rm src}(T)J_m]\},
\quad m=0,\ldots,K_T-1.
\tag{34}
\]
所有 \(J_m\) 有限。第一物理延迟段的释放率由初始 age 给出，至多 \(J_0\)；
已构造部分的全时间 mild 式与 (19) 给 flux 上界。下一延迟段的
\(I(t)=F_0(t-\tau)\) 因而至多 \(J_1\)。依次归纳，(34) 给整个有限时域的一项**事先可计算**上界
\[
I_*=J_{K_T}.
\tag{35}
\]
这不是根据已完成解的最大 flux 反向选择收缩时间。

用此 \(I_*\) 固定 (32) 的统一步长，再将时间轴按 \(h_*\)、输入切换点和必要延迟端点分段，段数有限。在任意新段，当前 age 确定下一段旧释放，§4 线性构造适用，§7 给唯一反馈固定点。每段末传递同一个完整 \(b,u,\rho,E\)，不重置等待时钟或 escape。归纳得到定理 A 的存在。

唯一性也逐段进行：任意符合同一 killed-law/FIFO 语义的解，(8) 的变分常数公式使 boundary 在区间内、速度在 \(\mathcal V\)；在第一小段它必是同一个 \(\Phi\) 固定点。以后状态和 age 历史相同，重复同一论证。不能另选一个只匹配 boundary 但不同 age 的解。

任意粒子的连续两次左达至少相隔 \(\tau\)，故有限 \(T\) 的左达次数不超过 \(1+\lfloor T/\tau\rfloor\)。这排除路径级 reset 爆炸；它本身不证明 flux 密度有界。后者由 (14)–(19)、(34) 单独完成。

### 8.1 时间连续与正则升级的准确范围

构造一开始只使用可测速度 \(L^\infty\)，不调用旧 gauge/Dyson 公式里的 \(\nu'\)，也不先要求 \(b\in C^2\)。

由 active mild 式的 \(L^1\) 强连续性、有限源质量及 drift 的可积热核界，\(u(t)\) 在 \(L^1\) 中连续。age 的明确特征线为
\[
\rho(t,a)=\begin{cases}\rho_0(a-t),&a>t,\\F_0(t-a),&0<a<t,\end{cases}
\quad(0<a<\tau),
\]
等号按几乎处处代表解释。将 \(F_0\) 与初始 age 拼成有限时间上的有界函数，以上公式就是其平移；\(L^1\) 平移强连续保证 \(\rho(t)\) 在 \(L^1(0,\tau)\) 连续。\(E\) 是有界 flux 的时间积分。因此完整 \(\lambda(t)\) 在 TV 中连续。

于是当输入连续时，(7) 使实际反馈右端连续，\(b\) 可升级为 \(C^1\)；在输入跳点只承诺 \(b\) 连续而速度可跳。若 (6) 的空间/age 导数满足 §2.2 的强化条件，弱式给观测的有界时间导数，例如
\[
\frac d{dt}\int uf
=\int u(Df_{yy}+\nu f_y)
-F_0 f(0)-F_L f(L)+I f(z)
+\sum_j b_j'\int u f_{b_j},
\]
\[
\frac d{dt}\int\rho q
=F_0q(0)-Iq(\tau)+\int\rho q_a
+\sum_jb_j'\int\rho q_{b_j}.
\tag{36}
\]
加上输入的分段 \(W^{1,\infty}\)，得到 \(b\) 分段 \(W^{2,\infty}\)。
这仍不是无条件经典 \(C^2\)：要在角点以外声明 \(C^2\)，还需相关 flux/release、输入与初始 age 的连续性/相容性，使 (36) 的右端连续。本文的存在唯一性不依赖该升级。

## 9. 必要的完整切向与一个仍需单独证明的算子引理

### 9.1 不能由前向 Lipschitz 自动推出可微

定理 A 已经闭合前向存在唯一性及有界 flux；它没有使用 moving FIFO v2 的 A3b 参数差商假设。另一方面，(22)、(26) 是 Lipschitz 估计，不自动是 Fréchet 可微性定理；有界 flux 也不自动给出 flux 对参数的导数。尤其点源移动时，active 切向一般在 reset 处有跳跃。

因此本节首先给出所有合法切向必须满足的合同；随后精确列出把它升级为闭环参数可微定理所需的引理。不能用本节的条件结论冒称原 finite-grid 反向传播已经有了连续极限。

### 9.2 初态、反馈、漂移和 reset 的所有作用点

对一个参数方向或可见输入方向，记
\[
\beta_i=\partial_\theta b_i,\quad
\xi_i=\partial_\theta u_i,\quad
k_i=\partial_\theta\rho_i,\quad e_i=\partial_\theta E_i,\quad
\gamma_i=\partial_\theta I_i.
\]
本 profile 的 \(r,\mu,D,L,\tau,\kappa,\ell,s\) 固定，所以
\[
z_i^{(1)}=-\beta_i,\qquad \nu_i^{(1)}=-\beta_i'.
\tag{37}
\]
若 logits 的方向为 \(l^{(1)}\)，encoder 质量方向为
\[
\pi_j^{(1)}=\pi_j\{l_j^{(1)}-\sum_m\pi_m l_m^{(1)}\},\qquad
\beta_{i0}=s\,\sigma'(a_i)a_i^{(1)}.
\tag{38}
\]
\(\xi_{i0},k_{i0},e_{i0}\) 分别是 (5) 的固定基加权方向，初始完整质量方向和为零。初始基在**相对坐标**中固定，这是 encoder 的明示定义；若改成固定实验室坐标密度，必须再加平移导数，不能仍用 (38) 的简单公式。

对于 (6)，完整方向为
\[
\begin{aligned}
O_\alpha^{(1)}={}&
\int f_\alpha\xi_j+\int q_\alpha k_j+h_\alpha e_j\\
&+\sum_m\beta_m
\left\{\int (f_\alpha)_{b_m}u_j+
\int(q_\alpha)_{b_m}\rho_j+E_j(h_\alpha)_{b_m}\right\}.
\end{aligned}
\tag{39}
\]
若把测试场本身也参数化，还须另加其显式参数导数；本简单 fixed-basis profile 没有该额外自由度。网络方向必须包括直接参数、所有 boundary、所有这些 full-carry 观测和合法输入：
\[
g_i^{(1)}=D_\theta g_i\,\theta^{(1)}
+D_b g_i\,\beta+D_Og_i\,O^{(1)}+D_xg_i\,x^{(1)}.
\]
于是闭环边界切向为
\[
\beta_i'=\kappa\{s\sigma'(g_i)g_i^{(1)}-\beta_i\}.
\tag{40}
\]
不能因某一个网络参数块冻结，就把 state→observable→velocity 的链删掉。

### 9.3 bulk/FIFO/escape 的必要弱切向

对 (9) 微分，并用 \(\langle\delta'_z,\phi\rangle=-\phi'(z)\)，得到
\[
\boxed{
\partial_t\xi_i=D\xi_{iyy}-\nu_i\xi_{iy}
+\beta_i' u_{iy}
+\gamma_i\delta_{z_i}+I_i\beta_i\delta'_{z_i}.
}
\tag{41}
\]
注意最后项的正号来自 \(z^{(1)}=-\beta\)；其对测试函数的作用是
\(-I\beta\phi'(z)\)，并不是正的弱作用。

端点及其对应 flux 方向，在迹存在时为
\[
\xi_i(t,0)=\xi_i(t,L)=0,\quad
F_{i0}^{(1)}=D\xi_{iy}(t,0),\quad
F_{iL}^{(1)}=-D\xi_{iy}(t,L).
\tag{42}
\]
age 与 escape 必须同时传递：
\[
(k_i)_t+(k_i)_a=0,\quad k_i(t,0)=F_{i0}^{(1)}(t),\quad
\gamma_i(t)=
\begin{cases}
k_{i0}(\tau-t),&t<\tau,\\
F_{i0}^{(1)}(t-\tau),&t>\tau,
\end{cases}
\quad e_i'=F_{iL}^{(1)}.
\tag{43}
\]
不得只反传当前 active，或者重新初始化等待 carry。

对 \(\phi\in C^2([0,L])\)，完整弱式为
\[
\begin{aligned}
\frac d{dt}\int\xi_i\phi
={}&\int\xi_i(D\phi''+\nu_i\phi')
-\beta_i'\int u_i\phi'
-F_{i0}^{(1)}\phi(0)-F_{iL}^{(1)}\phi(L)\\
&+\gamma_i\phi(z_i)-I_i\beta_i\phi'(z_i).
\end{aligned}
\tag{44}
\]
取 \(\phi=1\) 并合并 (43)，总切向质量恒为零。只在零 Dirichlet 测试函数上写 weak PDE 不足以独立证明这个账本，因为常数 1 不在那个测试域中。

在分段经典的 reset 两侧，原稿已给出
\(D[u_y]=-I\)。因此
\[
[\xi_i]=-\frac{I_i\beta_i}{D},\qquad
D[\xi_{iy}]+(z_i'-\nu_i)[\xi_i]=-\gamma_i.
\tag{45}
\]
固定物理 reset 时 \(z_i'-\nu_i=-\mu\)，但 \(z_i'=-b_i'\) 本身通常非零。
一般 \(\xi_i\) 不属于全区间 \(H^1\)。可以沿 moving FIFO v2 使用
\((H^2\cap H_0^1)'\) 承接 \(\delta'\) 弱源，并另保留质量/端点迹；不能改成不保 Dirichlet 半群的 clamped \(H_0^2\) 对偶后省略说明。

### 9.4 可微固定点的准确充分条件

**KR（尚需独立闭合的线性响应引理）。** 在上面统一有界、统一 reset 内部分离的局部邻域中，给定速度的完整 killed-record/FIFO 响应对速度 \(v\in L^\infty\) 构成 \(C^1\) 映射；对所用参数化初态/旧历史族也有一致的方向差商极限。响应拓扑至少应包括：

- active 与 age 在连续时间 \(L^1\) 状态中的强差商；
- escape 的连续时间差商；
- 两端首达时间密度的 \(L^1\) 时间差商，足以将延迟的 release 方向传给下一段；
- 移动源和 drift 的交叉项余项趋零，不能仅给形式分布方程。

其关键未免费获得的部分可缩成一个明确问题：在 \(z\in[d,L-d]\) 上，
\(z\mapsto\mathcal L(\Xi_h)\) 是否在 TV 中 \(C^1\)，且该差商强收敛在
\[
C\{d^{-1}+(Dh)^{-1/2}\}
\tag{46}
\]
的统一可积支配下传过有界释放积分，并与 bounded-drift 参数响应一致。对首达端点须同时覆盖时间密度而非只覆盖总吸收概率。空间光滑热核/内部源的高斯端点导数估计是一条可用证明路线；本稿没有仅凭 (22) 或图范数强连续性宣布这项强差商引理已证。

其中若干部分已经直接可用：初态固定混合是线性的；释放质量方向按线性核传播；同初值、同 \(D\) 的漂移方向可对 Girsanov 密度微分，在 \(L^1\) 中得到
\[
\mathrm D_\nu E_\nu[F][\delta\nu]=
E_\nu\left[F\int \frac{\delta\nu(t)}{\sqrt{2D}}\,dW_t\right]
\tag{47}
\]
对有界路径记录成立。这个 score 不处理不同 Dirac 起点，也不代替 (41) 的移动 reset 源项。

**定理 B（有条件的闭环参数可微提升）。** 若 KR 在所用局部开邻域/参数族中成立，且 encoder、网络和输入参数族满足相应 \(C^1\) 条件，则 §7 的 \(\Phi(v,\theta)\) 是 \(C^1\)，
\(\|D_v\Phi\|\le q(h)\le1/2\)。因此
\[
v_\theta=(I-D_v\Phi)^{-1}D_\theta\Phi,\qquad
\|(I-D_v\Phi)^{-1}\|\le2.
\tag{48}
\]
Neumann 级数构造逆算子；对固定点差商作同一收缩估计即得 (48)，不需要先假设参数解存在。各 cell 的完整 carry law 方向由 KR 产生，且满足 (38)–(45)。固定延迟与有限段数允许逐段传递；旧 age 方向必须保留，不能把每段历史重置成零。

KR 未闭合之前，定理 A 的前向适定性不受影响，但定理 B 不能写成无条件结论。也没有给出任意 reset/first-passage 数值离散的可交换参数极限。若参数改变 \(\tau,D,L,r,\kappa\)，或者切换时刻依参数变化，还须另加延迟/边界/扩散/系数及切换项，不能借本稿未含的自由度训练。

## 10. 与真实代码连接及未闭合事项

### 10.1 可继承的语义，不是原 400 已连续化

原代码给
\[
D=1/32,\quad \mu=-1/2,\quad L=2,\quad
r=1/5,\quad\tau=1/10,
\]
以及名义实数 \(\ell=-9/20,s=2/5,\kappa=3/2\)。这些值使名义 reset 间隔为
\(d_0=1/4\)，\(V=3/5\)，\(N=11/10\)；例如 (28) 的几何条件是
\(h\le5/88\)，还须同时满足 \(\tau\) 和 (32) 的反馈条件。
这里只是代数说明，不是选择了一个已执行网格或训练协议。若要逐字对应保存 F64 常数，应将其确切 dyadic 值作为定理输入，再验证 (2) 与所有常数；不能把十进制理想值当整图 IEEE 误差证明。

本稿精确保留：\(\mu-b'\) 符号、左等待/右永久 escape、固定物理 \(\tau\)、释放时 \(r-b(t)\)、完整 active/age/escape 反馈链、固定初态编码的方向和可见输入界限。原代码的 Euler 单拍、40 active/8 age、B3 新帧沉积及既有离散反向算子都未改变。

本构造的指数滤波 \(B^v\) 是证明工具；它只在固定点等于 boundary 解，不表示原生一步 Euler 已被替换，也不构成一个新的免费控制动作或费用折扣。有限迭代实现的误差、CFL、source/readout 近似、参数切向极限和浮点误差仍需单独资格。

### 10.2 八个边际不决定完整输出/目标联合律

定理 A 给八个单元各自的完整 active/age/escape **边际**及它们通过可见统计量的确定性耦合。它不指定不同 cell 的 Brownian 耦合、初始 joint copula、输出 token/图像的相关性，亦不学习未知目标的 posterior。

即使每个边际相同，两个二元变量仍可完全同向或完全反向；对二者联合回报的指数矩会不同。要评价 joint NDU、多个模态联合质量或部分可见控制，必须另给完整联合 law/belief、噪声相关结构和合法可见过滤。不能将八个 marginal 的乘积当作由本定理推出来的真实联合 law。

### 10.3 本次真正闭合与明确保留

本稿主证明闭合了指定 smooth-mixture/finite-observable profile 的构造性前向存在唯一性、完整 carry TV 收缩、reset 内部分离、质量守恒、有限时域有界 flux 和无 Zeno 延拓。特别是没有把后续 flux 有界作为未经证明的全系统假设。

仍保留：

- KR 的强参数差商与端点时间支配，故未无条件关闭连续闭环全部切向理论；
- 当前原生 phase 字段/encoder 到本连续 profile 的具体一致性和参数统一常数验证；
- 扩大 active/age 网格后的统一一致性、收敛阶与梯度极限；
- 原 NumPy/Rust IEEE、codec、离散 gate、first-passage 路径导数的实际实现语义；
- joint target/output law、在线滤波、连续 NDU/HJB 和可行风险预算的额外合同；
- 任意真实训练收益、全局神经最优或运行效率。

## 11. 原始资料与复用范围

[P1] Elton P. Hsu and Karl-Theodor Sturm, *Maximal Coupling of Euclidean Brownian Motions*, 作者公开稿，§2 的镜像耦合与 first-passage tail：
https://sites.math.northwestern.edu/~ehsu/CouplingNewVersion.pdf
本文只复用标准镜像耦合思想；带吸收记录的 \(d^{-1}\) 项、候选路径 margin 与反馈常数均在本文独立推导，不声称原论文证明了 Hepta 闭环。

[P2] 曼海姆大学公开 *Heat Equation*, Chapter 4, §4.5，区间 Dirichlet 热核的谱式、图像式和尺度变化：
https://www.wim.uni-mannheim.de/media/Lehrstuehle/wim/schmidt/HWS2024/IntroPDE/introPDE-script-2024-004-corrected.pdf
本文的移动点源梯度常数、Volterra 界和 FIFO 递推另给了完整推导。

[P3] moving FIFO v2，Git blob
\(\texttt{05ea84565053c8cccd6bf518282fcc4e195c1a14}\)：
复用固定物理 reset/elapsed-age 语义、弱切向与界面符号；原 A3b 保持为其自身参数 trace 条件，不被改写为本文已证明 KR。

[P4] 原生 \(\texttt{hcsn_qvi.rs}\)，Git blob
\(\texttt{bf8a50aa595d30513303ee744c6fcbcf6ecc2890}\)：
本次读取 constants、initial_state、step 和 law_step 的相关原文。没有运行该源码，也没有重读/重跑任何旧资格结果。

所有外部参考仅作原始数学资料及出处，不是新数值结果。本文没有新训练、新数据读取或 Git ref 更新。
