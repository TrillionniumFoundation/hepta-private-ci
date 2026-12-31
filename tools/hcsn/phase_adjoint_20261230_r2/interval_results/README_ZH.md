# 固定时间窗口的伴随资格结果

这里汇总同一冻结源 [c3baa3e](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c3baa3ee1f774b9dee7487b78bd13a60bca09bbb/tools/hcsn/phase_adjoint_20261230_r2) 的两个预先拆分实例。两者都是固定时间、独立初态下的离散观察损失；“一周期”和“三周期”用于说明窗口长度，不代表求了完整四状态周期边值问题。

| 项目 | 一倍旧参考周期 | 三倍旧参考周期 |
| --- | --- | --- |
| 时间长度 | 21.205773051590203 | 63.61731915477061 |
| 固定输入段数 | 4 | 12 |
| 实际执行环境 | 本地审计 CPU 回退 | HeptaRuntime ROG CPU 回退 |
| 模型调用数 | 66 | 67 |
| 科学入口秒数 | 193.739834 | 68.316068 |
| 完整 14 参数差分误差，h=2e-4 | 2.052111e-6 | 3.435553e-8 |
| 完整 14 参数差分误差，h=5e-5 | 1.528686e-7 | 1.996284e-8 |
| 伴随/前向变分参数误差 | 1.223770e-9 | 1.604977e-11 |
| 单样本伴随秒数 | 6.856569 | 2.335136 |
| 单样本前向变分秒数 | 6.373576 | 1.225662 |
| 保留稠密数组字节数 | 8,744 | 24,384 |
| 原实际资格 | 3 个汇总门、9 个实例门通过 | 3 个汇总门、9 个实例门通过 |

一周期原始结果与来源见 [ONE_PERIOD_RESULTS.json](ONE_PERIOD_RESULTS.json)、[ONE_PERIOD_EXECUTION.json](ONE_PERIOD_EXECUTION.json)；细节及作者算术复核见 [ONE_PERIOD_RESULT_REVIEW_ZH.md](ONE_PERIOD_RESULT_REVIEW_ZH.md)、[ONE_PERIOD_RESULT_REVIEW.json](ONE_PERIOD_RESULT_REVIEW.json)。其 h=2e-4 的初态方向相对误差 2.8671e-5，低于但接近事先的 3e-5 门；不能仅展示整体参数误差而隐藏这一项。

三周期原始结果与来源见 [THREE_PERIOD_RESULTS.json](THREE_PERIOD_RESULTS.json)、[THREE_PERIOD_EXECUTION.json](THREE_PERIOD_EXECUTION.json)；完整分析及作者算术复核见 [THREE_PERIOD_RESULT_REVIEW_ZH.md](THREE_PERIOD_RESULT_REVIEW_ZH.md)、[THREE_PERIOD_RESULT_REVIEW.json](THREE_PERIOD_RESULT_REVIEW.json)。其十倍容差收紧的三个梯度块相对变化均不超过 7.612e-11。

两个实例均使用原前向稠密轨迹求反向伴随，验证了参数、输入、初态的有限时间梯度。当前实测均未显示伴随快于已有前向变分；两个 provider 的总时间不能作为跨窗口性能比。稠密数组计数也不是进程峰值内存。

短资格中的非默认 m_ref=.9/coupon_ref=7.1、孤立内部/末端观察和断耦合控制已在较早独立执行完成，本表不冒称重新跑过这些实例。完整周期的初态/周期导数及受保护响应编辑分别见 [周期边值结果](../../phase_orbit_20261230_r2/results/README_ZH.md) 和 [周期响应编辑结果](../../phase_response_edit_20261230_r2/results/README_ZH.md)。

一周期原审阅当时将三周期结果标记为“未知”，那是当时真实状态，保留不改。后续 ROG 结果具有新的执行 ID。之前本地断连丢失的执行仍然结果未知、成本未知；没有被这次成功覆盖。
