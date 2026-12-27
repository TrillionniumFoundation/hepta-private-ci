# 有限参数路径边界控制：独立数学与来源审阅

2026-12-14。审阅对象为 root 编写的 `finite_boundary_control/THEORY.zh-CN.md` 与 `PROTOCOL.zh-CN.md`。读取快照与 SHA256 记录在 `REVIEWED_SOURCE.json`；本稿不修改生产者文件，也没有执行尚未冻结的有限实验。

## 审阅结论

当前稿件明确固定了参数初态、已知参考 Markov 动力学、正有界终端 likelihood 和路径律 KL 代价。在这些条件下，终端倾斜、反向势、有限 CTMC 速率以及独立 Cell 的 tensor 分解均成立。第7节的特殊谱公式确实给出连续时间生成元在指定网格上的精确有理数半群；不是用任意有理核冒充 CTMC 矩阵指数。

该正结果选择一个新参数路径律及终端分布，不识别历史大模型权重。它也不保证真实 Hepta 可写参数族包含所得反馈。当前稿已保留这些边界，并已加入扩散控制幅度不能仅由 likelihood 正下界控制、signed factor 的消去风险及受限控制值只能得到下界等补充。

需要在最终说明继续保留的要点是：正 likelihood 属于软终端偏好；原 PFT 的 utility、noise sensitivity 与本稿 cost/desirability 是不同对象；低秩消息计数不等于完整求解复杂度；参考 Cell 独立不保证最优受控 Cell 独立；历史 R6 已包含一般 Gibbs 路径恒等式与高斯显式特例。以下逐项给出理由与来源重合范围。

## 1. 路径律最优性和初始边缘

令 \(\beta>0\)、\(\varepsilon\le g=e^{-\Phi/\beta}\le1\)，参考律为 \(P\)，\(Z=E_Pg\)。对有限代价 \(Q\ll P\)，

\[
E_Q\Phi+\beta D(Q\|P)
=-\beta\log Z+\beta D\!\left(Q\middle\|\frac{g(X_T)}ZP\right).
\]

因此固定初态下的最优路径律唯一，等号由 \(Q_*=g(X_T)P/Z\) 达到。唯一性指概率律的等价类；同一路径律可能有不同的参数化、冗余控制或模型权重表示。即使有限链不可约，正 likelihood 通常保留多个终端状态的正概率。

若 \(P_0=\rho\) 为非退化分布且允许改变它，全局倾斜把初始边缘改为 \(\rho(dx)h(0,x)/Z\)。若任务要求固定初始边缘，则应使用 \(g(X_T)/h(0,X_0)\)，最优值是 \(-\beta E_\rho\log h(0,X_0)\)。当前公式 (4) 正确。

一个无需数值计算的区别例：初态在 0、1 等概率，动态恒定，\(g=(1,\varepsilon)\)。全局倾斜把初始概率变成 \((1,\varepsilon)/(1+\varepsilon)\)；保持初始边缘时动态无法改变，最优值只能是 \(\frac\beta2\log(1/\varepsilon)\)。它与全局倾斜值 \(-\beta\log((1+\varepsilon)/2)\) 一般不同。

另外，由 \(g>0\) 可知 \(Q_*\) 与 \(P\) 等价，且

\[
0\le D(Q_*\|P)=E_{Q_*}\log g-\log Z\le\log(1/\varepsilon).
\]

这个熵界并不限制每个时刻的控制幅度，也不说明目标参数被唯一确定。

### 软 likelihood 与硬终端不是同一个问题

若把目标改为事件 \(A\) 上的指示函数，必须先有 \(P(X_T\in A)>0\) 才能正常归一化；此时严格正下界消失，反向势可以为零，变换后的速率也可能在终点附近发散。连续状态的单个精确端点通常是零概率事件，不能直接令 \(g=1_{\{X_T=y\}}\) 后继续使用本稿的正有界公式。桥接的条件分布或奇异极限需要另外定义。原 R6 高斯审阅已经保留该硬端点与有限能量的区别。

## 2. CTMC 速率与 Hepta 可写性

当前 row convention 下，\(h_t+Ah=0\)、\(A\mathbf1=0\)。由

\[
K_*(s,t)_{ij}=P(s,t)_{ij}\frac{h(t,j)}{h(s,i)}
\]

