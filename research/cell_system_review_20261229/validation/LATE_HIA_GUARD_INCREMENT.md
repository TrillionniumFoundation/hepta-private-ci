# HIA 四输出预算守卫：17bc 固定增量审计

## 1. 结论、截止与本次实际工作

**固定语义截止：`17bc5b840e93e931f7163784ef8764cffd7c4472`。在声明的单函数、无借用、unsigned scalar acyclic profile 内，已有真实 HIA native 功能资格和有条件的全输入 lowering 精化回执；本次未发现需要阻断这一限定结论发布的新增 P0/P1/P2。** 首次执行的资源预算失败、另一候选的等价性 `unknown`、未采用与未证明净收益均须保留。不能从本结果推出 TemporalTrace V2 borrowed 入口获得支持、HCSN 浮点核已接入 native，或完整七族学习／控制系统已经闭合。[执行回执][execution] [精化范围][refinement] [增量原报告][delta]

审阅范围为 `experiments/multimodal_output_portfolio/hia_budget_guard_20261229/` 的 **19 个文件**及指定的 `LATEST_HIA_BUDGET_GUARD_DELTA_ZH.md`。该目录在 `f037cdc0dd8a11bf31d86e42200560b01596193e` 至本截止之间没有内容变化；`17bc` 增加的是上述 79 行增量审阅文稿。因此原文以 `f037` 绑定其源证据与本次截止一致。本报告的 GitHub 链接统一固定到 `17bc`。

本次只做固定 Git blob 阅读、JSON／字节摘要／案例集合静态核对，并通过 `hia_read` 读取**既有** build、evaluation 和 measurements；对异步读取只取回其已有输出。未调用 candidate／verify／emit／evaluate／adopt，未执行新 HIA、Rust 测试或模型实验，未修改源码、门限、工作负载、既有报告或配置。唯一新增文件是本报告。此前 Rust 阶段的测试成绩不计入本次证据。

## 2. 守卫的数学域与实际预算含义

实际文件名为 `budget_guard.hia`。`remaining(budget,text,audio,image,video)` 的五个参数及返回值均为 `u32`，唯一声明 effect 为 `trap`。源码第 4–7 行依次做三次 checked addition 和一次 checked subtraction。设数学整数 `S=text+audio+image+video`，`M=2^32−1`：[源码 L1–L9][source]

- 若 `S≤budget`，非负性保证每个前缀和不超过 `S≤budget≤M`；三次加法及最后减法均可表示，返回精确的 `budget−S`。
- 若 `S>budget`，或者某个前缀和超过 `M` 而加法 trap，或者总和仍可表示但最后减法下溢而 trap。checked 运算不允许先回绕再误收超预算输入。

这是对全部合法 `u32` 输入的源级算术论证，不是本次重新执行的形式证明。负值、浮点数、调用前强制窄化造成的信息丢失、不同单位之间的换算均不在函数输入契约内。native 的 trap 观察为不返回的 `abort`，精化回执明确不承诺保留各个 HIA trap code。[原契约][readme-contract] [native 假设与未证事项][refinement-assumptions]

**函数只核算传入的整数份额，没有账本、跨调用余额或模态执行。** early 返回的余额须由调用者带入 late；如果两次都传回原始预算，两次各自合法并不限制两次总和。例如两次分别以预算 4 支出 4，均可返回 0，而累计已支出 8。这是对无状态接口的静态说明，不是新运行，也不是其单次契约的反例。实际服务量子如何对应时间、能耗、显存或真实模型调用，以及目标揭示时机、NDU 单调门、HCSN 参数域、模型误差，仍由外围系统负责。[README L15][readme-contract] [原增量 L11–L13][delta-contract]

## 3. 四项 required claims 的实际强度

`objective.json` 要求四项 claims，但它们的 `proved` 各有不同含义，不能合并称作“全语言、全硬件、全资源安全已证明”。四项回执均绑定 exact subject 和 context，且均保留 `execution_authority_granted=false`、`global_safety_proved=false`。[目标][objective]

