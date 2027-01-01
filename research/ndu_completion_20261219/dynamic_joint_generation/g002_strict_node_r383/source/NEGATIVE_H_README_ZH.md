# 原费用下的严格负半轴 H 求逆

新增 `strict_negative_h.py` 和固定21输入 `negative_h_cases.py`，复用本目录原 `strict_h.py`、`dyadic_interval.py`；旧公开 [-4,0] 求逆合同不改。

显式目标为 SOURCE_COEFFICIENT_REAL_LIFT 或 PROFILE_PARAMETER_REAL_LIFT。两种 a 不同，不能混用。
允许 -2^20 ≤ rhs_low ≤ rhs_high ≤ 0，输出精度16至128位，输入宽度须≤(a-b)·2^-q/4。
依全局负侧导数界、log2正项级数及有理指数尾界给出向外区间；最多21次中点H计算。
所有费用维持原单位和数值，固定原T0/T1账单在21输入中保留。

新 API：`inverse_negative_interval(rhs_low, rhs_high, target, output_bits=80, journal={})`。
参数须为显式 Fraction；每次调用使用新的调用方 journal。拒绝与失败保留已完成的算术前缀。

完整源码、证明、历史修订和21输入：Git blob e8e203395e421ccbb11fee3a6130c6a4e4e1983b，64094 B，SHA256 1eaea841f0dcc3621d8e6af12164c57aaa6bf63613d41d9c10b5dbab5d967c31。
本提交发布的是已审源码；独立物理资格尚未执行。实际资格及完整原始记录另提交，不从源审继承 PASS。

确定性单原子动作可用 F(Y)=Y；随机组合仍需各自净payoff law的保序条件。
本模块不执行模型、训练、质量评分或最优策略搜索，也不提供浮点模型与精确实数的误差桥。
