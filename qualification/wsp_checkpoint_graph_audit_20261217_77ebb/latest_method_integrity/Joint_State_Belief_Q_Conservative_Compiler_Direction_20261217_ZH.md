# 状态、Belief 与 Q 联合编辑：保守曲率编译方向

日期：2026-12-17。状态：理论提案，未执行新的模型、solver、seed 或留出集；没有读取 Fresh128 结果。下面是可实现的充分条件，不是既有实验的结果，也不承诺一定可行。

## 1. 从完整控制目标定义安全动作

在固定的有限无环环境图中，对每套 law ℓ 使用父策略的后续价值：
\[
Q^\ell_0(s,a)=r^\ell(s,a)+\sum_{s'}P^\ell(s'|s,a)V^\ell_0(s').
\]
令
\[
S_s=\{a\in L_s:\ \forall\ell,\ Q^\ell_0(s,a)\ge V^\ell_0(s)\}.
\]
L_s 是合法动作集。同输入且相同合法 mask 的状态，使用其 S_s 交集。这样不会要求已经安全的多个动作互相打败，更不会为了复制旧动作而制造不必要的 Belief 符号冲突。

对每个设计状态预选一个 witness w_s∈S_s。对于 u∈L_s∖S_s，定义
\[
m_{wu}=\begin{cases}m>0,&u<w,\\0,&u>w.\end{cases}
\]
要求 score_w−score_u≥m_wu，即足以使原 first-max argmax 落在 S_s。实际获胜者可以是其他安全动作。这是固定严格余量的充分内近似；并非所有真实安全策略的精确刻画。

若所有状态的新实际动作都属于 S_s，逐层向后归纳得到 V_new^ℓ(s)≥V_0^ℓ(s)。该结论要求 reward、合法动作、transition law 和完整状态图均固定，只覆盖已验证的有限设计图。它不证明新世界、费用外目标、非线性 NDU 或生产部署安全。

## 2. 同时编辑 Q147 与 Belief49

先固定去 charge 后的 hidden，附加 bias 得 h_s∈R^49。三个 continuation 分数为 h_sᵀq_j，Belief logit 为 z_s=h_sᵀb。统一写六动作分数：
\[
f_a=A_a+\beta_a t(z),\qquad t(z)=\tanh(z/2),
\]
其中 A_0=A_4=A_5=0，A_j=h^\top q_j (j=1,2,3)，β=(0,0,0,0,−1,+1)。

原 Actor 实际用有 clip 的 sigmoid 后生成终端分数；以下恒等式按实数计算，并要求预声明信赖域满足 |z_0|+ρ<700，避开 logit clip 边界。浮点实现仍须独立重放。

令 d=hᵀΔb。由于
\[
t'(z)=\tfrac12(1-t^2),\qquad
t''(z)=-\tfrac12t(1-t^2),\qquad
\sup|t''|=\frac1{3\sqrt3},
\]
Taylor 余项满足
\[
|t(z_0+d)-t(z_0)-t'(z_0)d|
\le \frac{d^2}{6\sqrt3}
<\frac1{10}d^2.
\]
最后一个有理上界无需浮点平方根：100<108。

若 t_0 与 t'_0 以数值近似 \hat t,\hat g 存储，必须证明
|t_0−\hat t|≤ε_0、|t'_0−\hat g|≤ε_1。仅把 binary64 变成 Fraction 不会证明它等于真实超越函数值。对 |d|≤ρ，可取
\[
E(d)=ε_0+ρ ε_1+\tfrac1{10}d^2.
\]

统一安全比较为
\[
A_w-A_u+(\beta_w-\beta_u)(\hat t+\hat g d)
-|\beta_w-\beta_u|E(d)\ge m_{wu}. \tag{1}
\]
这是关于全部 196 个 head 参数的凸二次约束，配合最小编辑范数、原参数允许集合和信赖域可写成凸 QCQP/SOCP。

- Q 对 Q：β 差为 0，保持精确线性约束。
- continuation 对某终端，或终端对 continuation：余项系数为 1。
- 一端终端对相反终端：余项系数为 **2**，不能误用单份余项。
- STOP 与终端同样适用，合法 mask 决定是否生成该行。
- unsafe 为空时不生成约束，不能强迫 STOP 获胜或额外强迫 z=0。

这避免了“先选 Belief，再发现 Q147 无法补偿”的人工串联限制。不过固定 witness 仍是一种分支选择，式 (1) 不可行不等于整个 safe-set 并集不可行；信赖域大小也不能看到新留出结果后再调。

## 3. 延伸到状态层时的可证明交叉项

如果另行允许 W1 与 b1 变化，必须单独预注册更大的可写族，不能继续称同一个 196 维实验。charge 列为零仍作为硬约束；不添加未经证实必要的新特征。

对一个状态的隐藏预激活 a_j，设 δa_j=δW1_j x+δb1_j，固定盒界 |δa_j|≤ρ_a,j。隐藏 tanh 满足
\[
|\tanh(a_j+\delta a_j)-h_{0j}-(1-h_{0j}^2)\delta a_j|
\le \frac{2}{3\sqrt3}\delta a_j^2
<\frac25\delta a_j^2 .
\]
对任一第二层输出 vᵀh+bias，令 |δv_j|≤ρ_v,j。其精确变化的线性项为
\[
L=\delta v^\top h_0+
v_0^\top\operatorname{diag}(1-h_0^2)\delta a+\delta bias.
\]
利用 tanh 的 1-Lipschitz 性，未纳入 L 的余项绝对值可被固定常数包住：
\[
E_{\rm out}\le
\sum_j|v_{0j}|\frac25\rho_{a,j}^2
+\sum_j\rho_{v,j}\rho_{a,j}. \tag{2}
\]
第二项正是 head×hidden 的交叉影响，不能忽略。

Q 输出直接用 L_Q±E_Q。Belief 输出先用 |z−z_0−L_z|≤E_z；然后选择能界住**完整变化**的
ρ_z≥sup|L_z|+E_z，并保持 |z_0|+ρ_z<700。终端分数相对于 t_0+t'_0 L_z 的额外界为
\[
E_{\rm terminal}\le \tfrac12 E_z+\tfrac1{10}\rho_z^2,
\]
再加入中心值和斜率的向外误差。对 witness 下界、unsafe 上界按式 (1) 的 β 差组合即可得到线性/QP 内近似。所有 hidden、斜率、系数与信赖域常数也需区间计算；若仅用缓存浮点作为精确系数，所得证书的范围必须明确写成该数值代理。

## 4. 可执行研究顺序与判定边界

先只实现固定 hidden 的 196 维式 (1)，用现有 33 个设计世界构建固定矩阵和安全集合。比较既有分步 B→Q 与一次联合凸求解时，保留相同 head 范数上限、设计数据、目标及 witness 规则，记录不可行证书和总成本；不把优化器内部使用解析导数说成“没有任何优化”。

候选需先冻结完整 bytes，再检查精确约束/范数、原 Actor 实际 legal argmax、双 law 完整 DAG 价值。只有这些通过之后，才另行冻结新的独立检验。实际浮点重放是对已经发生的执行语义的必要检查，不会自动变成所有 F64 输入上的形式证明。

本提案没有计算候选，没有调任何已有 candidate；式 (1)–(2) 的曲率常数、终端系数 2、交叉项与 tie 方向已由团队内另一 Agent 独立纸面核对。该核对不构成 compiler 实现或新实验资格证据。
