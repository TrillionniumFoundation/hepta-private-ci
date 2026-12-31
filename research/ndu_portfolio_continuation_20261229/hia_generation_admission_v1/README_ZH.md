# HIA generation admission：固定十六例功能资格与完整原件

本目录保存一个六个 `u64` 参数、返回无符号标量的 admission 谓词，以及一次已完成的独立 V2 功能资格。固定 16 个案例中，baseline 与 candidate 使用同一份 native 产物，两侧各调用 16 次；另外各运行 16 个 VM 参考案例。四路返回值逐例相同。原评估结果为 `unchanged`，没有 adopt，也没有性能或完整净优化收益结论。

完整结果以 [ACTUAL_SUMMARY_V2.json](actual_v2/public_readout_v2/ACTUAL_SUMMARY_V2.json)、[MEASUREMENTS.json](actual_v2/retained_artifacts_v1/MEASUREMENTS.json) 和 [ROOT 出版审阅](reviews/ROOT_ACTUAL_PUBLICATION_GATE_V2.json) 为准。出版只复制已有原件并生成索引；没有重新执行 candidate、native、VM、SMT、神经模型、NDU 求根或训练。

## 程序与固定案例

`admit_generation.hepta` 是原 assembly 源，`admit_generation.core.json` 是作者提供的 Core。实际解析得到的 canonical Core 与作者 Core 使用任意精度 JSON 逐结构核对一致；二者的排版与文件 SHA 不相同，原字节分别保留。

该谓词核对请求 mask 与可用 mask 的范围、非空请求及子集关系、正的 cost 与 remaining 余额比较，以及 expected/current revision 相等。它不执行预算原子扣费，不验证 owner 的 epoch、state 或完整四轴事务，也没有接入生产 owner 的执行证据。16 个案例不是对全部 `u64` 输入的穷举。

原 `WORKLOAD_V1.json` 和测量文件包含 `2^64-1` 等边界整数字面量，出版逐字复制。公开案例表使用十进制字符串保留精确整数，不能把这些原件经 JavaScript binary64 解析后重写。

| 实际量 | 原观察 |
|---|---:|
| 固定案例 | 16 |
| 重复次数 / warmup | 1 / 0 |
| baseline native 调用 | 16 |
| candidate native 调用 | 16 |
| native 进程 | 2 |
| VM 参考案例 / VM 进程 | 32 / 2 |
| 四路返回不一致 | 0 |
| 两侧 native 产物大小 | 各 13,720 B |
| 两侧 native SHA256 | 相同 |
| 目标 / 结果 | artifact_bytes / unchanged |
| adopt | false |

本次唯一 evaluate 的权威作业为 `x230 / 1a2c68269f6-49c7-20c53`，终态 succeeded、exit 0。原件同时保存各阶段 request 与实际终态；平台作业成功不能替代上面的逐案例核验。

## 三类证明的范围

[BOUNDED_PROOF_SCOPES_V1.json](actual_v2/public_readout_v2/BOUNDED_PROOF_SCOPES_V1.json) 与六份官方原件保存每个 claim 的条件。

| Claim | 本次证据支持的范围 |
|---|---|
| core_admission | 指定 checker 接受 exact Core；不自动授予部署权限。 |
| encoding_check | 同实现的重发射、链接字节和 ABI inventory 一致；不排除共同实现错误。 |
| lowering_refinement | 独立 Core/x86/ELF 标量无环模型和 SMT 过程，在声明的 unsigned profile、caller、栈、loader、checker 与模型前提下给出有条件结果。 |

这里没有证明整个 HIA 语言、任意调用者、真实硬件完整 ISA、并发与信号、侧信道、全部 trap 或真实资源耗尽行为。三类结论不能合并成全局安全保证。原 `execution_authority_granted=false`、`global_safety_proved=false` 及 `DENY_ALL` 范围均保留。

