# 多模态输入到完整初始概率场：推导、接线与检验

## 1. 现有源码中的输入维数

固定版本 7fe55e7b930a38ed7f6db42b777b478fa428fa31 的 natural400_input.py 接受每行四组 768 维特征与四个 missing 比例。四个 stem 先产生16维，再与 missing 拼为20维，fusion 输出5维 x。qvi_batch.initial_state 以 x 和每 cell 的8×6 adapter 决定8个初始边界，再由实际 B3 deposition 决定 active40 质量，age8 与 escape1 初值为零。

固定参数与观测 mask 后，连续输入到初值是 I(f(z))，其中 z∈R3076、f(z)∈R5。因此链式法则给出
$$
\operatorname{rank}D_z s_0
\le \operatorname{rank}D_z f\le5.
$$
natural400_core.py 中 actor 使用边界8、x5与两个固定时钟量，创新 kernel 也使用这15维；每条物理边使用 x 加固定偏移。归纳每个离散节点可知，树内连续状态、head输出、actor与创新概率均经 x 因子化，固定路径上的相应输入 Jacobian 也至多秩5。

这条结论描述固定参数的输入映射。参数 Jacobian、可见原字复制、argmax/round/序列化与变化的观测 mask 不在该结论之内。它也不单独证明现有自然数据负结果的成因。此前修复8边界 readout 的成果与此处输入限制分别成立。

源码依据：
- [输入桥](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7fe55e7b930a38ed7f6db42b777b478fa428fa31/experiments/multimodal_output_portfolio/native_c0_integration_20261226/source/legacy/natural400_input.py)
- [初始化与物理递推](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7fe55e7b930a38ed7f6db42b777b478fa428fa31/experiments/multimodal_output_portfolio/native_c0_integration_20261226/source/legacy/qvi_batch.py)
- [实际树](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7fe55e7b930a38ed7f6db42b777b478fa428fa31/experiments/multimodal_output_portfolio/native_c0_integration_20261226/source/legacy/natural400_core.py)

## 2. 边界与概率质量的联合初始化

每个 cell 的状态包含边界1、active40、age8、escape1，共50个坐标；49个质量坐标之和为1，局部自由度49。八个 cell 的完整状态具有392个局部自由度。

令旧 affine 为 r_j^0，增加从原始 z 而来的两个仿射通道：
$$
a_j=U_jz+d_j,\qquad v_j=V_jz+c_j\in\mathbb R^{49}.
$$
每个 cell 使用一个独立参数 λ_j∈[0,1]：
$$
r_j=r_j^0+\lambda_j a_j,\quad
b_j=L+S\,\sigma(r_j),\quad
P_j=\operatorname{softmax}(v_j),
$$
$$
q_j^0(b_j)=(D(b_j),0_8,0),\qquad
q_j=(1-\lambda_j)q_j^0(b_j)+\lambda_j P_j.
$$
D 与 D' 直接使用现有 B3 实现，包含边界方向的负号与归一化微分。这个 λ 控制初始表示，与后续输出组合、动作策略、风险权重或计算份额均为不同参数。

在实数运算下，有限 logits 使 P 为严格正的归一化质量；q 非负且和为1。λ>0 一般为 age 与 escape 分配正质量，故该 profile 明确表示 warm initial law。它是对潜在已历时状态的先验；若任务要求绝对 cold start，必须采用 λ=0 或另给历史一致性条件。

实现检查有限词、质量、原边界与B3支持域、softmax严格正性，不静默 clip 或重归一化质量。F64 的极端饱和或下溢不被实数证明掩盖。

## 3. 可表示性与局部秩的精确结论

当 λ=1 且 a、v 可以自由选择时，对任意 b∈(L,L+S) 和严格正概率向量 q，有
$$
a=\operatorname{logit}((b-L)/S)-r^0,\qquad
v=\log q+\text{共同常数}.
$$
因此这个坐标化可覆盖开边界区间与 simplex 内部。固定有限权重盒、有限网络或共享参数不会自动继承全域覆盖；本实现使用有限权重盒 [-4,4]。

此外，有限权重盒内仍能构造局部秩392的输入映射。取旧 adapter=0、r^0=0，四个单位 embedding 都以最后一维为1。第一模态前392个坐标是单位球切空间的独立局部坐标。每 cell 的 U 选取其中一个坐标，V 的前48行选取另外48个互异坐标，第49行零。所有选取系数为1，bias为0。固定各 λ_j>0，构造点满足 b=L+S/2、P=1/49。

以每 cell 的边界与前48个质量坐标作为输出局部坐标，其 Jacobian 是块下三角矩阵。边界对其独立输入的导数为 λ_j S/4；质量对48个独立 logits 的主块为
$$
\lambda_j J_{48},\qquad
J_{48}=\frac1{49}I_{48}-\frac1{49^2}\mathbf1\mathbf1^\top.
$$
J 的特征值为 1/49（重数47）与1/2401（重数1），故
$$
\det J_{48}=49^{-49},\qquad
\det M_j=(S/4)\lambda_j^{49}49^{-49}>0.
$$
8个 cell 使用互异输入坐标，总 minor 非零，局部秩为392，达到状态流形的维数上限。单位向量补全坐标的导数在构造点为0，所以单位范数约束不破坏该 minor。

