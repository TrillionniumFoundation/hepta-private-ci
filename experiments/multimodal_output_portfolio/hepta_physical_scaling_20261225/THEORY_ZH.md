# 当前 Hepta 400 维更新的连续控制缩放

## 1. 源码对象与结论

本节从当前源码推导统一实数正性和守恒、固定 FIFO 的连续化障碍及 NDU 决策时钟的缩放。现有算子保存微观扩散的概率律；固定输入和控制下，其 400 维前向更新是确定性的。微观扩散系数不能直接成为这 400 个概率坐标的 Brownian 协方差。

源码固定于 commit 42d4bcf2d86c7a6f4be0397cadf8d78051297750：

- [qvi_batch.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/42d4bcf2d86c7a6f4be0397cadf8d78051297750/experiments/multimodal_output_portfolio/observation_bayes_full400_20261225/upstream/qvi_batch.py)。
- [weighted_implicit_feedback.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/42d4bcf2d86c7a6f4be0397cadf8d78051297750/experiments/multimodal_output_portfolio/observation_bayes_full400_20261225/upstream/weighted_implicit_feedback.py)。
- [observation_objective.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/42d4bcf2d86c7a6f4be0397cadf8d78051297750/experiments/multimodal_output_portfolio/observation_bayes_full400_20261225/observation_objective.py)。

以下证明使用源码常数对应的数学实数，不将其与实际 binary64 运算混同。没有执行新模型、训练或旧数据重放。

## 2. 统一正性与守恒

单 cell 状态为 \(S=(b,m_0,\ldots,m_{M-1},a_0,\ldots,a_{K-1},e)\)：b 为移动边界，m 为活跃质量，a 按剩余不应期排列，e 为累计 escape 质量。当前 8 cells、M=40、K=8，总维数为 8(M+K+2)=400。

空间步 \(h=1/20\)、时间步 \(\Delta=1/80\)、L=2、不应期 \(\tau=1/10=K\Delta\)、D=1/32、\(\mu=-1/2\)，边界区间 \([\ell,H]=[-9/20,-1/20]\)，回复率 \(\lambda=3/2\)。有限参数和输入经 sigmoid 产生 \(\widehat b\in[\ell,H]\)，故
\[
v=\lambda(\widehat b-b)\in[-3/5,3/5],\qquad
b'=(1-\lambda\Delta)b+\lambda\Delta\widehat b.
\]
\(\lambda\Delta=3/160\)，所以 b' 仍在原区间。该实数界独立于权重大小；不保证 F64 对任意巨大有限权重无溢出。

相对漂移 \(c=\mu-v\in[-11/10,1/10]\)。向右、向左和端点吸收率为
\[
r=D/h^2+c/(2h)\in[3/2,27/2],\quad
l=D/h^2-c/(2h)\in[23/2,47/2],\quad k=2D/h^2=25.
\]
内部 stay 为 11/16，下端 stay 至少 83/160，上端至少 63/160。

### 命题 1

若 b 合法、所有质量非负，且 \(\sum m_j+\sum a_j+e=1\)，任意有限步实数更新都保持这些性质。

**证明。** 边界不变性已证。B3 四权重在 t∈[0,1] 上非负且和为 1，reset 与 b 的距离在 [1/4,13/20] 内，当前四点支撑始终位于活跃网格。内部活跃列的 stay、左移、右移系数和为 1；下端的 stay、右移和 FIFO 吸收系数和为 1；上端的 stay、左移和 escape 系数和为 1。a1 至 aK−1 各前移一格，a0 完整 deposit，旧 e 保留。每个旧状态确定的概率列转移均非负、列和为 1，反馈不改变这一恒等式。归纳得证。

一般网格的充分条件是 deposit 支撑合法，且
\[
h(|\mu|+\lambda(H-\ell))\le2D,\quad
0<\Delta\le\min\left\{\lambda^{-1},\frac{h^2}{2D},
\frac1{3D/h^2+(|\mu|+\lambda(H-\ell))/(2h)}\right\}.
\]
这是全状态的实数代数结论，不是有限样本稳定性观察。

## 3. 固定 FIFO 的连续化障碍

### 命题 2

保留 M=40、K=8 及每步整体前移 FIFO，仅令 \(\Delta\downarrow0\)，不会在整个现有状态域上产生有限的一阶差分生成元。

**证明。** 取某 cell 的 a0=1，其余概率质量为 0。任意小 \(\Delta\) 的一步都将这 1 单位质量完整 deposit，并清空 FIFO。概率坐标的 L1 差为 2，故 \(\|P_\Delta(S)-S\|_1/\Delta\ge2/\Delta\to\infty\)。线性测试函数“总活跃质量”的差分商也为 \(1/\Delta\)。证毕。

反例针对固定维度、固定队列更新和整个合法状态域。规则年龄密度的某些离散序列中，单 bin 质量可随步长缩小；这需要另一套状态嵌入和初值，不能消除反例。

