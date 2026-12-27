# 输出头风险与 NLL：有限改动恒等式及 AQ fresh8 事后诊断

**状态：获知已完成评估结果后的数学解释与诊断。本文不是新候选、盲审或新科学运行。候选参数、原六门、阈值和已暴露任务均保持原样。本文未重新调用模型或访问原 validation。**

## 1. 结论与适用范围

有限输出头改动对交叉熵的影响，可以精确分成两个部分：

\[
\boxed{\Delta {\rm CE}_y=(p-e_y)^\top\delta+D_{\rm KL}(p\Vert q).}
\tag{1}
\]

第一项包含真实标签方向，能够为正或负；第二项总非负。控制 logit 扰动平方范数可以控制 KL 的上界，但不能决定标签方向项的符号，也不能单独保证 NLL 不增加。以下证明适用于任意有限实数 logits，不使用“小扰动近似”。

本次结果符合这一结构：原缓存上的加权 AQ logit 风险相对 AE 下降约 49.48%；新 fresh8 面板上的实际 native logit 风险只下降约 5.70%。AQ 的平均标签方向项比 AE 小，但仍为正，而且 KL 略增。最终 AQ 的平均 ΔNLL 和最差两任务平均 ΔNLL 均为正，原六门中的这两门继续失败，primary_success=false。[E1，C1]

这里讨论固定 backbone、固定 teacher-forced hidden 的输出头改动。它不自动覆盖更新 backbone、自由生成导致上下文分布改变、未知测试标签，或所有参数场的全局恢复。

## 2. 有限改动的精确交叉熵分解

设词表大小为 \(V\)，原 logits 为 \(z\in\mathbb R^V\)，改动为 \(\delta\in\mathbb R^V\)，并定义

\[
A(z)=\log\sum_{i=1}^V e^{z_i},\qquad
p_i=e^{z_i-A(z)},\qquad
q_i=e^{z_i+\delta_i-A(z+\delta)}.
\]

真实类别为 \(y\)，\(e_y\) 为该类别的单位向量；采用自然对数，因此 CE/NLL 的单位为 nat。所有有限 logits 对应正概率，以下 KL 有限。

**命题 1。** 式 (1) 对任意有限 \(z,\delta\) 精确成立。

**证明。** 交叉熵之差为

\[
\Delta {\rm CE}_y
=-\log q_y+\log p_y
=A(z+\delta)-A(z)-\delta_y.
\tag{2}
\]

另一方面，

\[
\begin{aligned}
D_{\rm KL}(p\Vert q)
&=\sum_i p_i\log\frac{p_i}{q_i}\\
&=\sum_i p_i[-\delta_i+A(z+\delta)-A(z)]\\
&=A(z+\delta)-A(z)-p^\top\delta.
\end{aligned}
\tag{3}
\]

把式 (3) 代入式 (2)，即得式 (1)。证毕。

这不是把 KL 当作无穷小二阶项：KL 在有限改动下就是精确余项。对任意有限任务面板按固定权重平均，仍有

\[
\overline{\Delta {\rm CE}}
=\overline{(p-e_y)^\top\delta}+\overline{D_{\rm KL}(p\Vert q)}.
\tag{4}
\]

因此，平均 NLL 不增加的充要条件是

\[
\overline{(p-e_y)^\top\delta}
\le -\overline{D_{\rm KL}(p\Vert q)}.
\tag{5}
\]

单独证明 KL 很小，或只证明扰动很小，并未证明式 (5)。

### 一个完全解析的符号反例

取二分类 \(z=(0,0)\)、真实标签 \(y=1\)、\(a>0\)，并比较

\[
\delta_+=(a,-a),\qquad \delta_-=(-a,a).
\]

两种改动的平方范数都是 \(2a^2\)，KL 都是 \(\log\cosh a\)，但