| Claim | 实际方法和已建立的范围 | 仍不能推出的结论 |
|---|---|---|
| `core_admission` | `hepta.hia_program.verify_program` 接受固定 canonical Core；`method=core_admission`，状态 `proved`。 | 不是语言健全性定理，也不单独证明行为或 native 正确性。[Core L24–L59][core-admission] |
| `behavior_equivalence` | `method=canonical_core_identity`；baseline 与 candidate 的 Core 摘要相同，对相同 Core 语义、trap 和模型资源成立反身等价。 | 没有证明加法版本与减法改写等价，也没有证明发生了优化。[Core L118–L191][core-identity] |
| `encoding_check` | `complete_native_rederivation`：同一安装的 lowering／encoder／linker 重新发射，核对 retained object、实际 ELF、符号及 ABI。 | 同一实现可能共同保留缺陷；这一项不构成独立 Core→机器语义精化。[native L13–L129][encoding] |
| `lowering_refinement` | `independent_safe_core_machine_validation`，独立 Core／x86／ELF 模型和固定 Z3 4.15.4；对 exact Core／object／最终 ELF 的单个 unsigned scalar acyclic 函数，检查全输入 return／abort、模型内存界、SysV 保存状态与模型终止。 | 条件性、限定 profile 的证明；没有借用入口、foreign entry 或完整实际 CPU／任意 caller 安全结论。[native L137–L282][refinement] |

最后一项的重要前提包括：合规 SysV AMD64 caller；活跃、不回绕且 RSP 下有 16 KiB 可用空间的栈；正确的 loader 映射；立即绑定且不返回的 libc `abort`；可信 Python 检查器、模型及指定 Z3。真实资源耗尽、墙钟时间、并发／信号／硬件故障，以及这些模型到完整硬件 ISA 的机器检查健全性证明不在结论内。原生 trap 的粗粒度 abort 观察也不等于保留第一处 trap 的全部 Core 细节。[native L137–L169、L250–L282][refinement-assumptions]

### 与 Temporal V2 borrowed 入口的准确分界

`DISCOVERY_MANIFEST.json` 同时列出较广 raw checker 的能力描述和 Agent 实际选中的入口投影，不能仅凭底层 profile 名字中的 borrow 或 generic limits 认定 Agent 支持借用。当前 `agent_scalar_projection` 明确只接纳单个 unsigned scalar acyclic 函数、空 foreign export manifest；**broader raw checker's borrowed-range support is not exposed here**。因此预算守卫成功与本轮 Temporal V2 borrowed 入口 unsupported 可以同时为真。该守卫没有覆盖 Temporal 的借用 checkpoint、低位状态、codec／冷重放，也没有执行 HX／renewal／theta 浮点模型。[选中能力][discovery-proof] [入口投影 L163–L169][refinement-projection]

## 4. Build、来源绑定和目标是否真的改变

build 回执记录 `codegen_backend=hia-direct`、`llvm_codegen_used=false`、`external_assembler_used=false`、`linker_used=true`。本次另完整读取其引用的 8,644 字节 retained build receipt，重算 SHA-256 匹配。其具体产物为 Linux x86-64 的 shared ELF，导出 `remaining`，未解析导入为 `abort`；native `.text` 504 字节、记录的函数 frame 176 字节、最终 ELF **13,720 字节**。链接器为被单独标识的 GNU ld 2.42，角色是链接生成的 object；这不表示整个编译／检查服务已 self-hosted。[构建引用][build] [安装／frontend 范围][discovery-frontend]

build 阶段的 `native_execution_observed=false`／`native_emitted_not_executed` 是该阶段的事实；其后的 evaluation 才提供执行证据，二者并不矛盾。两个 context 的 ELF 内容摘要相同，每个 evaluation 的 baseline/candidate 更是同一 artifact 引用。实际评估的是**原加法程序与自身**。[首次执行][first] [最终执行][execution]

| 关键对象 | 固定 SHA-256 |
|---|---|
| 原 assembly，397 字节 | `f9dbaff15d13782ca18761edc581920355f1962ba8c1bec92d3b2f0fcffa4558` |
| 未证明的减法 assembly，447 字节 | `c29f6378119897e78a1eb5956beb2a902b4b5c82b3a39101b641387ad4927361` |
| 实际使用的 canonical Core | `539c1904f8a2046d9e8e0ad835743e962fe8d67df19ced2d6d6fba64028738be` |
| 原生 ELF，13,720 字节 | `e907d3d6879bf9af68d74d472a070d2b589af5a2321a5e473d2f95d8b5bbdd1d` |
| workload，24,005 字节 | `5d4b2702b7b8394d3108951de53b41614bad9f5bf5710b9f444e799632b34dbc` |
| objective | `dafc364179ed56fc228de82a4e0a277211ae8ccf962a1d6c065f619b6fb39dec` |
| cost policy | `3aa50f0c8a9510fe6f120fa37d7f6f2cd6209bb3ee64907cabbe9ab2f8e8fe53` |
| V2 context | `da4d560a39aa0984908a04b7a26f026b6a882318f2bf29f9292dd59ad15acef6` |
| 安装 catalog | `e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9` |

