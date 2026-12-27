# 固定参数射线上的真实 CE 约束求解与矩阵曲率 gap

日期：2026-12-19（America/New_York）。本目录接续已有 `cell_ce_reference` 的完整词表 CE 和 `preservation_interval.py` 的保持区间，补上**预投影后的标量求解、约束端点停止量，以及多维保持约束的矩阵曲率 gap**。不可写词表的 logsumexp 合并是已有实现，不计为本轮新增。

本文是已有固定特征子问题的数学与数值扩展，使用标准凸分析和弱对偶；不主张这些通用工具的优先权。它提供可实现的 PFT 候选选择环节：给定边界逆动作或其他来源的参数方向，直接优化该方向上的真实 CE，并保留预先定义的保持约束。实现不重新加载模型、不改变训练/选择/留出数据身份，也不把缓存求解写成全模型训练或物理多节点性能。

## 1. 冻结的问题与仿射基点

固定父模型完整词表 logits `z_i ∈ R^V`、隐藏特征 `h_i ∈ R^d`、目标 token `y_i`、保护特征矩阵 `P ∈ R^{M×d}`、有序可写列 `S`（大小 `c`）。参数修正 `Δ ∈ R^{d×c}` 只作用于这些列。令 `Embed_S` 将可写列嵌入完整词表，目标为

\[
F(\Delta)=\frac1N\sum_{i=1}^N\left[
\operatorname{LSE}(z_i+\operatorname{Embed}_S(h_i\Delta))
-z_{i,y_i}-(\operatorname{Embed}_S(h_i\Delta))_{y_i}
\right]
+\frac\beta{2M}\|P\Delta\|_F^2+\frac\lambda2\|\Delta\|_F^2.
\]

要求 `N>0`、`λ>0`、`β≥0`。`β>0` 时要求 `M>0`；`β=0` 时保护项定义为零，允许 `M=0`。类别外的目标仍使用自己的父 logit，不能把它替换成可写集合中的目标。

记

\[
Q=\lambda I_d+\frac\beta M P^\top P\succ0.
\]

在 `β=0` 时第二项省略。于是正则与保护成本为 `tr(ΔᵀQΔ)/2`。

固定仿射射线

\[
\Delta(\alpha)=E+\alpha D,\qquad \alpha\in[a,b],
\]

其中 `a,b` 有限、`a≤b`。默认 `E=0`。如果 PFT 方向是在 mean-optimizer proposal 处生成，`E` 应记录该 proposal 相对父模型的增量；方向的生成基点和保持约束的父模型基点不能混用。

## 2. 完整词表的准确压缩与一次投影

对每一行，把所有不可写类别合成

\[
c_i=\operatorname{LSE}(z_{i,j}:j\notin S).
\]

无不可写类别时 `c_i=-∞`。固定的 `c_i` 加上可写类别 logits，给出与完整词表相同的分母。此等价是代数上的准确等价；实际保存的 `c_i` 仍有其数值来源和精度。

只需预计算一次

\[
A_i=z_{i,S}+h_iE,\quad v_i=h_iD,\quad PE,\quad PD.
\]

之后第 `α` 次评价仅使用 `A_i+αv_i`、`c_i` 和对应目标项。`RayCell` 不保留原始完整 logits 或隐藏矩阵。`from_compressed` 直接接收已有 `class_logits / rest_logsumexp / own_logits` 等价数组；调用者必须绑定其样本、父模型、词表与来源。函数能检查 shape、目标列及有限性，不能由一个 logsumexp 反证省略的所有 logits 的来源。

实现先减去一个共同的行偏移，避免父 logits 含巨大共同常数时丢失小的 CE。softmax 二阶项使用中心方差，避免用两个接近的二次量相减。

## 3. 实际 CE 的一维导数、曲率和有限步求解

记 `φ(α)=F(E+αD)`，将 `v_i` 扩展为完整词表方向 `\bar v_i`，其中不可写类别方向为零。令 `p_i(α)` 为实际完整词表 softmax 概率，则

\[
\phi'(\alpha)=\frac1N\sum_i
\big[\langle p_i(\alpha),\bar v_i\rangle-\bar v_{i,y_i}\big]
+\operatorname{tr}\big(D^\top Q(E+\alpha D)\big),
\]

\[
\phi''(\alpha)=\kappa+\frac1N\sum_i
\operatorname{Var}_{p_i(\alpha)}(\bar v_i),\qquad
\kappa=\operatorname{tr}(D^\top QD).
\]

因此若 `D≠0`，则 `κ>0`，并有全域曲率界

\[
\kappa\le\phi''(\alpha)\le
L:=\kappa+\frac1{4N}\sum_i
\big(\max_j\bar v_{i,j}-\min_j\bar v_{i,j}\big)^2.
\]

上界来自有界随机变量的方差极差界。若全部类别均可写，不必额外加入不存在的零方向；只有一个类别时 CE 方差为零。