\[
\Delta {\rm CE}_y(\delta_+)=-a+\log\cosh a<0,\qquad
\Delta {\rm CE}_y(\delta_-)=a+\log\cosh a>0.
\tag{6}
\]

相同的 logit 风险与 KL 可以对应相反的标签损失方向。令 \(a\) 任意小，第二种改动仍使 NLL 增加。这是解析反例，不是额外模型实验。

## 3. Softmax Hessian 的全局谱界与 KL 上界

有

\[
\nabla A(z)=p,\qquad
H(z)=\nabla^2 A(z)=\operatorname{diag}(p)-pp^\top.
\tag{7}
\]

**命题 2。**

\[
0\preceq H(z)\preceq \frac12 I,\qquad H(z)\mathbf1=0.
\tag{8}
\]

**证明。** 对任意 \(v\in\mathbb R^V\)，

\[
v^\top H(z)v
=\sum_{i<j}p_ip_j(v_i-v_j)^2\ge0.
\]

又由 \((v_i-v_j)^2\le2(v_i^2+v_j^2)\)，

\[
v^\top H(z)v
\le2\sum_i p_i(1-p_i)v_i^2
\le\frac12\sum_i v_i^2.
\]

最后 \(H(z)\mathbf1=p-p(\mathbf1^\top p)=0\)。证毕。

常数 \(1/2\) 是统一欧氏谱界；二分类均匀概率处可取到。不能把单个对角元的上界 \(1/4\) 直接写成整个 Hessian 的谱上界。

由带积分余项的 Taylor 恒等式，式 (3) 等价于

\[
D_{\rm KL}(p\Vert q)
=\int_0^1(1-t)\,\delta^\top H(z+t\delta)\delta\,dt.
\tag{9}
\]

Softmax 对所有 logits 加同一常数不变。令 \(\delta_c=\delta-c\mathbf1\)，则其候选概率仍为 \(q\)，并可在式 (9) 中用 \(\delta_c\) 替换 \(\delta\)。结合式 (8) 与 \(\int_0^1(1-t)dt=1/2\)，得到

\[
\boxed{
D_{\rm KL}(p\Vert q)
\le\frac14\min_{c\in\mathbb R}\|\delta-c\mathbf1\|_2^2
=\frac14\|P_V\delta\|_2^2
\le\frac14\|\delta\|_2^2,
}
\tag{10}
\]

其中

\[
P_V=I-\frac1V\mathbf1\mathbf1^\top,\qquad
c_*=\frac1V\mathbf1^\top\delta.
\]

这同时说明：

- 对所有词表坐标的共同平移会计入未经居中的 logit 平方风险，却完全不改变概率、KL 或 NLL。
- 较小的风险上界不对两个候选的实际 KL 建立大小顺序。两个真实 KL 都可能远低于各自上界。
- 标签项也满足 \((p-e_y)^\top\mathbf1=0\)，所以真正相关的是去掉共同平移的扰动，但去掉这个冗余仍不能决定标签方向。

对固定面板平均后，

\[
\overline{\Delta {\rm CE}}
\le\overline{(p-e_y)^\top\delta}
+\frac14\overline{\|P_V\delta\|_2^2}.
\tag{11}
\]

若能另外证明右边不大于零，才得到平均 NLL 非增的一个充分条件。式 (11) 中的标签项必须来自允许使用的已知标签；它不能由无标签平方风险自行替代。

## 4. 固定 hidden 的 trace 恒等式与分布转移条件

令输出头改动为 \(D=\Delta W\in\mathbb R^{V\times d}\)，hidden 为 \(h\in\mathbb R^d\)。先在精确实数线性代数中固定 \(D\)，并设 \(\mathbb E\|h\|^2<\infty\)。未中心化二阶矩为

\[
C=\mathbb E[hh^\top].
\]

这里必须使用未中心化二阶矩；若用中心化 covariance，还需加回 hidden 均值的外积项。

**命题 3。**

