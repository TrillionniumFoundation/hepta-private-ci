# V2：不改变原边界门槛的有界 Newton–CG 驻点精修

本文件是 V1 失败后的开发修复推导，不把同一 case03 的后续运行称为独立确认。V1 原源码 SHA256 为 `22c3bd99789fe503bb687e6a42cecd43c1cb499cef6b2be5d0867bd527ceca57`，原字节另存 `parent_v1/path_probability_floor.py`，不得覆盖。V1 的真实案例中，整条路径概率门已达到，但最终原坐标驻点残差没有通过；V2 必须保留这一失败记录。

## 1. 目标与可改变部分

原问题仍是固定隐藏特征和线性输出头上的凸问题：

\[
\min_U E(U)=\tfrac12\operatorname{tr}(U^T Q U),\qquad
PU=0,\qquad L(U)=\sum_i \operatorname{CE}_i(U)\le -\log(0.95).
\]

Q 为正定度量，所有目标行使用完整词表分母。写入集合 S 包含目标 token，但不包括整个词表。通过原 V1 的同一白化、保护零空间和目标行空间约化，得到 U=FV、A=HF、E=||V||²/2。数值秩及约化检查均不修改。

V2 只在每一次原 L-BFGS-B 内问题返回有限点后，增加固定预算的驻点精修。原 L-BFGS-B 的最大调用、最大迭代、gtol、ftol、最大乘子、括区间与二分预算保持原值。最终的概率、保护、能量一致性、范围一致性、原坐标驻点和对偶间隙门全部保持原表达式。原协议没有的正概率 buffer 不加入。

## 2. Hessian–vector 公式与强凸性

固定非负乘子 λ，内问题为

\[
F_\lambda(V)=\tfrac12\|V\|_F^2+\lambda L(V),\qquad
g(V)=V+\lambda A^T(p_S-Y_S).
\]

这里 p_S 是完整分母中的可写 token 概率，行和一般小于 1。不可将 p_S 重新归一化；也不可由已经减过 onehot 的梯度再加 onehot 恢复极小目标概率。实现直接从同一稳定 logits 与冻结 logsumexp 质量重新计算 p_S。

对任意方向 D，令 B=AD，则

\[
\mathcal H_V[D]
=D+\lambda A^T\{p_S\odot[B-\langle p_S,B\rangle_{row}]\}.
\]

每一行的概率 Hessian 是完整 softmax 协方差的主子矩阵
K_i=diag(p_i)-p_i p_i^T，故 K_i 半正定。完整协方差各行绝对值和最多 2p_j(1-p_j)≤1/2，因此其谱范数最多 1/2，主子矩阵也满足此界。由此，在精确实数算术下，

\[
I\preceq\mathcal H_V\preceq
\bigl(1+\tfrac12\lambda\|A\|_2^2\bigr)I.
\]

所以每个有限 λ 的内问题是 1 强凸，存在唯一驻点。Jacobi 对角预条件器的精确公式是

\[
M_{jk}=1+\lambda\sum_i A_{ij}^2p_{ik}(1-p_{ik})>0.
\]

实现不构建 (rq)×(rq) Hessian，不加 jitter，不截断其特征值。非正或非有限曲率直接使这次精修停止，仍由原最终门判定整个求解结果。

## 3. 为什么改用驻点残差 merit

有限精度下，Fλ 的函数值可能先停止变化，而 g 仍大于要求；仅要求更小 ftol 不能保证获得可分辨的函数值下降。精修使用

\[
M(V)=\tfrac12\|g(V)\|_F^2
\]

作为步长搜索 merit，但不把 M 换成原优化目标，也不改最终可行性和最优性要求。

PCG 近似解 H d=−g。必须重新计算实际、未预条件的残差 r=Hd+g，并要求

\[
\|r\|_2\le\eta\|g\|_2,\quad
\eta=\min\{0.25,\sqrt{\|g\|_2/\max(1,\|V\|_F)}\}<1.
\]

递推残差只作为停止提示。方向还必须通过实际导数检查 \(\langle g,Hd\rangle<0\)。精确算术中残差条件给出

\[
\langle g,Hd\rangle
=-\|g\|^2+\langle g,r\rangle
\le -(1-\eta)\|g\|^2<0.
\]

因此非零 g 时该方向对 M 下降。仅有预条件残差小不够；−M⁻¹g 也不能一般地替代这一导数门。V2 没有未经此门的 fallback 方向。

对 α=1,1/2,1/4,…，要求

\[
M(V+\alpha d)\le M(V)+c_1\alpha\langle g,Hd\rangle,\quad c_1=10^{-4}.
\]

