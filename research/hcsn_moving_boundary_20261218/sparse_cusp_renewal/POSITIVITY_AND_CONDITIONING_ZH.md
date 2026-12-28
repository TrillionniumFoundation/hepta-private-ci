# 稀疏折点修正：权重正性、有限递推与求和条件数

本节分析已冻结的 fixed-macro cusp 离散公式，不修改运行器或既有资格结果。
它补充 [精确稀疏分解](../aggregate_renewal/SPARSE_CUSP_THEORY_ZH.md) 的数值合同。
结论首先属于实数算术；浮点实现、连续方程误差和反向传播误差分别讨论。

## 1. 固定配置与权重

时间为 t_n=nh，n=0,…,N，h>0；不应期为 d 个网格间隔，d≥1 为整数。
宏节点固定，beta 只在内部宏节点非零，beta_0=beta_N=0。
平方根梯形误差为

\[
E_0=0,\qquad
E_m=h^{3/2}\sum_{\ell=0}^{m-1}
\frac{1}{6(\sqrt\ell+\sqrt{\ell+1})^3}.
\]

各增量严格正，故 E_m 严格递增。内部计数权重与可达重注入权重为

\[
c_j=h+\beta_jE_{N-j},\quad 1\le j<N,
\qquad
W_{nj}=h+\beta_jE_{n-j-d},\quad j+d<n\le N.
\]

端点 c_0=c_N=h/2 为正；J_0=0。无折点的内部节点 beta_j=0。
窗口内不可达的晚宏节点仍有 c_j，但没有对应的单位重注入 cohort。

## 2. 计数正性蕴含全部可达重注入正性

**命题。** 若全部内部 c_j>0，则所有可达 W_nj>0。

当 beta_j≥0 时，W_nj≥h。当 beta_j<0 时，由
1≤n−j−d≤N−j−d<N−j 与 E 的严格递增性，有

\[
W_{nj}-c_j=\beta_j(E_{n-j-d}-E_{N-j})>0.
\]

因此 W_nj>c_j>0。证明不要求等长宏区间，只要求底层均匀时间网格及固定 d。
无内部宏点、无可达 cohort 的情况按空集处理。

这个包含关系解释了既有拒绝面板：在当前合同下，无法构造“所有 count 权重合法，
但某个可达 reinjection 权重为负”的实数案例。early 负权重记录先被 count 门拒绝，
不能称为独立覆盖了后面的拒绝分支；这个分支本身在上述数学域中是冗余保护。
保留它有助于发现实现、表格或非有限值问题，但不需要为了分支覆盖伪造物理案例。

反向包含不成立。一个窗口内不可达的晚折点可令 c_j<0，而不改变任何可达 W_nj；
已保存的 late-only 拒绝记录正属于这类情况。

## 3. 非负递推与有限唯一解

令 f_n≥0 为初始 cohort 的首达密度；g_nj≥0 为在 j+d 释放的单位重置 cohort
在 n 的首达密度。正求积权重和非负 killed kernel 保留每个单位 cohort 的非负性。
固定网格的修正方程为

\[
J_n=f_n+\sum_{j+d<n}W_{nj}g_{nj}J_j.
\]

令 T_nj=W_nj g_nj，其他元素为零。按第2节条件，T 非负且严格下三角，
每次非零索引跃迁至少 d+1。因此 T 的某个有限次幂为零，

\[
J=(I-T)^{-1}f=\sum_{k=0}^{G}T^k f\ge0,
\qquad G=\left\lfloor\frac{N}{d+1}\right\rfloor
\]

是一个安全的有限截断上界。无需假设 ||T||<1；对每个固定已接受 profile，解唯一。
所有 c_j>0 进一步给出计数 c^T J≥0。

这不是离散概率总质量守恒或路径事件数上界的证明。有限求积得到的 T 尚未证明
满足原连续过程的全局质量恒等式；有限逆存在也不保证其范数小。

## 4. 带符号分解的逐点求和条件数

稀疏实现将同一 J_n 写成非负 base 与带符号修正：

\[
b_n=f_n+\sum_{j+d<n}hJ_jg_{nj},
\qquad
J_n=b_n+\sum_{j+d<n}\beta_jE_{n-j-d}J_jg_{nj}.
\]

