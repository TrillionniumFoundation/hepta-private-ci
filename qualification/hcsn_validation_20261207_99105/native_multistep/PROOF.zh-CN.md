# 原生 population 核的两步混合条件与实际适用范围

这是对现有 `hcsn_population.rs` 的独立数学审阅和精确有理数检查。它不改变现有实现、训练参数或生产状态。审阅的研究分支为 `research/hcsn-message-budget-20261207-5ff3`，commit `acea280fe62b516c4f0a97c7c498d1fbf2bab174`。本文的矩阵论推导针对精确实数参考核；浮点实现另有逐步残差，不能直接将以下结论套到实际浮点位模式上。

仓库 `qualification/hcsn_reset_identification_20261204/normalized_flux/NEW_KERNEL_AND_MEMORY_STATIC_REVIEW.md` 已经审阅过固定正率扩展核的 primitive 性及可观察性。本文补的是显式两步共同质量、随外生速率变化的一致下界、零速率 admission 反例和闭环充分增益条件，不把已有 primitive 性证明当成本次新增发现。

## 1. 当前内核已经实现什么

现有 Rust 核接受 26 个向上、26 个向下的外部给定 FP32 速率，保存 26 个 active 状态及 2 个 refractory age 状态，使用固定 `dt` 位模式 `0x3ccccccd`。其参考步为

\[
T_t(p,a_0,a_1)=\left(R_tp+r a_0,\ a_1,\ e_t^Tp\right),
\qquad R_t=(I-hQ_t)^{-1},\quad e_t^T=h d_{0,t} e_0^T R_t.
\]

向上速率在顶端为零；底端向下速率形成 escape。reset 分布在 0-based 网格下标 2、7、12 处分别为 1/4、1/2、1/4。每个精确参考步是非负列随机矩阵，所以全状态 L1 范数不扩张。当前原生端没有重算反馈、He–Xiong 的边界、Bernoulli 速率或网络训练梯度；外部速率输入与完整闭环实现必须分开判断。

已有后续 closedloop 分支已经将真实反馈速率误差纳入原 12 条、每条 40 步的数值上界。因此不能沿用早期 native README，把这批有限轨迹的非线性速率误差继续记作完全未解决。但那些有限轨迹上界也不等于任意新参数、无限时域或端到端任务能力保证。

## 2. 公开输入域不支持统一多步严格收缩

公开 constructor 允许所有速率为零。在这个合法输入下，任意 active 单点质量都保持不变。对于两个不同 active 网格的单位向量，任意有限步数后半 L1 距离仍为 1。因此在现有整个 admission 域上，不存在与输入无关的固定整数 m 和 rho<1，使所有 m 步都统一严格收缩。

即使速率正，一步全状态严格收缩也不成立：age0 单位质量下一步进入 reset，age1 单位质量下一步进入 age0，两者支持不相交。这是保留 refractory 状态的结构性质；不能据此推断实际网络发散。

## 3. 正速率条件下 resolvent 的显式下界

设网格数为 G，h>0。假设在考虑的所有步骤中，所有相邻有效跳转速率和底端 escape 速率具有统一下界 lambda>0；顶端 reflecting 的零速率不包括在此下界中。再取

\[
\nu\ge\sup_{t,j}(u_{j,t}+d_{j,t}),\qquad D=1+h\nu.
\]

有限上界和严格正下界是额外假设。对于固定参数、严格正扩散以及紧致控制域，它们可以从实际速率律另行证明；单纯的 Rust `[0,4096]` admission 并不提供 lambda>0。

令 P_t=I+Q_t/nu。它非负、列次随机，故有收敛的 Neumann 展开

\[
R_t=\frac1{1+h\nu}\sum_{n\ge0}
\left(\frac{h\nu}{1+h\nu}\right)^n P_t^n.
\]

任意 i,j 之间存在长度 ell=|i-j| 的相邻网格路径。只保留上述级数的 n=ell 项及该路径，得到

\[
(R_t)_{ij}\ \ge\ L_{ij}:=
\frac{(h\lambda)^{|i-j|}}{(1+h\nu)^{|i-j|+1}}>0.
\]

特别地 R_t[k,k]>=1/D。这个下界包括 i=j 的零长度路径。它没有声称任意路径贡献之和就是准确矩阵元素，也不需要用浮点矩阵指数近似该展开。

## 4. 两步扩展核已经有共同质量

保持同一个 reset 分布 r，选择任意 r_k>0 的 active 网格。对任意两个允许的外生速率步骤，S=T_2 T_1 的第 k 行满足

\[
S_{k,j}=(R_2R_1)_{kj}\ge D^{-1}L_{kj}
\quad(0\le j<G),
\]

\[
S_{k,\mathrm{age0}}=(R_2r)_k\ge D^{-1}r_k,
\qquad S_{k,\mathrm{age1}}=r_k.
\]

因此取

\[
\epsilon_k=\min\left\{D^{-1}\min_jL_{kj},\ D^{-1}r_k,\ r_k\right\}>0,
\]

所有列都包含共同的 epsilon_k e_k 质量。将共同部分减去并除以 1-epsilon_k，可得另一个列随机矩阵。因此对等质量的有符号差分 z，

\[
\|Sz\|_1\le(1-\epsilon_k)\|z\|_1.
\]

等价地，Dobrushin 系数 tau(S)<=1-epsilon_k<1。注意等质量前提：列随机核保留总质量差；对于任意不等质量差分，不能把 L1 非扩张直接升级为上述严格收缩。