\[
\boxed{
R_C(D):=\mathbb E\|Dh\|_2^2
=\operatorname{tr}(DCD^\top).
}
\tag{12}
\]

**证明。**

\[
\mathbb E\|Dh\|_2^2
=\mathbb E\operatorname{tr}(Dhh^\top D^\top)
=\operatorname{tr}(D\,\mathbb E[hh^\top]D^\top).
\]

固定 \(D\) 的有限维矩阵与有限二阶矩允许交换期望和迹。证毕。

经验面板同样精确成立：\(C_n=n^{-1}\sum_jh_jh_j^\top\)，风险是对 context 平均、对词表坐标平方求和，**不除以词表大小**。若 \(D\) 由训练数据选择，式 (12) 可在固定该训练结果后，分别对其经验分布或条件下的新分布使用；不应在未说明依赖关系时把随机 \(D\) 从总体期望中提出。

### 条件式的风险转移界

**命题 4。** 如果对同一 hidden 定义、同一冻结 backbone 有可验证的矩阵不等式

\[
C_{\rm new}\preceq\kappa C_{\rm train}+\varepsilon I,
\qquad \kappa\ge0,\quad\varepsilon\ge0,
\tag{13}
\]

则

\[
\boxed{
R_{\rm new}(D)\le
\kappa R_{\rm train}(D)+\varepsilon\|D\|_F^2.
}
\tag{14}
\]

**证明。** 由式 (13)，矩阵
\(S=\kappa C_{\rm train}+\varepsilon I-C_{\rm new}\) 为半正定，因此

\[
0\le\operatorname{tr}(DSD^\top)
=\kappa R_{\rm train}(D)+\varepsilon\|D\|_F^2-R_{\rm new}(D).
\]

证毕。对 \(P_VD\) 也有同一不等式。若 logits 的改动确实为 \(Dh\)，还可组合式 (10)：

\[
\mathbb E_{\rm new}D_{\rm KL}(p\Vert q)
\le \frac14 R_{\rm new}(P_VD)
\le \frac14\left[
\kappa R_{\rm train}(P_VD)+\varepsilon\|P_VD\|_F^2
\right].
\tag{15}
\]

式 (13) 是一个**需要额外证据的条件**，不是由输出头公式、训练风险下降或同一模型架构自动产生的结论。本报告没有估计或认证本次面板的 \(\kappa,\varepsilon\)。

特别地：

- 原缓存只有 64 个 hidden、维度为 128，经验 \(C_{\rm train}\) 在精确代数中的秩至多为 64。新 hidden 可能含训练张成空间之外的方向。[C1]
- 例如 \(C_{\rm train}=\operatorname{diag}(1,0)\)、\(C_{\rm new}=\operatorname{diag}(0,1)\)，\(D\) 的两行为 \((0,a)\)、\((0,-a)\)。此时训练风险为 0，新风险为 \(2a^2\)；\(\varepsilon=0\) 时没有有限 \(\kappa\) 能覆盖该转移。
- 给训练矩阵加 ridge 可以改善求解条件，但不会自动证明一个有用的新分布支配常数。式 (13) 中的 \(\varepsilon\) 不是构造协议里同名的 ridge 参数。两者必须区分。
- 即使式 (14) 已被严格证明，它仍不包含 \(y\)。一个无标签风险转移界不能自动补足式 (5) 的标签方向条件。
- 自由生成会改变后续上下文与 hidden 分布；在固定 teacher-forced 面板上证明的界，需要新的分布条件才能用于完整自回归轨迹。

### 数值实现口径

式 (12) 对精确的 \(Dh\) 成立。实际 native F32 乘法的分数差可写成

\[
\delta_{\rm native}=Dh+\eta,
\]

其中 \(\eta\) 代表两个矩阵乘法及其差的数值误差。若另外知道其二阶矩，则 Minkowski 不等式给出

