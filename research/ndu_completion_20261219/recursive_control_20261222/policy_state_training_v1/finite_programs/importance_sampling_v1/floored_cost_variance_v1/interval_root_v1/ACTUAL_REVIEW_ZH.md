# 有下限成本—方差区间求根器：首次实际验收

三件源码和固定请求先固定于 Git 后，唯一调用新入口。8 个求解调用全部返回；254 项独立检查通过。原始 calls 含每次全部 trace、pending、资源计数、真实可行分布和精确有理值界，完整保留。没有调用旧238项入口、模型、RNG或LP。

| 固定案例 | 实际状态 | 外层/内层迭代 | 含义 |
|---|---|---|---|
| active_positive | value_enclosed | 15/36 | 含严格活动概率下界，gap达到1/1048576 |
| active_zero_A | value_enclosed | 14/44 | 零A坐标严格保留在下界，gap达到1/1048576 |
| equal_cost | value_enclosed | 1/1 | 精确最优值49/2，gap=0 |
| zero_variance | value_enclosed | 0/0 | 精确零方差出口，gap=0 |
| irrational_CS | value_enclosed | 17/33 | 全局界包含7+2√6，根盒包含alpha=0和beta边界 |
| invalid_floor_sum | invalid | 0/0 | 下界和为1的输入明确拒绝 |
| input_domain_unresolved | domain_unresolved | 0/0 | 指定单层输入精度未决，未伪装成不合法 |
| outer_budget_zero | budget_exhausted | 0/0 | 保留真实q0及更好的实际可行incumbent |

独立检查器直接重算概率、下界、C/S/V/Γ，并通过精确有理平方比较验收含√6的解析真值；检查全局LB≤真值≤实际可行UB。最大实际求解计数为12213次有理构造/比较、208644次GCD步、422次整数根调用，均低于预先固定硬帽。没有扩大原迭代、位数或精度预算。

本次闭合的是固定系数的M>=0区间求根与对应失败状态。它与固定批量D>=0的成本份额凸求解器分别对应不同目标。训练时仍需当前贡献二阶矩、成本和目标语义一致；不能由八个有限维案例推断端到端大模型收益。
