# 原可行域上的精确方差下界与解析加强

状态快照：2026-12-17。原执行 d61ac8 → session 44025 → 214aaa exit0；ROOT完整接收核验8ea78c。8产物1088114B，219839项显式检查，CPU2.080992933秒、wall2.045788614秒。全部原输入后置字节检查通过。

保持原32κ、原费用、原公开信息结构与同一occupancy可行域P。五动作原latent ratio21多面体有30个两级顶点；每个物理child的条件方差对动作分布为凹函数，故最小值可在顶点取得。64个节点各检查全部30顶点，共1920有理案例；二阶矩减均值平方与九叶中心平方和逐项相等。64个下界ν全部严格为正，和约0.016401999471236318。

令g是h(y)=9y/8+y³/64的逆。输入[0,1]上g′≥64/75；公开group的全方差至少为其物理child方差下界的条件加权和。经过两层g，利用原context权重1/8与physical reach≥1/32，得到同一整个P上逐点统一差

D = (4/5625) Σν = 0.000011663644068434716…。

上一批原始K16对偶上界B0覆盖整个P上的去方差目标V0*。逐点统一差允许先比较Vν(u)≤V0(u)−D，再取同一个P上的supremum，因此原NDU*≤B0−D。不能从任意已经包含方差的其他上界扣D，也不需要再加K16网格误差。

新implicit上界为0.644242546748229，已验证可行值仍为0.6269311477944751，严格最优性gap区间为[0,0.017311398953753953…]。这是小幅但严格的改善，未证明全局最优。mean/MV原上界及三个profile的九组候选gap完整保留。

本次没有新LP、R、inverse或模型调用。另保存952条加强inner cut，136条root cut保持不变；这些加强cut只是准备，尚未新求解。随机源、F32部署、encoder/decoder联合训练与全仓完成均未据此关闭。

[完整推导](../continuous_policy_exact_variance_floor_v1/ANALYTIC_BOUND_ZH.md)、[实际结果](../continuous_policy_exact_variance_floor_v1/actual_one/RESULT.json)、[全部1920案例](../continuous_policy_exact_variance_floor_v1/actual_one/VARIANCE_FLOORS.json)、[ROOT正常核验](../continuous_policy_exact_variance_floor_v1/ROOT_NORMAL.json)。
