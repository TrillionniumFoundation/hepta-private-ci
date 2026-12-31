# API 草案 V1

IntervalPointOracle(G,columns,ownership,context,*,limits=None,trace=None)
输入形状继承旧 exact core，不 import 或修改旧 core。
columns=(j,w,((alpha,beta),...))；j连续唯一；ownership互斥完整；context64hex。
query(u,round_number) -> exact Fraction endpoint energy/left/right；u=1 right=null。
column_bounds(u,worker) 暴露同一 vectorized pipeline 中间区间供合成包含性检查，不做逐列 exact fallback。
query 为 canonical reduced hex Fraction；reply bounds 为 finite canonical float.hex；
strict duplicate-key/roster/context/round/u/worker completeness 检查。

solve(...,target_gap=Fraction(1,10**6),max_rounds=96,limits=None,trace=None)
返回 lower/upper/gap,best_u,bracket,cutoff,distance²,termination,target_gap_met。
termination=endpoint_optimum|target_gap|derivative_uncertain|round_budget。
endpoint_optimum 保留能量区间宽度。
caps:768cols,8workers,8192lines,8192fractionbits,5Mexact,50Mfloatendpoint,96rounds,32768Bmessage。
所有初始转换与逻辑输入分发、逐轮消息和 partial failure work 分别记录。
physical_network_measured=false,node_honesty_proven=false,stored_weight_optimality=false。
一次新合成资格；旧31不重跑，真实NPZ/actual不执行。

