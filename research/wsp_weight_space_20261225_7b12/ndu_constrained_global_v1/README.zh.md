# 带原始预算与共同策略约束的全局 NDU

本包补上两个明确的数学与实现缺口：固定 law 下同时限制均值、损失 CVaR 和调用次数的全局目标，以及两个评估 law 必须执行同一可观察策略的约束。全部数值验证使用公开构造的小型有限 DAG；实际 Hepta 159 参数的端到端结果另见 `neuron/risk159_v1/RESULTS.zh.md`。

## 已验证结果

| 验证 | 固定 law 的预算约束 | 两个 law 的共同策略 |
| --- | --- | --- |
| 构造任务 | 6 个 | 3 个 |
| 精确参考 | 69,450 个有理线性系统 | 43 个可行阈值对的精确原始解、对偶界 |
| 不可行性处理 | 枚举有限策略混合的顶点 | 200 个阈值对的精确 Farkas 分离不等式 |
| 最大全局/对偶界间距 | 27 / 197032483697459200 | 约 5.1071 × 10⁻¹⁷ |
| 实际 CPU 秒 | 3.913294588 | 1.303458217 |
| 新模型调用、Hepta 世界、参数梯度 | 全部为 0 | 全部为 0 |

固定 law 证明使用占用测度线性约束。枚举所有可达终端损失原子作为 CVaR 阈值，可以得到原有限状态随机策略问题的全局最优值；风险预算可能使部分阈值不可行，因此不能把无约束目标的 Lipschitz 插值公式直接套到有约束最优值上。

共同策略证明改用同一可观察历史上的确定性策略树混合。两个 law 只改变转移概率，不能改变输入编码、后验计算或动作映射。分别为两个 law 选择 VaR 阈值，并枚举有限笛卡尔积后，求共同混合权重的线性规划。使用每个 law 各自的最优策略再合并分数不满足这一部署约束。

其中一个反例中，两种 law 各自选择策略可报出 0.4675，而真正共同策略的最优最坏 NDU 为 −0.01。该差异来自可用信息和策略约束，不是求解精度。

## 复现

Git 中保留如下相对目录，所有依赖源均有 SHA-256 绑定：

```
ndu_constrained_global_v1/
  ndu_eta/qualify_eta_global.py
  ndu_constraints/qualify_constrained_ndu.py
  ndu_shared_law/qualify_shared_policy.py
```

在 `ndu_constrained_global_v1` 中执行：

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python ndu_constraints/qualify_constrained_ndu.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python ndu_shared_law/qualify_shared_policy.py /tmp/shared-law-replay.json
```

本次实际环境为 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0。数值求解器提出候选后，结论由原有理系数上的精确复核确定；不把浮点 solver 的成功状态当成证明。重新运行会重新计时，输出文件的完整 SHA 因时间字段而改变。

`CONSTRAINED_NDU_READONLY_REVIEW.json` 和 `SHARED_POLICY_NDU_READONLY_REVIEW.json` 是独立源码与证明审阅记录，没有额外执行求解器。两份审阅均未发现阻断缺陷。共同策略原型的三个任务中，正负两种信号概率均严格为正；推广到零概率观察时必须保留显式观察标签，不能把省略后的分支位置当作同一历史。

## 与权重编辑的连接

这些结果给出全局价值目标和预算的正确规划形式。是否存在满足该策略的 159 参数残差头，是另一个需要显式动作不等式和实际 decoder 复核的问题。策略 LP 的可行性不自动意味着某个固定神经网络能表达它；平方误差目标接近最优也不自动意味着该策略价值提高。

对应完整证明分别保存在 `ndu_constraints/CONSTRAINED_GLOBAL_NDU.zh.md` 与 `ndu_shared_law/SHARED_POLICY_NDU.zh.md`。所有失败、不满足预算的候选和数值误差修正都保留在各自的 qualification 文件中。