得到行归一化与 Chapman–Kolmogorov；对时间求导产生非对角速率 \(A_{ij}h_j/h_i\)，对角线必须重新设为负行和。当前稿件两处处理都正确。

由于 \(\varepsilon\le h\le1\)，原边支持保持，且 \(\varepsilon A_{ij}\le A^*_{ij}\le A_{ij}/\varepsilon\)。有限参考跳率因此仍有有限变换跳率。这依赖真正的 Markov 生成元。之前 reward uniformization 使用的增广 reward/direction 矩阵一般不是守恒 Markov 生成元，不能把其矩阵指数直接代入这里并套用同一个正性区间。

路径律 KL 的逐边积分为

\[
E_Q\int_0^T\sum_{j\ne X_t}
\left[r_{X_tj}\log\frac{r_{X_tj}}{A_{X_tj}}-r_{X_tj}+A_{X_tj}\right]dt.
\]

零参考边必须保持零；在正参考边上逐边自由优化才给出本稿的闭式反馈。以下真实实现条件均可能使该反馈不可写：共享 rate 参数、固定时齐参数、上限或下限、可写边掩码、Q24 格点及其他 owner 约束。即使参考生成元时齐，最优反馈一般也随剩余时间变化。不能仅凭图支持相同就认为一组静态共享参数可以实现它。

当前三状态共享 birth rate 例子有效：在终端邻域两条右边所需比值不同，同一个 birth 参数无法同时满足。该例只否定明确规定的共享参数子族；它没有审查全部 HCSN 的可写族，也没有声称后者普遍不可实现。

若可写路径集合为 \(\mathcal Q_{\rm allowed}\)，无限制最优值仅为其下界。对于已实际构造的 \(\widehat Q\in\mathcal Q_{\rm allowed}\)，仍可使用精确差额

\[
\mathcal J(\widehat Q)-\mathcal J(Q_*)
=\beta D(\widehat Q\|Q_*).
\]

但不可写本身不自动给出一个严格正的最优差额：集合可能有逼近序列，且实际受限极小值未必达到。当前稿没有作这种过强声明。

## 3. 扩散、BSDE 符号与控制能量

对于参考扩散 \(dX=b\,dt+\sigma\,dW\)，记 \(L=b\cdot\nabla+\frac12\sigma\sigma^\top:D^2\)。在所需正则条件下，

\[
V=-\beta\log h,
\qquad V_t+LV-\frac1{2\beta}\|\sigma^\top\nabla V\|^2=0.
\]

令 \(Z^V=\nabla V\,\sigma\)。沿原参考律，

\[
dV=+\frac{\|Z^V\|^2}{2\beta}dt+Z^VdW,
\quad
V_t=\Phi(X_T)-\int_t^T\frac{\|Z^V_s\|^2}{2\beta}ds-\int_t^TZ^V_s\,dW_s.
\]

所以用终端 BSDE 的通常积分记法，原参考律下 driver 是负二次项。沿最优受控律，\(u_*=- (Z^V)^\top/\beta\)，Brownian 驱动改变后漂移变为负二次项。当前 (10)、(11) 与受控公式的符号一致。

原稿的 utility 只能在这里另行规定的 additive-cost profile 下取 \(U=-V\)；不能直接等同原 PFT 任意递归 FBSDE 的 \(Y\)，也不能把 \(Z\) 当成参数梯度。若 \(\sigma\) 有核，落在该核的控制没有改变状态动态但仍可消耗能量。一般带额外随机化或额外过滤信息的控制，其驱动噪声空间能量不必等于状态路径律 KL；精确等号需要指定相应过滤与最小能量控制表示。最优状态反馈在适当条件下可达到等号，足以支持此特例，不能据此把任意控制都逐项等同。

当 \(\sigma=0\) 且参考路径确定时，改变确定性轨迹通常产生相互奇异的路径律。熵表述不会通过一个形式变换给任意确定性网络提供有限 KL 参数编辑能力。

### likelihood 正下界不控制扩散幅度

取一维单位 Brownian 参考和

\[
g_n(x)=a+b\sin(nx),\qquad a=(1+\varepsilon)/2,\quad b=(1-\varepsilon)/2.
\]

