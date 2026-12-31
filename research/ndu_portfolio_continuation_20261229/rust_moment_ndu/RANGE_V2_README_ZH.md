# Rust NDU 单调不变域准入 V2：实际结果

本阶段提供一个独立的 V2 准入构造，使若干被原保守条件拒绝的有限 NDU profile 可以进入同一标量点求解器。76 个 Rust 测试通过；8 个扩大范围的 profile 被旧 probe 全部拒绝，在 V2 下完成 256 个基础案例、832 行原生输出和 192 次独立差分检查。科学主报告 passed=true。**外层流水线的原 FINAL_GATE_RECEIPT 仍为失败**，原因是 finalizer 错读成功字段；这个失败没有被重写。

## 数学与代码范围

真实标量方程保持为 H(u)=(1+Δρ)u+Δλ logcosh(u)，风险项使用完整有限结果分布的均值与方差。在已证明逐坐标单调的值域 [-M,0] 内，最坏输入是恒定 -M、最坏即时收益是 -R，因此统一域保持条件可按 ρM−λ logcosh(M)≥R 理解；证明先在全实轴定义 H 的严格递增逆，避免循环使用输出域。

实际 V2 采用可审核的充分下界 (ρ−λ)M+λ g_lower：M<1 时 g_lower=M−M²/2，M≥1 时取1/2，并逐步向下舍入。它仍要求对所有 law 统一成立的 βM≤1，没有实现 law-specific 的尖锐概率门。两个 F64 正数的乘积用106 bit整数乘积作精确 dyadic 比较，避免真实乘积大于1却舍入成1后被接受。收缩常数采用保守上界。

新增构造在 moment_ndu 的独立子模块中；原 V1 构造和 backup 方程保持原样。源 freeze 为 00b0eb549303aaa339f2b37ac95e31c225c732f99f7cdc66a82525b183557e2c。EXACT_INVARIANT_DOMAIN_ZH.md、RANGE_V2_ADMISSION_ZH.md 与 RANGE_V2_PROTOCOL.md 给出证明、实现边界和预定资格。

## 实际证据与失败解释

主依据：[原始科学报告](actual_range_v2/gates_v1/qualification_v1/RANGE_QUALIFICATION.json)、
[原始失败流水线回执](actual_range_v2/gates_v1/FINAL_GATE_RECEIPT.json)、
[执行后只读字段核对](actual_range_v2/gates_v1/POST_EXECUTION_SCHEMA_REVIEW.json)。

四个子阶段 just test、just fix、probe build、科学资格均实际退出0，85个源身份匹配。外层作业1a2c19c3531-49c7-153df退出1：finalizer查询 all_passed，而冻结科学格式使用 passed。只读附录74563a86…确认了字段差异和实际科学通过，新增科学执行与测试执行均为0；本包同时保留两份互不覆盖的记录。

观察到的最大根差1.57965e−14、均值差4.44e−16、方差差2.22e−16、隐式残差4.44e−16、差分导数差1.07058e−11；有限检查中单调性/收缩违例均为0。标量科学检查0.076025秒；这些数值是资格观测，不能替代全舍入误差上界。该版本的 all_roundoff_error_bound 仍为 null。

## 发布顺序与保留材料

本包先于 stationary point、scalar enclosure 和 stationary enclosure。manifest 对 moment_ndu.rs 的前置原标量 blob 与新增子模块后的 blob 分别绑定；它不回写其他阶段的库文件。每个逻辑组列出非机械变更行数，原 gate/source 字节保持不变。二进制和 Cargo target 不复制进 Git，BINARY_RETENTION_RECEIPT 及完整未复制工件身份保留可追溯路径。

这是固定有限模型的域准入和点计算结果，0训练；没有据此证明自然多模态世界模型、神经权重或连续时间控制的全局最优。
