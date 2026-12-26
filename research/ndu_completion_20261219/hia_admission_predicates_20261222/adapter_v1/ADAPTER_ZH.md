# 两个窄 HIA 准入原语：固定 40 例 typed 工作流适配

状态：仅源码与请求计划。作者没有调用 HIA、编译器、证明器、VM、原生入口、H 或宿主。实际安装、Core、object、ELF、精化及运行结果均未取得；不会借旧 Q30 或 Q52 结果填入这些槽。

## 1. 直接复用的接口

当前可调用元数据提供原 11 个 HIA 工具，包括 artifact/context/candidate/verify/emit/evaluate 及 describe/read/inspect。本包仅用 describe/read 收取原件；不调用会生成 object 的 lowering inspection。本包使用它们的原参数格式，不增加 compiler、Owner、ABI loader 或模拟器。当前公开元数据没有 hia_slot_status、observation_key、workspace 导入或 executable 输出字段；本计划不发送这些字段。

| 步骤 | 原入口 | 本任务选择 |
|---|---|---|
| 输入冻结 | hia_artifact | 完整 UTF-8 文本；不用未知宿主路径 |
| 上下文 | hia_context | 一原语一个 context；固定 workload、objective、cost policy |
| Core 导入 | hia_candidate | kind=import, format=hia-asm.v1 |
| Core 准入 | hia_verify | subject.kind=core；仅 core_admission |
| 代码生成 | hia_emit | 原 hia-direct、canonical lowering、shared ELF |
| 供应字节精化 | hia_verify | subject.kind=native_artifact；同一次 emit 的 final ELF 与 build receipt |
| 固定例运行 | hia_evaluate | baseline/candidate 都指同一份新 ELF；对冻结期望逐字核验 |
| 作业收尾 | 原 process status/read/wait | 只观察该调用返回的同一 host/job；不另起或取消作业 |

仓内 normal-ref 源、当前工具元数据、历史安装是三种不同证据。Root 必须先执行 REQUEST_PLAN.json 的 D01–D03，只读取得 manifest、language 与 backend 资源，再通过原 hia_read 读齐具体 profile 和工具 catalog。

最小第一请求：

```json
{"section":"manifest","max_bytes":65536}
```

工具名为 mcp__codex_apps__h_hia_describe。后续引用只来自这次真实返回；安装路径、artifact URI、profile id/SHA、worker/backend/catalog SHA 均不猜填。当前 hia_verify 元数据的类型声明是不透明的 unknown & unknown & unknown；本包附已有真实 catalog 的完整 verification schema，仍要求 Root 对照**本次安装返回**的 catalog，不能由描述相同推断 schema 已被当前服务接受。

本适配只允许原 direct Linux x86-64 shared/profile。若实际安装另选 hosted ARM、selfhost、workspace 或只允许 object 的 producer，应在候选创建前停止；本包不暗中改选另一后端，也不调用 native Python API 绕过工具准入。

## 2. 源码与 40 个输入保留原字

上游 INDEX：b3c827a46857f53465e95d99d9e47d5784ab6326。两份 assembly 与 FIXED_CASES.json 复用原 blob：

- ndu_s7_risk_row.hiaasm：2002 B；四个 u64 参数、一个 u64 状态值。
- ndu_budget_coordinate.hiaasm：1708 B；六个 u64 参数、一个 u64 状态值。
- 原 R01–R24 和 B01–B16 的参数、顺序、期望值不变。

两个新 workload 使用原 hepta.hia.agent.workload.v1。每项只有原 schema 允许的 function/arguments/expected，没有把作者 case id 或注释塞入工具 schema。原 R/B id 与数组位置一一对应。

参数在原计划中是规范十进制字符串。生成 workload 只将已检查的数字字符拼成 **UTF-8 文本内的精确 JSON integer token**，再把整段文本作为 hia_artifact.source.text 传入。没有先转成 JavaScript Number。18446744073709551615 的每次出现都逐字保留；最大 u64 用例仍是实际 typed 输入，不会先溢出或被舍入成 2^64。

后端参考代码用 Python json.loads 接收整数字面量；原 scalar validator 要求整数类型及精确范围，ctypes 映射使用 c_uint64。收取测量 JSON 时也必须保留原 UTF-8 或使用无损整数 parser；不能先 JSON.parse 成 Number 再写回作为原件。