\[
\sqrt{\mathbb E\|\delta_{\rm native}\|^2}
\le\sqrt{R_C(D)}+\sqrt{\mathbb E\|\eta\|^2}.
\tag{16}
\]

本报告没有建立该严格误差界，原 F64 对照也没有提供区间误差包络。因此，存档 F32 权重用 F64 算出的 trace 风险，与真实 native F32 分数扰动分开报告。式 (1) 对实际分数作为实数向量仍然成立；从已有浮点汇总指标作差的诊断保留原舍入误差。

## 5. 本次 AE/AQ 的精确来源与量化诊断

### 5.1 三种不同的风险口径

| 测量对象 | AE | AQ | 解释 |
|---|---:|---:|---|
| 原 64 缓存 hidden、理想 F64 patch 的 logit 风险 | 0.6198376660265728 | 0.313140957279087 | 下降约 49.48016643% |
| 原 64 缓存 hidden、实际存档 F32 权重，以 F64 运算算风险 | 0.6198377126449663 | 0.31314097021467113 | 下降约 49.48016814% |
| 新 fresh8、16 行真实 native scores 的平方 logit 扰动均值 | 0.3515549789494503 | 0.3315033857775341 | 下降约 5.70368630% |

前两行来自原 construction RESULTS 的 construction.energy 和 stored_head_energy；最后一行来自本次 evaluation RESULTS 的 native_fresh_squared_logit_score_perturbation。[C1，E1]

实际存档权重的 \(\|D\|_F^2\) 从 AE 的 0.01262710022286517 增至 AQ 的 0.013638999434276211，增加约 8.01371014%。[C1] 因此即使已知同一组 \(\kappa,\varepsilon\)，训练风险部分下降也不能独立决定式 (14) 整个右侧的变化。并且实际新风险不是靠这个条件界推测出来的，而是原评估已保存的 native 分数直接测得的。

### 5.2 NLL 与标签方向项

以下均值按 8 个任务等权；每任务固定 2 行，所以也等于 16 行等权。AE 只是原冻结参考，AQ 是原协议唯一主候选。所有指标保持原记录。[E1，S1]

| 指标 | Parent | AE | AQ |
|---|---:|---:|---:|
| 平均 NLL | 6.0483506260567665 | 6.054316671417205 | 6.053654801892327 |
| 相对 Parent 的平均 ΔNLL | 0 | +0.005966045360438527 | +0.005304175835559631 |
| Parent→候选平均 KL | 0 | 0.0011445327067688784 | 0.0011580295598940678 |
| 平均标签方向项 \(\overline{(p-e_y)^\top\delta}\) | 0 | 约 +0.004821512653669649 | 约 +0.004146146275665563 |
| 最差两任务平均 ΔNLL | 0 | +0.023642893595466896 | +0.02268287088603982 |
| 相对 Parent 改善 / 恶化的任务数 | — | 2 / 6 | 3 / 5 |

平均 NLL 是对 RESULTS 的 task_rows 中已保存 NLL 用标量求和取均值。标签方向项由式 (4)，对已保存十进制字面值作减法：

\[
\begin{aligned}
L_{\rm AE}
&=0.005966045360438527-0.0011445327067688784\\
&=0.0048215126536696486,\\
L_{\rm AQ}
&=0.005304175835559631-0.0011580295598940678\\
&=0.0041461462756655632.
\end{aligned}
\tag{17}
\]

这些是汇总指标的事后代数分解；形成本节诊断时没有重新打开 FRESH_INPUTS、NATIVE_SCORES、原 validation 或模型。随后单独冻结并执行的[只读工件复算](../aq_fresh_evaluation/artifact_audit/execution_v1/AUDIT.stdout.json)另行记账，不是本节代数分解的输入，也不构成新模型评价。式 (17) 的十进制字面值精确相减，不意味着原浮点测量具有对应位数的严格区间精度。[E1]

