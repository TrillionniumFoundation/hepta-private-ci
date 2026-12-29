# HIA 四输出预算守卫：固定 native 增量审阅

## 1. 结论与审阅范围

本次固定 `f037cdc0dd8a11bf31d86e42200560b01596193e` 的 `experiments/multimodal_output_portfolio/hia_budget_guard_20261229`，到此冻结，不继续追 main。**已有真实 HIA native 功能执行**：四项 u32 开销的预算检查器完成 source→Core→hia-direct ELF→原生 return/abort 资格；不能继续泛称 HIA 没有实际 native。它与 TemporalTraceV2 borrowed kernel 是不同对象，没有因此闭合后者或 HCSN 浮点动力学的原生接线。

本次只读核对 17 个固定文本及服务保留的执行证据，未重新编译、验证、运行或改变任何 profile。17 个 Git blob 全部重算匹配；原始 assembly、未证明候选、workload、objective、cost-policy 的 SHA256 与 retained input identities 全匹配。另经 `hia_read` 读取实际 evaluation receipt 及 measurements 的完整 `native_runs` 区段，逐条对照冻结 workload；并非只引用 README 的通过数。[README][readme] [原始执行回执][execution]

## 2. 守卫究竟保证什么

入口 `remaining(B,text,audio,image,video)` 的输入及返回为 u32，effects 为 trap。源码用三次 checked addition 累加四项开销，再 checked subtraction 计算 B−S。用数学整数记 S：S≤B 时全部前缀和≤S≤B≤2³²−1，故返回精确余额；S>B 时，或者加法溢出，或者末次减法下溢，均拒绝。这个覆盖全部 u32 输入的高层论证正确。[源码][source]

native ABI 将 trap 观察为不返回的 abort，未承诺保留不同 HIA trap code。该纯函数不记录跨调用余额、模态身份、资源实际消耗或策略历史。调用者须把 early 返回余额作为 late 的新预算，防止每次复用原始 B；还须检查逻辑量子到服务/耗时/能耗/显存的映射、目标信息揭示时机、HCSN 参数域、NDU 单调门及模型误差。**外部模型守卫仍然必要。**

## 3. 四项资格与实际边界

| 已通过项 | 回执中的实际含义 |
|---|---|
| core_admission | 固定 canonical Core 被当前整程序检查器接受；不是全语言健全性定理。 |
| behavior_equivalence | 原加法程序与自身 canonical Core 字节相同的反身性。 |
| encoding_check | 实际 ELF/object 与同一安装实现重新发射的字节一致；可能共同保留实现缺陷。 |
| lowering_refinement | 独立 Core/x86/ELF 模型及固定 Z3 对单函数、unsigned scalar、acyclic、无 borrowed/foreign entry profile 的全输入检查。 |

实际文件为 `CORE_VERIFICATION_V2.json`。后端精化覆盖模型中的 return/abort、内存界、SysV 保存状态和终止，绑定当前 exact Core/object/final ELF。其前提包括合规 SysV caller、活跃且不回绕的栈及 RSP 下 16 KiB 空间、正确 loader 映射、立即绑定且不返回的 abort、可信检查器及 Z3。完整硬件 ISA/实际 CPU 的 kernel 证明、任意 caller 安全、并发/信号/故障、真实资源耗尽与 wall-time 不在结果内；回执保留 `global_safety_proved=false`。不能把条件精化扩大到整个 HIA 语言。[Core][core] [native 精化][verification]

发射回执明确 `codegen_backend=hia-direct`、无 LLVM codegen、无外部 assembler，使用单独标识的 linker。最终 ELF 为 **13,720 字节**，SHA256 `e907d3d6879bf9af68d74d472a070d2b589af5a2321a5e473d2f95d8b5bbdd1d`；两个 context 和两侧比较使用同样字节。构建回执中的 `native_execution_observed=false` 是构建阶段状态，后续执行证据另见 V2。[构建][build]

## 4. 直接核对的 native 通过数

workload 有 **283 个唯一输入**：B∈{0,1,2} 与四开销∈{0,1,2} 的 243 个组合，加 40 个边界例；51 个期望返回、232 个期望 trap，warmup=0、repetitions=1。本次重算全部期望，均与数学整数预算契约一致。[workload][workload]

从 retained measurements 的完整 native_runs 逐条核对得到：

| V2 同一 ELF 的两次执行 | 正常返回 | 预期 abort | 一致性与结束状态 |
|---|---:|---:|---|
| baseline | 51/51 | 232/232 | 每个返回值与 workload 一致；全部 trap 索引一致、returncode=−6、termination_confirmed=true。 |
| candidate（与 baseline 相同） | 51/51 | 232/232 | 同上；normal report complete=true，无返回 mismatch。 |

这是 **283 个不同案例、两侧共 566 次案例调用**，不能写成 566 个不同测试或两个不同算法。实际读取的 measurement artifact 为 `hia://artifacts/ffa07aec6a05457299eaac8a31629e21`，绑定 SHA256 `3731619a019564d125c33776526536c4ff5d6407fca5ea6567292467dd73b622`；本次读取其前 196,608 字节，其中已含完整 native_runs，未声称重算整个 measurement 文件摘要。完整 evaluation receipt `4c59845fc518f53280d65ffb17672ebed6a4b56b6a0f2562d9dd1b0091528761` 绑定同一 Core、context、ELF、两项验证回执与 measurement。

