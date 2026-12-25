# 七列保存表 LP：固定资格执行记录
## 已完成
11 个 payload 与 SOURCE_MANIFEST 先创建为不可变 Git blobs，全部全文回读相等；随后仅一次纯会话 ECMAScript 调用 runSevenLPQualification()。
原 source manifest 的 SOURCE_ONLY 状态保持交付时历史，不回写。本记录和原始 QUALIFICATION_RESULT 是随后发生的合成资格事实。
12/12 符合预声明：7 正常返回、5 指定异常。正常返回包含被拒绝的候选证书，不等同于七个可行解。
没有 H、host、模型、AD、exp、log、训练、随机取样或 ref 写入。单次观测 11344 ms；没有据此作性能或 OS 预算保证。
## 数学核实范围
Q01：两互补列各 1/2，目标 9，baseline 为 10；精确 primal、dual 和原七列 reduced costs 相接，gap=0。
Q02：pixel 行六系数全部为 1，任何非 baseline 质量都会违约；唯一可行点为 baseline，精确值 10。
Q03：P1078/C512 分离的缩小手例，P 改善但 C moment 不严格改善，两个标志保持不同。
Q04：不可行 primal 在 pixel row 2 拒绝。Q05：错误 dual 只能得到 feasible_only，不能宣称最优。Q06：奇异基明确异常。
Q07：完整 512 顶点算式下均值 pixel 为 −255/524288，而最坏同 μ 支持为 +767/268435456，候选拒绝。
Q08–10：错 ID、错列顺序与非有限 F64 字值均按指定入口拒绝，部分费用保存。
Q11：原 normalized 值相同但 raw MAC 增加 1/549755813888；四指标 LP 可精确最优，而 saved_recovery_candidate 必须 false。42 个 raw payload 的 adapter 回转与原 packet 完全相同。
Q12：integer_ops 帽为 0，第一次操作预约登记 attempted=1 后拒绝；此前全部结构/整数检查保留。
## 计费与保存
12 个 Work 全部保留；合计登记 integer_ops 907348、integer_checks 624417、gcd_steps 225、word_decodes 75461、coefficient_cells 87234、exact_rows 5194、determinants 80、float_ops 93347、pivots 5、bases_attempted 8。
计费量包含指定失败的预约；不是每个原语都已经完成的硬件指令计数。每个实例的原帽未变；合计最大整数位数观察为 2184，不冒充所有 32768 位边界实测。
fixture 五个 packet 单列 278250 个 word、55650 ID 和 5511216 B hash 输入。adapter 单列 534240 B payload hash、1102244 B packet hash、66780 次固定 fixture 写入。
原始结果 28769 B，SHA256 90a24634e28433854e27257e4824b3e332f30854d13166aa7bf6f6dcdad44b69；完整 first_error、not_run、每例 Work、输出分数和 42 个 payload pin 均在文件内。
## 尚未完成的真实应用
没有读取或求解真实七列重评分结果；实际 plan、七列 solution、dispatcher 均 null。来源 packet 只有在 Root 完整核收原 RESULT/MF/epoch/H/14 NPZ 后才可固定。
本次资格直接调用生产提案/精确验收/word admission/byte adapter；actual-mode 来源终态门与 runSevenSavedCatalog 文本包装只有静态核查，未冒称本次合成资格实际覆盖了这些门。
新入口已可消费固定保存字值，不代表连续 Torch 计算的理想误差界、physical q+、选择开销或完整策略部署已认证。
