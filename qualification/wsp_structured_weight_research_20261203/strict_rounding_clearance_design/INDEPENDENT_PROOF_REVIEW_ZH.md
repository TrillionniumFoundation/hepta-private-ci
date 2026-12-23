# P / P+ 固定余量：独立静态审阅

状态：PASS_STATIC_SOURCE_PROFILE_REVIEW。这里没有运行新 QR、NN、DP、权重候选或常数数值脚本，也没有授予修改后方法的实际收益结论。

全文复核根作者的 METHOD_ZH.md（SHA256 `0ea1010a66091821e5f14dc668ed3c76a31b2ff5773b0278bff9776b35379edb`）和 EXACT_CONSTANT_CERTIFICATE.json（SHA256 `106b2ee0ae428a32b3aef228bf3506919936a3ca5d0818eac2acf8b23511b802`）。同时逐段读取原 solver.rs、full_network_planner.rs、full_network_strict.rs、full_network_strict_rows.rs；四者的原件 SHA 与证书 source_pins 一致。

独立核对：

- 先通过原实际存储半径门，才得到 ||q0||<2、||qstored||<3、||delta_eff||<1。RNE 的逆向绝对误差满足 e<=u(3+e)+eta，因此每字 |e|<4u；不能先假设 QR 提案在半径内。
- 每条真实 strict 行至多两个 H49 块，l1<=98、l2<10。由 ||d||<2 得完整绝对乘积和<20，采用 294 次乘加的宽界没有漏掉 147 次累加中的零乘积。
- 147 乘加的每个精确乘积<2；部分绝对和<20，考虑舍入后<21。最终减法的有限域<277。因此这里使用的有限 RNE 误差桥不会自行引入溢出。此观察只覆盖最终完整扫描，不能升级为全部 QR 内部运算永不溢出的证明；仍要求求解器正常有限返回。
- dot 误差、RHS 减法误差、实际参数存储偏差三项分别为 <5900u+295eta、<=277u+eta、<392u，合计 <2^-40。原 FEASIBILITY_TOL=F64(1e-10)<2^-33 没有被删掉。
- P+ 从已经向上取整的语义 RHS b 加精确 2^-30，再取最小不小于它的 F64。故 P+ 与 P 的间隔至少为 2^-30，原 P 的余量严格大于 895*2^-40。不能用未上舍入的原公式 RHS 替代 b，也不能转而对 P+ 要求零容差精确可行。
- 原 solver 的最终完整扫描先将当前 point 写入 Outcome，再成功返回；正常成功路径之后没有另行重构或替换 point。其最终 scan 覆盖所有行，而非只有 active rows。

必须在实现与资格中保留的条件：原 P 全量不变；P/P+ 完整 wire、行顺序和逐字系数绑定；唯一固定 clearance；P+ 的 RHS 仍须在原 256 范围内；超界报告 unavailable，不能裁剪；精确验收实际存储 delta_eff；最终原全状态 floor、严格 root>0、完整字节恢复照旧。任一前提或数值求解失败只排除当前固定充分分支，不是全 Q147 权重不可行证明。

旧两图已有 3 条负余量、0 个候选前向、0 接受。后续仍使用这两张已见开发图，不把重新资格当作新泛化样本。
