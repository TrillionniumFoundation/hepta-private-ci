# Temporal V2：核特异 τ 信用与量化有限编辑界

日期：2027-01-01。源码基线：747f4508bd3147420d70e255229300176401e75d。

## 1. 对象与源码边界

本切片为 Temporal V2 的整数时间常数 τ 构造局部参数响应，包含未量化隐式 Euler 的精确敏感度、实际 Q61/Q24 回放、连接两者的有限编辑界，以及动作时刻和反馈绑定检查。它不是 Sparse eligibility，也不读取或修改 Sparse 状态。

权威动力学来自 [temporal_trace_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/747f4508bd3147420d70e255229300176401e75d/codex-rs/hepta-neuron/src/temporal_trace_v2.rs)。原状态是 Q61 i128，Q24 仅用于输出。τ 是配置参数，范围为 1 到 86,400,000,000 微秒。本切片没有计算任意权重矩阵、encoder 或反馈 law 的导数。

原 [cell_journal_eligibility.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/747f4508bd3147420d70e255229300176401e75d/codex-rs/hepta-neuron/src/cell_journal_eligibility.rs) 只接受真实 Sparse checkpoint；[cell_journal_plasticity.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/747f4508bd3147420d70e255229300176401e75d/codex-rs/hepta-neuron/src/cell_journal_plasticity.rs) 还重读当前 lineage、definition、writer epoch 和 fence。本切片不改变这些生产入口。

## 2. 实际整数动力学与未量化离散 shadow

以下按一个坐标推导，向量的各坐标共享 τ 但分别保存响应。令 F=2^37，输入 d_n 为 Q24 整数字，|d_n|≤H=8·2^24，相邻事件间隔 h_n≥1。首事件时间非零，初始化直接取其输入：

\[
S_1=Fd_1,\qquad
S_n=\operatorname{trunc}_0\frac{\tau S_{n-1}+h_nFd_n}{\tau+h_n},
\qquad q_n=\operatorname{trunc}_0(S_n/F).
\]

trunc_0 为向零截断。实现使用原源码的安全代数：计算 τ(old−drive)/(τ+h) 的商和余数，再修正完整值的截断方向，避免形成可能溢出的 h·drive。最大合法时钟间隔进入独立整数 oracle 检查。

整数 τ 的定义域本身没有普通实导数。即使连续化 τ 后再执行截断，实际输出也可能形成平台。因此下面的导数只属于明确指定的未量化 shadow：

\[
y_1=d_1,\qquad
y_n=a_ny_{n-1}+(1-a_n)d_n,\qquad
a_n=\frac{\tau}{\tau+h_n}.
\]

这是未量化隐式 Euler，不是连续 ODE 的精确解。所有响应均条件于同输入、同初始化和同事件时钟。编辑若改变上游 encoder、动作或后继观察 law，必须另行评价。

## 3. 精确 τ eligibility 与二阶响应

因为输入与初始化不依赖 τ，取 e_1=r_1=0。定义：

\[
e_n=\partial_\tau y_n,\quad r_n=\partial_\tau^2 y_n,\quad
a'_n=\frac{h_n}{(\tau+h_n)^2},\quad
a''_n=-\frac{2h_n}{(\tau+h_n)^3}.
\]

直接对递推求导：

\[
e_n=a_ne_{n-1}+a'_n(y_{n-1}-d_n),
\]

\[
r_n=a_nr_{n-1}+2a'_ne_{n-1}+a''_n(y_{n-1}-d_n).
\]

这给出每坐标常数状态的在线 τ 信用，单位为 Q24 字/微秒。这里需要同一 shadow 的 y_{n-1}，不能随意改用已量化读出后仍宣称恒等式精确。

若局部目标 ℓ 可微，其 shadow 参数响应为 ∇ℓ(y_n)·e_n。代码仅用冻结的平方读出目标演示实际有限编辑比较。生产的 prediction_error_q24 是原有整数平均绝对误差信号，并未被替换；平方目标也不是全系统 NDU。

独立 oracle 使用完整历史的乘积表达式：

\[
y_n=d_1\prod_{k=2}^n a_k+
\sum_{j=2}^n(1-a_j)d_j\prod_{k=j+1}^n a_k.
\]

分别对乘积权重求导得到另一个计算 e_n 的算法。验证以 Fraction 对闭式值、闭式导数与在线递推作精确等式比较，此外还有独立有限差分检查。

## 4. Q61 与 Q24 误差

