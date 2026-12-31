# 联合多目标 margin 的最小读出编辑

## 求解对象

在固定隐藏特征、固定父读出权重和固定保护子空间下，本模块共同求解所有目标的读出编辑：

\[
\min_{\Delta W}\frac12\|\Delta W\|_F^2,\qquad
\Delta WQ=0,
\]
\[
(W_{0,y_t}+\Delta W_{y_t}-W_{0,j}-\Delta W_j)h_t
\ge m_t,\quad j\ne y_t.
\]

这里 \(W_0\in\mathbb R^{q\times d}\)，\(H\in\mathbb R^{n\times d}\)，每个 \(m_t>0\)。函数以实际提供的 \(Q\) 的列空间作为保护空间。输入 \(Q\) 必须在已声明的正交性数值域内；实现使用完整 QR 的正交补，而不是把 \(I-QQ^\top\) 的微小舍入残量当作可编辑方向。

这是固定特征的严格凸二次规划。它允许未指定的类别分数与未激活的目标 margin 自由变化，因此可以比“先逐个选定分数位移，再作等式插值”费用更低。它不推断未知模型内部权重，也不负责生成隐藏特征。

## 联合求解为何必要

考虑两个二分类查询，\(h_1=(1,0)\)、\(h_2=(1,1)\)，原类别差向量为 \((0,1)\)，两个目标 margin 均为 1。

逐查询选择分数位移 \((1,0)\)，再固定这两个位移，会迫使类别差改变量为 \((1,-1)\)，最小权重费用为 \(1/2\)。联合不等式问题允许第二个查询最终达到 margin 2，只需类别差改变量 \((1,0)\)，费用为 \(1/4\)。这个例子说明先选分数位移会附加一个并非任务要求的等式约束。

## 对偶与重构

取保护空间的正交补 \(U\)，令 \(Z=HU\)、\(K=ZZ^\top\)。无保护空间时直接取 \(Z=H\)，不分配单位阵。令

\[
g_{tj}=m_t+S_{0,tj}-S_{0,t,y_t},\quad S_0=HW_0^\top,
\]
\[
B_t=\sum_{j\ne y_t}\alpha_{tj}(e_{y_t}-e_j),\quad \alpha_{tj}\ge0.
\]

对偶目标为

\[
\max_{\alpha\ge0}\sum_{t,j\ne y_t}\alpha_{tj}g_{tj}
-\frac12\operatorname{tr}(B^\top KB).
\]

最优权重改变量由 \(\Delta W=B^\top ZU^\top\) 重构。任意两条约束的对偶 Gram 元素为

\[
K_{ts}
(\delta_{y_ty_s}-\delta_{y_tk}-\delta_{jy_s}+\delta_{jk}).
\]

当 \(Z\) 满行秩时，可以独立配置这些查询的类别分数，严格可行性成立。这些类别差约束也线性独立，故完整对偶二次型正定。该参考实现限定在这一域内；遇到依赖查询时拒绝求解，并不宣称问题不可行。若父模型已经满足所有目标，则直接返回 NOOP，不要求查询满行秩。

实现按最大违反量加入约束，对工作集作 Cholesky 求解；出现非正乘子时沿保持非负的线段前进并移除边界乘子。公开接口有明确的工作集、迭代次数和条件数上限。预算耗尽或数值域不满足均显式拒绝，不隐式切换算法或删掉约束。

## 使用与返回值

从仓库根目录导入：

```python
from tools.parameter_field.joint_margin_dual import solve_joint_margin_edit

result = solve_joint_margin_edit(
    parent=W0,
    hidden=H,
    target_classes=targets,
    margins=1.0001,
    protected_basis=Q,
)

print(result.diagnostics)
```

上例的 1.0001 是调用方明确选择的构造 margin。任何操作门槛、构造余量或可接受的浮点格式都应在实验前固定。函数不会在观察结果后自行增加余量。

结果包含 F64 权重、请求改变量、实际存储后的改变量、工作集及乘子。以下状态必须分别解释：

- **numerical_status**：对偶算法是否在给定数值容差内收敛，或原模型是否已满足要求。
- **actual_requested_margins_pass**：重新计算的实际存储权重 margin 是否逐个按字面值满足 \(\ge m_t\)，不使用对偶容差放宽。
- **actual_protected_space_pass**：实际存储改变量在保护空间的漂移是否低于明确的 protection_tolerance。
- **actual_storage_gates_pass**：上述两项实际存储检查是否同时通过。

原权重很大时，有限的请求改变量可能在加法舍入中完全消失。对偶收敛不能替代存储后检查。有限权重也可能产生无穷 logits；实现拒绝这些结果。报告的浮点 primal-dual gap 是诊断量，不是经过严格浮点误差界证明的最优性结论。

默认 max_active=512，因此该算法适合工作集较小的研究问题。它不保证大词表稠密工作集的内存或耗时；这里不发布通用大模型训练效率结论。F32/BF16 写回、实际模型前向、完整生成、保留集与端到端代价必须另外验证。

## 验证

```bash
python -m unittest tools.parameter_field.test_joint_margin_dual -v
```

16 个测试方法包括 64 个独立构造的完整原始变量二次规划对照，以及解析耦合例子、坐标/类别/查询置换、公共 logit 平移、NOOP、保护空间舍入、工作集预算、存储加法舍入和有限输入导致输出溢出的反例。原始变量对照同时检查可行性、驻点和互补条件，保留求解器自己的状态；测试通过不把未成功状态改写为成功。

求解器仅依赖 NumPy。独立对照测试另外依赖 SciPy。测试不运行神经网络，也不修改在线模型。

