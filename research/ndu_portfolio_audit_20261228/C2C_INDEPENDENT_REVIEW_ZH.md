# C2c 独立审阅与最终候选复核

审阅对象为 `dirichlet_joint_20261228` 的有限联合 law 研究实现。结论限于预先声明的完整有限支持、固定条件 kernel、固定正 Dirichlet prior 与固定正风险参数；不把本次结果写成自然多模态生成的总体保证。

## 最终核验对象与实际执行

本次完整读过核心源码、理论、测试和实验脚本，并独立检查了 KKT 分支及统计事件的适用条件。最后复制源码到隔离目录运行现有完整回归，没有修改作者的源码或 oracle 记录。

| 对象 | SHA-256 |
|---|---|
| `dirichlet_joint.py` | `70ac266fab72f6dc3f9a83e88a2349f952a53649dce16f85824737e2b9a262eb` |
| `test_dirichlet_joint.py` | `948115272eac4d7f4e481244dec9f7a44ab9fbf8b4bf6eec0c4e20575f91af57` |

独立执行 `python -B -m unittest -v test_dirichlet_joint`：**8 项全部通过**，测试内部用时 3.803 秒，包含进程启动的外部计时 5.390 秒。隔离运行的 32 个约束优化器实例中，候选值与最佳被接受 oracle 值的最大绝对差为 **2.834495749226562e-9**，小于既定 `4e-7` 门限。这个数字来自本次独立运行；不同 BLAS/求解器执行中的末位差异不应混作同一个执行记录。

实际收据、原始测试输出、32 个 oracle 的成功/失败状态，以及下面的二进制精确反例分别保存在 [RECEIPT.json](c2c_independent_review/RECEIPT.json)、[test.log](c2c_independent_review/test.log)、[oracle_diagnostics.json](c2c_independent_review/oracle_diagnostics.json) 和 [dyadic_counterexample.json](c2c_independent_review/dyadic_counterexample.json)。收据核验被复制的两份源文件在执行结束时仍与作者目录逐字节一致。

## 数学核验结果

Dirichlet-mixture 对完整联合原子建模，经验中心必须为计数比例，不能用 posterior 平滑均值替代。零计数原子仍占有预先声明的 prior 坐标。真实 law 的某些原子概率为零时，似然比混合为非负超鞅；内点时为鞅。可预测地选择 row 不破坏该结论，但每次条件 law 必须仍为同一个固定 kernel。有限 row 并集和 Ville 界给出的事件同时控制整个 law，因此可以覆盖数据依赖的 continuation；这不能授权在模型、状态语义或评分规则改变后复用旧计数。

对于 `max q·y` 且 `D(p||q) <= r`，复核确认如下分支完整：

- `r=0` 返回经验 law；完整支持为单点时同样退化正确。
- seen payoff 非恒定时，`H(nu)` 严格递减，唯一 seen-only 根必须同时满足 `nu >= max_unseen y`。
- 只有 `max_unseen y > max_seen y` 且 `r > H(max_unseen y)` 时，才需要在未见最大原子上分配正质量；seen 总质量为 `exp(H-r)`，不能丢弃正计数坐标。
- seen payoff 全相同且已经达到全局最大值时，经验 law 已最优，KL 可有松弛。若存在更优 unseen 原子，seen 总质量为 `exp(-r)`。
- unseen 最大值等于 seen 最大值、且 seen payoff 非恒定时，有限半径不会激活 unseen 质量。多个未见最大原子并列时，最优分配不唯一，确定选择其中一个是合法实现。

独立手算的三原子锚点为 `p=(1/2,1/2,0), y=(0,1,2)`，转支半径 `log(3/(2 sqrt(2)))`。转支前的二原子闭式解、等号，以及转支后的 `q=(t/3,2t/3,1-t)` 均已纳入回归。上下 entropic 值分别转成指数矩的线性极值，方向与固定正 eta 的定义一致。

## 两轮实际发现并修复的数值问题

第一轮独立复核发现：`q=(1/2,1/2), x=(0,1), eta=最小正 subnormal` 时，旧小跨度表达式先乘概率、再除 eta，会返回 0，而实数 CE 接近 1/2。作者新增 subnormal risk-span 拒绝分支。

第二轮复核发现：仅检查 risk span 仍不够；概率加权后的指数增量也可能下溢。一个完全二进制可表示、概率精确归一化的反例是

\[
q=(1-2^{-53},2^{-53}),\quad x=(0,2^{52}),\quad \eta=2^{-1074}.
\]

此时 risk span 恰为最小正 normal `2^-1022`，旧表达式却返回 0。均值精确为 1/2，实数 CE 与均值之差至多 `eta*(max x-min x)^2/8 = 2^-973`，约 `1.2526e-293`。这不是无关紧要的末位误差。

最终候选对非恒定 payoff 同时检查 risk span 和实际概率加权指数增量；增量为零或 subnormal 时明确拒绝，并检查最终返回值有限。上述精确反例现返回 `ArithmeticError: weighted risk moment cannot support division by eta`。这是一项明确的数值域限制，没有悄悄替换为风险中性目标。相关旧反例已加入作者回归，二进制精确版本另保留在本次独立证据中。

## 准入边界

本次认可实数优化推导、已声明数值域内的研究实现和这些具体回归结果。F64 仍无有向舍入或总体误差传播证明；残差门限、有限实例 oracle 和模拟覆盖诊断不能替代该证明。零次访问的 row 当前明确拒绝，由上层选择声明的 full-simplex/fallback，不能伪造一个经验中心。

作者实验脚本明确模拟固定有限联合支持和 multinomial 充分统计量。其自适应覆盖记录实际保留 256 条序列中的 3 次全时刻/全 row 事件失败；这个有限模拟没有被当作覆盖定理的证明。本次独立回归没有另行重跑该实验，也没有恢复自然输出数据或验证未知/连续支持。

因此本次结果推进的是有限固定 law 下的 C2c 数学与研究实现，不会关闭 C1b 的真实 decoder 执行闭环、自然 joint-law 数据来源、训练后 kernel 重新认证、或端到端多模态 foundation model 的证据缺口。