由 AE 到 AQ，平均标签方向项约减少 0.000675366378004085，而平均 KL 约增加 0.0000134968531251894，合起来平均 ΔNLL 约减少 0.000661869524878895。这个改善发生在两个都使 NLL 高于 Parent 的候选之间，不能据此把 AQ 的原成功门改判通过。[E1]

较小的新 logit 风险伴随略大的 KL，并不违反式 (10)。例如只用未经去共同平移的风险，两个 KL 上界量级分别约为 0.08788874、0.08287585，均远高于约 0.00115 的实际 KL。降低一个保守上界不对实际 KL 排序。这里没有另算居中风险，也不把这些浮点代入量称为已认证的误差界。

### 5.3 尾部失败与原六门

AQ 中最差的两项仍是 task 1005 和 task 1004：

| AQ 任务 | ΔNLL | Parent→AQ KL | ΔNLL − KL，约 |
|---|---:|---:|---:|
| 1005 | +0.028041273581654647 | 0.0053958620552964215 | +0.022645411526358225 |
| 1004 | +0.01732446819042499 | 0.0014066651093961149 | +0.015917803081028876 |

两项都包含明显为正的标签方向项；均值改善没有抵消尾部损失。该定位用于解释已经暴露的结果，不把这两项据此重新挑选为新的盲测任务。[E1]

| 原固定门 | 原结果 |
|---|---|
| construction_and_native_conditions | 通过 |
| fresh_eight_mean_nonincrease，平均 ΔNLL ≤ 0 | **失败** |
| fresh_worst_two_mean_nonincrease，最差两任务平均 ΔNLL ≤ 0 | **失败** |
| fresh_parent_to_AQ_kl，平均 KL ≤ 0.01 | 通过 |
| independent_full_vocab_scores | 通过 |
| independent_metrics | 通过 |

**原结果保持 4/6 门通过，primary_success=false。** 本文不给原失败门增加容差，不改变候选、构造身份或任务聚合规则。[E1，S1]

## 6. 下一阶段需要对齐的目标与证据

平方 logit 风险仍可用于约束改动、构造度量和保持原行为。若目标包含真实标签 NLL 与任务尾部非增，下一阶段应在可使用标签的训练/开发队列上直接包含这些目标，同时保留明确保护条件。一个可供另行冻结协议讨论的形式是

\[
\begin{aligned}
\min_D\quad&
\frac1T\sum_{t=1}^T {\rm CE}_t(W+D)
+\lambda_{\rm tail}\operatorname{CVaR}_{\alpha}
  \bigl(\{\Delta{\rm CE}_t(D)\}_{t=1}^T\bigr)\\
&+\frac{\lambda_C}{2}\operatorname{tr}
  \bigl(D(C_{\rm train}+\lambda_0I)D^\top\bigr),\\
\text{subject to}\quad&
DH_{\rm protected}=0
\quad\text{或预先冻结的真实保护误差门},\\
&\text{固定目标端点/teacher-forced margin 条件与参数预算。}
\end{aligned}
\tag{18}
\]

这里 \(\alpha\) 表示尾部比例；例如可用
\(\min_{\eta}\{\eta+(\alpha T)^{-1}\sum_t(\Delta{\rm CE}_t-\eta)_+\}\)
定义有限面板 CVaR。所有系数、尾部定义、训练队列、保护门、运行预算和新评估队列均应在下一轮看见其 fresh 结果前固定。式 (18) 是目标设计建议，没有指定新数值超参数、选择新样本或构造新候选。

下一阶段至少需要区分三件事：