连续性及紧区间保证极小值存在，`D≠0` 时强凸性保证该区间中的极小点唯一。若 `a=b`，唯一可行点直接返回。若 `D=0`，目标恒定，所有可行点都是最优点；实现返回一个确定性代表，并明确标记 `constant_ray`，不声称唯一性。

在精确算术下：

- `φ'(a)≥0` 时最优点为 `a`。
- `φ'(b)≤0` 时最优点为 `b`。
- 否则唯一根在内部，严格递增的导数可以二分。

经过 `t` 次精确二分，根括界宽度为 `(b-a)/2^t`。中点到根至多为宽度的一半，且中点目标 gap 至多 `L(b-a)²/(8·4^t)`。这给出给定一维目标精度的有限迭代上界。每次评价避免重新执行 `H@D`，也不构造 `d×c` 的 CE 梯度/HVP。

代码的导数、区间端点和停止量用普通浮点运算，`numerical_converged` 是数值停止状态。`iteration_limit` 和 `floating_point_stagnation` 不返回收敛。可靠导数区间如果包含零，不能任意选一个符号更新严格括界；当前主求解器没有实现区间算术版本。

## 4. 约束端点正确的全局 gap

对任意可行 `α`，令 `d=φ'(α)`、

\[
s=\operatorname{clip}(\alpha-d/\kappa,a,b)-\alpha.
\]

强凸下模型给出

\[
0\le\phi(\alpha)-\phi^*\le
G_\alpha(d):=-ds-\frac\kappa2s^2.
\]

**证明。** 对所有 `t∈[a,b]`，
`φ(t)≥φ(α)+d(t-α)+κ(t-α)²/2`。右侧二次式在区间上的极小点正是 `α+s`；取下确界并移项即得。

这个量在 `α=a,d≥0` 或 `α=b,d≤0` 时等于零。裸梯度范数一般不会在约束最优端点消失，不能据此让已满足 KKT 的端点继续迭代。

如果另有可靠导数区间 `d∈[d_-,d_+]`，则

\[
\phi(\alpha)-\phi^*\le
\max\{G_\alpha(d_-),G_\alpha(d_+)\}.
\]

原因是 `G_α(d)` 是一族关于 `d` 的仿射函数的上确界，因而为凸函数。两个端点必须各自重算截断步 `s`。`interval_gap_with_derivative_uncertainty` 实现这个包络，但不自动生成可靠的导数区间，也不把普通浮点求值升级为严格包围。

## 5. 保持约束与分片聚合

对保护行的原父 winner `k`，父 margin `m_j=z_k-z_j`，固定域上的 logit 误差预算 `ε` 与正 margin `τ` 给出

\[
\alpha h(D_j-D_k)\le
m_j-2\epsilon-\tau-h(E_j-E_k).
\]

所有类别、所有保护行和用户给定区间共同交成一个闭区间或空集。`E=0` 时可直接使用已有 `preservation_interval.py` 的方向接口。`E≠0` 时须保留原 winner 并扣除偏置项，不能把更新后的 logits 当新父 logits 后重选 winner。

各 owner 的可行区间 `[a_s,b_s]` 合并为

\[
a=\max_s a_s,\qquad b=\min_s b_s.
\]

若 `a>b`，问题不可行，不能把负预算裁为零或人为回退到某个被排除的端点。CE 优化使用同一射线和同一约束集合。

各数据 owner 返回未归一化的 CE 值、一阶和二阶三个标量，以及对应保护二次项的三个标量与两个样本计数。协调者按全局 `N,M` 归一化，并添加**一次** ridge。owner 不必具有相同样本数，也允许零行 owner。平均局部最优 `α` 一般不等于全局最优 `α`；应合并同一个 `α` 处的导数再求根。

由此，一轮标量目标评价的数值载荷可为六个 float64 与两个计数，不需要传回 `d×c` 的完整梯度/HVP。该计数不包括身份、序列化、通信、初次方向/缓存分发及失败重试。当前 `RayObjective` 是单进程逻辑 owner 参考，单靠它不能宣称物理去中心化已部署或端到端更快。

## 6. 多维线性保持约束的矩阵曲率 gap

在完整可写矩阵上，令 `x=vec_col(Δ)`，`H_Q=I_c⊗Q`，保持约束 `Ax≤b`。对任意可行 `x` 和任意 `ν≥0`，定义

\[
r=\nabla F(x)+A^\top\nu,\qquad s=b-Ax.
\]

则

\[
F(x)-F^*\le\frac12 r^\top H_Q^{-1}r+\nu^\top s.
\]

**证明。** `F` 的 Hessian 至少为 `H_Q`，故拉格朗日函数
`L(z,ν)=F(z)+νᵀ(Az-b)` 在 `x` 处的二次下模型极小值为
`F(x)-νᵀs-rᵀH_Q^{-1}r/2`。弱对偶给出该值不超过 `F*`。不需要 Slater 条件，也不要求可行域具有非空内部。

如果将 `r` 按列恢复为 `R∈R^{d×c}`，二次项为

