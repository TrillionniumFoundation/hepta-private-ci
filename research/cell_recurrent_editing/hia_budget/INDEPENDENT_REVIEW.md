# 有理预算 HIA CoreJSON 与 Fraction 适配器独立源码审阅

审阅日期：2026-12-30。审阅者：cell_source_audit 子任务。

## 对象身份

- `rational_budget_hia/source.core.json`，SHA256：`82f4aeb5fdd2e89af572245c98c8d006e762ee86bff4dfe74ffd189d9e29aedc`。
- `rational_budget_hia/fraction_protocol.py`，SHA256：`589678319da9497005bde7d0c5f67912efccd90838766e2f3ace576553bb6ec8`。
- CoreJSON schema：`hepta.hia.program.v8`；module：`rational_budget_u32_factors_v1`；function：`compare_rational_budget`。
- 实际源码结构：5 个 basic blocks，共 20 个 operations，四个 u64 参数，单一 u64 返回值，无声明 effects。

## 源码逻辑审查

此源码在其声明范围内实现了正确的精确有理数预算比较。

entry 首先判断 b=0 或 d=0，成立直接进入 invalid 返回 2。这个检查先于范围检查，因此即使其他因子越界，只要分母为零，仍优先返回 2。

range 接收 entry 原样传来的 a、b、c、d，并分别要求它们小于等于 2^32−1。任何因子超过该界，进入 unsupported 返回 3；只有全部满足才到 compare。所有输入已经是 u64，因而无需另加负数分支。

compare 计算 a*d 与 c*b。两积的最大值是：

$$
(2^{32}-1)^2=2^{64}-2^{33}+1<2^{64}.
$$

因此在被 range 允许的分支内，`int.mul.wrap` 不发生数学溢出，结果与普通非负整数乘法一致。由于先前已确认 b>0、d>0，a*d ≤ c*b 与 a/b ≤ c/d 等价。select 在比较成立时返回 1，否则返回 0。五个 block 的参数顺序、分支条件及返回值与该契约相符。

## Fraction 适配器审查

`_exact_nonnegative` 明确拒绝 bool、float 和其他不允许的类型；接受整数、字符串、Fraction 后，以 Fraction 做精确规范化并拒绝负值。传入 `str(Fraction(...))` 时保留精确分子/分母，不经过 binary64。

`prepare_verified_solver_result` 检查 solver schema、算术域与明确的 constraints_feasible 布尔状态。不可行情形只有在 minimum_norm_squared 为 None 时才返回不派发；缺失或不一致的 feasibility 信息被拒绝。

适配器先约分再检查表示界。任何分子或分母超过 u64 上限都返回明确的 no-dispatch，不进行截断、wrap 或浮点转换。仍在 u64 内但超过 u32 factor profile 的四元组可以派发，随后由 native 返回 3。这个 3 被解释为 profile 不支持，未被误报为数学不可行。

参数输出采用十进制字符串，有助于避免 JSON/JavaScript 中间层把 u64 经 binary64 表示。最终调用原生函数的 transport 仍必须按无损整数解析这些字符串；字符串本身不自动证明后续所有适配层都无损。

`interpret_native_status` 只接受真正的 int 0/1/2/3，拒绝把 bool 混作状态。`summarize_native_minimum_comparison` 仅对 0/1 提供 minimum_feasible 值；2/3 返回 None，并保留 stored_edit_verification_still_required=true、adoption_performed=false。

## 结论范围

上述结论来自独立读取两份冻结源码及控制流/整数边界分析。我**没有重新运行**作者报告的 512 项原生有限 evaluation、真实桥的 10 个场景或 7 次 ELF 调用，也没有重新执行 supplied-ELF refinement。因此，本审阅不能作为另一次原生执行或独立编译器证明来计数。

HIA 模块只比较已经给定的两个非负有理数。它不验证 minimum 是原线性约束系统的真实最小范数，不检查矩阵证书、保护空间、量化后候选权重、未来输入或模型安装授权。适配器的文档已明确把这些前置/后置义务留给调用者。

即使状态为 1，调用者仍必须使用实际存储后的 old/new weights 检查范数及线性 residual；预算门通过不等于 candidate 已保持受保护能力，也不等于 adoption 获准。以这些边界解释时，当前源码与文档范围一致，未发现需要阻止交付的源码逻辑问题。

