# 指定终端分布到离散 Cell 边界势：既有熵控制的接口补充

## 0. 定位、已核读的旧成果与本次增量

本稿沿用已知参考 Markov 动力学下的 Schrödinger／Doob 结构，不声称发现新的一般控制理论，也不重建一个替代现有目录的控制系统。这里补的是明确的输入接口：用户指定终端状态分布或可观测输出分布时，怎样反求其终端 likelihood，处理不可达质量与零势，并检验固定混合初态不能被一个全局 tilt 悄悄改变。

已只读核对基线 commit **5390d01b0c923d4013cc1472cc56680242a974d5** 的以下文稿，均位于 research/pft_boundary_solver_20261214/：

| 既有文件 | 原 blob | 已包含、不能再算新结果的内容 |
|---|---|---|
| finite_boundary_control/THEORY.zh-CN.md | 79a928026040da5f4a1050ecac514346cf614730 | Gibbs 路径倾斜、唯一最优路径律、混合初态逐初态归一化、utility/cost 区别、有限 Cell 分解与可写控制族反例 |
| approximate_boundary_control/THEORY.zh-CN.md | 5188d1080b4a7d167653276802f3ae6e12061c78 | 全路径 KL 残差、共同缩放 gauge、离散网格的实际归一化分母、支持和严格正性条件 |
| factor_graph_control/THEORY.zh-CN.md | 9c0d0d609c3727762d9baeb65f38f91482202e6f | 低宽图消息、终点联合抽样／局部条件桥、离散正概率硬终点的有限熵、提前揭示终点的额外信息成本 |

因此下文的最优性、硬终点和消息结构是对已有理论的特例化与接口核验。增量是 **μ → h_T=μ/r_T** 的 exact Fraction 参考适配器、未访问行的识别标记、混合初态的明确反例、输出纤维的 canonical lift，以及这些输入语义的独立完整路径测试。

