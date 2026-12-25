# 输入揭示前的根目标：统一训练与实际 NDU 验收

## 1. 两个信息时点

令 X 是固定工作负载分布 p 下的输入。输入揭示后的初态由 encoder 给出，条件续值记为 Y₀(X)。输入揭示前的根值记为 Vroot。训练要先固定两层风险约定，不能仅因两者都叫“NDU”而互换聚合方式。

如果输入揭示前采用风险中性聚合，则 Vroot=EₚY₀。当前数值实验采用同一风险参数 η=5 的 entropic 聚合，因此
\[
Y_0(i)=-\eta^{-1}\log M_i,\qquad
V_{\rm root}=-\eta^{-1}\log\sum_i p_i e^{-\eta Y_0(i)}
           =-\eta^{-1}\log\sum_i p_iM_i.
\]
其中 \(M_i=E[e^{-\eta R}\mid X=i]\)，R 为同一实际净 reward。最后的等式来自同一风险参数与条件期望塔性质。训练目标应写为 max Vroot；推理给定实际输入后使用其条件控制问题。

这澄清 V9/V10 概括式 max EₓY₀ 的适用范围；此前实际 E96、USPS 根后处理和风险分解已经按联合 moment 定义计算，科学数值和原始结果无需改写。

## 2. 为什么均值不能替代

两个等权 context 的 baseline moments 都为1，candidate moments为5/4和19/25。平均条件CE增加 log(20/19)/10，但根CE增量为 −log(201/200)/5，严格为负。复制各context256次得到同样的512-context反例。

因此需明确选择风险中性外层或风险敏感根外层，再让训练损失、参考导数、Armijo和终端报告使用同一个目标。[固定context稳健合同](finite_context_robust_root_20261222/contract_revision_02/ROBUST_ROOT_CONTRACT_ZH.md)

## 3. 正确的根梯度

对固定 p 和可微条件值，
\[
\nabla V_{\rm root}=\sum_i w_i\nabla Y_0(i),\qquad
w_i=\frac{p_i e^{-\eta Y_0(i)}}{\sum_jp_j e^{-\eta Y_0(j)}}.
\]
等价地，使用保存 moment 可写作
\[
w_i=\frac{p_iM_i}{\sum_jp_jM_j},\qquad
\nabla V_{\rm root}=-\frac{\sum_i p_i\nabla M_i}{\eta\sum_i p_iM_i}.
\]
困难context的风险权重随参数变化。直接对加权平均 ∑wᵢY₀(i) 作为数值目标再求导，会引入额外的权重导数项；它不等于上述根目标。若使用当前权重固定的局部梯度代理，实际接受仍应检查真正的 Vroot。

当前 E96 root 行按 −Σ∂M/(5ΣM) 聚合；新稀疏 b0 与旧64 root 行保持相同原单位。实际构造和独立检查均已完成。[字段定义](e96_reference_projection_20261222/downstream_v1/FIELDS_ZH.md) · [实际结果](e96_reference_projection_20261222/downstream_actual_v1/)

## 4. 上下文权重与输出组合控制分开

p 或稳健集合中的 μ 描述输入揭示前的工作负载；模态动作、精修、路由和计算分配描述输入揭示后的控制。当前两个端点使用相同的 p/μ。若让候选改变工作负载权重以回避困难输入，评价对象已改变，需要重新定义资源和任务义务。

在固定有限输入、任意反馈可按输入分别选择且外层聚合对各条件值单调的情况下，逐输入的最优条件政策也优化该根聚合。共享参数网络把各输入耦合，有限函数类可实现性和外层非凸训练仍须单独处理。一般递归NDU还需明确根节点的条件评价算子；entropic公式不自动推广到任意非线性递归驱动。

## 5. 当前实现要求

1. encoder初态保留公开历史、完成义务、预算和偏好；评价标签只用于已声明的离线scoring。
2. 同一实验预先固定外层聚合、风险参数、上下文分布和完整净reward定义。
3. 候选梯度、实际F64步的预测、Armijo与完整端点都使用同一根目标。
4. 条件CE均值、点态负项和根CE分别报告；负结果保持原定义。
5. 有限训练支持的权重稳健保证与新输入域泛化分别确认。

本说明为数学和目标契约澄清，没有新模型、梯度、LP或数值实验。