其反向势为 \(h_n(t,x)=a+b e^{-n^2(T-t)/2}\sin(nx)\)。取 \(t_n=T-n^{-2}\)、\(x=0\)，则

\[
|u_*(t_n,0)|=\frac ba e^{-1/2}n\longrightarrow\infty.
\]

这给出终点之前而不只是恰在 T 的明确反例。必须增加空间平滑度、噪声/时距条件或实际控制幅度核验，才能得到点态可写性。前述熵界在可达到能量等号时仍提供期望积分能量界；二者并不矛盾。

## 4. tensor 分解成立的准确范围

对独立参考生成元的 Kronecker 和，联合半群是局部半群的 tensor product。因此线性作用在 \(\sum_r c_r\prod_k g_{kr}\) 上，严格得到当前式 (14)。系数有符号不妨碍代数恒等式，但整体正性必须另有解析依据；当前 AND/OR 模型提供了这个依据。

\(R>1\) 时，变换后的第 k 个 Cell rate 一般依赖所有其他 Cell 的当前状态。当前共同 snapshot 和排己 product 协议正是处理这种耦合所需的信息。若消息陈旧、epoch 不同或异步时序未处理，就不再是同一个精确反馈。

O(KR) 是一个共同状态 snapshot 上的标量聚合数量。局部 backward 求解还需考虑每个状态数 \(d_k\)、矩阵结构、计算时点及终端分解构造成本；预存所有局部势通常需要 \(O(R\sum_k d_k)\) 标量。全局完整分布、路径枚举、网络路由开销及有效数值精度也不包含在该通信标量计数里。多观测后 R 的增长已在当前4.1节明确保留。

### 零 factor 与 signed factor

全局 \(h\ge\varepsilon\) 不意味着各个 \(h_{kr}\) 都为正。直接用全 product 除本地值可能产生零除；当前排己 product、zero count 或 prefix/suffix 方案正确。signed decomposition 还可能产生严重数值消去。当前新增的局部误差传播式是有效的 product telescoping 上界；迁移到浮点或定点后还应额外包括 product、sum、系数及消息编码自身的舍入误差，不能只计算局部半群近似误差。

一个可选的更强特例：若所有 \(c_r\ge0\)，且每个 factor 已归一化为 \(\varepsilon_{kr}\le g_{kr}\le1\)，令

\[
\omega_r=\frac{c_r\prod_\ell h_{\ell r}}h.
\]

则第 k 个 Cell 的 rate 比值等于 \(\sum_r\omega_r h_{kr}(j)/h_{kr}(i)\)，是局部比值的凸组合。因此可用局部 \(\varepsilon_{kr}\) 给出 rate 比值界，不必一律使用可能随 K 指数缩小的全局 \(\varepsilon\)。本次 OR 分解有负系数，不能直接套用这一特例。

若后续利用非负混合先抽一个共同 latent r 再让各 Cell 条件独立采样，需要区分路径律目标和看到 latent 的控制者代价。对于混合 \(Q=\sum_r\pi_rQ_r\)，

\[
\sum_r\pi_rD(Q_r\|P)=D(Q\|P)+I(R;X_{[0,T]}).
\]

所以这种表示可产生相同的边缘路径律，却不能无说明地宣称带 latent 的实际条件控制能量也达到相同最优值。当前主稿没有作此额外主张，保留为后续算法设计边界。

## 5. 数值误差和精确有限模型

当前式 (16) 的上界有效，且可代数化简为下式。也可由分母直接拆分得到同一个界：若每分量绝对误差不超过 \(\delta<\varepsilon\)，

\[
\left|\frac{\widehat h_j}{\widehat h_i}-\frac{h_j}{h_i}\right|
\le\frac{\delta}{\varepsilon-\delta}
+\frac{\delta}{\varepsilon(\varepsilon-\delta)}
=\frac{\delta(1+\varepsilon)}{\varepsilon(\varepsilon-\delta)}.
\]

这是与原式完全相等的化简，不是更紧的上界。早先沟通中把该式称作收紧不准确，本稿在交付时明确更正。当前 Duhamel contraction 界和离散 telescoping 界都要求两端确实是 Markov 半群或随机核。终端倾斜 TV 界及值差界正确，且已截到概率距离的有效范围。

