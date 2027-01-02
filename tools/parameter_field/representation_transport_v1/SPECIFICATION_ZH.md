# 精确重复中心表示运输：研究实现规格与预算

## 范围与固定来源

本规格在实现与功能核验前写定。新增独立模块，不修改 Gaussian 基模块或 QR 聚合模块。
使用同一导入身份的 GaussianField；基模块 SHA256：
a05882d54866e318cada0afe3ab0c662af36a8d5eb4707c8f672093ce89d78ad。
实现针对实数中的等价表示，数值执行为 NumPy binary64，允许声明的浮点容差。
不做近似中心聚类，不宣称唯一全局函数规范，不自动分配 PoN credit。
不读取 digits 新标签，不计算新模型质量；GitHub 由根代理统一发布。

## API 与数学目标

merge_exact_centers(parent) 返回 merged_parent 与可序列化 transport 元数据。
fit_transported_readout(parent, inputs, targets, ridge, *, sample_weights=None,
protected_inputs=None, return_lift=True) 返回 merged_candidate、可选 lifted_candidate、report。
中心按 binary64 数值完全相等分组，正负零视为同值；组顺序取原表示首出现顺序。
保存原 parent SHA、全部原组/保留组索引、质量、每个原行的 q、每组 v 及合并 parent SHA。
组质量为原质量之和；q_j=a_j/m_G，v_G=sum(q_j²)，合并 parent 读出为 sum(q_j beta_0j)。
全零质量组删除；活跃组内零质量行 q=0；所有零质量原行的 lift 增量为零。
若组质量溢出，或正质量 q 下溢为零，拒绝该输入，不改变质量比例继续运行。

令 Pbar 为合并场在 t=0 的特征，S=diag(sqrt(v))，W=sum(w)>0。
优化 .5||sqrt(w/W) Pbar S C - sqrt(w/W)(Y-Pbar Bbar0)||_F² + rho/2||C||_F²。
rho 必须为正有限数；权重必须有限非负，至少一个为正。
保护矩阵为 Pbar_protect S；其 SVD 正交 nullspace N 满足 C=N coefficients。
数值秩阈值固定为 max(anchor_rows, original_basis_count)*eps*largest_singular_value，以保留原表示的尺寸约定。
自由度为零时直接返回 parent 场，无最终 readout SVD。
合并更新为 sqrt(v_G) C_G；原表示最小范数 lift 增量为 q_j C_G/sqrt(v_G)。
仅支持预测型保护；不保证逐中心额外限制在合并后等价。

## 资源与报告预算

原 basis、合并 basis 和输出维数均不超过 1024；单数组不超过 4,194,304 元素。
训练和保护行数各不超过 262,144；Gaussian 查询继续受冻结基模块自身上界限制。
SVD 工作代理为 rows*cols*min(rows,cols)，实际执行的保护与最终 SVD 代理和不超过 268,435,456。
训练特征先检查元素上界，不能用未执行的完整训练 SVD 预算拒绝全冻结或强保护情况。
最多 1 次保护 SVD 与 1 次最终 ridge SVD；不形成正规方程求解，不作秩截断近似拟合。
源码及测试合计目标少于 450 行，不使用 __future__；只用已有 NumPy 和冻结基模块。
报告 parent 身份、q/v、原/合并维数、实际 SVD 数、工作代理、样本全局权重、
约化驻点残差、保护残差、诱导正则与最小范数 lift 的一致残差及目标值。
保护 SVD 使用数值秩约定；实数等价不意味着跨 BLAS 位相同或任意病态数据上相同数值秩。
上述秩尺寸、实际执行预算和全部原组记录在首次运行前由独立静态审阅修正；未据数据质量调参。

## 必要功能核验

1. 非均匀重复 q=(1/3,2/3)、零 parent、rho=1：正确预测 5/14，朴素合并为 1/2。
2. 非零 parent、非均匀样本权重：与原 fit_readout 直接对照；核对可选最小范数 lift。
3. 预测保护与全冻结自由度零；核对保护残差和最终 SVD 实际调用数。
4. 合并前后 potential/u/R/Z 在多个时点一致；零质量、严格相等分组及输入拒绝边界。
容差：小型确定性案例的字段/参数/目标差 atol=rtol=2e-10，驻点与保护残差 <=1e-10。
不据这些功能案例声明真实任务预测质量、分布式加速或生产协议准入。
