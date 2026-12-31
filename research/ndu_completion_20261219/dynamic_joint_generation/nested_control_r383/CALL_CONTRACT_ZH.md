# 组合器调用合同

该接口拼接同一个声明实数目标的完整上界和可行见证下界。数学证明见 NESTED_CONTROL_THEOREM_ZH.md；源码为 nested_control_cover.py。完整独审与尚未执行的16项手算菜单保留在 SOURCE_REVIEW_AND_HAND_SPEC.json。

## 参数语义

allocation_value_modulus 的 inverse_slope 参数必须传共同根域上 H'(q) 的正下界 m。函数除以 m；不能传 H^{-1} 的 Lipschitz 上界 1/m。名称保留以保持独审原源逐字不变。

inner_value_gap 的单位是 Q=H^{-1}(F+delta*r-C) 的值。来自 F 空间 FW gap Gamma 时先取有效上界 eta=Gamma/m；只有真实单点内层动作集才直接令 eta=0。

每个样本 band 是同一完整动作的严格值带；binding 和 control_id 仅标识对象，不证明值带、可行性、同情景联合分布或资源成本。调用者必须保留其实际来源。

## 完整域与上、下界

ALL_VERTICES 必须逐 canonical ID 覆盖整个矩形盒的全部不重复角点。SYMBOLIC_LATENT_CLASSES 另须完整事件、payoff、费用及控制域在 latent 交换下不变，不能仅凭 mask 边际相等使用。

每个 cover 均保留整个 [0,1] 的无洞划分；本实现每份 cover 使用统一 Lipschitz 常数。eligible_ids 只决定下界见证，不删除任何叶的上界。STOP 是独立合法直接终值带，平局时优先保留 STOP。

MACHINE_SUBSET 的值仍是声明实数目标在已准入控制处的值，不是实际机器数值目标。后者需要完整控制映射、全域误差界及实际数值见证。共享神经策略实现性、完整递归和真实 setup 另行接合。

## 有界输入与失败保留

沿用2048-bit外部有理数和16384-bit work 门；派生 hi+eta 也必须通过内层 cover 的2048-bit外部门。各自合法的 hi、eta 可能相加后被准确拒绝，不能声称所有初门输入保证成功。4094-bit 分母的确定负例已保留。

至多32份 cover、每份129 anchors和128 leaves。失败 journal 保留已完成 cover、当前 sample index、selected/prepared 前缀和内层 started/completed；不同阶段的记录数不得混用。

本组合器不计算风险、H逆、模型或 provider。原 allocation20、FW20、geometry13 的实际通过不计为本组合器执行通过；16项手算菜单当前只作为预先声明的资格设计。
