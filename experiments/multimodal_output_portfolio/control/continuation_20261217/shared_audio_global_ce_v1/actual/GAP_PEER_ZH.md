# shared-z actual GAP：独立保存数据窄审

结论：所审保存JSON算术全部一致，215项数据检查通过。没有执行原scientific source、exp/log、model、codec、projection、solver、H或CI，也没有重选候选或改ref。

## 原件与范围

固定ROOT本地ZIP为Hepta_Shared_Audio_50551487672_Originals.zip，3,710,303 B，SHA256 e035c1757cb048adcffbba279ad98b3836d4ca529d180b457b3b1dfb9b97d42f，先核完整bytes/SHA后只读PROBLEM/BASELINE/CANDIDATE/GAP/COEFFICIENTS五件JSON。
完整复算记录9f3a0a13b8cdc34c8cb199423ef60ee5d8f2dfcb，143,011 B，SHA256 a75dbba372b8c6cc5415da09bdba867ccc9eeff707a5a59b0cd9468a591720a9。保留64行有理梯度、128端点最大点和二次值、各原件SHA及reader负记录。
全ZIP双manifest/SEARCH/PCM/32floor来源由runtime另审，本次不冒领。输入G、152项指数区间和J区间采用已保存原字，不在本次独立重算exp/log。

## 精确复核

- 152正加权项上下端分别相加，精确等于final partition grid；upper_new < lower_baseline成立。
- 用152×64=9728个G加权项的符号选端，正partition分母四角相除，再算(m−2d)/(4K)。64个保存梯度区间全部逐Fraction相等。
- A=1/(4K)，每个梯度两端以delta=clip(g/(2A),box−d)得128个二次最大值；逐坐标max与GAP.rows完全一致。
- 直接Taylor差值上界是Σ coordinate_bound，锚点精确J在差值中抵消；不必再加J区间宽度。连续绝对上界则为J_upper+Σbound。这两保存字段均精确成立。
- gain区间恰为[Jnew_lower−Jold_upper,Jnew_upper−Jold_lower]；旧Q32宽度精确等于215/3138550867693340381917894711603833208051177722232017256448，并与旧解析值的2^-33扰动范围相容。
- 未来新Q32宽度预算恰为gain_lower−2^-31−width_old，且为正。它是严格上界预算，未来还须实际新宽度小于该值并验证实际完整模型门，不能由ideal flag替代。
- 64整数系数与COEFFICIENTS一致且在原盒内；最终聚合在内的已复算有理数最大979bit，低于4096。没有增加新精度或算法预算。

## 主要数值和边界

解析增益区间两端在显示精度下均为2.36762387233701474579105671242723983924e−8，精确不同端点完整保存在记录。
continuous J*−Jcurrent上界为1.81995655340883391268294238898733911591e−8。
continuous J*上界为0.720295138015858669449546417380343767715。
future new-Q32 width严格上界预算约2.32105774360624082000980671242723983924e−8；旧Q32宽约6.85029521786954479e−56。

该GAP仅覆盖固定64对/整盒收益分支/固定law连续松弛及其真实可实现子集；八球只在上界中放松，不证明任意共享网络最优。JSON保留19发生质量下降（SSE增加）、D_min=−1897038，本次没有用逐发生正改善替代原8条件floor，也未重算这些PCM分数。

actual_bias_realization、actual_full_tree_acceptance、actual_new_Q32_width、sufficient_actual_width_preflight均仍null，adoption=false，actual_F32_realizability_proved=false。这些状态与保存数据一致。

## 自有reader负记录

首次误要求direct gap等于continuous upper−J_lower；该式额外加入J区间宽度，是更松而非应当相等的界。查阅冻结continuous_gap正文（只读）并独立复算后，差恰等于1333/3138550867693340381917894711603833208051177722232017256448，已闭合，科学原件未改。
最初本地max-bit标签只统计坐标；最终明确补入总gap/绝对上界并报告979bit。原本地记录保留。没有把这些reviewer错误记成候选失败，也没有重跑科学。