有一处目标名的精确更正：旧 ABI 文档的 x86_64-linux-gnu 是作者写的简写；原 hia_program_native.TARGET 实际是 **x86_64-unknown-linux-gnu**。本适配按后者准入并记录更正。SysV AMD64 u64 ABI、函数代码和测试均未改变。

## 3. 明示调用次数与时间预算差量

原 source plan 写 40 reference + 40 native。原 HIAAgentService._hia_evaluate 始终先后处理 baseline 与 candidate，先各跑一批 reference，再各跑一批 native；两者相同也没有去重分支。

| 项 | S7 行 | 预算坐标 | 总计 |
|---|---:|---:|---:|
| 不同输入 | 24 | 16 | 40 |
| reference 入口调用 | 48 | 32 | 80 |
| native 入口调用 | 48 | 32 | 80 |
| reference 进程批次 | 2 | 2 | 4 |
| native 进程批次 | 2 | 2 | 4 |
| 手核预期 reference VM ticks | 1116 | 628 | 1744 |

每个 engine 内应有 20 个状态 0、60 个指定非零状态；全部 160 条返回观察合计 40 个状态 0、120 个指定非零，零 trap。非零是普通返回的已声明拒绝码，不是资格失败。

相对原计划：reference +40、native +40、reference ticks +872。仍是两 candidate、两 emit、两次供应字节精化、两 evaluate；原输入没有扩充，也没有重跑旧 JS 资格。差量在 REQUEST_PLAN.json 中明确保留，不能把 80 记成 40。

context 的截止从创建时算起，后续编排和读回也消耗时限。runtime_hia 提供的既有记录显示，另一个 portfolio 的 300000 ms context 曾在 Core verify 前到期；这不是本任务的耗时测量，但说明不能把编排时间视为零。本适配提出每组件 **1800000 ms** context，代替原拟议 120000 ms；保持每组件 max_native_wall_ms=10000、max_memory_bytes="268435456"、max_candidates=1、max_model_tokens=0。Root 审阅这项显式改动后才派发。超时仍是失败，不能改 key/context 重跑。

这些数值是原接口可请求的上限，不是已测 wall/RSS，也不表示整个证据运输被两 context 的时间和约束。原工具的外层作业 Owner 仍管原请求的实际终止。native 子批次共享原 native 预算；本计划不增加新 Owner。

18 个有状态 typed 请求为：6 artifact、2 context、2 candidate、2 Core verify、2 emit、2 native verify、2 evaluate。另有 3 discovery 与有界原件分页读取。编译、链接、solver、加载、哈希、FFI、序列化均不是零工作，不能只统计用户入口次数代替它们。

## 4. Core 与供应 object/ELF 绑定

每组件导入完成后，Root 读回完整 canonical Core 与 diagnostics，按 assembly 核 schema、module/export、参数返回类型、常量、ordered ops、SSA/block 参数、所有边与返回。返回 Core 的完整字节给出真实 SHA。作者不预填 Core digest，不把 core_admitted=true 当作机器证明。

原 import request 绑定 source artifact 与 context。若 diagnostics 返回 source-map index，读齐其页面并核原 source SHA/bytes 与 Core SHA；不要把 Core verifier 的 input_sha256 直接当成 assembly 原文本 SHA。无 source-map 的旧 frontend 仍须保留原 import request 并完成逐项 Core 对照，不能补造 map。

一次 canonical emit 返回两个不同引用：result.native_artifact 和 result.build_receipt。从完整 build receipt 再取 object_artifact。必须保留并整字核验本组件的真实 canonical Core、该次 emit 保留的 object、该次 emit 的最终 shared ELF。

Native verify 的 subject 填同一 backend profile、native artifact、build receipt；claims 仅为 ["lowering_refinement"]。原 _independent_native_refinement 从 _build_inputs 收取保存的 object/ELF 后调用 validate_safe_core_artifact，核 retained Core、最终 ELF SHA、entry symbol、foreign exports 与原 proof query 绑定，不另生成机器码。