1. **可用标签与推理信息。** 监督训练或明确给定 input/solution 的样本可以使用 \(y\)；正常推理时未知的真实标签不能成为求解器输入、验收 oracle 或额外取得的测试条件。无标签 KL/风险保持仍不等价于真实未知标签的 NLL 非增。
2. **构造约束与真实保护。** 固定 hidden 的线性等式只保护已约束的表示。仍需按预先定义的真实 forward、序列与原任务范围验收；如果更新 backbone 或生成路径，需重新说明条件。
3. **新队列与失败保留。** 本次 fresh8 已暴露，只能作为已知诊断材料。任何后续调参、CE 目标或尾部修复都应先固定新候选与新评估协议，再按固定排除规则启用未暴露队列；原六门失败永久保留。不能在当前 8 项上反复修改后重新宣布同一盲评通过。

本文没有运行式 (18)，没有开展新训练、调参、模型 forward 或科学评估。当前可确认的范围是：缓存输出风险下降并不是 NLL 非增的充分条件；剩余 blocker 需要对标签目标、尾部、保护与分布覆盖分别给出新的构造和证据。

## 7. 原始来源与身份

**[E1] 本次唯一 Stage AQ evaluation 原始结果。**

仓库交付原件的相对位置：[execution_v1/RESULTS.json](../aq_fresh_evaluation/execution_v1/RESULTS.json)。整合时保持下列原始字节身份。

- 已读取的确切原件：/workspace/scratch/c1ae0dcd7982/aq_preflight/evaluation_raw/RESULTS.json。
- 43,051 bytes；SHA256：6ab299243b900066b0d0328ce7a5d705fe06a2eeafe9e36118b589e949509ebd。
- 使用字段：native_metrics.euclidean、native_metrics.weighted、native_fresh_squared_logit_score_perturbation、fresh_identity、gates、primary_success，以及 source/protocol/binding 身份字段。
- 原件声明的执行源码为 381592a13f9d834dbf6aadf393692fa9af7f5a7d，协议为 ce019afef9e29cdff468394a04ad4eac379c2e829e23fdee49c0857f98857b50，binding 为 60086b2d5f614ce055811b907d598c7fc7f06b34bb82a171456f820ab0079d7b。
- 本文不把旧 construction 提交 9c6a95… 误称为新 evaluation 的发布提交。新结果的 Git 交付身份由整合收据另行记录；这里以现存原件路径、长度和 SHA 为锚。

**[C1] 已冻结 construction 原始结果。**

[固定 9c6a95edc220021af828db888ba555263b9cc29f 的 construct_run_v1/RESULTS.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/covariance_head_fixed_endpoint_v1/construct_run_v1/RESULTS.json)。

本地回读原件：/workspace/scratch/c1ae0dcd7982/aq_preflight/construction/RESULTS.json；48,957 bytes；SHA256：8e3340a2d9473a0903a574933d26b6eb90c40b0059d6d2543f4699eb3d02dea4。使用 construction.energy、stored_head_energy、construction.epsilon、construction.trace_covariance 和原计数/定义字段；构造不因本报告重复。

**[S1] 固定评估语义与阈值。**

- [source381 的 evaluate_fresh.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/381592a13f9d834dbf6aadf393692fa9af7f5a7d/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/covariance_head_fixed_endpoint_v1/evaluate_fresh.py)，SHA256：3a22d9e9879283c98223f732c183a96a91bd495a1b9282599d40c8be50fd5d14。
- [source381 的 PROTOCOL.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/381592a13f9d834dbf6aadf393692fa9af7f5a7d/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/covariance_head_fixed_endpoint_v1/PROTOCOL.json)，SHA256：ce019afef9e29cdff468394a04ad4eac379c2e829e23fdee49c0857f98857b50。
- [已发布 3282f8ec127ca3aca00a2d0b4a683b7a11d60659 的 BINDING.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3282f8ec127ca3aca00a2d0b4a683b7a11d60659/research/pft_boundary_solver_20261214/continuation_20261227_c1ae/aq_fresh_evaluation/BINDING.json)，SHA256：60086b2d5f614ce055811b907d598c7fc7f06b34bb82a171456f820ab0079d7b。

数学命题 1–4 与解析反例均在本文给出完整证明；其成立不依赖本次指标是否通过质量门。