以下先假定 J_j、f_n、g_nj 是该实数递推的精确非负值。对 J_n>0，定义这次求和的
绝对分量条件数

\[
\kappa_n=
\frac{b_n+\sum_{j+d<n}|\beta_j|E_{n-j-d}J_jg_{nj}}{J_n}.
\]

由于分子与分母均由相同非负 J_j g_nj 加权，逐项比较即得

\[
1\le\kappa_n\le
\max\left(1,\max_{j+d<n}
\frac{h+|\beta_j|E_{n-j-d}}{h+\beta_jE_{n-j-d}}\right).
\]

beta_j≥0 的比值恰为1。beta_j<0 的比值随 E 增大；故用该 cohort 的最大可达年龄
N−j−d 可得全窗口上界。initial 项和非结构节点都贡献条件数1。
若 J_n=0，非负形式强制所有实际非零权重所乘贡献为零，相应绝对误差界仍适用，
但相对条件数为0/0，不应在报告中造一个有限相对误差。

## 5. 可供数值合同使用的正性余量

定义内部计数相对余量

\[
\delta=\min\left(1,\min_{1\le j<N}\frac{c_j}{h}\right)>0;
\]

内部节点集合为空时定义 delta=1。端点的 h/2 不参与这个内部最小值。
负 beta 满足 |beta_j|E_{N-j}/h≤1−delta，所以对全部可达年龄

\[
\kappa_n\le\frac{2-\delta}{\delta}.
\]

更紧的全窗口界可用 R_j=E_{N-j-d}/E_{N-j}<1：

\[
\kappa_n\le
\max\left(1,\max_{j\in A,\,\beta_j<0}
\frac{1+(1-\delta)R_j}{1-(1-\delta)R_j}\right),
\quad A=\{j:\ j\text{ 为内部宏节点},\ j+d<N\}.
\]

例如若额外要求 delta≥1/2，则分解求和条件数至多3；若 delta≥1/10，则至多19。
这两个数是代数边界，不是新测量，也不是已冻结实现新增的拒绝规则。
仅要求 delta>0 而不固定下界时，随接受域扩大不能声称存在统一的小条件数。

## 6. 对误差和 HIA 的具体含义

若一次求和的各项已经算出，标准浮点加法误差界为
gamma_s 乘以分量绝对值之和，其中 gamma_s=s*u/(1−s*u)、s*u<1。
在没有上溢、下溢且满足相应浮点模型时，此局部求和相对误差至多 gamma_s*kappa_n。
如果每个精确分量又各有相对误差 eta，则一次局部组合可按
`[eta + gamma_s*(1+eta)]*kappa_n` 控制。这里没有把不同层、不同时间的传播误差算作零。

设实际扰动方程为

\[
(I-\widetilde T)\widetilde J=\widetilde f+e,
\]

则精确恒等式为

\[
\widetilde J-J=(I-\widetilde T)^{-1}
\{(\widetilde f-f)+(\widetilde T-T)J+e\}.
\]

因此 HIA 合同至少要区分核误差、E/beta/权重误差、各步组合误差和有限递推放大。
正性余量能控制局部取消，却不能单独控制上述逆矩阵范数或累积总误差。
低精度正性也需要将 c_j 的实际计算误差与 delta*h 比较；不能把一个浮点正号
当作精确正性证明。现有 `maximum_absolute_signed_flux_correction` 只是净修正量，
它没有提供绝对分量和，不能据此替代 kappa 或其解析上界。

同样，beta=0 时前向分解无取消，不表示 beta 的导数为零。
零幅单位 cohort、count 的 beta 直接链及所有物理参数链仍须保留。
本节给出前向求和界；VJP 的绝对/相对误差还需跟踪其带符号伴随和参数导数，
不能把前向 kappa 直接移用为梯度误差界。

## 7. 交付范围

本节没有修改已有前向/VJP 源码、运行协议、接受门或原始结果，没有新增科学运行。
它证明当前合同中两个权重门的关系，并提出可定量执行的正性余量及局部求和界。
可达 cohort 稀疏性、晚节点计数作用和零幅梯度路径均保持原语义。
