# 后继有限资格清单（源码计划，尚未执行）

直接复用已发表 finite_case_inputs 的九个有理几何：one_axis、infinity_not_l1、hard_wall、zero_root_row、opposite_roots、strict_open_supremum、do_not_add_mean_zero、last_hard_row_matters、nondyadic_optimum。每个固定一次 uniform 数值提议、一次 strict_interior 数值提议、一次独立包含核；不执行原精确字典。对已知闭 optimum P，必须核 L<=P<=U；有正见证的五个案例必须完整证明2048行。无见证不能仅凭数值状态宣称不可行。

增加 H=(e1,-e1)、g=R=e2 的有限例，检查 primary 边界见证可通过而 strict_interior 的零不能排除原弱 hard 问题。原例嵌入96维只约束有效坐标，未使用的零列仍自由，不称整个96维只剩零。

独立证明边界固定包括：小于数值容差但大于2^-160的真实 hard 违反；正根小于外包分辨率时保留未证实；有理相消恰零 hard 的保守未证实；非负 dual 的有效上界；负 multiplier 拒绝；盒外字值拒绝；NaN/Inf拒绝；bool替换epsilon/seed拒绝；零方向不当成功；strict_open_supremum 的2^-20修复系数；全零g的零上界；高位原系数×有限binary64的<18000位包含界。

最后保留单独 PlannedCallback，在真实全局checkpoint前后调用，只有该专用错误可作为计划负例；真实wall/cap/IO失败不吞为通过。所有输出先保存、原字节回读再给独立核。完整预定数量/入口及下一实际请求会在薄接线包冻结；本清单不是“已经通过”的记录，不授权执行当前核心。
