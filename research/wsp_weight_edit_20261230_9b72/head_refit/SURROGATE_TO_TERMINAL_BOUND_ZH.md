# 解析末层修复如何连接实际重建与固定 NDU

2026-12-30。本推导对应本目录冻结的 masked ridge 增量方法，提供可检查的数学联系。实际模型质量由五组完整 Predictor 回放判定。本文没有读取新数据、增加候选或改变六个 γ 的选择规则。

## 1. 固定设计下的严格凸问题

第 i 条语音的有效长度为 L_i。对输出坐标 j，令 D_j 为对角矩阵，其有效项是冻结的正 binary64 权重 D_f,i，其他项为零。X 是冻结的 hidden 加一列常数，θ₀,j 是原末层参数。将实际算出的目标和残差存储字固定为 t_f,j 与 r_f,j。求解

\[
J_j(\Delta_j)
=(X\Delta_j-r_{f,j})^\top D_j(X\Delta_j-r_{f,j})
+\lambda_j\|\Delta_j\|_2^2,\qquad\lambda_j>0.
\]

在这些存储字所表示的实数问题中，唯一最优解为

\[
\Delta_j^*=(X^\top D_jX+\lambda_j I)^{-1}X^\top D_jr_{f,j}.
\]

实现用 Cholesky 和多右端求解，不显式计算逆。相同有效行集合共享一个分解；本轮每臂最多 64 个集合。无支持坐标保持原参数。

写 \(\tau_j=\operatorname{tr}(X^\top D_jX)\)，并向上舍入设置 \(\lambda_j\ge\gamma\tau_j\)。因为 Gram 半正定且最大特征值不超过 trace，

\[
\kappa_2(X^\top D_jX+\lambda_j I)
\le1+\tau_j/\lambda_j\le1+1/\gamma.
\]

这是每个 mask 组的界，不能将它直接推广为所有输出合并后未经预条件的 Hessian 条件数界。它针对冻结 dyadic X/D/λ 定义的实数问题；实际 BLAS 形成 Gram、Cholesky 和参数写回的舍入误差另行记录。

## 2. 条件 head-LOO 的定义

令 A=XᵀDX+λI，H=X A⁻¹XᵀD。保持设计、先验、权重与 λ 固定，仅删除第 i 行的加权残差项，删行预测增量满足

\[
\widehat r_i^{(-i)}=r_i-\frac{r_i-(Hr)_i}{1-H_{ii}}.
\]

有效行的杠杆值满足 \(0\le H_{ii}\le\tau/(\tau+\lambda)\)，所以

\[
1-H_{ii}\ge\frac{\lambda}{\tau+\lambda}
\ge\frac{\gamma}{1+\gamma}>0.
\]

证明：写 A=B+vvᵀ+λI，其中 B 半正定、v=√D_ii x_i。Sherman–Morrison 给出 H_ii=s/(1+s)，且 s=vᵀ(B+λI)⁻¹v≤‖v‖²/λ≤τ/λ，结论成立。

本轮删行时不重新归一化权重、不重算 λ。hidden 和先验 θ₀ 已经受整个 TRAIN 的历史训练影响，这里评价的是条件末层删行风险。它不是把原神经网络从头进行独立交叉验证；选择六项最小值也会带来选择乐观性。

## 3. 从 logit 残差到实际 PCM 误差

令 q_ij=1/(64L_i)，只在有效前缀上定义

\[
\|a\|_q^2=\sum_{i,j\text{ 有效}}q_{ij}a_{ij}^2.
\]

q 总质量为 1，数学定义上的逐样本平均重建 MSE 正是 ‖x̂−x‖²_q。实际浮点平方、加法和除法的聚合结果还含计算舍入，不能把两者视为逐字节相同。令 c 为裁剪后的 target、t*=atanh(c)，t_f 是程序冻结的 atanh 存储字。p₀ 是冻结的基线矩阵乘法存储字，r_f 是冻结的残差存储字。定义

\[
\eta_t=t_f-t^*,\qquad
\eta_r=t_f-p_0-r_f,\qquad
e_p=p_{\rm actual}-(p_0+X\Delta).
\]

p_actual 是实际写回 θ₀+Δ 后完整模型产生的 logit；e_p 包含参数相加、矩阵乘法及执行路径的舍入差。精确恒等式为

\[
p_{\rm actual}-t^*=X\Delta-r_f+e_p-\eta_r+\eta_t.
\]

实数 tanh 为 1-Lipschitz。若 η_tanh 表示实际 tanh 输出与实数 tanh(p_actual) 的误差，三角不等式给出

\[
\sqrt{M^*}
\le\|X\Delta-r_f\|_q
+\|e_p\|_q+\|\eta_r\|_q+\|\eta_t\|_q
+\|c-x\|_q+\|\eta_{\tanh}\|_q.
\]

