# 从单偏置冲突到 49 参数 READ 读出修复

本研究接续实际保存的 Hepta Neuron `direct_joint196` 检查点。先前单 READ 偏置实验发现：362 个 WAIT 修复约束要求偏置变化不大于 `-0.0969668433940`，88 个有益 READ 保留约束要求其不小于 `+0.0104527091079`。因此，这个单参数族无法同时满足两组声明的条件。

本增量保持同一组冻结的 450 个开发状态、同一 H48 表示与其余输出参数，只把允许修改的范围扩大到 READ 读出行的 48 个权重和 1 个偏置。全部 305 个世界此前已经被查看，本研究为回顾性修复，不能称新的独立测试。

## 固定参数问题

令 `z_s = [H48_s, 1]`，增量参数为 `d`。对 WAIT 状态，约束为

\[
z_s^T d \le Q_{WAIT}(s)-Q_{READ}(s)-m_s-\epsilon.
\]

对需要保留的 READ 状态，约束为

\[
z_s^T d \ge \max_{a\ne READ}Q_a(s)-Q_{READ}(s)+m_s+\epsilon.
\]

`m_s` 使用先前已冻结的原模型裕量与解析教师优势的较小值。合并为 `A d <= b` 后，求解

\[
\min_d \tfrac12\|d\|_2^2\quad\text{subject to }A d\le b.
\]

目标严格凸，存在可行解时最优参数唯一。运行时另检查增量范数不超过 `rho = 0.6290078693833516`。这是围绕 joint 检查点的增量预算，不等同于旧实验围绕 E6 的全 196 参数预算。

实现用 HiGHS 检查有界坐标可行性，再用 SLSQP 求最小范数解。该求解器使用参数凸问题的解析导数；没有对原神经网络做反向传播。它应称为结构化权重求解，不能称完全不使用导数的优化算法。每个右端项先向负方向取相邻浮点数，再加 `1e-8` 的保留裕量，之后以实际模型的分开矩阵乘法及偏置相加重新验证。

## 拟合结果

协议在求解前冻结，SHA-256 为 `c6b937e7df5724ed18b12e1671bdff6264e029684ac3ff5347a9bd7fdeed6746`。

| 方法 | 修改字数 | 增量 L2 | WAIT 裕量违例 | READ 裕量违例 |
|---|---:|---:|---:|---:|
| 最小范数 QP | 49 | 0.5017858640 | 0 | 0 |
| 同问题对偶梯度 20 步 | 49 | 0.0229479988 | 68 | 42 |
| 同问题对偶梯度 500 步 | 49 | 0.0439580217 | 54 | 30 |
| 同问题对偶梯度 2,000 步 | 49 | 0.0807645784 | 36 | 22 |

四组候选的 WAIT、REPAIR、Belief 输出原字均没有变化。最小范数解的数值最优性检查记录：驻点残差 L2 `1.84e-15`，最大互补残差 `4.19e-15`，原始/对偶目标差约 `-1.11e-16`。负的极小目标差是浮点误差，不作为严格精确算术证明。最终采用条件检查的是存回 F64 后的真实输出裕量，450 条全部通过。

对偶梯度使用同一个硬约束 QP 的对偶目标，初始乘子为零，步长为 `1/lambda_max(A.T@A)`，固定保留 20、500、2,000 步结果。它是数值收敛对照，并非通常的全模型 BP 训练。已有 196 参数 ridge 与 PGD 的质量比较仍是另一项实验，不能混在本表里推断“WSP 普遍优于训练”。

本次拟合及输入验证共约 1.46 秒墙钟、1.43 秒 CPU，包含 2,250 次缓存 H48 的真实读出调用；最小范数求解本身约 0.165 秒 CPU。2,000 步对偶梯度累计约 0.036 秒 CPU，但尚未达到相同约束精度。因此，这些数字不能直接构成同质量加速比。

## 质量验证边界

局部裕量通过只说明这 450 条冻结条件成立。WAIT 排序约束只比较 WAIT 和 READ，未保证 WAIT 优于其他所有动作；不同动作也会改变未来状态占用。完整验证必须在全部 305 个世界、learned 与 independent 两种规律下，重算动作、完整支付分布、根价值、状态价值、费用和 CVaR，并报告全部退化世界。此步骤单独冻结执行族；拟合结果中的 `quality_admission` 一律为 `false`。

所有参数候选在完整评估之前已经保存并固定身份。模型参数、H48 原字、约束明细和原始世界仅保留在私有证据包。公开源码和聚合用于复核方法，不发布来源未核实为公开的检查点。

## 复现

`constrained_read_row.py` 需要 Python 3、NumPy、SciPy，以及前一实验的冻结依赖目录。该目录必须包含 `margin_common.py`、`pinned_source/`、`INPUT_MANIFEST.json` 和 `fit/` 内的原始约束及封存记录。它的相邻 `src/` 提供原有的限额及哈希绑定读取器。依赖逐文件身份包含在协议中，任意变化都会在求解前拒绝。

先使用新的输出目录冻结协议，再把输出的完整协议 SHA 传给运行阶段：

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 constrained_read_row.py freeze \
  --dependency-root /absolute/frozen-bias-study \
  --output /absolute/new-read-row-study

OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 constrained_read_row.py run \
  --dependency-root /absolute/frozen-bias-study \
  --output /absolute/new-read-row-study \
  --archive /absolute/Hepta_OwnC_Head196_Complete_Comparison_20261221_0b80.private.zip \
  --protocol-sha256 FULL_SHA_FROM_FREEZE
```

协议与源码按真实字节绑定，新的路径布局可不同，但内容和依赖必须匹配。所有输出采用创建新文件的方式保存，不覆盖生产模型或旧实验。