第7节基础三状态矩阵的正交特征方向为 \(\mathbf1\)、\(v=(1,0,-1)^\top\)、\(w=(1,-2,1)^\top\)，特征值依次为 0、−1、−3，平方范数为 3、2、6。令 \(\Delta t=\log2\) 与整数倍率 \(\nu\)，得到

\[
e^{\Delta t\nu A}
=\mathbf1\mathbf1^\top/3+2^{-\nu}vv^\top/2+2^{-3\nu}ww^\top/6.
\]

全部元素精确有理，有限网格 h 核可用 Fraction 完整核验。连续时间 rate 仍在整个时域由解析 h 定义，网格枚举核验的是其采样律与指定时点关系；没有必要把有限路径枚举说成枚举所有连续跳跃轨迹。协议目前恰当地做了这一区分。另设的耦合反例明确属于离散 Markov 核，不宣称是指定 CTMC 的指数。

## 6. 已有来源重合与本轮增量

| 来源 | 已有内容 | 本轮不应重复声明的新增性 |
|---|---|---|
| Kappen, PRL 95, 200201 (2005), Eqs. (5)–(11) | 噪声和二次控制成本匹配时的对数变换、线性 backward 方程与终端指数期望 | 一般 HJB 指数线性化不是本项目新原理 |
| Todorov, PNAS 106, 11478–11483 (2009), Eqs. (2)–(8)、(20) | KL 控制、desirability、已知 passive dynamics 下解析控制；终端 desirability 线性组合 | 非二次终端偏好及 primitive desirability composition 已有直接先例 |
| 旧 single-input `BOUNDARY_CONTROL.zh-CN.md` 第4节，commit `6b6cb63eeefb81cce3a7f1e1be4f62664fca62d3` | 各向同性参数扩散的 Cole–Hopf 表示，并说明参数维期望与梯度成本 | 本轮不是第一次提出参数空间终端指数期望 |
| 已捕获 R6 `gaussian_bridge/README.zh-CN.md` 第1–3节及独立 review | 一般 Gibbs 路径差额；线性二次终端高斯解；初始分布、控制能量和参考/受控 Brownian 区别 | 唯一路径律、有限能量边界及这些变量区别已有仓内记录 |
| PFT 有效正文 `JMLR.tex` 与当前变量映射 | 训练状态含参数、优化器记忆和上下文；有限 action 熵正则与递归 utility 有各自定义 | action 随机化熵不自动等于所有路径转移的 KL；原 utility 不自动等于本稿 V |

本轮有价值的具体推进可以表述为：在明确的 Hepta 参数编辑语义下，把正有界非二次终端目标、有限 CTMC 反馈、tensor Cell 的实际消息内容、共享 rate 族反例及数值/弱耦合误差连成一个可完整核验的小模型。若后续实际实现，还需证明输入数据如何得到终端低秩结构、实际 writable mapping 可行，并测量完整成本与新任务质量。

### 原始文献与仓内读取范围

- [Kappen 原始论文公开版](https://www.snn.ru.nl/v2/serve.php?doc=PhysRevLett.95.200201.pdf)，[arXiv 版本](https://arxiv.org/abs/physics/0411119)，DOI `10.1103/PhysRevLett.95.200201`。
- [Todorov 原始论文公开版](https://lazowska.cs.washington.edu/emo.pnas.pdf)，DOI `10.1073/pnas.0710743106`；特别检查了第4页 Eq.(20) 的终端组合和第5页噪声/控制空间限制。
- [旧参数边界控制稿](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b6cb63eeefb81cce3a7f1e1be4f62664fca62d3/qualification/pft-single-input-20261213/BOUNDARY_CONTROL.zh-CN.md)。
- 本地已捕获 R6 的读取文件为 `theory-audit/sources/r6/gaussian_bridge/README.zh-CN.md`、`gaussian_bridge/review/README.zh-CN.md`、`math/BOUNDARIES.zh-CN.md` 和报告；未声称本次逐行复核 R6 的全部代码与全部历史实验。
- 有效 PFT 正文来源及固定 commit 以 `reward_uniformization/PFT_VARIABLE_MAP.zh-CN.md` 为准；本次针对变量和 action entropy 的相关段落检查，不把 1.7 MB 正文全部论证标为独立复核。