此处 M* 是实际输出字所定义的精确 q 损失；若浮点聚合报告 M_f=M*+η_agg，则还需显式控制 η_agg，不能将 M_f 直接代入而省去该项。求解器采用 D_f，而 M* 采用精确 q。令 ρ=max_i(q_i/D_f,i)，所有有效权重为正时

\[
\|X\Delta-r_f\|_q^2
\le\rho\sum_j(X\Delta_j-r_{f,j})^\top D_j(X\Delta_j-r_{f,j})
\le\rho J(\Delta).
\]

因此 √(ρJ) 加上明确列出的舍入、函数求值和 target 裁剪项，构成 sqrt(M*) 的上界 B；随后有 M*≤B²，M_f≤B²+|η_agg|。不能把 J 降低直接当成同幅度 MSE 改善，也不能将数学库 atanh/tanh 的误差默认为零。本次协议保存实际目标、D、参数和完整输出身份，但没有对数学库给出全输入误差区间，故上述式子是条件解析界，不报告未经计算的数值上界。

## 4. 从实际重建到固定全局 NDU

定义理想 speech 终值 Y*_i=−1/4−(1/2)M*_i；实际终值字记为 Y_f,i=Y*_i+e_Y,i，包含 MSE 聚合及终值计算的舍入。image 终值及两模态权重固定。对相同 target x∈[-1,1] 和两个处于 [-1,1] 的重建 a、b，

\[
|(a-x)^2-(b-x)^2|\le4|a-b|.
\]

故每条语音的理想终值差满足 |ΔY*_i|≤2δ_i，实际字则满足 |ΔY_f,i|≤2δ_i+|e_Y,i(new)−e_Y,i(old)|。δ_i 是有效前缀上两个重建的 RMS 差。对固定概率 p 和

\[
F(Y)=\mathbb E_pY-\beta\bigl(\sqrt{\varepsilon+\operatorname{Var}_pY}-\sqrt\varepsilon\bigr),
\quad\varepsilon>0,\ \beta\ge0,
\]

有 |F(Y)−F(Ỹ)|≤√(1+β²)‖Y−Ỹ‖_{p,2}。详细推导见同一研究目录的 `ndu_binding/NDU_EVALUATOR_BINDING_ZH.md`。

该界控制误差传播，不自行决定改善方向。一般参数下，此均值–方差型 F 不是逐坐标单调函数。不过，本轮固定 β=binary64(0.1)、ε=1、所有实际终值字属于 [-9/4,-1/4]，有 ∂F/∂Y_i≥p_i(1−2β)>0。因此，对冻结实际终值字，所有坐标不降且至少一项严格提高，足以推出固定 F 严格提高；有升有降时仍须完整聚合。这个专门化判据与原生实现另见运行时研究目录的 `native_ndu/DERIVATION_ZH.md`，不改变本次完整区间评价规则。

这里 F 的解析结论针对其参数 Y 所表示的精确实数。实验会先冻结原终值函数实际返回的 binary64 字，再对这些字定义的经验律给出 Q128 平方根区间；原终值计算自身的舍入已经固化在输入 Y 中，不能据此反称其等于理想实数 MSE。可编辑的 NduValue/ContinuationQ 输出不能兼任唯一验收分数。

## 5. 本轮检验的因果问题

已有表示诊断观察到：四个 TRAIN hidden 均有 64 个不同状态，中心化数值秩为 63。这排除了这 64 条输入在已观察 hidden 上的完全塌缩，但不证明语义表示充分或总体可泛化。弱正则末层有大量自由度，因此结合以下固定对照判断：

- 常数头：改善是否只来自 target 的平均形状，与 hidden 无关。
- 固定特征置换：破坏 hidden 与 target 配对后，改善是否仍存在。
- GD128/GD512：同一固定凸目标的有限步梯度解与解析解，分别报告求解差距和实际质量。
- 五组完整回放：训练、已暴露 validation/test、当前谱系未见但项目已暴露的 FSDD、另来源单说话人 LibriSpeech。
- identity 输入回用：source=target 时直接复制本就零误差，重建成功本身不能证明语言理解、交易收益或新 foundation 能力。

以上 surrogate 界使用同一固定 TRAIN 设计 X/D/r，不能直接把训练 J 的数值套到其他 split；置换对照也使用自己重新形成的 X′/D/r′。六 γ 选择成本全部计入直接法；GD 使用同一选定 γ，附加 512 步成本另列。解析法没有反向传播，但仍有数据处理、矩阵形成、分解、模型验证和候选保管成本。本轮不是与完整骨干反向传播等预算的比较。