表内源码与输入摘要由 Git bytes 重算；Core／ELF／context 身份来自相互对应的冻结回执，本次没有重新导入源程序或下载 ELF 来重编译。V2 evaluation 绑定上述 Core、context、ELF、build 和两项 verification receipt（分别包含两项 claims），没有把 V1 context 的验证直接冒用为 V2。[retained 输入][identities] [Core 验证][core-identity] [native 验证][refinement] [V2 context][context]

## 5. 实际案例数、初始失败与预算修订

### 5.1 冻结 workload 与原生观测逐条核对

静态读取 `workload.json` 得到 **283 个唯一的 `(function, arguments)`**：预算及四开销均取 `{0,1,2}` 的完整笛卡尔积共 243 例；预算分别为 `4、8、12、24、4294967295` 的 40 例，每个预算 8 例。共 51 例期望返回、232 例期望 trap，`warmup_iterations=0`、`repetitions=1`。用数学整数重算全部 expected 均一致。这只是检查冻结数据，不是新 HIA 测试。有限样本也不等于穷尽全部 `u32` 组合或每个加法位置的边界溢出路径。[workload][workload]

本次直接读取 V1 measurements 的前 **131,072 字节**、V2 的前 **196,608 字节**，其中分别完整包含 `native_runs`（结束字节位置为 88,225、146,565）。将正常返回序列与 workload 的正常案例子序列对照，将 trap 记录的原始索引与期望 trap 索引对照，得到：

| 原有执行阶段 | 正常返回及值匹配 | 完成的预期 trap | 原始状态与计数含义 |
|---|---:|---:|---|
| V1 baseline | 51/51 | 232/232 | baseline 已完成；所有预期 trap 为 `returncode=-6`、`termination_confirmed=true`。 |
| V1 candidate，同一 ELF | 51/51 | 33/232 | 下一条 workload 索引 **34**（零起始）已启动，但为 `budget_exceeded`、`returncode=-9`、终止确认；不能计作预期 abort 通过。整轮 `planned_workload_complete=false`。 |
| V2 baseline | 51/51 | 232/232 | 全部值／索引匹配，正常报告 complete，预期 trap 均为 `-6` 且终止确认。 |
| V2 candidate，同一 ELF | 51/51 | 232/232 | 同上；两侧完整通过固定 workload。 |

V2 是 **283 个不同输入、两侧共 566 次完成的案例调用**，不是 566 个不同案例，也不是两个算法。V1 第二侧只有 84 个完成案例；被预算停止的子进程不能证明已执行到函数体或取得预期 trap。V1 receipt 的 `report_complete=true` 仅表示结果报告完整，不能覆盖 `planned_workload_complete=false`。[V1 引用和状态][first] [修订记录][revision] [V2 引用和状态][execution]

### 5.2 修订了执行预算，没有改成功条件

首次 native 上限为 **120 秒**，原始 evaluation 为 `budget_exceeded`。V2 按保留的实际耗时调整为 **360 秒** native 上限；V2 request 明确总上限 900 秒、内存上限 268,435,456 字节（256 MiB）、`max_candidates=1`、`max_model_tokens=0`。README／revision 记载总额和内存维持原值；本次直接核对的是 V2 request、V1 失败回执和修订记录，未另取 V1 完整 context manifest。不得把后续成功回填成原 120 秒约束下已完成。[原执行说明][readme-budget] [预算修订 L59–L67][revision-budget] [V2 request L7–L18][request-budget]

原 283 例、expected、Core／ELF 和四项证明要求保留；新 context 下重新取得验证回执，最后 evaluation 才为 `outcome=unchanged`、`planned_workload_complete=true`、`report_complete=true`、`termination_confirmed=true`、`adopted=false`。资源上限的修订必须作为实验条件变化披露；当前证据支持修订后有界资格，不支持“原预算达标”或“性能变快”。[修订理由][revision-budget] [最终执行][execution]

## 6. 实测资源、逻辑预算与收益须分开记账

以下数值来自上述**既有** `native_runs`，不是本次新测量：

