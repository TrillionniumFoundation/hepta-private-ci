# 数学到实际资料及源码的映射

状态：source-only。该目录没有 EXECUTION_REQUEST，没有 checkpoint 写入器；admission_stub 恒拒绝。全部算法未 import、未调用、未做数值或功能资格。

## 输入接口

| 几何核输入 | 实际资料位置/含义 | 当前绑定状态 |
|---|---|---|
| u86 | 已完成 PRIMAL_POSTERIOR.json 的 normalized86，86项含最后bias | 原件4868B，SHA aca39727edf7211a6a8e99a37cdcc4700d192c2c88a4269acc9298ea41b4871e |
| current_body48×86 | e6 checkpoint 的 W1 各行85项加b1 | checkpoint身份 e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4；尚需冻结原解码器和逐字张量映射 |
| current_head4×49 | 同e6的四个W2行48项加b2 | 同上；不能把旧head Q147数组误作全部196 |
| original_head_reference4×49 | 原 R4 门真正绑定的 reference | 必须恢复原gate/anchor来源，不能选择R3替代 |
| original_body_reference48×86 | 已定义的body/full-model预算的reference body | 当前未绑定；缺失就 BODY_REFERENCE_UNBOUND |
| κ_min | 预先声明的非负有理缩放下界 | 未冻结；κ_min=0只作闭射线下界 |
| body_budget_squared | 原已授权body半径平方，或None | None仅输出必要距离，不做采用结论 |
| receivers48 | 每个source一个预先固定且不同的receiver | 未冻结；不在核内搜索48×47 |
| head_budget_squared | 原head门的完整半径平方 | 必须与原gate一致，不从旧数字猜测新合同 |

完整 source binder 必须同时固定原 XBAR 特征次序、597行身份、normalized86正margin原结果、当前checkpoint、原reference、所有写参数的索引顺序与原gate。该binder尚未编写，数学核不能绕过它直接成为科学请求。

## 源码对应

body_ray_table 对每个j构造 D_j=Aκ²−2B_jκ+C_j，使用精确 max(κ_min,B_j/A) 取闭射线最小值，全48条返回。原dot/平方均是 Fraction 四则，没有sqrt、LP、方向扫描、exp或tanh。

head_merge_lower_bounds 对48个预先固定(j,k_j)，完整包含其余46列、source列、receiver合并和head bias。分别输出四维v自由与v3=0的几何最小值，不返回readout或checkpoint。

这些必要门明确命名 necessary_unrounded_*。从未舍入下界得到存储F32全域排除，还必须有整个域的有效舍入半径E并检 D_min>(ρ+E)²。源码没有偷偷把浮点舍入误差设为0。

## 静态操作数展开

若正常完整返回，body48阶段为12662乘、12614加、4224减、48除，共29548四则。若同时计算预冻结48个receiver的head下界，再加1012乘、1300加、772减，共3084四则，总32632。计数来自源码固定循环的解析展开，不是实际执行观测。

decision_order只记录显式决策比较；输入验证、异常条件、计数器维护与Python/大整数指令不混入四则账。缺省上限200000包括已标记decision_order，规范化分数上限8192位；这些是草案防失控参数，不是已资格运行预算。完整数据binder和父封套冻结时必须另行确认。

所有48条应分页完整保全。8192位分子/分母的有理字符串连符号/斜线不足5000字符；按每条body记录64KiB、head记录32KiB的保守字节封套，48+48条不足4.5MiB，加元数据可以冻结8MiB总输出、单页≤512KiB。最终writer必须对实际JSON字节检查，不只依赖理论位数。

## 下一次执行的最小前置

1. 恢复原head reference和明确body预算语义；不能因半径不合适改anchor。
2. 冻结κ_min与是否启用receiver表；记录48或48+48个解析结构假设。
3. 独立审实际decoder、Fraction输入与完整source pins、资源封套和一次请求。
4. 正常可用计算通道中单次运行，保存全失败与必要下界；仍0模型候选、0Actor、0DP、0训练。

未来目标是尽早识别“分离存在但参数实现太贵”，不是用该几何表代替实际动作或价值验收。
