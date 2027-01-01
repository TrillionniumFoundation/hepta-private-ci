# 从 moment NDU 备份到受控生成元与复位边界（V1）

状态：SOURCE_ONLY，待独立审阅。本文证明一个有明确前提的生成元一致性结论，以及已有平滑有界解条件下的时间离散收敛。没有新模型、候选或求根执行；现有 Delta=1 的资格不是连续时间收敛实验。

## 1. 时间尺度与费用

给定步长 d>0，在本步固定动作 a，令 P_d^a 是真实 forward process 的条件核。状态必须由允许决策信息 F_t 可测取得，并对受控转移、费用、动作和终值充分；P_d^a 是该信息和动作下的真实条件核。状态可包含有效历史、HCSN/cell 内部状态、年龄或复位标记、预算和输出前缀。不可见物理 latent 须改用正确 belief 或可观测信息状态，压缩是否充分须另证。设

\[
h_d(u)=(1+\rho d)u+\lambda d\log\cosh u,
\]
\[
B_d^a v=h_d^{-1}\left[
P_d^a v(t+d,\cdot)
-\beta d\left\{\sqrt{1+\operatorname{Var}_{P_d^a}(v(t+d,\cdot))/d}-1\right\}
-c_d^a(t,s)\right].
\]

动作目录有限且非空，B_d v=max_a B_d^a v。h_d 与动作无关且严格递增，因此可先最大化括号，再求逆。假设 rho>lambda>=0、beta>=0。

费用 c_d 是本步确定的已声明效用成本。有限连续费用率 k^a 要求 c_d^a=d k^a+o(d)，在所用状态和动作范围内一致。固定启动或调用费不能因网格细化被假装成 O(d)；应作为明确的信息取得或干预事件保留。随机费用也不能未经证明直接换成均值。

这里保留 Var/d。当前 Delta=1 程序不经参数、费用和数值资格变更，不能作为任意 d 的实现。

## 2. 单调与稳定性

设所有子值在 [-M,0]，beta M<=1，备份保持该盒。一个充分费用条件为 0<=c_d^a<=d M(rho-lambda)。因为 log cosh M<=M，而风险聚合在两个常数端点分别等于 -M 和 0，h_d(-M)<=-M-dM(rho-lambda) 保证逆函数准入。

对同核下的有界随机变量 X 及扰动 Z，定义
\[
F_d(X)=EX-\beta d\{\sqrt{1+\operatorname{Var}(X)/d}-1\}.
\]
直接求导得
\[
DF_d(X)[Z]=E\left[\left(1-
\frac{\beta(X-EX)}{\sqrt{1+\operatorname{Var}(X)/d}}\right)Z\right].
\]
系数非负且期望为 1。因此 F_d 单调，并且通过两点间线段积分得到 sup 范数下的 1-Lipschitz 性。又因
\[
h_d'(u)\ge1+d(\rho-\lambda),\qquad C_d=[1+d(\rho-\lambda)]^{-1}<1,
\]
每个动作备份及有限最大值均满足
\[
\|B_d v-B_d w\|_\infty\le C_d\|v-w\|_\infty.
\]
这里比较同核、同费用、同动作目录的两个价值函数；模型差异需要另计。

## 3. 统一局部展开与控制方程

以下展开是定理前提，不由 encoder 存在或拟合损失下降自动得到。设 V(t,s)∈[-M,0]，在所用状态、时间和全部动作上一致有
\[
P_d^a V(t+d,\cdot)=V+d(\partial_t+\mathcal L^a)V+d r_{1,d}^a,
\]
\[
P_d^a[V(t+d,\cdot)^2]=V^2+d(\partial_t+\mathcal L^a)(V^2)+d r_{2,d}^a,
\]
其中 r 的 sup 范数趋于零，V 和相关导数有统一界。记
\[
\Gamma^a(V)=\mathcal L^a(V^2)-2V\mathcal L^aV.
\]
将第一式平方并从第二式减去，时间项抵消，得到
\[
\frac{\operatorname{Var}_{P_d^a}(V(t+d,\cdot))}{d}
=\Gamma^a(V)+r_{2,d}^a-2Vr_{1,d}^a
-d\{(\partial_t+\mathcal L^a)V+r_{1,d}^a\}^2
=\Gamma^a(V)+o(1).
\]
Gamma 非负，因为它是非负方差率的极限。风险项由同一个受控 forward 生成元产生；不能另放一个未与该过程绑定的协方差矩阵。

假设 c_d^a=d k^a+o(d) 同样一致成立。平方根连续性、有限动作的一致余项及 h_d 的均值定理给出
\[
\frac{B_d V-V}{d}\longrightarrow
\partial_tV+\max_a\left\{\mathcal L^aV-k^a
-\beta(\sqrt{1+\Gamma^a(V)}-1)\right\}
-\rho V-\lambda\log\cosh V.
\]
为说明求逆这一步，括号内的最大值为 V+d b+o(d)，h_d(V)=V+d(\rho V+\lambda\log\cosh V)，两者相减后除以介于 1+d(rho-lambda) 与 1+d(rho+lambda) 的斜率即可。

对应的候选连续控制方程为
\[
0=\partial_tV+\max_a\{\mathcal L^aV-k^a
-\beta(\sqrt{1+\Gamma^a(V)}-1)\}
-\rho V-\lambda\log\cosh V,\qquad V(T,s)=G(s).
\]
这使终值、动态、风险偏好、费用和可行控制都明确。连续动作集合还需要紧性、取得性与一致展开，不能直接沿用有限目录证明。

