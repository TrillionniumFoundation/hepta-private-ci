# 固定特征线性头：旧锚点保持编辑候选

本目录将 `OPERATOR_AND_EDITING_THEORY_ZH.md` 第 6 节落为独立 NumPy FP64 CPU 实现。交付包含硬约束最小 Frobenius 范数候选、旧锚点约束下的 ridge 候选，以及实际运行的 11 组合成解析资格。它返回候选矩阵和诊断，不写模型或 checkpoint；现有 trainer、冻结源码与真实模型权重保持原状。

## 输入合同

| 输入 | 形状 | 含义 |
|---|---|---|
| `old_keys = H0` | `d × n0` | 需要保持输出的旧特征列，允许 `n0 = 0` |
| `new_keys = H1` | `d × n1` | 要编辑的新特征列 |
| `residual = R` | `m × n1` | 希望增加的线性输出，通常为 `desired_output - W0 @ H1` |
| 返回 `delta` | `m × d` | 线性头参数增量 |

**例子是列，输出是行。** 所有特征来自同一个固定特征映射和相同归一化；编辑后的线性输出为 `(W0 + delta) @ H`。各残差分量须有明确的输出单位。本实现没有缺失标签 mask，也不填补监督；有不同监督 mask 的角色应分头选取有效列后调用。概率或 CE 目标不能直接假定为线性输出残差。

输入接受实数浮点及整数二维数组，复制并转为 FP64；复数、非有限值和维度不一致明确报错。诊断记录原 dtype、计算和输出的 `float64`，不修改调用者数组。返回矩阵只读。写入较低精度模型后的误差需要另行核验，当前资格仅覆盖返回的 FP64 候选。

`bias_mode="none"` 不增加任何隐式常数坐标。`bias_mode="last_row_one"` 要求 `H0/H1` 的最后一行严格为 1；这时头的最后一列表示 bias，返回 `delta` 的最后一列是 bias 增量。最小范数与 ridge 都包含该 bias 坐标的惩罚。

```python
import numpy as np
from anchored_edit import hard_edit

# 保持 x=1 的旧输出，使 x=2 的线性输出增加 3。
old = np.array([[1.0], [1.0]])
new = np.array([[2.0], [1.0]])
candidate = hard_edit(old, new, np.array([[3.0]]), bias_mode="last_row_one")
assert candidate.accepted
np.testing.assert_allclose(candidate.delta, [[3.0, -3.0]])
print(candidate.diagnostics["actual_anchor_change"])
```

## 两个目标与实现

`hard_edit` 检查 `delta H0 = 0` 与 `delta H1 = R` 的一致性。令 `P` 为旧锚点列空间正交补的投影、`A = P H1`，精确算术中的可行条件是 `R = R A† A`；条件成立时唯一最小 Frobenius 范数解为 `delta = R A†`。不一致时返回 `accepted=False, delta=None`，并记录可行性残差。

`ridge_edit(..., ridge=lambda)` 要求有限的 `lambda > 0`，优化

\[
\frac12\|\Delta W H_1-R\|_F^2 + \frac\lambda2\|\Delta W\|_F^2,
\qquad \Delta W H_0=0.
\]

目标是未除以样本数的平方误差和；没有隐藏的均值化或输出加权。实现使用投影新特征的薄 SVD 和滤波系数 `s/(s²+lambda)`，与理论中的零空间 ridge 解等价。滤波采用缩放形式，避免直接形成 `s²`。**软目标保留所有新特征奇异值**；硬可行性使用的数值秩截止只作软解的诊断，不偷偷改成截断 ridge。

旧空间投影通过紧凑正交基乘法完成，没有显式构造 `d × d` 的 `P`、完整零空间基或 `n1 × n1` 的新样本投影矩阵。薄 SVD 的内存仍随输入矩阵及其较小维度增长；这是有限编辑批次候选，没有宣称可以无成本地处理任意大小的特征集合。旧锚点数值秩已满时直接采用零编辑空间，并跳过对零投影矩阵的 SVD。

## 数值秩和接受门

`Tolerances` 明确给出秩、目标残差、锚点变化及软目标一阶最优性容差。每次 SVD 的有效相对秩阈值不低于 `eps(float64) × max(matrix.shape)`；新投影矩阵的秩参考尺度还包含原 `H1` 的 Frobenius 范数，以免把投影消去误差识别为新容量。判断采用严格的 `singular_value > cutoff`，诊断保留请求值、实际值、秩、截止值、保留条件数以及临界奇异值。

硬可行性和最终新目标误差使用 `residual_atol + residual_rtol × ||R||F`；旧锚点变化使用独立的绝对 `anchor_atol`，单位为这些线性输出的联合 Frobenius 范数。它不是按 `||delta||` 放大的相对保持门。

候选形成后，直接用**原始 FP64 的 `H0/H1`** 重算锚点变化和新目标误差。即使数值秩舍弃了很小的旧方向，原锚点变化超限仍会拒绝，不输出可应用矩阵。软候选另检查投影梯度 `((delta H1-R)H1ᵀ + lambda delta)P`，并记录两项真实目标值。中间计算非有限或线性代数失败也返回明确拒绝。

浮点接受表示“满足所报告的数值容差”，不是符号意义的精确相等证明。旧锚点之外的任务没有由这些约束得到保证；更新共享主体后必须重新建立特征与旧任务保持证据。这一数学候选也没有证明 BP 替代、通用模型质量或 RSI 全局改进。

## 实际资格

运行：

```bash
python tools/hcsn/rsi_stem_20261227/anchored_edit_candidate/qualify.py
```

`qualification.json` 保存完整实际诊断、解析预期、误差、源码和理论版本 SHA256、NumPy/Python 版本与运行耗时。11 组分别覆盖：秩亏但可行的最小范数解及可行扰动范数差；相互矛盾的新目标；旧跨度已满；无旧锚点；新秩阈值两侧及不截断的小奇异值 ridge；被截掉的旧方向仍由原锚点门拒绝；投影消去误差；已知二维零空间的 ridge 解析解和目标差；显式 bias/FP64 转换；公共输入合同错误；有限输入但中间量超出 FP64 范围。

资格仅使用少量合成矩阵，没有读取真实样本、test、未来指标或模型权重。原先待恢复的 1B 初始化对照及完整 135 DEV GPU 核验仍是独立未完成工作。
