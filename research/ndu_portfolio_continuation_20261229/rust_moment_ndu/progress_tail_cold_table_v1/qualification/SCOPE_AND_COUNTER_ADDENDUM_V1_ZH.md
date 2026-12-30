# 包围范围与诊断计数：原 V1/V2 的限定补充

这是 SOURCE ONLY 独立补充。原 progress_tail_cold_table_source_v1/v2 每份源/理论/协议原字节保留。本补充纠正两处过宽表述，不改变数值核、计费规则、容差或执行门。

## 区间多项式与图值域的不同保证

令 I 是向外计算的 continuation+reward 区间。窗口覆盖 I 时，节点区间、完整 I 的 Newton 区间计算与四阶余项给出 P_pre，其中 g(I)⊆P_pre。这里包含全部 RHS 区间；没有假设三次插值多项式单调。

全图 B=min(M,L+H F) 包围的是该合法图的真实最优值、完整所选策略值、动作值和 WAIT 中间值。最终 P_post=P_pre∩[-B,0] 保证保留这些图值。它不必包围整个 g(I)：I 可能含并非该图任何真实后继/费用组合的过宽端点。原理论 §4 的“求交。因此包围全部 g(I)”由以上两句替代；原 §6 的备份正确性也是针对该图真实值的归纳，不是对任意独立 next/reward 输入的函数区间宣称。

严格归纳为：已包围真实后继值→真实 RHS 属于 I→真实备份值属于 P_pre；图的结构界独立给真实备份值∈[-B,0]，所以求交保留它。所选策略传播另做相同归纳，不能借最优区间取代。冷节点标量根沿原核在[-M,0]求解，不使用图 B 裁剪；它们与图查询的角色分开。

新增 private arithmetic Rust 夹具故意把实际图点 -0.1 包在 I=[-4,-0.1]，设合法代表点的 B=0.5：g(-4)<-0.5 可被裁掉，而 g(-0.1) 仍保留。这个夹具不是把所有 I 值宣称可达，也不是通过公共 parser 创建不合法图。另一个完整 RHS 夹具明确断言其端点根包围在[-2,0]，故该例的全部 g(I) 确实在最终求交域中。两者共同防止资格把图语义和无条件函数区间混淆。

## 每个诊断字段的时点

| 字段 | 实际增加时点 | 失败时含义 |
|---|---|---|
| cold_grid_roots | 调旧标量核之前 | 尝试次数，可能含最后失败根 |
| fallback_backups | 调旧备份之前 | 尝试次数，可能含失败回退 |
| coefficient_windows | 差商运算与 push 完成之后 | 完成的系数窗口 |
| geometric_rows | 该行乘加与 push 完成之后 | 完成的几何系数行 |
| exact_zero_nodes | 识别 g(0)=0 后、push 前 | 识别次数 |
| window_rejections | 完成窗口不覆盖判断后 | 完成的覆盖拒绝 |
| interpolated_backups | 多项式+余项检查后、最终 clip 前 | 已完成前段算术；clip 仍可能失败 |
| cached_tail_lookups | 两端粗界算术后、最终 clip 前 | 已完成前段算术；clip 仍可能失败 |
| cold_setup_started_at | Numeric::new 前记录共享 counter | 已开始冷构造 |
| cold_setup_operations | 整个 Numeric::new 成功后作差 | None 表示没有完成，不表示花费为零 |

共享 completed_operations 沿原 tick 先加一再 checkpoint；失败计数含触发拒绝的 tick。原 NUMERIC 的字段保留旧实现语义，不能用新 TABLE 字段伪造旧统计恒等式。独立 codec 的严格等式只检验完整成功输出；失败保留原始 error/两组诊断而不套成功等式。外部全部物理成本也不等于这些诊断计数。