令 x_n=S_n/F。每次向零截断满足 |ε_n|<1/F，所以：

\[
x_n-y_n=a_n(x_{n-1}-y_{n-1})+\varepsilon_n.
\]

令 B_1=0，B_n=a_nB_{n-1}+1/F。归纳即得 |x_n−y_n|≤B_n。因为 h_n≥1、a_n≤τ/(τ+1)，所有有限前缀均有：

\[
B_n\le(\tau+1)/F.
\]

Q24 投影再增加小于一个 Q24 字的误差，故 |q_n−y_n|≤B_n+1。首事件两者完全相等，半径为零。本界不包括输入量化前的 encoder 误差或连续时间离散误差。

## 5. 整个候选 τ 区间的曲率界

给定 I=[τ_−,τ_+]⊂[1,MAX_TAU]，定义：

\[
A_n=\frac{\tau_+}{\tau_++h_n},\qquad
D_n=\frac{h_n}{(\tau_-+h_n)^2},\qquad
E_n=\frac{2h_n}{(\tau_-+h_n)^3}.
\]

y_{n-1} 是先前输入的凸组合。因此逐坐标取：

\[
C_n=\max\{|\min_{j<n}d_j-d_n|,|\max_{j<n}d_j-d_n|\}.
\]

从 T_1=M_1=0 开始递推：

\[
T_n=A_nT_{n-1}+D_nC_n,\qquad
M_n=A_nM_{n-1}+2D_nT_{n-1}+E_nC_n.
\]

在整个 I 上都有 |e_n|≤T_n、|r_n|≤M_n。证明是第三节导数递推、凸组合范围和三角不等式的归纳。代码中的参数采样只用于查错，区间结论来自解析递推，不依赖网格覆盖。

## 6. 实际有限编辑响应

令 τ'=τ+Δτ。候选从首事件 fresh seed 回放，不复用旧配置 checkpoint。Taylor 定理和两端量化误差给出：

\[
\left|[q_n(\tau')-q_n(\tau)]-e_n(\tau)\Delta\tau\right|
\le B_n(\tau')+B_n(\tau)+2+\tfrac12 M_n(\Delta\tau)^2.
\]

M_n 在连接 τ 与 τ' 的整个区间计算；首事件响应与半径均为零。这里证明的是输出的有限编辑界，不是量化程序导数或业务收益。

最终候选比较使用实际整数回放的目标值，不凭一阶提示接受编辑。结果保留三种现象：shadow 导数非零但实际 Q24 响应为零；同一目标下有改善和恶化候选；观测读出改善仍可被额外动作成本反转。

## 7. 动作、反馈与版本

ActionCredit 包含原输入前缀、原 Rust 配置摘要、scope、objective、body、runtime、clock epoch、run、writer epoch、动作序号与时刻。追加后续合法观察不改变旧信用或旧编辑比较。序列从1开始且连续，时钟严格递增。

compare_tau_edit 重算原信用并比较完整对象，检查反馈 subject、可用时刻及明确的最大延迟。generation、模型、输入、objective、clock epoch 或 writer epoch 变更均拒绝旧信用。配置摘要采用原 domain、两项32字节摘要与四个大端 u64 字段；Generation 的非零约束和 SHA-256 定义来自固定源码。

这些检查确保调用者提供的数值数据一致，不认证真实观察或权限。生产接线必须由原 owner 从已见证历史和输入 artifact 构造这些类型，并在准入时重读当前 lineage/fence。本参考不生成生产 receipt，也不调用 Sparse plasticity。

## 8. 下一工程接口

先为原 Temporal V2 owner 建立独立历史类型，回读实际配置与完整已提交输入前缀。只读 checkpoint 的 Q24 输出不足以重建候选 τ 的历史，不能从丢失信息的读出反推原输入。

其次在隔离的新候选配置下 fresh-seed 回放，分别记录固定输入误差、真实反馈和全部成本。上线选择须经过已有 Evaluation/Selection/NextUse，不能由 improves_observed_squared_error 直接触发。

HIA 应先实现实际 Q61 积分及边界，再为敏感度规定定点尺度和向外误差传播。Fraction 是数学 oracle，不是已实现的有界 HIA 后端。本目录 native/Rust/HIA 新执行为零。

若编辑上游驱动权重，还需真实驱动对参数的 Jacobian 与量化误差。τ 的一维信用不自动成为任意权重矩阵的信用，也不继承其他数值核的资格。
