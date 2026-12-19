# 连续内层原件与递归 NDU 全局组合：接入字段说明

状态：只读原件映射与待实现接口；不是新 worker、reader、owner 准入或已执行结果。
配套正文为 NDU_LOCAL_INTERVAL_GLOBAL_RESIDUAL_ZH.md；本文件只定义如何承载该文所需量，不重复其证明。
当前数学 core 2d180d2f3032281810221295b3285bc8dba32a6a 和 Colab v2 source 2c5f31352cd41f81212be0cc01a1e033bdf4736b 已逐字段读；下列“原字段”均来自其真实源码。
本文件不预填 Colab v2 的终态、数值或原件 SHA；应由 ROOT 的正常收件另绑定。v1 的 argv guard 失败、零求解及已 release 原事实继续保留。

## 1. 当前原件实际能表达什么

| 原件 / 字段 | 原语义 | 不能据此推断 |
|---|---|---|
| sources.json 的 worker/core 原文及 worker_identity/core_identity | 实际保留的源码字节、SHA 与读取版本；外部正常 intent 另绑定预期源 | 模型、critic 或所有依赖已准入 |
| cases.json 的 normal/budget_tail/sampling | 八个固定解析例及一个到期例，sampling=false | 自然数据分布或全域随机覆盖 |
| case_XX.candidate.json 的 input.h/input.d/input.R/input.tol | 原固定有理参数，输入对是 JSON 整数的 [numerator,denominator] | 真实 Hamiltonian 的系数已由 critic 推出 |
| 同文件 result.q/lower/upper/gap/R/tolerance | Fraction 以两个十进制字符串编码；q 是该原问题的保存可行点，gap=upper−lower | 其它预算、动作域或 checkpoint 的相同界 |
| result.P/J/vertices/pure_positive/nodes/active_node_ids/transitions | 正/非正分支及实际保留的覆盖结构，含事务替换前后关系 | 任意模型状态的覆盖或所有神经参数最优 |
| result.stop_reason/tolerance_met/budget_before/budget_after | 数值精化停止和共享计数，未收敛仍可能保存有效宽区间 | 真实输出已经 STOP，或未花费计算 |
| result.gradient_claim/global_NDU_or_model_claim | 当前固定为 false | 梯度误差或全局 NDU 已获界 |
| case_XX.check.json 的 analytic_optimum/selected_value/valid_interval | 当前固定解析例的独立参考值界与所选点值界 | 另一个模型/任意用户查询的独立 oracle |
| report.json 的 passed/interval_validation_passed/normal_tolerances_met | 原 worker 的完整检验结果；passed 不要求八例全达 tol | 全局价值或训练改进通过 |
| report.json 的 budget/independent_root_calls/cost | 实际算法计数与 pre-final-report 进程快照 | 完整 H 终态费用、聚合物理内存或未知工作为零 |
| manifest.json 的 members/excludes | 原已保留成员身份；明确排除 manifest/report 自身 | 缺失文件可从哈希恢复，或日志无损自动成立 |

收件须先绑定完整 normal intent/source、真实 execute/collect/release、每件原字身份及其适用作用域。
解析原件时不能把两个十进制字符串先转 F64；分母须正，用精确整数/有理数解释并保留原文本。
当前参考只有预固定例子的 producer，没有从神经 checkpoint 读取 u、Du、D²u 再产生任意查询的接口。
因此真实接入需要新的明确查询 producer；本稿没有把旧 cases.json 替换成自然任务输入，也没有启动它。

## 2. 新的只读组合结果建议结构

建议 schema 为 hepta.local-inner-recursive-bound.proposal.v1。它是新增接口设计，不声称当前 worker 已写这些键。
所有缺失数据填 null 并列入 missing_obligations；不允许以省略、0、空数组或来源摘要代替缺失误差界。
顶层建议五组：

1. numeric_observation：原 candidate/check/report 的精确身份与 JSON Pointer、输入有理 h/d/R、所选 q、L/U/gap、真实 stop_reason；区分原 worker 检验与接收方独立检验。
2. query_binding：共同目标/单位、critic checkpoint、模型/driver、噪声坐标、状态值来源、动作/预算/停止合同、原始时间点及查询序号；每项绑定完整原字段或明确原件引用。
3. uniform_error_bounds：相关域、比较策略类、所选策略类、确定性时间包络与覆盖依据；字段须能直接代入正文公式而不是泛称“误差小”。
4. boundary_contract：所有合法 STOP/强制终止/失败支付、终端上下界；如存在 reset，另有事件算子、J/K/ζ 与状态域闭合。
5. conclusion：local_interval_available、uniform_value_bound_available、bound_scope、实际向上数值总界、missing_obligations；默认 owner_authorized=false、automatic_redispatch=false。

