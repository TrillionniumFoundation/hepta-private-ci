# 独立候选：先再注入再求解，及其精确平稳均值

本说明研究一个新的离散核，未更改现有 Rust kernel，也未更改正在运行的 VarPro pilot。现有 pilot 继续使用已经封存的原顺序：**先解 active killed step，后加 reset**。以下新性质只属于本文候选。

## 1. 原顺序及额外一个 tick

设 Q 是有限维不可约 killed column generator，底端吸收流率为 d0，顶端 reflecting；假设最终吸收概率为 1、平均吸收时间有限。取单位 reset 分布 r，h>0，R=(I-hQ)^(-1)，以及 L>=1 个 queue slots q0,...,q(L-1)。令

\[
c^T=h d_0e_0^TR,\qquad M=\mathbf1^T(-Q)^{-1}r.
\]

原核为

\[
p^+=Rp+r q_0,\quad q_j^+=q_{j+1}\ (j<L-1),
\quad q_{L-1}^+=c^Tp.
\]

固定 Q 的平稳每步事件质量记为 e。queue 各 slot 的质量都是 e。平稳 active 方程给出

\[
p=e\left[h^{-1}(-Q)^{-1}r+r\right],\qquad
1=e(M/h+L+1).
\]

因此原核每物理时间单位的平稳事件率为

\[
J_{\mathrm{post}}=\frac{e}{h}=\frac1{M+Lh+h}.
\]

这是原离散核的准确性质，不是浮点误差。增大浮点精度或增加训练步数不会消除该时间步偏差。

## 2. 新候选顺序

把即将释放的质量放入本步 killed solve 的 RHS：

\[
v=R(p+r q_0),\quad p^+=v,\quad
q_j^+=q_{j+1}\ (j<L-1),\quad
q_{L-1}^+=h d_0 v_0.
\]

必须同时重算 escape 为 h d0 v0，不能只把 reset 放入 RHS 而继续用旧 active-only escape。否则质量守恒会被破坏。

由 R>=0 和 `1^T R+c^T=1^T`，新 active+escape 对 p+r q0 的总质量恰等于 `1^T p+q0`；queue shift 保留其余质量。因此新扩展核非负、列随机，对任意 h>0 保持概率 simplex，并且线性求解工作仍为 O(G)。

## 3. 平稳率恰等于 1/(M+Lh)

新核平稳时，各 queue slot 仍为 e，active 方程变成

\[
p=R(p+r e),\quad (R^{-1}-I)p=r e,
\quad p=\frac e h(-Q)^{-1}r.
\]

归一化给出 `1=e(M/h+L)`，因此

\[
J_{\mathrm{pre}}=\frac1{M+Lh}.
\]

该恒等式对任意允许的 h、任意固定 Q 和单位 reset r 成立。它只匹配连续 killed chain 与标称 refractory 时间 Lh 的平稳平均事件率。它没有证明瞬态 first-passage 分布、频率响应、相位或记忆与连续模型完全一致。

## 4. 必须说明的 queue 时间语义

若将每一步产生的 escape 质量统一记在步末 t(n+1)，新候选会在 q0 所属步骤的步首将其释放进 active solve。一个新事件进入 q(L-1) 后，L-1 次 shift 即到 q0，因此其记账等待为 (L-1)h；随后 active killed resolvent 的首次事件均值是 M+h。两者恰好相加得到 M+Lh。

原核则在 q0 所属步骤的步末注入，所以记账等待为 Lh，再加 active resolvent 的 M+h，得到 M+Lh+h。新候选把最短重触发间隔从 (L+1)h 改为 Lh。

因此 **新的平稳均值正确，部分来自两个离散时间偏差的抵消**。它在有限 h 下改变了 queue/release 的瞬态语义，不是保持原精确确定延迟 Lh 的等价实现。若科学目标要求每条路径保留准确确定延迟，就需要连续 age transport 或直接的 renewal Volterra 算子，并对 first-passage 与 release 时刻进行正确积分。不能用平稳均值匹配取代这个任务。