V2 最终 `outcome=unchanged`，`planned_workload_complete/report_complete/termination_confirmed=true`，`adopted=false`。目标明确为 artifact_bytes、allow_unchanged=true、min_improvement_ratio=0、require_net_benefit=false；13,720→13,720、improvement_ratio=0，故这是功能资格，没有优化收益。cost-policy 的 expected_invocations 为 0，外部模型/发现成本不完整，evaluation 也明确 `net_optimization_benefit_proved=false`。[目标][objective] [成本策略][cost] [执行][execution]

## 5. 原失败和改写未通过均保留

第一次 120 秒 native 预算下，baseline 完成 51 个返回和 232 个预期 trap；仅 trap 子进程累计约 66.75 秒。第二侧完成 51 个返回、33 个预期 trap 后，下一 trap 触发预算停止；原回执为 budget_exceeded、planned_workload_complete=false，不能当作完整资格。V2 只把 native 预算调到 360 秒，总额仍 900 秒、内存 256 MiB、max_candidates=1，保持全部输入、expected、原 Core/ELF 及四项要求，并重新取得新 context 绑定的验证。没有删失败案例或移除证明门。[首次执行][first] [预算修订][revision]

连续四次 checked subtraction 候选通过 Core admission，但 `behavior_equivalence=unknown`，理由为 CFG/interface/ordered-effects/resource-operations 结构不一致。回执没有给出已建立的等价性，也没有给出反例。粗粒度预算 return/abort 契约相同，不能自动替代保留 first trap 和顺序 effects 的更细 Core 义务。实际 native 发射及执行使用原加法版本；没有把原程序 identity 证明冒充改写证明。[候选验证][rewrite] [具体原因][reason]

## 6. 报告应采用的准确表述

“HIA 已有标量整数预算守卫的实际 native 与条件精化证据；它为控制系统提供一个可验证的执行边界。Temporal borrowed kernel、浮点 HX/renewal/positive-memory 以及完整模态计算图需各自的原生资格和外部模型约束。现有守卫没有证明这些计算已部署、模型科学正确、物理预算真实或整体更快。”

## 7. 固定身份与链接

原 Core SHA256 为 `539c1904f8a2046d9e8e0ad835743e962fe8d67df19ced2d6d6fba64028738be`；V2 context SHA256 为 `da4d560a39aa0984908a04b7a26f026b6a882318f2bf29f9292dd59ad15acef6`；catalog 为 `e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9`。

| 关键固定文件 | Git blob |
|---|---|
| budget_guard.hia | `e50ddbdff11ff10658133bf9a28aacbdecd3c301` |
| workload.json / objective.json | `bd73989542ae779a85d46526135c00c2d23fbdf9` / `3a54f5401a05114b6ecf3dfba0c57c22b704c72a` |
| CORE_VERIFICATION_V2.json | `3ed12317a44cfa33f1e43c7832ddaad9e47c6799` |
| NATIVE_VERIFICATION_V2.json | `ae925dbf241c4b605860847d3acc8003dfc6f873` |
| NATIVE_EXECUTION_V2.json | `a3fce399226e5cab62ffc9541f7876a2c1b06fd3` |
| FIRST_EXECUTION_V1.json | `85a756d076600b51c907977bf8ec9f79144ff5ca` |
| UNPROVED_REWRITE_REASON.json | `05d14f53eb7bbd41b3581ecc759049a4314c1988` |

[readme]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f037cdc0dd8a11bf31d86e42200560b01596193e/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/README_ZH.md
[source]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f037cdc0dd8a11bf31d86e42200560b01596193e/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/budget_guard.hia
[execution]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f037cdc0dd8a11bf31d86e42200560b01596193e/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/NATIVE_EXECUTION_V2.json
[verification]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f037cdc0dd8a11bf31d86e42200560b01596193e/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/NATIVE_VERIFICATION_V2.json
[core]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f037cdc0dd8a11bf31d86e42200560b01596193e/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/CORE_VERIFICATION_V2.json
[build]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f037cdc0dd8a11bf31d86e42200560b01596193e/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/NATIVE_BUILD_V2.json
[workload]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f037cdc0dd8a11bf31d86e42200560b01596193e/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/workload.json
[objective]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f037cdc0dd8a11bf31d86e42200560b01596193e/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/objective.json
[cost]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f037cdc0dd8a11bf31d86e42200560b01596193e/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/cost_policy.json
[first]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f037cdc0dd8a11bf31d86e42200560b01596193e/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/FIRST_EXECUTION_V1.json
[revision]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f037cdc0dd8a11bf31d86e42200560b01596193e/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/BUDGET_REVISION_V2.json
[rewrite]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f037cdc0dd8a11bf31d86e42200560b01596193e/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/UNPROVED_REWRITE_V1.json
[reason]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f037cdc0dd8a11bf31d86e42200560b01596193e/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/UNPROVED_REWRITE_REASON.json
