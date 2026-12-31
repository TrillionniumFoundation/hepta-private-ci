# 有限 jump 强度风险算例核

这是独立的 **SOURCE_ONLY** 数学库，尚未调用任何候选函数。父非凹分配器及其实际结果保持原字。本包没有新的运行器、云分配或审批签署；root 可以对现有有限 owner 作小幅显式适配后首次运行。

## 目标和输入

在四维 simplex 上，原始输入 `r` 是非 jump 的线性系数。每个互斥标记保存完整原子通道模式、强度 `lambda0 + lambda_a·a`、reset 后状态/critic/value、一次费用及预算变化。净创新为 `d=after.value-current.value-fee`。库计算并保留

`mean0 = Σ lambda0*d`，`r_total = r + Σ lambda_a*d`，`c0 = Σ lambda0*d²`，`c = Σ lambda_a*d²`。

实际目标为

`mean0 + r_total·a - aᵀRa/2 - beta*(sqrt(1+||z0+La||²+c0+c·a)-1)`。

因此本包保留 jump 均值的常数项 mean0。它不影响分配，但不应在跨状态或收费比较中悄悄删除。其他与动作无关的完整 HJB 项不在这个有限算例的值中。

标记模型是 **显式有限 fixture 的假设**，不是对真实环境联合事件完备性的证明。`registry.patterns` 与 `marks` 必须一一对应；共同事件有自己的整体状态与一次费用，不能以单事件值相加。当前控制不能改变 beta、reset 映射、费用或 critic。每个标记强度在四个顶点非负，因而在全 simplex 非负。零强度标记仍保留。

比较门要求 `|d|<=innovation_bound`、`beta*innovation_bound<=1-margin`、`0<margin<=1`。这证明登记创新盒中的代数充分条件，不证明真实 BSDE 的所有未来创新都在这个盒内。不同标记的事件本体由输入声明，不能用该声明冒充物理校准。

## 四个全局例和六个诊断

1. `zero_jump_parent_regression`：父 `positive_quadratic_known` 的七个数值字段逐字相同，新增空 jump 模型。beta=0，因此 curvature 和完整细分规则也与该父例相同；原确值参考为 9/16，最优点 (3/4,1/4,0,0)。
2. `controlled_birth`：R=I/32、beta=1/2、λ=a1、d=1。a1=0 时事件消失但其方向均值和风险效应仍保留；边上二阶导数为 1/16>0。最优点 e1 的理论参考值是 95/64−sqrt(2)/2。
3. `joint_fee_budget`：memory、readout 及其联合事件三个互斥标记，含负的强度线性系数但所有顶点强度非负；联合事件拥有独立 continuation value、费用和预算。没有预填最优解。
4. `paid_noop_beta0`：状态不变、预算不变而效用收费 1/8 的事件。beta=0 不删除真实平均费用；理论全局最大值为 3/32，在 e1 取得。

六个诊断完整保存输入和中间有理量：有效权重正、零、负三例；N1=N2 的生成元/风险项反例；出生方向的均值和风险导数；正定 R 的正边曲率。零/负有效权重只作诊断，**不作为已通过全域比较门的控制问题**。三个有效权重例的 q 都为 4，需要三个实际 Q96 root 构造；曲率例用显式精确平方见证 1，不构造额外根。

## 调用接口

`jump_allocator.solve(spec, emit, deadline_ns=...)` 保留完整 input/model、point、cell、prune、split_start/finish、final。`produce_diagnostics(specs, case_specs, emit, deadline_ns=...)` 保存六条完整诊断。

独立进程只导入 `verify_jump_saved`，调用 `verify(records, expected_spec, deadline_ns=...)` 和 `verify_diagnostics(records, expected_diagnostics, case_specs, deadline_ns=...)`。reader 不导入 producer、不使用 isqrt、不重新求点或优化；它用 Fraction、保存平方端点和完整覆盖树重新核所有派生关系。

`jump_negative_fixtures` 只生成预注册变异及其无损 materialization，不能替代 verifier。20 个负例必须保存完整请求、完整原 base trace/diagnostics、完整替换行和实际拒绝码。八个输入负例分别交 producer.qualify 与独立 reader；其余只交 reader。cap-zero 正对照从已保存初始七行构成完整八行，必须实际通过 reader；把它的状态改成 DEADLINE 必须被 STOP_PRIORITY 拒绝。缺需要的 split_finish 等原件使测试失败，不能跳过。

## 结果范围

这是四维连续份额的有限全局区间，不是四个离散选项择优。每个完整 COMPLETE/HOLD final 保留可行下界、全覆盖上界和 gap。COMPLETE 优先于 split cap，cap 优先于 soft deadline。reader 不独立观察 producer 的截止触发时刻；deadline 的外部时钟事实仍需 owner 保存。

字节、位宽、硬截止、内存或 I/O 异常仅保全实际前缀，不能补造完整 final。本包不证明在所给资源帽内全部完成，也不模拟 CTMC、first-passage、真实 HCSN/critic 或 HIA。实际记录与批准字段保持 null。