正式研究依据包括 Pavon–Ticozzi, *Journal of Mathematical Physics* 51, 042104 (2010), DOI [10.1063/1.3372725](https://doi.org/10.1063/1.3372725)：作者公开稿第 III 节区分单边缘问题，第 IV 节处理两边缘约束。本文下列有限和证明自足；文献用于方法归属，不将作者公开稿误标为本次新证明。Léonard, *DCDS* 34(4), 1533–1574 (2014), DOI [10.3934/dcds.2014.34.1533](https://doi.org/10.3934/dcds.2014.34.1533)，附录 (A.8)–(A.10) 和命题 2.3 给出相应熵分解及条件桥框架。

## 1. 数据、可达性与闭式反向边界

状态空间为有限集合 \(E=\{0,\ldots,m-1\}\)，时间 \(t=0,\ldots,T\)，\(T\) 是非负整数。给定全部 row-stochastic 参考核 \(P_t\)，及一个确定初态 \(i_0\)。参考路径律是

\[
R(x_0,\ldots,x_T)=
\mathbf1_{\{x_0=i_0\}}\prod_{t=0}^{T-1}P_t(x_t,x_{t+1}).
\]

记参考时刻边缘为 \(r_t\)。目标 \(\mu\) 是已指定的终端概率向量。考察同初态且 \(Q_T=\mu\) 的所有路径律上的最小 \(D(Q\|R)\)，约定正质量落到 \(R=0\) 的路径时 KL 为 \(+\infty\)。

**命题 1。** 存在有限 KL 可行律，当且仅当

\[
\mu_j>0\Longrightarrow r_T(j)>0. \tag{1}
\]

在 (1) 下定义

\[
h_T(j)=
\begin{cases}
\mu_j/r_T(j), & r_T(j)>0,\\
0, & r_T(j)=0 \quad\text{（canonical 选择）},
\end{cases}
\qquad h_t=P_t h_{t+1}. \tag{2}
\]

则 \(h_0(i_0)=1\)。对 \(h_t(i)>0\) 的行取

\[
P_t^*(i,j)=P_t(i,j)\frac{h_{t+1}(j)}{h_t(i)}. \tag{3}
\]

对 \(h_t(i)=0\) 的行可保留原 \(P_t(i,\cdot)\)。这些行不会被构造出的过程访问。以 \(i_0\) 出发，得到

\[
\boxed{Q^*(x_{0:T})=R(x_{0:T})h_T(x_T)},\qquad
q_t(i)=r_t(i)h_t(i),\qquad q_T=\mu. \tag{4}
\]

**证明。** 若 (1) 不成立，某个终端事件在参考下为零而在目标下为正，故任何可行律的 KL 都无穷。若成立，有限和给出
\(E_Rh_T(X_T)=\sum_j\mu_j=1\)，所以 (4) 的路径密度归一化，且其终端质量恰为 \(\mu\)。在 \(r_t(i)>0\) 处，Markov 性给出
\(E_R[h_T(X_T)\mid X_t=i]=h_t(i)\)，进而得到边缘恒等式和 (3)。每个正消息行的和为一。非负性又给出：若 \(h_t(i)=0\)，则每条参考正边都满足 \(h_{t+1}(j)=0\)，且 \(q_t(i)=0\)。因此选取该行的任何随机概率向量都不改变已构造的路径律。也可直接把 (3) 沿一条正概率路径相乘，所有中间 \(h_t\) 相消得到 (4)。□

更强的逐边恒等式为

\[
q_t(i)P_t^*(i,j)
=r_t(i)P_t(i,j)h_{t+1}(j). \tag{5}
\]

代码逐项核对 (4)、(5)，独立测试另外从全部路径的概率乘积重算它们，不调用实现的前向／反向辅助函数。

## 2. 全路径最优性、唯一性与严格差距

**命题 2。** 在 (1) 下，

\[
\boxed{\min_{Q_T=\mu}D(Q\|R)=D(\mu\|r_T)}, \tag{6}
\]

且唯一的最优**路径概率律**是 \(Q^*\)。

对任意有限 KL 可行 \(Q\)，按终端状态分组写路径概率，直接展开对数：

\[
D(Q\|R)=D(\mu\|r_T)
+\sum_{j:\mu_j>0}\mu_j
D\!\left(Q(\cdot\mid X_T=j)\,\middle\|\,R(\cdot\mid X_T=j)\right). \tag{7}
\]

有限概率向量的 KL 非负，且仅在两向量相等时为零。因此最优律保持每个终端条件下的全部参考桥概率，唯一达到 (6)。等价地，

\[
D(Q\|R)-D(\mu\|r_T)=D(Q\|Q^*). \tag{8}
\]

不需预先把候选限制为 Markov 律；最优律的 Markov 形式是推导结果。若在同一终端的两条正概率路径之间搬移非零小质量，终端仍相同，但 (8) 严格为正。

这里的“唯一”不能扩大为完整转移表唯一。只有 \(q_t(i)>0\) 时，条件概率行 \(P_t^*(i,\cdot)\) 被路径律识别。若 \(q_t(i)=0\)，即使该状态的 \(h_t(i)>0\)，这一行仍不可由路径律识别。实现保留确定的表格约定，并逐行输出这个区别。当前代码计算单位 KL；第 3 节的 \(\beta\) 只用于说明一般代价尺度。

当 \(\mu=\delta_j\) 且 \(r_T(j)>0\) 时，

\[
Q^*=R(\cdot\mid X_T=j),\qquad
D(Q^*\|R)=-\log r_T(j)<\infty. \tag{9}
\]

离散事件本来就有正质量；这不与非退化连续扩散的无原子终端被压为 Dirac 时 KL 无穷相矛盾。此差别已在旧 factor-graph 文稿第 9 节讨论，本次只是精确接口回归测试。


## 3. 能反求的是哪一个势：cost、utility 和 gauge

为避免和 PFT 的 utility 终端函数混淆，用 \(h_T\) 表示 likelihood，用

\[
\Phi(j)=-\beta\log h_T(j),\quad
V_t(i)=-\beta\log h_t(i),\quad
Y_t(i)=-V_t(i),\qquad \beta>0. \tag{10}
\]

在 \(r_T>0,\mu>0\) 的状态上，这是有限实值；在 \(r_T>0,\mu=0\) 处，\(\Phi=+\infty\)、utility 终值为 \(-\infty\)。在 \(r_T=0\) 处，终端势不被本问题识别，代码只选 \(h_T=0\) 作规范值。不会在任何正目标质量上计算零分母。

把所有 \(h_t\) 同乘一个常数 \(c>0\)，(3) 不变。相应有限 cost 值平移 \(-\beta\log c\)，utility 平移 \(+\beta\log c\)。反过来，任意仅依赖终端、产生同一 \(Q^*\) 的非负 likelihood 倾斜，在参考可达终端上必须与 (2) 成比例。因此“终势只差常数”只适用于可达支持及这个终端倾斜表示；不可达位置存在额外自由度，未访问的完整核行也存在自由度。

单步 KL 控制的变分恒等式解释了这个边界的意义。对一个参考概率行 \(p\)，给定未来代价 \(V'\)，令
\(h'=e^{-V'/\beta}\)、\(Z=\sum_jp_jh'_j>0\)。任何有限代价概率行 \(a\) 满足

\[
\beta D(a\|p)+\sum_j a_jV'_j
=\beta D\!\left(a\,\middle\|\,p h'/Z\right)-\beta\log Z. \tag{11}
\]

因此 Bellman 递推为

\[
V_t(i)=-\beta\log\sum_jP_t(i,j)e^{-V_{t+1}(j)/\beta},
\]

并由 (3) 达到。对于规范选择 \(h_T=\mu/r_T\)，有 \(h_0(i_0)=1\)，故**KL 加终端势**问题的最优值 \(V_0(i_0)=0\)。这不表示纯边缘约束的路径 KL 为零；后者是 (6)。两种目标的终端势期望恰好抵消，不能混报。

\(h_t(X_t)\) 在参考 \(R\) 下是 martingale；对数 utility 是另一对象。若终端 likelihood 含零，其对数可为无穷，不能未经可积性检查把它宣称为任意平方可积 BSDE 的解。前向概率流和反向消息构成了一个离散边界问题，但这里没有把 \(Y,Z\) 当作大模型权重梯度或 PMP costate。

## 4. 固定混合初态：一次 μ/r_T 倾斜通常不满足两个边界

若参考初态为一个需要保持的分布 \(\rho\)，而非单点，取 \(h_T=\mu/r_T\) 的全局终端倾斜仍会给出终端 \(\mu\)，但初态变为

\[
Q_0(i)=\rho_i h_0(i),\qquad \sum_i\rho_i h_0(i)=1. \tag{12}
\]

若改为固定原初态 \(\rho\)，并仍使用 (3) 的逐行归一化，路径密度是

\[
\frac{d\widetilde Q}{dR}
=\frac{h_T(X_T)}{h_0(X_0)} \tag{13}
\]

（需要所用初态上 \(h_0>0\)），终端一般不再等于 \(\mu\)。这正是既有文稿已经指出的“给定终端 cost 时逐初态归一化”，但它不自动解决“同时指定初终两个 marginal”。

一个完整有理反例取

\[
P=\begin{pmatrix}9/10&1/10\\1/5&4/5\end{pmatrix},\qquad
\rho=\mu=(1/2,1/2).
\]

则

\[
r_T=(11/20,9/20),\quad
h_T=(10/11,10/9),\quad h_0=(92/99,106/99).
\]

全局 tilt 的初态为 \((46/99,53/99)\)，不是原 \(\rho\)；保持原初态并使用逐行 Doob 核，终端为

\[
\widetilde Q_T=(5121/9752,\ 4631/9752)\ne(1/2,1/2). \tag{14}
\]

真正的两边缘问题先需存在受参考总核 \(K=P_0\cdots P_{T-1}\) 支持的耦合 \(\pi\)，其行和为 \(\rho\)、列和为 \(\mu\)。这比聚合条件 \(\mu\ll r_T\) 强。例如 \(K=I\)、\(\rho=(1/2,1/2)\)、\(\mu=(1,0)\)，聚合支持足够，但保持初态且不改变参考边支持时不可能达到目标。

在活跃初终支持上 \(K\) 严格正等适当条件下，两势 \(f,g\) 满足

\[
f_i\sum_jK_{ij}g_j=1,\qquad
g_j\sum_i\rho_i f_iK_{ij}=\mu_j,\qquad
dQ^*=f(X_0)g(X_T)dR. \tag{15}
\]

这可用通常的矩阵缩放／Schrödinger 系统求解。有零支持且约束在边界时，不能保证存在处处有限、严格正的两势；还需支持可行性，必要时用限制支持或极限描述。本次适配器显式只接受一个整数初态，**没有实现或冒称解决固定混合初态的 Sinkhorn 问题**。

## 5. 用户只给输出 y：可观测分布的最小熵 lift

更贴近原问题的是：终端状态是参数候选 \(\theta\)，用户给的是输出，不是参数分布。假设还已知完整有限观测映射 \(o:E\to\mathcal Y\)，例如在固定 prompt \(x\) 上的 \(o(\theta)=f_\theta(x)\)。参考输出概率为

\[
p_y=\sum_{\theta:o(\theta)=y}r_T(\theta).
\]

给定目标输出分布 \(\nu\)，要求 \(\nu_y>0\Rightarrow p_y>0\)。取

\[
\boxed{
\mu^*(\theta)=r_T(\theta)\frac{\nu_{o(\theta)}}{p_{o(\theta)}},
\qquad
h_T(\theta)=\frac{\nu_{o(\theta)}}{p_{o(\theta)}}}
\tag{16}
\]

于参考可达状态；在零参考质量位置选 likelihood 为零即可。于是

\[
\boxed{\frac{dQ^*}{dR}
=\frac{\nu_{o(X_T)}}{p_{o(X_T)}},\qquad
\min_{Q:\ o(X_T)\sim\nu}D(Q\|R)=D(\nu\|p).} \tag{17}
\]

**证明。** 对路径作观测 \(o(X_T)\)，和 (7) 相同的有限分组给出
\(D(Q\|R)=D(\nu\|p)+\sum_y\nu_yD(Q(\cdot\mid o(X_T)=y)\|R(\cdot\mid o(X_T)=y))\)。
保持每个输出条件下的参考路径律唯一达到下界，终端质量即 (16)。也可先对任意满足 \(o_\#\mu=\nu\) 的参数终端分布分解

\[
D(\mu\|r_T)=D(\nu\|p)
+\sum_{y:\nu_y>0}\nu_y
D\!\left(\mu(\cdot\mid o=y)\,\middle\|\,r_T(\cdot\mid o=y)\right). \tag{18}
\]

故额外改变输出纤维内部的条件比例只会增加这个已声明的熵目标。□

若目标是单一答案 \(y\)，且 \(p_y>0\)，则
\(Q^*=R(\cdot\mid o(X_T)=y)\)，最小路径 KL 为 \(-\log p_y\)。
同一答案若对应多个有正参考质量的参数，\(\mu^*\) 就仍在多个参数上分配质量：

\[
\mu^*(\theta\mid o=y)=r_T(\theta\mid o=y). \tag{19}
\]

**答案没有恢复纤维内部缺失的信息。** 该规则只是在已知参考／先验和 KL 选择准则下选择一个路径律。即使得到唯一最优路径分布，也不意味着真实历史参数、唯一参数点、完整模型权重或最优 task loss 被识别。多 prompt 观测可组成联合映射，但获得该映射、计算它的 reference 质量、保证联合事件可达的费用仍须支付。

独立补充测试目前手工构造 (16) 的精确输入，再调用冻结的终端适配器；它并不是已经新增的生产 observable API。


## 6. Cell 消息、HIA 与计算范围

已知稠密核时，参考前向求 \(r_T\)、一次 backward 求 \(h\)、受控前向核验都需要 \(O(Tm^2)\) 次有理数算术操作。返回全部参考／受控核的当前参考实现保存 \(O(Tm^2)\) 个数；有理数位长和每次 gcd、乘除成本不能当作固定 8-byte 操作。代码未设置生产所需的状态数、时间跨度或整数位长上限。

按核行交给不同 Cell，可以并行计算同一时刻的
\(h_t(i)=\sum_jP_t(i,j)h_{t+1}(j)\)，但必须使用同一个完整下一时刻消息、同一状态编号与参考核；时间层之间仍有依赖。一般非对角核的行 owner 需要其他状态的势，不能由“按行分片”推出独立训练或无需通信。联合多 Cell 的状态总数也可能指数增长；已有低宽因子图结构必须真实存在，不能从 prompt/answer 假设得到。

HIA 可以用于精确规定状态编号、转移支持、消息版本、条件分支与算子执行，再分别证明量化／数值误差。它不能补出未知 reference dynamics、观测映射或训练状态。当前输出是 Fraction 概率表，**未执行原生 HIA，也未证明它属于真实 Hepta 神经元的可写共享参数族**。无 mask 的有限 softmax logits 不能精确表示需要的零概率；硬边界若要用这类参数化实现，还需显式支持处理或另解受限近似问题。

旧 approximate-boundary 文稿的正 likelihood 和正分母误差界，不能不加检查地用于本接口的零终端势。要复用这些界，应先限定真正活跃支持并满足其前提，或另给处理支持变化的误差分析。本次没有改写旧边界误差协议、原生代码或任何已冻结实验。

## 7. 源码差异审阅与独立实测

### 7.1 与既有代码的差异

除上述三份理论稿，还只读核对了旧 finite_boundary_control/finite_control.py，blob **7986d8ce23dc89f134997db3a51ec910b5bec65d**。其 terminal_factors 面向既定 AND／OR 正 likelihood；controlled_kernel 要求前后两时刻势全部严格正且精确满足 backward consistency。本次适配器接受一般有限概率核和指定 \(\mu\)，自行求参考终端、反求 likelihood，并处理零势和未访问行。它仍使用同一 Doob 公式，不替换旧代码，也没有证明更快。

实际执行的 finite_cell_bridge.py 是 **8728 bytes**，Git blob

**c0e341671dc2f1dcd5aae6c4b0cd122da6f814b7**，

SHA256

**60ca057733951f8eddb1585a275b4a312a90b212cdeba7bee1f95b862d3f79a5**。

已逐字节核对：相对提交审阅的 proposal blob 28e3f09ab2e72c9e230cef61dfe7b5578372ad65，仅多一个文件末尾 LF。独立审阅者未改核心源码。接口的完整 input snapshot 和 SHA256 用于内容绑定，不是数据真实性证明。

静态审阅未发现数学阻断：概率非负／总和／方阵检查与单一整数初态范围一致；支持门先于除法；零消息用原参考行；边缘和逐边恒等式均精确核验；报告依据实际 \(q_t(i)>0\) 标记转移行是否被路径律识别。Decimal KL 只作显示，报告明确不是区间证书。T=0、零目标质量、不可达参考状态与任意初态分布不支持的语义保持清楚。

### 7.2 两次首次执行均成功；没有覆盖失败

独立目录为 /tmp/pft_finite_bridge_independent_20261217。环境为 Python 3.12.16、Linux x86_64，测试只使用标准库。先冻结、复制核心字节，再执行独立枚举。两套首轮回执分别保留：

| 资格 | 首轮实际结果 | 包含内容 |
|---|---|---|
| 终端 marginal 核心接口 | **11/11，0 failures/errors/skips**；1.483560984 s | 3 状态 3 步全部 27 路径、4 状态 4 步全部 256 路径；exact density／边缘／KL；同终端扰动；3 个硬终点；零消息与未访问行；不可达目标；T=0；共同 gauge；混合初态反例；7 个行 owner 的逆序消息；15 项输入拒绝 |
| 多对一输出 lift oracle | **3/3，0 failures/errors/skips**；14.933610869 s | 输出分布 lift、纤维内另一个同输出终端律、硬输出事件保留两个参数状态、不可达输出拒绝 |

时间包含 Python 完整枚举、独立有理数对数因子分解与诊断，不是 solver latency 或训练速度比较。源码在每套测试前后 hash 相同。测试没有实际物理多机通信、native HIA 执行、LLM 拟合或任务收益观察。

路径概率／终端概率／对数恒等式用精确 Fraction 核对。KL 的每个正有理对数自变量分解为质数，比较 \(\log p\) 的有理系数，避免把近似十进制相等冒充精确恒等式。显示的 90 位 Decimal 数不是严格包围。

同终端扰动的实际质量搬移为 \(\varepsilon=36/1577\)，精确得到

\[
D(Q_{\rm alt}\|R)-D(Q^*\|R)
=\frac{288\log2+144\log3-216\log5}{1577}
=\frac{72}{1577}\log\frac{144}{125}>0.
\tag{20}
\]

这是可直接判断正号的严格反例；十进制约 0.006460347802 只作显示。它验证同一个终端并不能让任意路径都成为最小 KL 解。

零消息 fixture 中有 3 个零消息行和 3 个“消息为正但从当前初态不会访问”的行。独立修改一个未访问行后，所有路径概率保持完全相同，实际拒绝了“唯一最优路径律意味着完整核唯一”的错误扩张。

7 个行 owner、3 个时间步的逆序聚合核对了 21 个 backward 行任务、147 个内积项和 147 个 forward 边贡献。它只证明这些 exact 线性消息的代数重组相同；这里的“owner”是单进程测试中的逻辑分片。

输出 lift 的 hard-event fixture 对应输出 0 的两个参数终端仍分别有质量

\[
\frac{102544133953}{228439493369},\qquad
\frac{125895359416}{228439493369}.
\tag{21}
\]

二者都严格正且总和为一：指定答案没有确定一个参数点。

### 7.3 可复核的冻结对象

| 文件 | Git blob |
|---|---|
| finite_cell_bridge.py | c0e341671dc2f1dcd5aae6c4b0cd122da6f814b7 |
| independent_finite_cell_tests.py | ae81a759ac445e6f7a576df7a756a63e46e447d0 |
| independent_observable_lift_tests.py | 496917b9e3f49908e647871df76d92ad0899b007 |
| FINITE_CELL_INDEPENDENT_RECEIPT.attempt1.json | 294c3c5d1cd1f220012fb7e599aa5c8070bcacb5 |
| FINITE_CELL_OBSERVABLE_RECEIPT.attempt1.json | 2afcd6696cc2bf6f9d3d5a7375d4b5c72ea4f4ad |
| SOURCE_FREEZE.json | 39690ec19785c0a0c7af8869fc05cbd983b14b07 |

以上六个对象均在创建后重新 fetch，正文逐字节相等；独立代理没有更新 Git ref。

## 8. 对原问题可以作出的正面结论

若已知的是一个具体 checkpoint／状态、可计算的参考参数编辑或 agent 路由过程、明确的输出映射，以及目标分布，并且允许写入所得概率核，那么反推这个限定问题的终端 likelihood 与最小 KL 控制无需大模型参数反向传播。第 5 节把“指定答案”与“指定参数分布”之间的缺口显式写成参考条件分布，而没有把二者偷换。

未知参考转移、未知表示／训练记忆、庞大的联合状态、共享可写参数约束、真实 source 对齐、整机成本和泛化任务质量仍不是这个闭式公式提供的信息。该接口是现有理论在足够数据条件下的一项可执行补充，不是从一个 prompt 和一个 solution 直接恢复大模型全部权重的证明。

## 原始正式来源与实际读取位置

1. Michele Pavon, Francesco Ticozzi, *Discrete-time classical and quantum Markovian evolutions: Maximum entropy problems on path space*, Journal of Mathematical Physics 51, 042104 (2010). [出版社 DOI](https://doi.org/10.1063/1.3372725)、[作者公开全文](https://www.math.unipd.it/~pavon/Site/Publications_files/PontiJMP.pdf)、[大学机构记录](https://research.unipd.it/handle/11577/2463343)。已核读作者稿 III.3／III.4、III.5 及 IV.1–IV.3；出版社目录与大学记录核验出版信息。只讨论 classical finite-state 部分，没有把量子部分挪作本模型证据。
2. Christian Léonard, *A survey of the Schrödinger problem and some of its connections with optimal transport*, Discrete and Continuous Dynamical Systems 34(4), 1533–1574 (2014). [正式论文页](https://www.aimsciences.org/article/doi/10.3934/dcds.2014.34.1533)、[作者预印本全文](https://arxiv.org/pdf/1308.0215)。已核读附录 (A.8)–(A.10)、命题 2.3 与两势表示的附加条件；没有把一般边界支持情形无条件写成有限正势。