L=1 尤其直观：一个事件在下一步步首即可释放进 solve，按步末记账的 refractory 等待为 0，而 active resolvent 平均多出的 h 补齐了标称 h。这是可检验的离散方案选择，不能描述成生物学 refractory 时间已精确实现。

## 5. 瞬态仍不是精确 semigroup

R_h 一般不等于 R_(h/2)^2。即使首次步骤尚未出现任何 reset，active 状态就已存在时间分割缺陷。新顺序不会消除该缺陷。固定物理 refractory 时间 d=Lh 做网格细化时，L 必须随 h 改变；比较共同物理时刻的 active 质量、累计事件和年龄分布，不能直接比较不同维度 queue 的同一数组下标。

本次 `reinjection.py` 使用精确 Fraction 检查：

1. 直接构造原、新完整转移矩阵，并验证非负性及全部列和。
2. 从完整矩阵的平稳线性方程独立求出概率向量；用另一条 mean-first-passage 方程求 M，分别核对两个率公式。
3. 固定 d=1/20，改变 h 与 L，核对原率偏差及新率均值匹配。
4. 在 26 active + 2 queue 的 native 尺寸上重复矩阵检查。
5. 对同一物理时间 h 比较一个整步和两个半步的 active 状态，保留非零瞬态缺陷。

这是精确实数参考核的检查；没有声称新 Rust 实现、FP32 误差包络或任务收益已完成。下面另列的有理数伴随核验仅验证候选参考算子的导数恒等式。正在运行的旧核 VarPro 结果不能被新候选的平稳性质修饰。

## 6. 可微实现接口

对新核，设输出伴随量为 g_p、g_queue。记 q=p+r q0，以及

\[
\lambda=R^T\left(g_p+h d_0 e_0 g_{q_{L-1}}\right).
\]

则 active 输入梯度为 lambda，释放 slot 的梯度为 `r^T lambda`，其余 queue 为移位后的伴随量。对于只通过 Q 和 d0 进入的标量参数 theta，

\[
\partial_\theta\mathcal L
=h\lambda^T(\partial_\theta Q)v
+h(\partial_\theta d_0)v_0g_{q_{L-1}}.
\]

若 reset 也可训练，再加 `q0 lambda^T (partial_theta r)`；若 h 可训练，也必须包含 h 的直接导数与 queue 定义变化。上述梯度使用一个转置三对角求解，不需要展开矩阵逆。它是候选参考算子的解析 VJP，尚未用新浮点实现作梯度核验。

固定 queue 长度 L、把 h 当作一个普通参数时，其局部导数为

\[
\partial_h\mathcal L=\lambda^TQv+d_0v_0g_{q_{L-1}}.
\]

这个导数会同时改变标称延迟 Lh，不能直接解释成保持物理 refractory 时间固定时的导数。后者涉及改变 age 离散或另建连续时间算子。

## 7. 独立有理数伴随检查

`reinjection_vjp.py` 用两条不同计算路径验证上述导数：

- 正向路径使用 Fraction 双数，从原始线性方程的 Gaussian elimination 自动传播方向导数；没有调用伴随公式。
- 反向路径使用解析 VJP，分别得到 active、queue、向上/向下速率、reset 与 h 的梯度。

在 3 active + 1 queue 和 4 active + 2 queue 上检查全部坐标方向，并检查联合方向与保持 reset 总和不变的切向方向；在 26 active + 2 queue 上再检查关键方向及联合方向。合计 42 个方向的标量导数全部以有理数精确相等，结果记录在 `REINJECTION_VJP_RESULTS.json`。这也检查了 down[0] 的两条影响：它既改变 Q，也直接改变本步 escape。遗漏后者会产生非零误差。

这些检查不依赖有限差分步长，没有证实 FP32 条件数、GPU backward、可训练反馈边界的全链路导数或训练质量，也没有触碰封存 pilot 的模型。
