# 均值边界锚定：四组 Colab 对照结果

冻结源码：[295198863a476b79378098d87fc356d25941c3bd](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/295198863a476b79378098d87fc356d25941c3bd/experiments/multimodal_output_portfolio/ce_mean_anchor_v2)。执行日期为 2026-12-18（America/New_York）。科学执行使用普通 hepta-runtime Colab，单次派发，无拟合重试或超参数修改。

## 改动与实际结果

保留原 96 个完整 quadrature rows、风险域、费用、两种 ridge、三次特征和 Newton 求解器。唯一参数化变更是固定零风险截距：
\[
q_a(\eta)=\mu_a+\sum_{j=1}^3\beta_{aj}(\eta/2)^j,\qquad
\mu_{\rm safe}=1/2,\quad\mu_{\rm risky}=3/4.
\]
两个均值从原完整训练 law 计算，没有使用独立评价标签。所有四个 fit 在评价前保存。

| 组别 | 原 33 点最大 regret | 固定 4097 点最大 regret | 密网格错选数 | 零风险 regret |
|---|---:|---:|---:|---:|
| baseline，λ=1/64 | 0.250000000000 | 0.250000000000 | 340 | 0.25 |
| mean anchor，λ=1/64 | 0.206408583290 | 0.223833393959 | 328 | 0 |
| baseline，λ=1/256 | 0.250000000000 | 0.250000000000 | 340 | 0.25 |
| mean anchor，λ=1/256 | 0.032100634521 | 0.111621947664 | 159 | 0 |

均值锚定修复了边界，但保留正风险下的策略误差。baseline 在低风险区间错误选 safe；mean anchor 的错误区间移到真实切换点右侧，延迟切换到 safe。原 33 点网格明显漏掉第二组 anchor 的峰值，不能只报告 0.03210。4097 点结果也仍是网格结果；连续区间分析另行提供，不以密网格充当解析上界。

原完整 ridge 目标在施加约束后分别上升 0.023399695315417746 与 0.006817715865487406。报告保留固定截距的 ridge 常数；没有把中心化后较小的目标伪称为原目标改善。

## 工程与数值核验

四组完成，全部声明的数值核验通过。两个 baseline 的完整系数与 v1 逐个浮点值相同。四组合计 26 次 Newton 更新。mpmath 70 位参考独立微分原 outcome 目标；anchor 仅检验自由坐标的驻点条件，固定截距坐标的梯度完整保留。参考梯度的绝对误差上界仍为 null，因此残差除以 ridge 仅是附带条件的数值诊断。

收件独立复核检查 35 个 ZIP 成员、9 个冻结文件、82 条 TRACE 和 98,328 个保存的 GRID 标量。全部原分数、决策、regret、预测误差、接受步和原目标比较均保留。独立复核不重新拟合或抽样。

实际 science wall 2.530022642 秒，user CPU 2.10576 秒，system CPU 0.038856 秒，峰值 RSS 43,424 KiB。512 MiB 为 address-space 上限。Python 3.13.18、NumPy 2.4.6、mpmath 1.3.0；没有安装依赖。正常资源释放已确认。

## 范围与文件

这是四个 scalar critic 的精确有限 law 拟合，不是自然媒体模型训练，也不是独立内容泛化。拟合后的改进不能自动推广到风险相关或策略变化的 target。若 \(X_\eta=r+D V_{\rm child}(s',\eta D)\) 随风险变化，均值 anchor 应取实际 \(E[X_0]\)，不能混合所有风险 rows。

- 完整结果、系数和 traces 位于 results_v2。
- COLAB_PUBLIC_RECEIPT.json 记录实际执行与资源；INDEPENDENT_VERIFICATION.json 记录独立原件核验。
- GRID.npz 保存全部 4097 点输出，未丢弃正 regret。
- 原交付 ZIP SHA-256：0335a87764b8bb7805b764220e4f08a1c1c3d4d195e2a3c6aa8157778e419546。
- 结果 JSON SHA-256：41cbce3f9c98267b560d66c562caffdae919e8da8f531951ad636f21a1d7afd1。

## 连续区间审查

独立 Fraction/Sturm reviewer 已处理全风险区间 [0,2]，包括全部根、重复根、根簇和浮点评分不确定带。两个均值锚定模型的实数策略 sup regret 分别严格位于 [0.22445829317765261745, 0.22445829317766195067] 和 [0.11172334708512667977, 0.11172334708513664797]。基线两组仍精确为 1/4。原 4097 点值略低于连续上确界。

完整方法、可达 binary64 输入和条件浮点边界见 [连续区间独立审查](independent/ce_anchor_continuous_review.md)。同目录保留 reviewer、读取未来系数前的解析边界案例和逐点 GRID 读回。

![均值锚定的剩余策略误差](figures/CE_MEAN_ANCHOR_REGRET.svg)
