# 固定网格 renewal 的手工一阶 VJP

## 对象

固定均匀时间节点 t_i=ih、正不应期 r=Lh、空间求积节点 y 与权重 w。
输入为边界全部节点 b、初始安全距离 x_0、释放安全距离 x_r、常漂移 μ 和扩散 σ。
输出为有限求积事件强度 J_i。这里两个初始量都是 **margin**，并非绝对初值；
整体平移 b 不改变它们。本推导针对当前有限求积函数，未交换网格极限与微分。

前向复用已资格的 `renewal_transport.py`。Torch 桥自定义一阶 backward，既不
对未展开的大型 Torch 图反传，也不把 root 的 NumPy 值当作无梯度常数。后向
重放一次密度传播，保存预算内的每步 cohort mass，再逆序重算核及其偏导。

## 1. Volterra 的逆三角传播

已知初始首达密度 f_0 与逐释放时刻首达密度 f_{s,i}，

\[
J_i=f_{0,i}+h\sum_{j=0}^{i-L-1}J_jf_{j+L,i},\qquad J_0=0.
\]

给任意上游向量 λ，初始化 bar_J=λ，从 i=N 到 1 逆序执行

\[
\bar f_{0,i}\mathrel{+}=\bar J_i,\quad
\bar f_{j+L,i}\mathrel{+}=h\bar J_iJ_j,\quad
\bar J_j\mathrel{+}=h\bar J_if_{j+L,i}.
\]

L≥1 保证没有自依赖。J_0 是常数，其最终伴随不再传播。省略的梯形两端始终
为零，因为 x_0,x_r>0；没有遗漏随当前可训练参数变化的非零端点项。

## 2. Cohort 伴随

第 i 段的旧 cohort 密度 D_i 先乘空间权重：M_i=D_i diag(w)。旧 cohort 的
段末首达通量为 M_i f_i，后续密度为 M_i K_i。新释放 cohort 使用 x_r 的解析
flux 与 source kernel；首段另有 x_0 cohort。

若段末通量上游为 λ_i，下一密度上游为 bar_D_next，则旧行满足

\[
\bar M_i=\lambda_i f_i^\top+\bar D_{\rm next}K_i^\top,\qquad
\bar f_i=M_i^\top\lambda_i,\qquad
\bar K_i=M_i^\top\bar D_{\rm next},\qquad
\bar D_i=\bar M_i\operatorname{diag}(w).
\]

新出生行单独与 source kernel 偏导收缩。初始行只回传 x_0，每个 reset 出生
行都回传到同一个 x_r；不能仅对第一次 reset 求导。下一步 cohort 行数为
i+2，旧行是前 i+1 行，末行是本段出生行。最后一段无未来密度分支。

## 3. 解析局部偏导

令 z=y−x−ah、u=2xy/(σ²h)、n=exp(−z²/(2σ²h))/(σ√(2πh))，B=1−exp(−u)，
K=nB。实际计算 B 使用 `-expm1(-u)`。固定 h 与目标节点 y，有

\[
K_a=\frac{z}{\sigma^2}K,
\quad K_x=n\left[\frac{zB}{\sigma^2h}+\frac{2y e^{-u}}{\sigma^2h}\right],
\]

\[
K_\sigma=n\left[\left(\frac{z^2}{\sigma^3h}-\frac1\sigma\right)B
-\frac{2u}{\sigma}e^{-u}\right].
\]

其中 source 导数仅用于新出生的点质量，空间网格本身固定。三式已由另一个
agent 独立按乘积法则核对；正式数值证据另存，不将代数核对算作实验通过。

首达通量

\[
f(x,a,\sigma,h)=\frac{x}{\sigma\sqrt{2\pi h^3}}
\exp\left[-\frac{(x+ah)^2}{2\sigma^2h}\right]
\]

具有

\[
f_a=-\frac{x+ah}{\sigma^2}f,\quad
f_\sigma=\left[-\frac1\sigma+\frac{(x+ah)^2}{\sigma^3h}\right]f,\quad
f_x=\left[\frac1x-\frac{x+ah}{\sigma^2h}\right]f.
\]

汇总每段的 bar_a 后，由 a_i=μ−(b_{i+1}−b_i)/h，

\[
\bar\mu=\sum_i\bar a_i,\qquad
\bar b_i\mathrel{+}=\bar a_i/h,\qquad
\bar b_{i+1}\mathrel{-}=\bar a_i/h.
\]

所以 Σbar_b=0；同时变换 μ→μ+c、b_i→b_i+ct_i 不改变相对漂移，故
`bar_mu + dot(times,bar_b)=0`。两项均加入冻结检查。

## 4. 内存与接口合同

保留质量状态的元素数为 `M*(N*(N+1)/2−1)`（N>1）。工作区估计另外覆盖 cohort
law、伴随矩阵、密度和核临时数组；配置默认 64 MiB 数组预算，超过预算即在
创建求积工作区前拒绝。估计不包括 Python/Torch 库驻留与 BLAS 分配器开销，
不能解释为进程 RSS 的硬上限。当前方案仍有 O(N²M) 状态成本；更细大网格
可能需要分块检查点或更大的已批准资源，不会静默绕过预算。

Torch 桥只支持单路径 CPU/FP64，一阶物理参数梯度。保存输入版本计数，若前后
修改输入则拒绝使用旧 NumPy 快照。固定配置被复制并冻结；requires_grad 的
时间节点、不应期和配置标量被拒绝。higher-order、GPU、编译性能和 r 的索引
变化没有实现，也没有隐藏的代理梯度。

## 5. 资格含义

冻结协议检查两条非单调边界的全部 13 个物理坐标、两个上游目标、两个差分
步长；另在 16 段/192 节点上检查一个完整方向导数。直接差分重算原 NumPy
forward，独立于上述手工偏导。还检查平移、漂移补偿、无提前释放、预算拒绝、
Torch 输入版本计数，以及已知生成族里一项重置参数的单步损失下降。

资格网格用于验证有限求积 VJP，不是将已存在的 1024 段前向精度资格移植到
更粗的训练网格。成功也不意味着统一连续模型梯度界、一般 recurrent network
或大模型训练优势。原始阶段记录、失败与源散列必须保留，禁止据结果改门槛。