| 阶段／侧 | 51 次正常返回的计时合计（ns，含 ctypes FFI） | 正常批次子进程 wall（ns） | 已完成 trap 子进程 wall 合计（ns） |
|---|---:|---:|---:|
| V1 baseline | 136,581 | 275,300,909 | 66,754,216,205 |
| V1 candidate（部分完成） | 272,712 | 322,327,215 | 10,128,208,527 |
| V2 baseline | 126,571 | 214,559,277 | 45,955,431,798 |
| V2 candidate | 137,211 | 251,927,894 | 50,016,478,211 |

V1 被预算停止的下一 trap 子进程另记 wall **79,311,620 ns**，不含于“已完成 trap”列。V2 两侧正常批次与 trap 子进程 wall 相加为 **96,438,397,180 ns，约 96.44 秒**；这只是这些子进程的 wall 合计，不是完整 evaluation／整个研究阶段的 wall 或 CPU 账单。`total_native_ns` 在这里统计正常 ctypes 调用计时，不能用约 0.264 ms 的两侧合计代替包含隔离 abort 子进程的实际执行成本。各次运行环境／调度开销不同，也不能从这组数推出算法加速。[measurement 的固定引用][execution] [首次 measurement 的固定引用][first]

需要严格区分三个量：函数参数 `budget` 是调用者定义的整数份额；context 的 360／900 秒和 256 MiB 是执行准入上限；上表是特定测量口径下已经发生的耗时。内存上限不是实测峰值 RSS，模型中的 16 KiB 栈假设也不是整个进程内存消耗。该函数没有计量 GPU、能耗或模态模型执行成本。[参数契约][source] [预算配置][request-budget] [资源未证事项][refinement-assumptions]

目标实际上是 `artifact_bytes`，`allow_unchanged=true`、`min_improvement_ratio=0`、`require_net_benefit=false`。measurement 中为 **13,720→13,720 字节，improvement_ratio=0**。cost policy 的 `expected_invocations="0"`、外部 model tokens／model wall／discovery wall 为 `null`，`external_costs_complete=false`；`null` 不等于零。evaluation 明确 `net_optimization_benefit_proved=false`。因此 `unchanged` 是允许的不变产物功能资格，**没有优化采用、净收益或生产 slot 接入证据**。[目标][objective] [成本策略][cost] [原增量资源说明][delta-resources]

## 7. 未证明的连续减法候选必须保留

`unproved_subtractive_candidate.hia` 将四项支出改为连续四次 checked subtraction。其 Core admission 为 `proved`，但对原程序的 `behavior_equivalence=unknown`；保留理由为 `CFG, interface, ordered effects or resource operations differ`。详细 reason 中 `solver=null`、`obligations=[]`、`model_obligations=[]`，表明本次在结构要求处未建立请求的等价性，不能写成 Z3 已证明等价，也不能写成已求出反例。[候选源码][rewrite-source] [改写验证][rewrite] [完整理由][rewrite-reason]

两种源码在粗粒度数学预算 return／trap 契约上可作相同的非负整数论证，但当前结构证明还要求 scalar values、ordered effects、first traps 和 modeled resource traces。粗粒度论证不能替代该更细义务。真正发射、独立 lowering 检查和 native 执行使用的始终是原加法 Core `539c…`，而非未证明候选 Core `cc7dd82d18275d093a1c4400d10200938969ba1243b4eb3c46f990b4f8da3ef2`；未删门、未把 identity 成绩转记给改写。[实际 build][build] [改写所请求性质 L172–L177][rewrite]

## 8. Manifest 复核及证据完整性边界

`ARTIFACT_MANIFEST.json` 的 **18 个 entries** 覆盖目录内除 manifest 自身外的全部 18 文件；本次逐项重算 SHA-256、字节数及 LF 数均匹配。其 `lines=0` 的单行 JSON 无换行符，按记录的 LF 计数口径核对，不作为空文件。`RETAINED_INPUT_IDENTITIES.json` 的原程序、未证明候选、workload、objective、cost 五项字节长度与摘要也全部匹配。[manifest][manifest] [retained inputs][identities]

本次完整读取并独立重算摘要的服务回执为：

| 已完整读回的 retained artifact | 字节数 | SHA-256 |
|---|---:|---|
| V2 build receipt | 8,644 | `7095012e5cfa80749873d6b1724f5e309c96bbc4558a93c7f516c98df026361c` |
| V1 evaluation receipt | 2,240 | `900a8943a21dcce5076496661b8abf976606c02a94ccc2a0a5cacc21019e96a5` |
| V2 evaluation receipt | 2,233 | `4c59845fc518f53280d65ffb17672ebed6a4b56b6a0f2562d9dd1b0091528761` |