令 ell_k=max(k,G-1-k)。因为 h lambda / D<1，上式可简化为

\[
\epsilon_k=\min\left\{
\frac{(h\lambda)^{\ell_k}}{D^{\ell_k+2}},\frac{r_k}{D}\right\}.
\]

对一条外生速率序列重复分块，可得同速率输入下的半 L1 距离每两个步骤乘以至多 1-epsilon_k。若只知道非负速率而无统一正下界，第 2 节反例依旧成立。

## 5. 理论可用与数值有用是两件事

相邻路径下界可能极小。26 格时，即使 G 固定，h lambda/D 的十几次幂仍可能使 epsilon 接近零。所得严格收缩可能只证明长期混合存在，而不能为实际 40 步误差、通信丢包预算或长上下文记忆提供有意义的常数。

`verify.py` 对多个有理速率配置求精确 Fraction 逆矩阵和两步核，检查所有条目下界、列和、非负性、Dobrushin 系数、共同质量以及零速率反例。输出同时报告显式路径下界和矩阵实际的共同质量，展示其保守程度。检查的是小型精确矩阵实例及 26 格固定实例，不是任意实数输入的程序形式化验证；一般结论由以上证明给出。

## 6. 闭环反馈仍需增益条件

上述两步混合针对两条轨迹采用相同的外生速率矩阵。真实网络的两条状态轨迹通常产生不同控制。原闭环研究已经给出

\[
\tfrac12\|T(u)x-T(v)x\|_1\le h\beta\,|u-v|,
\qquad \beta=d/(top\,dx),
\]

其中 x 为概率状态，完整 active+escape contribution 已包含。设两条精确概率状态轨迹在同一外部输入下演化，每 cell 的半 L1 距离组成非负向量 e，控制差满足逐分量的 `|Delta u| <= L e`，L 非负。令 `B=diag(h beta_i)L`。一步已有 `e_1 <= (I+B)e_0`。

两步可以直接给出一个充分条件。使用第一条轨迹产生的两步控制序列，分解

\[
x_2-y_2=T(u^x_1)T(u^x_0)(x_0-y_0)
+T(u^x_1)[T(u^x_0)-T(u^y_0)]y_0
+[T(u^x_1)-T(u^y_1)]T(u^y_0)y_0.
\]

第一项由第 4 节的共同质量界收缩；后两项分别由 B e_0 和 B e_1 界定。因此

\[
e_2\le H e_0,\qquad
H=\operatorname{diag}(1-\epsilon_i)+2B+B^2.
\]

若 H 的谱半径严格小于 1，则存在一个正权加权最大范数使两步闭环映射严格收缩。更易检查但更保守的充分条件是

\[
2a+a^2<\epsilon_{\min},\qquad
a=\|B\|_\infty.
\]

这个条件不是必要条件。尤其当路径下界 epsilon 极小时，它通常无法验证实际网络；不通过此条件不等于实际网络不稳定。需要更紧的共同质量、局部受控不变域或不同度量才能取得实用余量。这里没有把现有 parent 的参数代入后声称条件已通过。仅证明 R>0、单步质量守恒，或者测到有限样本 Jacobian 谱半径<1，都不足以代替完整条件。

对实际 FP32 状态还需保留质量漂移。对于线性消息 c 和差分 z，正确界为

\[
|c^Tz|\le\operatorname{osc}(c)\|z\|_1/2
+|\operatorname{mid}(c)|\,|\mathbf1^Tz|.
\]

这也解释为何既有消息预算中的有限精度与质量修正不可省略。权重编辑若改变 incoming coupling、reset 支持或 diffusion 下界，应重新计算混合和增益常数。

## 7. 工程结论

该证明支持在明确正扩散和紧致参数域内研究多步稳定，而不是要求不可能的一步 refractory 全状态收缩。当前 fixed-grid Thomas 求解每 cell 每步为 O(G) 工作和 O(G) 状态；若网络使用稠密 C-cell 递归连接及 F 个 observable，网络反馈仍为 O(C^2 F)，不会因单个核可解析而自动变成整体线性成本。

现有 reset 在本步 active solve 后注入。两个 age 格与步长 h 的离散稳定更新，其固定生成元平稳 cycle time 为 M+2h+h，连续模型则为 M+2h。既有 moving-boundary protocol 已记录这一个额外步长偏差；必须通过时钟修正或 h 收敛研究处理，不能把该实现直接称为精确连续 renewal。

没有在本目录执行训练、比较 Transformer/SNN 准确率、测量 GPU 时间或推导训练加速。本目录只补足多步混合的可行条件、反例和可重复的矩阵检查。

## 8. 本次精确检查结果

三组 3 / 6 / 26 格实例共检查 1,442 个 resolvent 元素下界，全部通过；每个实例的一步 Dobrushin 系数均精确为 1，两步均精确小于 1。各个零速率实例在 1 / 2 / 8 步的系数仍精确为 1。

26 格实例采用 native dt 的精确有理值、第一步 up=1/down=2、第二步 up=3/2/down=5/2，以及实际 reset 分布。其显式路径 epsilon 约为 3.5672201347e-22，精确矩阵共同质量约为 6.6820338035e-18。JSON 展示用 float 会把两步系数舍入成 1.0；完整 Fraction 分子、分母保留在 `RESULTS.json`，判断严格小于 1 使用精确有理数。这组数据说明理论严格不等式本身不保证实用速度。
