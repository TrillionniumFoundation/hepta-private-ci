# Upper32 零质量分块传播

对全部 8 个候选、32 个样本、4 个 upper Cell、80 步保存轨迹，唯一分析执行完成，972 项检查通过，9 个 NPZ、211 个数组保留。[结果与解释边界](package/run/RESULTS_AND_LIMITS_20261221_ZH.md)记录全部候选和预先固定的分块。

零质量系数收益很小：25 步、40 步方案相对各自 no-contraction 对照的中位相对下降约为 7.86×10⁻¹¹、6.08×10⁻⁷；80 步单块没有系数收益，因为系数乘的是零初始误差。保留块内方向和时间顺序可以收紧这些保存轨迹的后验描述，不能把跨分块差额全归给收缩。核心 wall/CPU 为 29.029687171/28.644002493 秒，读回成本另计；没有新原生 forward、law、训练或求解。

40 个文件原字保留，包括[推导](package/plan/ZERO_MASS_BLOCK_DERIVATION_20261221_ZH.md)、[协议](package/plan/PROTOCOL.md)、[原 REPORT](package/run/execution-v1/REPORT.json)及[清单](package/PACKAGE_MANIFEST.json)。冻结期“尚未执行”的记录不被覆盖。本次没有重评 CE 充分条件，不改变前轮 0/8 候选通过结果，不证明整个非线性反馈稳定或 BP 时间优势；发布整理不运行科学代码。