query_binding 的 state_values 必须包含确实影响 law 或菜单的时间、剩余预算、prefix/context、decoder、mask 与 pending 成本状态。
保存摘要可以定位这些值的原件；仅给摘要而无法取得状态值，不足以重建查询或核实际可行性。
四模态相关创新必须一起绑定；固定 κ·z 的 driver 不能在 σ 坐标旋转后沿用未协变 κ。
同一个 h/d 的数字相等也不意味着目标相同，尤其时间单位、费用单位、噪声偏好和合法动作可能不同。

## 3. 组合字段与证明义务

| 字段组 | 必须记录的量 | 能接受的依据 |
|---|---|---|
| critic_residual | a0 的区间；它对应 u_t+c，含真实求导/张量舍入 | 明确 checkpoint 和全相关域的解析/严格数值界 |
| coefficient_rounding | eh、ed、相同 R 和 simplex，常数项误差 | 精确有理映射与定向舍入；用 R·eh+√R·ed 向上界 |
| model_generator | εb、εσ、εA、εg，P1、P2、Lz | 同状态/动作/创新坐标的真实模型与代理偏差界 |
| residual_envelope | α⁺ 全比较可达域，α⁻ 所选策略可达域 | 正文(5)的统一包络；仅节点样本不足 |
| comparison_domain | Ly、Lz、PRP、S²/H²、适定/比较条件 | 声明的模型定理及适用域；二次 entropic 另需相应条件 |
| terminal_boundary | β⁺、β⁻ 与支付类型映射；均有限非负 | 覆盖全部合法上界边界和所选实际下界边界 |
| reset | 单调算子、K、最多 J 次、ζ⁺/ζ⁻ | 真实费用计一次、时钟不清零及跳转后域闭合 |
| tree_bridge | B/Bhat、共同历史提升、Λ/κ/r±/η、Δclass | 一步递归算子与策略类的明确关系，非只匹配端点边际 |
| coverage_event | 是否初始可测、同时覆盖的模型/策略域 | 条件化后保留声明创新 law；不能事后删失败轨迹 |
| aggregation | exp/积分/根的向上界及实际误差 | 可复核的有理/定向数值运算；本稿尚无聚合器实现 |

e_eval 与 e_model 的构成必须可追溯，避免把同一误差重复加入或漏掉常数/导数/噪声项。
若没有 εA 但有 σ 的范数界，可以按正文(3)形成更保守界；没有这些范数时不能直接填零。
真菜单小于数值求解域时，U 可作为放松上界；但 q 必须经真实菜单核为可行，才能提供所选策略下界。
若比较策略类还有离散 decoder/模态动作，内层 U 必须覆盖每个可比较模式，或另给遗漏模式的上界。
全部来源和覆盖条件均满足后，才可把局部真实 L/U 代入正文(2)/(6)/(7)/(9)；无法建立的 Δclass 保持 null。

## 4. 停机与排队后的实际接入顺序

A. 原查询固定时，先验证候选 q 和 L/U 在其原精确有理问题下有效；tolerance_met=false 不抹去有效区间。
B. 建立统一残差及终端/边界域后，计算真实向上组合界；只有该数值界小于声明总容差，才得到指定策略类的近优结论。
C. 在实际消费前，现有 owner/admission 重新观察合法菜单、deadline、预算及来源；排队后变化需要新查询或已证明的扰动界。
D. 消费被拒绝或执行后出现 Err，原数值结果仍是原问题的结果；它不证明没有调用、没有耗费或可以自动重派。
E. 新反馈、参数更新、费用实现或 required-completion 改变目标/状态时，旧查询不能冒充新的 residual bound。
当前 Cell 的真实权限、签名、pending/readback 与费用结算规则独立存在，本数学接口不构造新 capability。
单个 local report 的 passed、small gap、small critic value loss 任何一个都不能跳过 A–E。

## 5. 可据当前原件填到哪一层

如果真实原字已收并独立核过，可填 numeric_observation；其 scope 仍是该固定例子及指定源。
目前 query_binding 的真实神经 critic/模型/自然状态来源、uniform_error_bounds、完整 boundary_contract 和 tree_bridge 均没有由参考 runner 产生。
因此直接从当前报告组合的 global conclusion 应为 available=false / obligations_missing，而不是全局值界为 0。
局部实验通过、v1 包装失败、未来 v2 实际结果、数学假设是否满足应分别保存，不能互相覆盖。
本接口正文不包含任何虚构 actual SHA、normal job、求解次数、运行时间或已达到容差；这些字段待实际收件。