\[
\frac12\operatorname{tr}(R^\top Q^{-1}R).
\]

所以只需求解 `d×d` 的 `Q`，不形成 `dc×dc` 大矩阵。`constrained_matrix_gap` 用 Cholesky whitening 计算该量；对于旧实验的 `d=128,c=846`，结构无需改变。行优先 vectorization 必须相应改为 `Q⊗I_c`，不可混用。

无约束或 `ν=0` 时，这给出矩阵形式的梯度 gap；一般强于只使用 `λI` 的 `||g||²/(2λ)`。有活动保持约束时，应把乘子与互补松弛同时计入，不能把约束点的非零裸梯度误作失败。

### 6.1 显式 Fenchel 对偶解释

令完整 logits 为 `z_i(x)=z_i^0+B_ix`，`p_i` 为任何完整词表概率，定义

\[
a(p)=\frac1N\sum_i B_i^\top(p_i-e_{y_i}),
\]

\[
k(p)=\frac1N\sum_i\left[(p_i-e_{y_i})^\top z_i^0-\sum_jp_{ij}\log p_{ij}\right].
\]

一个可行对偶值为

\[
\mathcal D(p,\nu)=k(p)-\nu^\top b
-\frac12(a(p)+A^\top\nu)^\top H_Q^{-1}(a(p)+A^\top\nu).
\]

取 `p_i=softmax(z_i(x))`，有准确恒等式

\[
F(x)-\mathcal D(p(x),\nu)
=\frac12r^\top H_Q^{-1}r+\nu^\top s.
\]

右侧是指定概率和乘子的联合对偶 gap；通常不是实际 `F(x)-F*`，也不等于仅固定 `ν` 后的精确拉格朗日 gap。独立测试直接从完整 logits、熵与二次最小点计算这个对偶值，再与实现比较。

## 7. 数值与安装边界

数学上界要求真实的梯度、共同目标、可行 slack 和有效曲率。接口拒绝 complex、非有限数、负 slack/乘子、非对称或无法 Cholesky 分解的 `Q`。调用者传入 `Aᵀν` 时须保证它与 slack、向量化顺序和同一安装点一致。普通浮点 Cholesky、导数与 slack 不构成严格误差包围。

实际参数安装仍需独立读回。当前已检查的 `natural_runtime.ParentIdentity.install` 先在 float64 做 `W0+Δ`，再转换为 float32；不能套用一个“先把 Δ 转 float32、再做 float32 加法”的不同程序。

在明确的最近舍入与渐进下溢模型、无溢出的条件下，若 `δ` 视作给定的 binary64 值，`t=RN64(W0+δ)`、`Wnew=RN32(t)`，记 `u64=2^-53,u32=2^-24,η64=2^-1075,η32=2^-150`，则

\[
|W_{new}-(W_0+\delta)|\le
[u_{32}+(1+u_{32})u_{64}]|W_0+\delta|
+(1+u_{32})\eta_{64}+\eta_{32}.
\]

该式逐坐标来自连续两次舍入误差的三角不等式。若 `δ` 自身通过 `RN64(αD)` 生成，还需计入该乘法；不能省略。此理论说明没有在本模块中实现严格向上求值，也没有覆盖隐藏特征改变、实际 GEMM、TF32/FTZ/DAZ 或未来完整模型前向。有效保持预算须覆盖所选择的整个更新域。

## 8. 运行与验证范围

在本目录执行：

```sh
python3 -m unittest discover -v
```

`test_ce_ray.py` 使用独立完整词表 dense oracle 与解析 logistic/二次问题，覆盖仿射基点、目标不可写、压缩缓存、不等行分片、空 owner、正则计数、全部类别可写、活动端点、零方向、终止状态与共同 logits 平移。

`test_curvature_gap.py` 由独立审阅者编写，以显式完整词表 Fenchel 对偶评价、活动约束与输入反例检查多维 gap。`INDEPENDENT_MATH_REVIEW_ZH.md` 保留数学核对的范围和限制。真实缓存的执行身份、时间、原始数据摘要和结果应由单独 runner 记录，不能由本说明中的测试替代。

### 外部背景与归因

- Li, Chen, Tai and E, *Maximum Principle Based Algorithms for Deep Learning*, JMLR 18(165), 2018：[正式论文](https://jmlr.org/papers/v18/17-653.html)。支持把训练写成最优控制并由必要条件构造算法；不提供未知权重的无条件唯一逆解。
- Li and Hao, *An Optimal Control Approach to Deep Learning and Applications to Discrete-Weight Neural Networks*, ICML 2018：[正式论文](https://proceedings.mlr.press/v80/li18b.html)。本目录的凸 CE 子问题与其中一般最优控制表述的范围不同。
- Boyd and Vandenberghe, *Convex Optimization*, Cambridge University Press, 2004：[作者开放版本](https://web.stanford.edu/~boyd/cvxbook/)，尤其凸函数、共轭与弱对偶。本文第4、6节是这些标准工具在已有固定特征目标上的具体推导。