独立审阅的 221 项机械核验和 12 项范围核验通过。当时只取得五份官方原件及明确标注的 core admission typed projection，因此其 S08 与 scope limit 如实保留。随后仅通过只读 `hia_read` 补取已存在的第六份 [CORE_ADMISSION_VERIFICATION.json](actual_v2/retained_artifacts_v2/CORE_ADMISSION_VERIFICATION.json)，4,574 B、SHA256 `9c40032cad324770be536be1477eeb0f066c363e8d1c7e82158b4ce2f7d17766`。ROOT 核对它与原 projection 逐结构相等，并与 evaluation 引用、Core 和 context 对齐。补取没有重新运行证明或案例；原独审未被追写成当时已覆盖第六份原件。

## 原失败、独立新任务与计量

最初的 300 秒不可变 context 在 evaluate 阶段返回 `E_HIA_BUDGET`，phase 为 context，message 为总墙钟预算已过期，retry action 为 correct_input。已发行契约没有保证这条错误前从未执行 native，因此原任务的案例数、native 次数与未观测费用保持 `null`。

V2 是另行审阅并授权的独立有限任务：新的 900 秒 context、native 10 秒、内存预算 256 MiB、最多 1 candidate、model tokens 上限 0；案例、程序、目标和计费政策保持原样。旧 context 没有扩容或重置，旧失败原件保留。新的预算声明也不等于已证明整机或整树资源上限。

baseline native 调用计时合计 49,574 ns，candidate 为 50,089 ns。单次、零 warmup 且包含 ctypes FFI，不能据此判速度胜负。两 native 子进程墙钟合计 424,812,868 ns；两个 VM 子进程墙钟和为 1,002,514,814 ns，另一个原字段 reference_wall_ns 为 1,003,749,960 ns。二者差 1,235,146 ns，只记录观察，不猜未观测的内部归因。

旧读报 V1 曾错误地要求 VM 子进程墙钟和等于 reference_wall_ns，导致只读脚本 AssertionError。其源码、失败与 V2 精确 patch 都保存在 `actual_v2/readout_history_v1/`；V2 分开保留原字段。此失败不属于科学案例失败，没有触发再次 evaluate。

公开费用投影只包含本次六个精确 request 能关联的条目及官方 evaluation、native、VM 成本。完整 7,470 条历史账本留在原私有位置，仅公开其路径、大小和 SHA。嵌套的 worker、evaluation、native、VM 和 controller 时间不能重复相加；97.706 秒控制流程不是 native 性能计时。后续只读收取不在原 ledger 快照内。

`external_costs_complete=false` 和 `full_search_cost_complete=false` 保持不变，未观测的模型、discovery、旧任务等成本不补零。model tokens 的预算上限 0 也不能代替外部研究成本测量。没有完整净收益或采用结论。

## 文件组织与复核入口

- 根目录保留原程序、固定 workload、objective、cost policy、原资格方案及 freeze。
- `source_metadata/`、`history/source_v1/` 和来源映射保存原 V1/V2 身份；未变的程序字节共用一份公开副本。
- `contracts/` 与 `independent_task_v2/` 保留已发行合同和独立新任务的原方案、参数与能力证据。原方案中的 SOURCE_ONLY / execution_authorized=false 是当时状态，后来的实际授权与执行由实际回执和 ROOT 门分别证明。
- `actual_v2/retained_artifacts_v1/` 保留原五份官方文件、actual canonical Core 与原 retention；`retained_artifacts_v2/` 保存后补的官方 Core 原件及只读回执。
- `actual_v2/public_readout_v2/` 保存实际数值、成本、证明范围与读报源码。
- `independent_review/` 保存独立 auditor、221 项原报告和范围说明。
- `history/expired_context_v1/` 保存旧预算错误的安全投影与只读工具。
- `PUBLICATION_MANIFEST_V2.json` 逐项列出原件路径、字节、SHA256、Git blob、目的路径和小提交分组。

包含未关联历史的完整费用账、原始平台状态、会话字段和 native 二进制不进入此公开包。程序与官方证据中的 server-issued artifact refs 原样保留，它们是复核身份，不是新的执行授权。