FIFO 入队到释放的格距跨度为 \(K\Delta\)，端点通量约定带 O(\(\Delta\)) 离散误差。固定 K 会令其趋于 0；若 phase_fields 仍用 \(e^{-R(0.1)}\)，概率输运与读出的不应期便不一致。当前固定步长实现本身没有这个缩放问题。

保持物理参数的一个网格族为
\[
h_j=(1/20)2^{-j},\quad\Delta_j=(1/80)4^{-j},\quad
M_j=40\,2^j,\quad K_j=8\,4^j.
\]
它保持 \(M_jh_j=L\)、\(K_j\Delta_j=\tau\)，并满足上述 CFL 条件。状态维度依次为 400、912、2320。CALL、PSI、WAITING、KILL、deposit 和 geometry 必须由同一网格契约重建，不能只改 DT。该构造证明逐网格合法性；奇异 reset 源、边界层和冷启动点质量的全局数值收敛尚需单独证明。

## 4. 密度与剩余年龄系统

令 \(\rho(t,y)\) 为相对移动边界坐标 y∈(0,L) 上的活跃密度，r(t,s) 为剩余不应期 s∈(0,\(\tau\)) 的密度，E 为 escape 质量。定义
\[
J(t,y)=(\mu-v)\rho-D\partial_y\rho,\qquad j_0=-J(t,0),\quad j_L=J(t,L).
\]
与源码机制对应的候选系统为
\[
\dot b=v,\quad
\partial_t\rho=-\partial_yJ+r(t,0)\delta_{\mathrm{RESET}-b(t)},\quad
\rho(t,0)=\rho(t,L)=0,
\]
\[
\partial_t r-\partial_s r=0,\quad r(t,\tau)=j_0(t),\quad \dot E=j_L(t).
\]
剩余时间使输运项取负号，与 FIFO 向小索引移动一致。初始 refractory 为空时，对足够规则的解，t≥\(\tau\) 有 \(r(t,0)=j_0(t-\tau)\)。weighted_age 对应 \(W(t)=\int_0^\tau e^{-Rs}r(t,s)\,ds\)。CALL/PSI 对应对 \(\rho\) 的积分，phase_fields 使用同一 b 和物理 \(\tau\)。

### 命题 3：条件质量平衡

若系统有可积分边界通量及支持分部积分的解或弱形式，则
\[
\frac d{dt}\left(\int_0^L\rho\,dy+\int_0^\tau r\,ds+E\right)=0.
\]
**证明。** 三项导数依次为 \(-j_0-j_L+r(t,0)\)、\(j_0-r(t,0)\)、jL，相加为 0。此条件结论不替代存在、唯一性或离散收敛。

远离转移边界，对光滑测试函数 \(\varphi\)，空间对偶差分为
\[
\frac D{h^2}[\varphi(y+h)-2\varphi(y)+\varphi(y-h)]
+\frac{\mu-v}{2h}[\varphi(y+h)-\varphi(y-h)]
\to D\varphi''+(\mu-v)\varphi'.
\]
Taylor 展开给出内部局部一致性。reset、escape 与年龄释放的生成元域还需转移位置的测试值兼容条件。

微观首达扩散与其概率律是两个层次。没有公共噪声或随机可见观测时，概率状态 HJB 中不能增加未经推导的 400×400 扩散矩阵。随机 query 的后验跳变应进入非局部控制算子。已有 integrate-and-fire 的特定 diffusion-jump/Fokker–Planck 理论不直接覆盖当前移动双边界、固定不应期和神经反馈，见第 8 节。

## 5. 保留延迟的环形更新

保留长度 K 的 ring FIFO、释放位置与 \(A=\sum a_j\)、\(W=\sum e^{-R(j+1/2)\Delta}a_j\)。若释放 a0，新入队质量 f，则
\[
A'=A-a_0+f,\qquad
W'=e^{R\Delta}(W-e^{-R\Delta/2}a_0)+e^{-R(\tau-\Delta/2)}f.
\]
**证明。** 新向量是 \((a_1,\ldots,a_{K-1},f)\)。每个旧 j≥1 的新权重是原权重乘 \(e^{R\Delta}\)，最后格权重为 \(e^{-R(\tau-\Delta/2)}\)，逐项代入即得。

年龄读出与更新只需常数次运算，存储仍为 O(K)，活跃更新 O(M)。沿上述网格族、固定物理时长，朴素年龄复制操作量 O(h^-4)，ring 可降为 O(h^-3)。这是算法阶数，不是实测速度或训练收益。