当 λ→0，相关奇异值趋向0。满秩并不意味着良好条件数或训练快速；该退化解释了为什么训练时需要明确的 λ 初值/续进策略，而固定 λ=0 应作为严格兼容基线。

## 4. 完整反向公式

令上游完整状态 cotangent 为 bar_b 与 bar_q。定义
$$
\beta_j=\bar b_j+(1-\lambda_j)
 \langle\bar q_{j,\mathrm{active}},D'(b_j)\rangle,\qquad
\bar r_j=S\sigma'(r_j)\beta_j .
$$
则
$$
\bar a_j=\lambda_j\bar r_j,\qquad
\bar v_j=\lambda_jP_j\odot
 \left(\bar q_j-\langle\bar q_j,P_j\rangle\mathbf1\right),
$$
$$
\boxed{\bar\lambda_j=\langle\bar q_j,P_j-q_j^0\rangle+\bar r_j a_j.}
$$
第二项来自 λ 对边界的影响，省略会产生错误梯度。逐 cell 的 λ 共享于 batch 各行，所以最终只沿 batch 求和。mass-logit 梯度沿49维求和为0。

仿射参数与直接输入梯度为
$$
\bar U_j=\bar a_j z^\top,\quad \bar d_j=\bar a_j,\quad
\bar V_j=\bar v_j z^\top,\quad\bar c_j=\bar v_j,
$$
$$
\bar z_{\rm direct}=\sum_jU_j^\top\bar a_j+
                   \sum_jV_j^\top\bar v_j.
$$
旧 affine 仍接收 bar_r：body[68:76] 沿行求和，adapter 梯度为 bar_r^T x 与偏置和，x 的 cotangent 加上 adapter_w^T bar_r。

证明直接对 dr=dr^0+λda+a dλ、db=Sσ'(r)dr 与
dq=(1-λ)D'(b)db+λ(diag(P)-PP^T)dv+(P-q^0)dλ
作内积并收集系数即可。所有共同上游变量的贡献应相加。

## 5. 在真实物理反向中的位置

全部20条边的现有 reverse 先汇总根 carry。新的 initial_field_adjoint 在根调用 initial_field.pullback 一次，取代旧 q.initial_pullback。之后将实际每 tick held-input 的 xbar 与新旧 affine 的 encoded bar 相加，对旧 input bridge 调用一次 pullback，再加上直接 embedding/missing bars。

新增 owner 有5个参数块，expanded core 的 owner、tree、initial tape identity 都包含它；完整参数块数从17扩为22。若 old helper 与新 helper 同时调用，会重复计算 deposition，并使用错误的旧 sigmoid 点。本实现保留唯一根调用。

有两个明确端点合同：
- legacy_exact：固定 λ=0，前向和旧参数反向直接调用原实现，新增参数与直接输入 bars 为0；
- trainable_mixture：λ=0 的状态字与旧实现相同，同时保留由 a/P 决定的单侧 λ 导数。λ=1 使用向区间内的单侧方向。

missing bar 仅是连续数学敏感性，不允许改变真实观测 mask 或 targets 释放时序。foundation encoder 在本包仍冻结；如将来需要 encoder 训练，须另接模型 autograd、归一化/池化反向与实际显存预算。

## 6. 计算成本与已冻结检验

新增参数为
$$
8(3076+1)+8\cdot49(3076+1)+8=1,230,808,
$$
F64 参数字占9,846,464字节。每样本两个 dense affine 含1,230,400个乘加，不包含softmax、校验、拷贝、反向或旧模型。以上为算术计数，未将乘加数量当作墙钟速度。

initial_field_core 保留旧时钟特征用于隔离数值接线，但 work() 明确拒绝使用旧费用；新增工作尚须实测标定，才能进行相同预算的质量比较。源码发布或局部导数通过不会自动成为最优组合收益结论。

首个固定数值检验使用两行合法合成特征，分别检查10组局部方向、联合方向、λ两端单侧导数、边界 λ 项遗漏诊断、完整16 tick 物理链与 input bridge 复合链。原始输入、方向、梯度和状态保存为 NPZ 并逐数组读回。它关闭的是新算子的导数/接线数值风险；真实训练原件、21节点树、native C0、自然数据质量与成本比较另列实际证据，绝不由这个小实验代替。

八个 cell 的边际初始 law 也不自动构成多模态 target 的完整联合 belief。全局递归 NDU 的因果 law、统一风险度量、输出联合性、约束预算和共享模型优化仍须按已有完整调用链处理。