两份 measurements 只读取到足以完整核对 `native_runs` 的上述前缀，**没有声称重算整个 measurements 摘要或完整 VM trace**。V1 measurement URI 为 `hia://artifacts/9380ce0f13454f3ba41340294824c3a5`，回执绑定摘要 `8cc2a477d74dfe3d099b4c31b7ef0923e092830842501372f1d9205077282ee3`；V2 为 `hia://artifacts/ffa07aec6a05457299eaac8a31629e21`，绑定摘要 `3731619a019564d125c33776526536c4ff5d6407fca5ea6567292467dd73b622`。这些 URI 及 build／evaluation 引用均直接来自固定 JSON，未由 ID 猜测拼接。[V1 refs][first] [V2 refs][execution]

完整 measurements、完整服务 cost ledger、object／ELF 本体没有内嵌在这 19 个 Git 文件中；Git 保存的是可追溯 URI／摘要和摘要回执。本次未完整读取全局 cost ledger，因而不报告全流程成本总和或对该大文件的独立全量摘要核验。这一可复核性边界与已经完整核对的 native 案例应分别报告，不能用 manifest 的匹配代替外部大产物的全量审查。[manifest 分组][manifest] [服务账本引用][execution]

## 9. 对七族／HCSN stem 计划的增量结论

本轮可新增的准确进度是：**CTRL／ACT 外围已有四输出整数预算守卫的 source／Core／native 构建、限定 profile 条件精化及完整原生功能执行证据。** 它可作为调用契约的一块基础，但目录中没有与真实 allocator 的余额状态、因果目标揭示、HCSN 浮点流、编码器／解码器、NDU 训练或 production consumer 的接线证明。函数名中的 NDU 与四个模态参数名不增加这些能力。[README 范围][readme-scope] [接口／采用边界][discovery-entry]

发布时保留四条边界：283 个不同输入而非 566 个不同测试；原 120 秒失败而非原约束通过；减法改写 unknown 而非等价成立；标量守卫成功而非 Temporal V2 borrowed 入口资格。无需为本报告修改源程序。当前可发布结论已经由相应固定源和已保留执行记录支持，未来集成或新 profile 须另行绑定来源与资格。

[source]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/budget_guard.hia#L1-L9
[readme-contract]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/README_ZH.md#L5-L15
[readme-budget]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/README_ZH.md#L32-L46
[readme-scope]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/README_ZH.md#L48-L56
[objective]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/objective.json#L1
[workload]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/workload.json#L1
[cost]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/cost_policy.json#L1
[core-admission]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/CORE_VERIFICATION_V2.json#L24-L59
[core-identity]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/CORE_VERIFICATION_V2.json#L118-L239
[encoding]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/NATIVE_VERIFICATION_V2.json#L13-L129
[refinement]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/NATIVE_VERIFICATION_V2.json#L137-L282
[refinement-assumptions]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/NATIVE_VERIFICATION_V2.json#L137-L282
[refinement-projection]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/NATIVE_VERIFICATION_V2.json#L163-L169
[build]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/NATIVE_BUILD_V2.json#L10-L35
[first]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/FIRST_EXECUTION_V1.json#L4-L36
[execution]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/NATIVE_EXECUTION_V2.json#L4-L36
[revision]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/BUDGET_REVISION_V2.json#L1-L68
[revision-budget]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/BUDGET_REVISION_V2.json#L59-L67
[request-budget]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/CONTEXT_REQUEST_V2.json#L7-L18
[context]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/CONTEXT_V2.json#L9-L20
[rewrite-source]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/unproved_subtractive_candidate.hia#L1-L9
[rewrite]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/UNPROVED_REWRITE_V1.json#L142-L240
[rewrite-reason]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/UNPROVED_REWRITE_REASON.json#L1-L15
[identities]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/RETAINED_INPUT_IDENTITIES.json#L1-L77
[manifest]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/ARTIFACT_MANIFEST.json#L1-L161
[discovery-entry]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/DISCOVERY_MANIFEST.json#L3-L24
[discovery-frontend]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/DISCOVERY_MANIFEST.json#L302-L370
[discovery-proof]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/DISCOVERY_MANIFEST.json#L372-L425
[delta]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/LATEST_HIA_BUDGET_GUARD_DELTA_ZH.md#L1-L79
[delta-contract]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/LATEST_HIA_BUDGET_GUARD_DELTA_ZH.md#L9-L13
[delta-resources]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/LATEST_HIA_BUDGET_GUARD_DELTA_ZH.md#L28-L47