## 4. 扩散、共同噪声与有限强度跳跃

若内部生成元为
\[
\mathcal L^a\phi=b^a\cdot\nabla\phi+
\tfrac12\operatorname{tr}(A^aD^2\phi)
+\int[\phi(R^a(s,z))-\phi(s)]\,\nu^a(s,dz),
\]
其中 A^a=sigma^a(sigma^a)^T 半正定，跳跃强度有限且积分准入，则
\[
\Gamma^a(V)=(\nabla V)^TA^a\nabla V+
\int[V(R^a(s,z))-V(s)]^2\,\nu^a(s,dz).
\]
证明：代入 V^2 并减去 2V L^aV，一阶漂移抵消，扩散留下梯度二次型，跳跃留下差值平方。带线性补偿的生成元中，一阶补偿也抵消，但仍须满足积分条件。

共同噪声保留在 A 中；退化 A 不需要取逆。来自同一隐藏状态的 cell 或模态不能擅自改成独立噪声。立即跳跃费用或新增可见信息应进入正确状态和价值映射。这不允许把所有首次到达 reset 当作独立泊松重启。

## 5. 首次到达和复位的边界

到达阈值后的强制 reset 是边界或混合系统事件，内部生成元不决定跨边界后的价值接续。

若具体合同规定到达边界立即转到 R(s)，没有时间流逝、费用或额外信息，则价值匹配为 V(s)=V(R(s))。有边界动作、费用、持续时间或随机后继时，须定义对应边界备份算子 M，并使用 V=M V。可选干预需要比较继续与干预；强制 reset 不能凭空增加“继续”动作。非零持续时间事件使用该持续时间的 h 和费用时钟。

若边界处缺少第 3 节统一展开，局部推导只适用于内部。全域收敛还要处理兼容边界及其误差；内部 PDE 检查不等于完整 first-passage 系统闭合。

## 6. 已有平滑有界解条件下的离散收敛

以一个已经存在且满足上述统一条件的平滑有界解 V 为前提。取 N d=T；正确处理边界后，假设精确核时间备份有统一局部残差
\[
\sup_{t,s}|B_dV(t,s)-V(t,s)|\le d\epsilon_d,\qquad\epsilon_d\to0.
\]
令 V_N^d=G，V_n^d=B_dV_{n+1}^d，终值允许有 sup 误差 e_T。稳定性逐步给出
\[
e_n\le C_d e_{n+1}+d\epsilon_d,
\]
\[
e_n\le C_d^{N-n}e_T+
d\epsilon_d\frac{1-C_d^{N-n}}{1-C_d}
\le e_T+(T-nd)\epsilon_d.
\]
因此 e_T→0 时一致收敛。只有另有 epsilon_d=O(d)，才可宣称 O(d) 的时间误差。

该论证不证明一般退化带复位系统的全局平滑解存在，不建立任意神经参数化的全局优化，也不替代一般黏性解收敛理论。

### 模型和算术精度应与步长配合

对同盒上的两个核 p,q，采用 TV=半个 l1 距离，有
\[
|F_{d,p}(y)-F_{d,q}(y)|
\le (M+\beta M^2/2)\operatorname{TV}(p,q).
\]
证明中均值差至多 M TV；由 Var_p(y)=min_{b∈[-M,0]}E_p(y-b)^2，方差差至多 M^2 TV；平方根导数与外层 d 抵消，风险差至多 beta M^2 TV/2。

所以固定每步核误差 tau 不自动带一个 d，累积上界可能约为 tau/d。欲应用上面的连续极限，每步新增模型、费用和算术误差需要是 o(d)，或者存在更强的结构估计。固定 256 类舍入、固定 P256 网格和固定误差盒不自动覆盖任意细网格。有限 d 的工程误差界仍可用，但应按真实步长和步数报告。

## 7. 接入 HCSN/cell 和 HIA

encoder 可以提供 forward 初值；HCSN/cell 状态更新、真实输出状态、预算和有效信息共同定义动态。NDU critic 评价这一个过程，actor 选可执行的动作或组合，decoder 交付外部可评分输出。

首先可实现的是明确步长、有限调用目录的递归控制。M4/M9 算术和概率组合可承担已经验证的子问题。连续时间扩展需要与同一 forward 过程绑定的 L、Gamma、费用率、终值和 reset 边界。

HIA 可以承担状态推进、数值备份、费用和事件处理，使真实执行成本下降。其数值正确性、速度、自然任务收益和全模型训练各需要相应证据。本证明不要求把整个 foundation model 预先改写为某一 SDE 求解器。

## 8. 依据与归属

- 已有一般 Delta 的 moment NDU 递归方法：7a33f38d6ac851a04294f3b953aedbbb9062f1c0。
- 有限状态反馈与联合核误差推导候选：ebbe05c876549ce8c244d6e3f6179d506c8e285f，V2 SOURCE_ONLY 待窄修订复核。
- Merton (1971), Journal of Economic Theory 3(4), 373–413, https://doi.org/10.1016/0022-0531(71)90038-X 。
- Duffie and Epstein (1992), Econometrica 60(2), 353–394, https://doi.org/10.2307/2951600 。

经典文献提供连续控制与递归效用背景。这里的特定平方根风险、Gamma 展开、费用尺度和误差递推由本文公式直接证明，不将其反向归于文献作为该特定模型已经发表的定理。
