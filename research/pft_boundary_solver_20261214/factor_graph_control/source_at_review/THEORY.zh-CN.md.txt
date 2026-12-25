# 非二次终端目标的参数路径选择与可分解 Cell 边界势

2026-12-14。本补充给出一种有明确附加结构的正结果：已知参数编辑的参考动力学、终端损失与熵代价时，可以通过反向线性方程生成最优路径律。它选择参数路径与终端参数分布；一对输入输出仍不识别历史权重。

KL 控制、指数变换与控制/推断的关系已有正式研究基础，见 [Todorov, PNAS 2009](https://doi.org/10.1073/pnas.0710743106) 的[大学公开版](https://lazowska.cs.washington.edu/emo.pnas.pdf)以及 [Kappen, Physical Review Letters 2005](https://doi.org/10.1103/PhysRevLett.95.200201)。本目录以自足的有限模型推导检验它们与当前参数场、Cell 分解和可写控制通道的关系，不宣称该一般控制原理是新发现。

仓库先前的 [BOUNDARY_CONTROL 第4节](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b6cb63eeefb81cce3a7f1e1be4f62664fca62d3/qualification/pft-single-input-20261213/BOUNDARY_CONTROL.zh-CN.md) 已给出各向同性参数扩散的 Cole–Hopf 表示；Todorov 的正式论文式 (20) 已讨论终端势的线性组合。这里继续落实的内容是明确的参数编辑语义、有限 tensor 分解下的消息、可写共享参数族的冲突，以及真正来自连续半群的精确有理核验。

[hepta-papers 的固定 R6 研究版本](https://github.com/TrillionniumFoundation/hepta-papers/tree/0662e06ffc428c8f9b1ea5468b65f71853d6a015)中的 Gaussian bridge 原稿第1节也已写出完整 Gibbs 路径倾斜和 KL gap，独立审阅还已指出随机初始分布的条件化问题。下文前两节把这些已有基础统一到本补充的符号与控制范围，不能计为本轮首次解决的理论障碍。

## 1. 已知信息和优化问题

令 \(\Theta_t\) 是**参数编辑状态**，初态固定为已知 checkpoint 的状态 \(\theta_0\)。给定参考 Markov 路径律 \(P\)，它描述在没有终端偏好时允许的编辑、噪声与先验。\(P\) 本身的系数必须已知；输入输出并没有替代这些信息。

对观测输入 \(x\) 与目标 \(y\)，定义终端函数

\[
\Phi(\theta)=\ell(f_\theta(x),y)+\Omega(\theta),\qquad
g(\theta)=\exp[-\Phi(\theta)/\beta],\quad\beta>0.
\]

本补充先固定 \(0<\varepsilon\le g\le1\)。等价地，终端代价有界于 \([0,-\beta\log\varepsilon]\)。这是一项显式的目标约束；不能事后裁剪原损失而宣称仍在求同一个问题。

在所有与 \(P\) 绝对连续、同初态的路径律 \(Q\) 上考虑

\[
\mathcal J(Q)=E_Q[\Phi(\Theta_T)]+\beta D_{\mathrm{KL}}(Q\|P). \tag{1}
\]

这里只向路径律收取 KL 代价。若还要求每个时间的 drift、跳率、稀疏性或 owner 写入都处于额外限制集合，下面得到的候选还需满足这些限制。

## 2. 终端函数确定唯一最优路径律

记 \(Z=E_P[g(\Theta_T)]\in[\varepsilon,1]\)，定义

\[
\frac{dQ_*}{dP}=\frac{g(\Theta_T)}Z. \tag{2}
\]

对所有有限代价的 \(Q\)，由 Radon–Nikodym 导数相乘，

\[
\begin{aligned}
\beta D_{\mathrm{KL}}(Q\|Q_*)
&=\beta D_{\mathrm{KL}}(Q\|P)-\beta E_Q\log g(\Theta_T)+\beta\log Z\\
&=\mathcal J(Q)+\beta\log Z.
\end{aligned} \tag{3}
\]

所以 \(Q_*\) 是唯一最优路径律，最优值为 \(-\beta\log Z\)。这不意味着终端参数是唯一的。有限不可约链在正时间的参考终端质量为正，且 \(g>0\)，故多个参数状态仍有正的最优终端概率。选择 MAP 或采样是另外的候选生成规则。

正的 g 对应软终端偏好，不要求目标答案以概率一达到。硬事件约束需要另取 g 为指示函数并核对参考事件概率；若该概率为零，就不能沿用这里的绝对连续公式。本文保持已声明的正 likelihood 目标。

初态若是必须保持不变的分布 \(\rho\)，则不能直接把整个路径律按一个全局 \(Z\) 倾斜，因为那会把初态也改为与 \(\rho(\theta)h(0,\theta)\) 成比例。正确公式是条件化地使用

\[
\frac{dQ_*}{dP}=\frac{g(\Theta_T)}{h(0,\Theta_0)},\qquad
\inf\mathcal J=E_\rho[-\beta\log h(0,\Theta_0)]. \tag{4}
\]

本次实验均使用一个确定的初态，避免混用两种信息条件。

## 3. 反向势、实际控制律与 FBSDE 变量

定义

\[
h(t,\theta)=E_P[g(\Theta_T)\mid\Theta_t=\theta],\qquad
V=-\beta\log h. \tag{5}
\]

\(h\) 是反向势，\(V\) 是最小未来代价。若沿用原 PFT 的 utility 约定，则 utility 是 \(U=-V=\beta\log h\)，不是把 cost \(V\) 直接改名为原稿的 \(Y\)。

### 3.1 有限连续时间编辑图

令参考生成元 \(A\) 采用 row convention：\(A_{ij}\ge0\)（\(i\ne j\)），\(A\mathbf1=0\)。则

\[
\partial_t h+Ah=0,\qquad h(T)=g,
\qquad h(t)=e^{(T-t)A}g. \tag{6}
\]

由条件路径概率，最优非齐次转移核是

\[
K_*(s,t)_{ij}=P(s,t)_{ij}\frac{h(t,j)}{h(s,i)}. \tag{7}
\]

行和为一，因为 \(P(s,t)h(t)=h(s)\)。Chapman–Kolmogorov 中中间的 \(h\) 相消，因此这些核确实定义一个 Markov 过程。取 \(t=s+dt\)，得到

\[
A^*_{ij}(t)=A_{ij}\frac{h(t,j)}{h(t,i)},\quad i\ne j;
\qquad A^*_{ii}=-\sum_{j\ne i}A^*_{ij}. \tag{8}
\]

零边保持为零，且

\[
\varepsilon A_{ij}\le A^*_{ij}\le A_{ij}/\varepsilon. \tag{9}
\]

这个式子保留图支持，但不保证属于原来由少数共享物理参数生成的那一小族矩阵。

对有限跳率的绝对连续路径，瞬时相对熵代价是

\[
\beta\sum_{j\ne i}\left[r_{ij}\log\frac{r_{ij}}{A_{ij}}-r_{ij}+A_{ij}\right].
\]

令它加上 \(\sum r_{ij}(V_j-V_i)\) 后逐边求极小，得到 (8)。代入后极小值是 \(\beta\sum(A_{ij}-A^*_{ij})\)，与由 (6) 得到的 \(\partial_t V=\beta\sum(A^*_{ij}-A_{ij})\) 抵消。这是该有限 HJB 的直接核对。

### 3.2 已知扩散与允许的噪声通道

若参考参数动态为

\[
d\Theta_t=b(t,\Theta_t)dt+\sigma(t,\Theta_t)dW_t,
\]

且允许的控制恰为 \(b+\sigma u\)，在使 Girsanov 变换和 Feynman–Kac 公式成立的正则/可积条件下，

\[
u_* = \sigma^\top\nabla\log h
=-\sigma^\top\nabla V/\beta. \tag{10}
\]

沿参考过程定义 \(Z^V=\nabla V\,\sigma\)，Itô 公式给出

\[
dV_t=\frac{\|Z^V_t\|^2}{2\beta}dt+Z^V_t\,dW_t,
\qquad V_T=\Phi(\Theta_T). \tag{11}
\]

沿受控过程，\(u_*=- (Z^V)^\top/\beta\)，所以

\[
dV_t=-\frac{\|Z^V_t\|^2}{2\beta}dt+Z^V_t\,dW_t^*.
\]

再加运行控制代价 \(\beta\|u_*\|^2/2\) 后得到 martingale 条件。这里的初态、已知 \(b,\sigma\)、终端函数和噪声/控制匹配缺一不可；原 PFT 中任意依赖 \(Y,Z\) 的递归 drift/diffusion 不会因此普遍线性化。计算高维 \(h\) 仍可能比原训练更难。

需区别 state-path KL 与任意随机控制的能量。含额外随机化或冗余 Brownian 通道的 u 一般只满足路径 KL 不超过相应控制能量。这里的最优候选取明确的 Markov 最小范数通道 \(u_*=\sigma^\top\nabla\log h\)。其密度过程 \(D_t=h(t,\Theta_t)/h(0,\theta_0)\) 由 Itô 公式满足 \(dD_t=D_tu_*^\top dW_t\)，且有正的上下界。对 \(D\log D\) 作局部化 Itô 展开，再用单调收敛，可得

\[
D_{\mathrm{KL}}(Q_*\|P)=\tfrac12E_{Q_*}\int_0^T\|u_*\|^2dt.
\]

最后的路径密度只依赖参数终端，因而不会因遗漏辅助 Brownian 坐标而损失熵。该等式针对这个实际可实现的 h-transform，在上述正则和弱唯一条件下给出能量问题的达到解；没有把任意候选 u 的能量都与其 state-path KL 逐项等同。

扩散的控制幅度没有仅依赖 epsilon 的统一上界。例如一维终端函数 \(g_n(\theta)=(1+\varepsilon)/2+(1-\varepsilon)\sin(n\theta)/2\) 始终在同一个正区间，但终端 \(\partial_\theta\log g_n\) 的最大幅度随 n 增长。式 (9) 的有限跳率比值界不能替代连续参数控制的梯度/幅度约束。

## 4. Cell 分解何时精确成立

假设参数被分成 \(K\) 个 Cell，每个有限状态为 \(\theta_k\)。参考生成元是已知独立 Cell 的 Kronecker 和

\[
A_0=\sum_{k=1}^K I\otimes\cdots\otimes A_k\otimes\cdots\otimes I. \tag{12}
\]

进一步假设终端函数已有显式有限分解

\[
g(\theta_1,\ldots,\theta_K)
=\sum_{r=1}^R c_r\prod_{k=1}^K g_{kr}(\theta_k). \tag{13}
\]

系数可以有符号，但整体仍须有独立有效的正下界 \(\varepsilon\)。本实验用明确的 AND/OR 结构证明下界，不从有限抽样猜测全域正性。

独立 semigroup 与线性性给出

\[
h(t,\theta)=\sum_{r=1}^R c_r\prod_k h_{kr}(t,\theta_k),
\qquad h_{kr}=e^{(T-t)A_k}g_{kr}. \tag{14}
\]

证明只需先对一个 product 应用 tensor semigroup，再对 r 求和。它不假设最优受控 Cell 仍独立；一般的 (13) 会通过 (8) 引入条件耦合。

Cell k 从状态 i 转到 j 时需要的比值为

\[
\frac{\sum_r c_r h_{kr}(t,j)\prod_{\ell\ne k}h_{\ell r}(t,\theta_\ell)}
{\sum_r c_r h_{kr}(t,i)\prod_{\ell\ne k}h_{\ell r}(t,\theta_\ell)}. \tag{15}
\]

所以共同 snapshot 下，每个 Cell 发送自己的 R 个当前势值；一次逐因子的 product 聚合足以得到所需的除己 product。遇到零分量时必须使用零计数和非零 product，或 prefix/suffix product，不能直接除以本地零值。整体分母仍至少为 \(\varepsilon\)。这给出本研究采用的明确通信内容，不构成隐私保证。

只计算一个当前状态下的速率时，聚合的标量数量是 O(KR)；各 Cell 另需计算其局部矩阵作用，计算量依赖局部状态数和方法。保存整个参数联合分布仍需 \(\prod_k d_k\) 项；R 本身也可能随着终端数据或任务复杂度指数增长。一个普通 Transformer 的耦合损失没有自动提供小 R 分解。

有符号分解还要支付数值消去的代价。若真局部势绝对值不超过 \(M_{kr}\)，每项误差不超过 \(\delta_{kr}\)，精确 product 的 telescoping 给出整体绝对误差界

\[
|\widehat h-h|\le\sum_r|c_r|\left[\prod_k(M_{kr}+\delta_{kr})-\prod_kM_{kr}\right].
\]

本次 Fraction 实验没有浮点 product 舍入；迁入浮点/HIA 定点实现时，应把该传播与 (16) 的分母正性一起核验。O(KR) 标量计数不说明其所需字节精度与代价固定。

上式把聚合视为精确运算。真实机器上的 product/sum 舍入还需再加入各运算的有效误差项；有符号系数的消去不会让这些项消失。

### 4.1 增加观测的实际代价

若每个观测的 smoothed likelihood 有两项 product 分解，m 个观测的联合 likelihood 直接展开可有至多 \(2^m\) 项。可以寻求额外低秩、稀疏或图结构，但必须量化近似误差。不能一边追加观测来修复可识别性，一边继续按固定 R 宣称求解开销不变。

## 5. 倾斜、离散化和弱耦合误差

### 5.1 有效势误差对速率的影响

若实际精确 \(h\in[\varepsilon,1]\)，近似 \(\widehat h\) 满足每分量绝对误差不超过 \(\delta<\varepsilon\)，则对原支持上的边

\[
\left|A_{ij}\frac{h_j}{h_i}-A_{ij}\frac{\widehat h_j}{\widehat h_i}\right|
\le A_{ij}\left(\frac{\delta}{\varepsilon}
+\frac{(1+\delta)\delta}{\varepsilon(\varepsilon-\delta)}\right). \tag{16}
\]

这是按 \(h_j/h_i-\widehat h_j/\widehat h_i\) 加减 \(\widehat h_j/h_i\) 后逐项界定。还要用数值区间检查 \(\widehat h>0\)；对 denominator 的正性仅看相对残差不够。

### 5.2 参考 Cell 存在未建模耦合

若 \(A=A_0+E\) 与 \(A_0\) 都是有限 Markov 生成元，行无穷范数的 contraction 和 Duhamel 恒等式给出

\[
\|e^{\tau A}-e^{\tau A_0}\|_\infty
\le\tau\|E\|_\infty,
\quad
\|h-h_0\|_\infty\le\tau\|E\|_\infty\|g\|_\infty. \tag{17}
\]

令固定初态下的终端分布为 p、p0；同一 g 倾斜后的分布为 \(\pi=pg/Z\)、\(\pi_0=p_0g/Z_0\)。记 \(e=\|p-p_0\|_1\)。因两个归一化常数至少为 \(\varepsilon\)，

\[
\|\pi-\pi_0\|_1\le2e/\varepsilon,
\quad |\beta\log Z-\beta\log Z_0|\le\beta e/\varepsilon. \tag{18}
\]

分布界应截到有效范围：总变差不超过 \(\min(1,e/\varepsilon)\)。这些界可以很保守，且依赖一个真实全域耦合范数上界。

对离散时间的两个 Markov 核 P、P0，同样由 telescoping 得到
\(\|P^H-P_0^H\|_\infty\le H\|P-P_0\|_\infty\)。本目录的精确耦合反例采用这一离散版本；不把它声称为某个指定 CTMC 的矩阵指数。

## 6. 可写参数族的反例

考虑三状态 birth/death 生成元，其所有向右边共享同一个参数 b、所有向左边共享 d。取参考 b=d=1，终端 \(g=(1,2,3)/3\)。在 T 时，(8) 要求两条向右边的速率分别是 2 和 3/2。任何一个共享 b 都不能同时实现它们。由连续性，这个冲突也存在于 T 之前的一个时间区间。

因此保留稀疏图支持仍不足以证明可以用同一小组神经元物理参数写入该控制律。若允许逐边参数则可以；若只允许特定 drift/diffusion/reset 参数，则需做带约束求解并承担投影误差。此反例针对明确定义的子族，没有把它未经审查地外推为整个 HCSN 实现的不可实现性证明。

若候选不属于实际允许的控制集合，式 (3) 给出的最优值只是受限问题的下界。不能把不可写候选的代价记成真实模型已实现的收益。

HCSN 的状态可以表示电位/相位，而这里的状态表示可编辑参数。将一个生成元作用于前者的成果转到后者，必须明确构造参数图与实际写入含义；相同的矩阵指数公式本身不完成这个映射。

## 7. 精确有限实验所代表的模型

每个 Cell 有一个离散权重 \(\theta_k\in\{-1,0,1\}\)，固定输入 \(x\in\{-1,1\}\)，局部响应为 \(s_k=(1+x\theta_k)/2\)。非线性输出选择

\[
f_{\rm AND}(\theta,x)=\prod_k s_k,
\qquad f_{\rm OR}(\theta,x)=1-\prod_k(1-s_k).
\]

目标是 y=1，likelihood 为 \(g=\varepsilon+(1-\varepsilon)f\)，终端损失为 \(-\beta\log g\)。AND 的分解系数为 \((\varepsilon,1-\varepsilon)\)，OR 为 \((1,-(1-\varepsilon))\)；两者整体都在 \([\varepsilon,1]\)。权重初态均为 0。

三个权重状态上的参考生成元为

\[
A_k=\nu_k\begin{pmatrix}-1&1&0\\1&-2&1\\0&1&-1\end{pmatrix},\quad\nu_k\in\{1,2,3\}.
\]

取观察时间间隔 \(\Delta t=\log2\)。上述基础矩阵的特征值为 0、-1、-3，因此

\[
P_k=e^{\Delta t A_k}
=\tfrac13\mathbf1\mathbf1^\top
+\tfrac{2^{-\nu_k}}2 vv^\top
+\tfrac{2^{-3\nu_k}}6 ww^\top,
\quad v=(1,0,-1)^\top,\ w=(1,-2,1)^\top. \tag{19}
\]

所有元素都是精确有理数。有限网格核是实际连续过程的精确 semigroup，不是 Euler 离散化。有限网格上的 (7) 也是连续最优过程的精确采样核。

实验会以完整联合核、局部因子反向递推、按消息聚合的速率、全部有限路径的 likelihood ratio 和实际前向概率分别核对。不同路径数属于同一个小模型的完整枚举，不作为独立训练样本或 LLM 数量。

在同一个输入上，倾斜分布的期望输出有精确关系

\[
E_{Q_*}f-E_Pf
=\frac{(1-\varepsilon)\operatorname{Var}_P(f)}{E_Pg}\ge0. \tag{20}
\]

这个提高是已选择目标与已知 likelihood 的结果。另一个输入的效果由联合分布决定；本协议同时保留 x=-1 的输出变化，不能从 (20) 推出未知任务泛化。该模型不是 Transformer、未执行 Hepta owner adoption，也不把局部计算时间换算成训练优势。

还有独立可算的对照。对本模型从中间状态出发的参考过程，\(E s_k=1/2\)，并且

\[
E s_k^2=5/12-2^{-3\nu_kH}/6,\qquad
E[s_k(1-s_k)]=1/12+2^{-3\nu_kH}/6.
\]

所以 AND 的参考均值是 \(2^{-K}\)、OR 为 \(1-2^{-K}\)，两者的方差均为 \(\prod_kE s_k^2-4^{-K}\)。另一输入与训练输入输出的协方差均为 \(\prod_kE[s_k(1-s_k)]-4^{-K}<0\)。这些是首次执行前由对称性与谱投影手推的数值对照，同时说明本例的另一输入正响应会降低；未知任务的正确标签并未由一对训练端点给定。

## 8. 与主目标的连接

这一类问题给出的是：已知初始权重状态和参考编辑动力学，观测端点用于指定终端损失，再通过可计算 h 构造参数控制与终端分布。可分解 Cell 使某些非二次目标仍可精确分布计算。一般大模型还需要可用的参数图、控制通道、低复杂度终端表示、有效数值界、实际新输入质量和完整物理成本。这些条件在本目录分别检查，不由公式 (2) 自动提供。
