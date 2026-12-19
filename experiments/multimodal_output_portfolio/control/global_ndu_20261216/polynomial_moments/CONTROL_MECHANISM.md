# 嵌套梯度偏差会把有限 NDU 控制推向错误的最优点吗？

本验收给出一个明确的有限控制机制例子。它使用完整有限概率枚举和确定性的期望梯度更新，
没有随机 SGD、GPU、多模态数据、神经网络训练或新增科学 cohort。
它把已发现的嵌套估计偏差与真实控制目标损失联系起来，不把组件验证宣称为全模态全局最优证明。

## 固定目标、估计器与运行协议

控制量 theta 在 [0,1] 上改变 child Bernoulli(theta) 的分布，child mean 为 theta。
取固定多项式 psi(y)=0.4y+0.1y^3 和确定性代价 theta^2：

\[
J(\theta)=0.4\theta+0.1\theta^3-\theta^2,\qquad
J'(\theta)=0.4+0.3\theta^2-2\theta.
\]

因为 J''(theta)=0.6theta-2 在 [-2,-1.4] 内，J 严格强凹，唯一内点驻点是该有限问题的全局最优：

\[
\theta_*=(10-2\sqrt{22})/3
\simeq0.206389493451046963622913257637.
\]

child batch 大小固定 M=4，单样本 score-payoff 梯度 G_i=X_i/theta，故 E[G_i]=1。
同 batch 估计使用 psi'(mean X)*mean G；cross-fit 使用两个独立 batch。
新的 distinct-index 方法对每个世界实际调用 [已验证 kernel](README.md)，并统一减去确定性代价导数 2theta。
对应的三个期望梯度分别为：

\[
g_{same}=0.41875-1.83125\theta+0.1125\theta^2,
\]
\[
g_{cross}=0.4-1.925\theta+0.225\theta^2,
\qquad g_{distinct}=J'(\theta).
\]

脚本先在五个固定有理数 theta 上完整枚举 16 个 Bernoulli 世界，用 Fraction 严格核对上述公式。
此后预先固定三方法、两个共同初值 0.1/0.7、共同学习率 0.2、每轨迹 200 次更新。
每一步再次对所有 16 个世界积分；cross-fit 用独立期望乘积，distinct 方法调用真实 NumPy kernel。
所有状态与更新使用 float64；参考根用 80 位 Decimal 闭式加独立二分法校验。
真实 J 与 regret 从实际 float64 状态的精确 Decimal 表示计算，不将负舍入误差截为零。
全部六条 201 点轨迹保留，未早停、未投影裁剪、未选最佳迭代或改变超参数。

## 已执行的结果

Python 3.12.16、NumPy 2.3.5、CPU 单线程，实际运行约 0.772 秒；源代码为 170 行。
验证状态 passed，完整回执为 `control_mechanism.json`，两份执行源码的 SHA256 保存在回执内。

| 方法 | 两初值末点在显示精度下一致 | 相对真实最优的 J 损失 |
|---|---:|---:|
| 同 batch | 0.231974818060954 | 约 0.000612402681656 |
| 独立 cross-fit | 0.213100061368812 | 约 0.000042213280662 |
| distinct-index kernel | 0.206389493451047 | 两轨迹分别约 3.6234e-33、4.1832e-34 |

新 kernel 对真实最优控制的最大末点误差约 6.215e-17；运行中期望梯度与闭式的最大差约 9.557e-17。
两个 biased 方法从 0.1 出发越过真实最优后分别出现 78 和 73 次真实 J 下降；新方法两轨迹均无下降。
完整原始轨迹及 float hex 状态同时保存，不用表格的显示精度替代真实证据。

这说明：即使 child mean 的梯度本身无偏，嵌套乘法仍可改变控制的稳定点；独立 cross-fit 消除协方差后，
非线性导数的 Jensen 偏差仍可留下真实效用损失。在这个固定多项式、IID、有限控制例子中，distinct-index
构造恢复了正确的期望梯度，并实际收敛至真实最优的浮点邻域。
它没有证明随机梯度轨迹也单调，没有消除高阶方差、模型误差、非多项式近似误差或 learned critic 偏差，
也没有把有限一维结论推广为任意多模态最优 portfolio 的定理。

复现命令：

```bash
python -B verify_control_mechanism.py --output control_mechanism.json
```