要求 method=independent_safe_core_machine_validation；service profile=hia.agent.safe-core.scalar-supplied-elf.x86_64.v1；artifact profile=hia.safe-core.unsigned-acyclic-single-borrow.supplied-elf.x86_64.v1。本任务 foreign buffers 为零。每组件完整五义务依原顺序成立：

| 义务 | 要求 |
|---|---|
| caller_contract_nonvacuous | sat |
| machine_memory_access_bounds | unsat |
| sysv_stack_alignment_and_preservation | unsat |
| all_inputs_reach_a_terminal_model_outcome | unsat |
| core_to_final_image_return_abort_and_caller_bytes | unsat |

还须核完整 subject、checker source closure、solver/library identity、所有 query SHA、deadline、raw validation complete/ok、假设与未证明项。这是在独立 Core/x86/ELF 模型及 caller/loader/solver 假设下的精化；不是整个 ISA、语言或任意宿主程序的形式化正确性。

本计划不请求 canonical_lowering subject，也不请求 encoding_check。后者在原代码中调用 _compile 重生 object/ELF，是同实现再推导，增加编译费用且不能代替独立语义精化。同样不使用 hia_inspect(view=lowering)：该 view 自身会额外生成 object。

旧 Q30 的零差不能给新 subject 立证明；其 checked-multiply 精化曾明确 unsupported。Q52/portfolio 的实际也只属于原 subject。本次任何 unsupported、unknown、refuted 或超时都保留，不绕过 proof 宣称资格完成。

## 5. 固定例验收、异步作业与失败前缀

OBJECTIVE.json 选 artifact_bytes、allow_unchanged=true、min_improvement_ratio=0，required claims 是 core_admission 与 supplied-byte lowering_refinement。baseline/candidate 同填新 ELF，baseline_program=null。原实现允许此用法；它完成固定期望检查，不主张候选比另一个算法更优。

正常结果要求 unchanged、report/plan complete、termination confirmed、adopted=false。完整读取 measurements、两 reference reports、两 native reports、evaluation receipt 与 cost ledger，逐例核参数及冻结期望；不能只读正确数 summary。

遇到 accepted/unknown，只沿该返回的 operation.host/job_id/request_sha256 收取原作业。原 hepta-runtime provider 将原 stdout 解析为 hia-agent-worker-report-v1，绑定 tool、request/profile/catalog/worker/backend SHA、exit0，再消费 report.response。直接恢复 stdout 也须做同样身份核对，不能把任意 exit0 或任意 status=completed JSON 当成本请求成功。

按真实 next offsets/cursor 串联，保留终端与 stdout/stderr 双 EOF。不启动新普通 H、不 cancel、不分配替代 key、不借旧 job。工具错误、超时、不可达、收取超帽都保留原前缀。

原 reference/native runner 在批次结束后才写完整报告；硬终止可能没有本批逐调用的持久前缀。本适配不改变其恢复粒度：保存已完成请求、原始流及报告；缺失的实际调用数保持 null，仅列已知计划上限，绝不填 0 或补成功行。

COST_POLICY.expected_invocations="0" 仅表示未承诺未来采用调用量，不表示本次 80 native calls 为零。原 ledger 的 unattributed、truncated 和 unknown external cost 标志保持；它不是完整物理总成本或 net-benefit 证明。

## 6. 可接受结论与交接

后续全部门实际完成后，可接受的结论限于两个冻结无状态 arithmetic predicate 的 Core 准入、两个 exact Core/object/ELF 的模型内供应字节精化、原 40 例精确返回及该原工作流的真实收尾记录。

本适配不验证 iid 抽样、structural atom 全集、encoder/lift 充分性、完整有理数内核、所有风险列、严格 NDU 改进、保护状态原子更新、完整物理成本或部署采用。预算函数仍只核一个传入坐标；完整 15 维、paid mask、completion、clock 与执行权仍由原 Owner 绑定。

SOURCE_BINDINGS.json 给 normal-ref/blob/bytes/SHA、审阅范围和未成功的历史源定位；TOOL_METADATA.json 保留当前可调用元数据与原 verification schema。二者不冒充当前安装观察。

REQUEST_PLAN.json 的 bind 是字段来源说明，不是新 HIA API 字段。Root 只用真实返回填这些 null 槽，提交实际 args 前保存其完整原字节和 SHA，顺序执行一次并完整保留原件及失败。无需另一套 harness。
