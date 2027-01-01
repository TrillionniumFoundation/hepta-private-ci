# 七坐标规范与连续耦合动力学的直接接线

`FeaturePhaseNetwork` 将已经证明的两个 Call/F/G 参数等价方向消去，接入同一个两层受迫 ODE，而不改变其向量场、层间耦合或积分程序。

设固定金融期限为 m_ref，固定票息为 C_ref。七坐标顺序为

\[
\xi=(rm,\delta m,\sigma\sqrt m,\alpha_*,\tau_*,\ell m,P_*).
\]

原八坐标顺序为

\[
\eta=(rm,\delta m,\sigma\sqrt m,\alpha,\tau,\ell m,Cm,P).
\]

在同一个 m_ref 下，接线就是插入常数 C_ref*m_ref。对每层选取原八列的 `[0,1,2,3,4,5,7]` 即得七坐标完整导数；两层对应十四个参数列。此后保留所有输入列及四个初态列。不存在将原始九参数的 coupon/maturity 导数简单置零的操作：原参数到规范坐标的导数仍由 `FeatureChart.from_theta(..., with_jacobian=True)` 完整提供。

两种等价关系对每个固定实际资产的 Call/G/F 都成立。层间只通过这些特征传递、资产参考固定、输入与初态相同，并且共同继续域中的 ODE 解唯一时，两个参数代表产生同一完整耦合轨迹。代码仍对实际规范端逐项准入；没有把理想实数等价当作 F64 边缘接受规则相同。

## 实际验证

```sh
python3 -B tools/hcsn/phase_network_20261230/verify_feature_chart.py \
  --output /tmp/hcsn_phase_feature_chart.json
```

本轮输入为四个固定区间，各长度0.6；目标为显式给定的上层状态，不使用作者 `qualify.py` 的训练目标。10项检查通过；完整原始结果及全部依赖 SHA-256 在 [FEATURE_CHART_RESULTS.json](FEATURE_CHART_RESULTS.json)。

| 结果 | 数值 |
| --- | ---: |
| 七坐标与等价原参数的整个四状态轨迹差 | 1.14e-13 |
| 上层预测差 | 2.69e-14 |
| 原输入梯度保持误差 | 1.06e-15 |
| 原初态梯度保持误差 | 9.95e-15 |
| 两档十四维完整损失梯度差分相对 L2 误差 | 1.55e-8 / 3.55e-8 |
| 整个资产图的两层 log-distance 下界 | 0.2030 / 0.1293 |

敏感度数组的列数也按十四参数、各段输入、四个初态的顺序检验；由返回敏感度重新计算的损失梯度与接口输出一致。复数目标被显式拒绝。

示例：

```python
network = FeaturePhaseNetwork(maturity=1.0, coupon_ref=6.39)
coordinates = network.chart.from_theta(original_two_layer_parameters)
result = network.loss(coordinates, inputs, target, gradient=True)
# result['gradient'] has shape (2, 7).
# result['sensitivities'] carries 14 + len(inputs) + 4 columns.
```

这完成了已识别特征规范与连续耦合训练链的接线。当前实现积分前向变分方程；参数更多时，规模化反向伴随或自定义 VJP 仍须实现并比较实际成本。有限时间梯度、单细胞自主 Hopf、耦合网络长期动力学和真实任务质量各有自己的验证范围。
