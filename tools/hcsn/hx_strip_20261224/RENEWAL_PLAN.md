# 有限群体与真实 BP 的距离

固定[两阶段模型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cb74699ddac3e2946851f7c0debe2c08f9f8100f/tools/hcsn/erlang_flow_20261224/cell.py)和[未闭合的问题](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cb74699ddac3e2946851f7c0debe2c08f9f8100f/tools/hcsn/erlang_flow_20261224/SIGNAL.md)。只考虑增益 .35、任意实值驱动、相同的可行确定初态。每帧按已有定义更新就绪人数和边界。终端观测先取边界本身，再取同时观察恢复和边界的光滑函数。

1. 用标记单元的条件差分推导离散群体的精确期望导数，无需让单个 0/1 样本可导。给出一般时长下连续群体 BP 的近似误差，尝试让界与步数无关。分清逼近期望损失、期望梯度与单条样本梯度。
2. 小群体分别穷举全部发放与释放人数，以路径概率自动微分、中心差分和标记单元法交叉核对。在确切穿越拼接处和远离拼接处分别测误差随群体大小的变化，检验是否存在优于平方根的统一速率。
3. 在 HeptaRuntime 的 T4 上用更长轨迹验证时间依赖和有限群体效应，分开报告采样误差。优先选用最后一步或最后两步能够解析积分的观测。保持原模型参数与释放规则，给定相同的外源驱动，不能用另一个合约的结果替代。