代码两边除以 ||g||²/2，直接比较范数比的平方，减少平方极大或极小数带来的问题。真实导数为负且 M 光滑时，精确算术下足够小的正步长能通过 Armijo。预算最多试 24 次；超限就保留最后一个已通过 merit 门的点，不把未通过的试点作为输出，不宣称不可行。

精修复用原标量数值 `inner_gtol=1e-10`，但新增停止规则为 L2 相对形式 ||g||≤inner_gtol·max(1,||V||)，不同于 SciPy 原绝对无穷范数 gtol；原 SciPy 参数和最终驻点门不变。最多 8 次 Newton 步、每步最多 min(128,rq) 次 PCG。有限预算和普通 F64 不保证每个问题都达到目标；报告明确记录是否达到。若内部 F64 的 logsumexp 丧失概率单纯形资格，直接给数值拒绝记录并保留最后有效点；不把概率重新归一化来掩盖误差。

## 4. 三种驻点量必须分开

1. 精修量：约化坐标 g=V+λAᵀ(p−Y)。
2. 原 V1 内层下界诊断量：在完整数值保护零空间 N 上的 grouped 梯度，包含目标行空间之外的表示误差。
3. 原 V1 最终门：从原 H、Z、Q 和完整词表独立重建，计算 NᵀC⁻¹(QU+λHᵀD)。

约化梯度很小不保证后两者都小；V2 记录三者，但不会用第一项替换后两项。另调用原 `original_space_dual.py`，在原完整输出头坐标求等式乘子诊断，不依赖数值 N 或目标行空间秩。该模块的 `ordinary_F64_diagnostics_only` 与未机器证明的可行性/下界标志保持原样。独立原空间计算不能被缩小到只重放约化空间。

`retain_candidate=True` 只额外保存已进入最终门的有限 U、V；最终门失败时函数仍返回 None，记录 accepted=false。这样失败候选也能接受独立原空间审查。不会安装模型，也不会把保存行为算成通过。

## 5. 预算、复杂度与计数

设 n 为目标行数、r 为约化特征数、q 为可写词表数。一项 HVP 需要 AD、逐行概率协方差作用和 Aᵀ乘法，算术量 O(nrq)，辅助存储 O(nq+rq+nr)。Jacobi 构建 O(nrq)。不存储密集 Hessian。

设 I≤41+60=101 为内问题数，S=8、K=128、B=24。每次内问题精修最多：

- HVP：S·(min(K,rq)+1)，最后的 +1 是方向准入前重新算 Hd。
- grouped 梯度：1+S·B，含开始的梯度，所有失败试点也计数。
- 概率重算、Jacobi：各最多 S。
- accepted Newton 步≤attempted Newton 步≤S，PCG attempted iterations≤S·min(K,rq)；每步还记录 completed iterations。HVP 异常前的尝试和进度保留。

采用不依赖未知 r、q 的保守全局上界：新增 HVP≤104232，新增 grouped 梯度≤19493。原 L-BFGS 梯度≤404000；再加原每内问题诊断 101，总 grouped 梯度≤423594。初始及最终完整词表梯度、下界诊断另外保留原计数。底层 BLAS 浮点操作数不声称已仪表化。

V2 的计数恒等式是 `grouped = lbfgs_objective_gradient + inner_solves + refinement_grouped`。新增的 refinement 计数是 total grouped 中的子集，不应再相加当成双倍总成本。完整 callback 迭代、SciPy 返回统计、预算中断和网络前向/反传零次声明保留原语义。

## 6. 验证范围与尚未闭合的目标

原 V1 7 项测试保存原字节并在 V1 上运行；V2 回归保留同一数学夹具，仅将两处 V1 专用的计数断言更新为新增精修后的恒等式。原 5 项独立原空间检查保存原字节。新增合成检查包含：HVP 对独立 dense Kronecker Hessian 与完整词表差分；完整分母及极小目标概率；目标函数 F64 完全不变而驻点改善；PCG 预算、非正曲率与递推残差误导；步长搜索/试点评估失败；失败候选原空间复核；所有原门和默认值的 AST 等同性。

本版本只改善固定特征凸子问题的数值实现。它不证明从一个 input/output 唯一反推完整大模型权重，不消除 Transformer 特征提取成本，不是全参数训练反传的替代证据，也不建立去中心化多轮训练的全局收敛或成本优势。开发期间不读取真实案例矩阵；在源码、协议、测试及独立审阅冻结后，同一 case03 至多按单独协议运行一次开发复核。结果无论通过与否都保留，不调参重试。