原 F64 WAITING 逐项由 exp 生成，不严格构成浮点几何级数；递推还改变累加顺序。需要独立参考、误差和完整 adjoint 资格。在相同释放/入队输入序列下，若每步绝对局部误差已有界 \(\varepsilon_n\)，则
\[
|e_n|\le e^{Rn\Delta}|e_0|+\sum_{j=1}^n e^{R(n-j)\Delta}\varepsilon_j .
\]
比较两个完整闭环时，W 的误差还会改变后续释放和入队；此时 \(\varepsilon_n\) 必须同时覆盖 \(-e^{R\Delta/2}\delta a_0+e^{-R(\tau-\Delta/2)}\delta f\) 与算术误差，或另行建立联合全状态稳定界。该式不能仅用 ring 局部舍入误差推出完整闭环误差。观察到的小误差不能替代这些前提。现有 HIA 整数子集可管理索引和控制选择；W、密度与 phase_fields 需要浮点后端。

## 6. NDU 决策时钟

当前实数节点为
\[
(1+\rho)u+\kappa u^3
=qV_-+pV_+-A\tanh^2(\sqrt{pq}(V_+-V_-)),
\]
\(\rho\in[0.05,0.125]\)、\(\kappa\in[0.02,0.0625]\)、A∈[0.10,0.25]。这是明确的有限决策节点偏好。

### 命题 4：常值一致性

每个物理小步插入一个系数范围不变的此类 NDU 节点，不满足有限连续效用生成元的常值局部一致性。

**证明。** 两个 continuation 均取 1、费用为 0。风险差项为 0，唯一正根满足 \(u+\rho u+\kappa u^3=1\)，故 \(u\le(1+\rho)^{-1}\le20/21\)。于是
\[
(T_\Delta[1]-1)/\Delta\le-1/(21\Delta)\to-\infty.
\]
缩小物理 DT 不能自动把 h=1 节点变成连续 NDU driver。证毕。

### 明确的新连续候选

另设 \(\rho_\Delta=\Delta r\)、\(\kappa_\Delta=\Delta k\)，A 有有限极限。对于 p=q=1/2 的弱创新，假设
\[
V_\pm=V+\Delta a\pm\sqrt\Delta z+o(\Delta),
\]
r、k≥0，a、z 局部有界。由 \(\tanh^2((V_+-V_-)/2)=\Delta z^2+o(\Delta)\)，及隐式导数 \(1+\Delta r+3\Delta k u^2\ge1\)，得到唯一根和局部展开
\[
u=V+\Delta(a-rV-kV^3-Az^2)+o(\Delta).
\]
节点外支付 \(\Delta c\) 时，生成元再减 c。三次效用和风险项可以有明确连续局部极限，但需要新的系数域、创新缩放和误差条件。原 Coefficients 检查会拒绝许多缩放系数，不能沿用旧 profile 身份。

这不是一般随机控制的 BSDE/PDE 全局收敛定理。O(1) 后验跳变应有有限强度非局部模型，不能把每个小步发生的 O(1) 观测当成 Brownian 弱创新。

## 7. 实现与原目标

近期可保留 0、0.2、0.4 等原物理决策时刻，在各段内部细化 M、K、\(\Delta\)，而不增加 NDU 聚合次数。encoder 负责唯一冷启动的边界和 deposit；各输出过程共享完整状态、可见历史与预算，控制器选择追加的信息/生成计算或停止。

这里的 portfolio 是可执行的生成、信息和计算分配，终端联合输出由共同目标律及跨模态评分定义。Merton 式动态规划可组织状态、控制、预算、效用，其金融闭式配置不能直接移植到 nonlinear Hepta 动力学。

物理决策时长和求解器工作量分别计费。网格细化增加计算，不能仍把更昂贵的 tick 计为原先一个单位并宣称同成本提升。先固定多网格参考和完整工作计数，再校准硬件成本及比较优化效果。

本节给出实数正性/守恒证明、固定维度 FIFO 的小步反例和 h=1 NDU 无条件细分的反例。新 profile 的全局良定性、收敛、有限精度、完整 adjoint 与强匹配基线上的多模态收益仍待推进。

## 8. 一手文献和范围

1. Nicolas Brunel, “Dynamics of Sparsely Connected Networks of Excitatory and Inhibitory Spiking Neurons,” Journal of Computational Neuroscience 8, 183–208 (2000), DOI 10.1023/A:1008925309027。[作者机构原文](https://webhome.phy.duke.edu/~nb170/pdfs/brunel00JCNS.pdf)。此处只引用扩散、首达和不应期联合建模的背景。
2. Jian-Guo Liu, Ziheng Wang, Yuan Zhang, Zhennan Zhou, “Rigorous Justification of the Fokker–Planck Equations of Neural Networks Based on an Iteration Perspective,” SIAM Journal on Mathematical Analysis 54(1), 1270–1312 (2022), DOI 10.1137/20M1338368。[作者机构原文](https://sites.math.duke.edu/~jliu/pdf/LWZZ_SIMA_2022.pdf)。其特定模型的 diffusion-jump/flux-shift 连接不是当前完整神经反馈系统的现成定理。

本稿为源码约束的数学推导，尚需独立审阅。新模型、数值资格、训练、自然数据和机器调用均为 0。
