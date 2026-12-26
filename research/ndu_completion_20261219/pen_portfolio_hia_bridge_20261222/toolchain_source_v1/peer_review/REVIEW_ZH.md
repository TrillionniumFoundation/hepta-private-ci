# HIA portfolio 工具链前置包独立源码审阅

## 结论与范围

对原索引 `10d26e7106ee4fb701589d12b7761a504f4000b1` 的八件 payload、最终显式响应映射补充 `c8d398d9c637d567da1a902a3870cf9c7e2102fd`，以及本报告列出的历史接口原件作完整静态审阅。原请求模板存在一项确定的响应字段歧义 F1；补充文件已按真实完成回执逐项消除。合并使用原模板与该补充后，限定范围内未见新的确定性正常路径阻断。

这不是新安装准入、Core 证明、ELF 证明或运行资格。当前发现、候选、build、两次 verify、新 ELF/runtime 和 Rust 实际全部仍为 null。执行只能由 Root 在完整绑定后进行。本次没有 HIA/host/H 调用，没有候选、模型、Rust 或测试执行，也没有 ref 写入。

完整首末读取 27 个 Git 对象，共 278,347 B，逐字相同；其中原八件新 payload 为 40,338 B，五件待 retain 输入为 15,992 B。62 项静态字段/字节/字面表检查全同。检查记录是静态审阅产物，不是程序资格结果。

## F1：响应别名并非 API 原字段

定位：`HIA_REQUEST_TEMPLATES.json` 的 substitution_rules 及第 8–10 请求；第 10 请求 subject.build_receipt 绑定本地名 `build.receipt`。原第 9 次 emit 的真实完成原件 `cbbf052d13e9df8a4787dc004302757db1231872` 在 `report.response.result` 中返回 `native_artifact` 与 `build_receipt`，没有 `receipt` 字段。原第 8/10 次验证完成原件返回 `verification_receipt`，不能把整个 result 当作 receipt 引用。旧模板“immediately preceding successful response”也不足以表达对前面多项引用的依赖。

最终补充明定本地 alias 不等于 API field，且只在完整成功 operation 中取值：

| 请求 | 原完成回执投影 | 本地名 |
| --- | --- | --- |
| 1–5 | report.response.result.artifact | retained.assembly / authored_core / workload / objective / cost_policy |
| 6 | report.response.result.context | context |
| 7 | report.response.result.candidate | candidate |
| 8 | report.response.result.verification_receipt | core_verification |
| 9 | report.response.result.native_artifact | build.native_artifact |
| 9 | report.response.result.build_receipt | build.receipt |
| 10 | report.response.result.verification_receipt | native_verification |

十份历史完整 operation 全文读取，以上 11 个引用投影均存在；所有请求依赖仅指向更早步骤。新运行必须复制本次服务实际返回的完整引用对象，不得复用表中历史 ID/URI/SHA、异步初始 acknowledgement 或自造引用。缺字段、歧义、不成功、不匹配即停，没有 fallback。原模板不改，F1 负面发现保留；此项仅源码接线关闭。

## 原 typed 工作流与新对象

`HIA_TOOLCHAIN_REUSE_PLAN.json` 的 old_actual_evidence / fixed_expected_profiles / discovery 与四份旧原件逐项核同。完整历史 request arguments 明确复用五次 h_hia_artifact、一次 h_hia_context、一次 h_hia_candidate、一次 Core h_hia_verify、一次 canonical shared h_hia_emit、一次 native h_hia_verify；总共十个不同固定 request_key。没有新 compiler、Owner 或模拟器。

assembly 与 authored Core 仍是前包原字：一个函数、五个 u64 入参、一个 u64 返回、一个 block、46 个操作，导出 pen_portfolio_select_v1。函数先要求四 score 均不超过 2,674,012,278,751,232 且 mask≤15；空 mask 或任何越界返回 0；合法动作按固定顺序保留首次最大值。这里只核源码语义和已有 safe adapter 接点；数量低于旧工具界限不代表本次工具已经准入。

context baseline 必须是本次 authored Core。第 8 步对本次 imported candidate 与该 baseline 求 Core admission/equivalence；第 9 步 emit 使用本次 core_verification；第 10 步同时使用本次 candidate、native_artifact、build_receipt 与固定 backend/profile。计划要求新完整 canonical Core、原 object、最终 shared ELF、symbol/ABI、checker/profile/assumptions 和 obligations 全部保存并对应同一次构建。Unknown/unsupported/refuted/不完整及 subject mismatch 均不算通过。

旧发现资料中的 language catalog v8 与实际原标量 Core v6 分开，不能按名字自动转换。只有重新 describe/read 的完整 catalog/backend/worker 与所列 profiles 相符才可按旧合同复用；不符需要明确修订。旧摘要或 digest 不赋予权限，也不预留资源。

## u64 工作表与零 evaluate

`WORKLOAD70.json` 作为 8,307 B 原 UTF-8 字符串保存并首末核 SHA。特别保留无引号十进制 18446744073709551615。没有 JSON.parse 后经 V8 Number 重序列化该工作表。审阅只提取字面数字字符串核对 64 个合法 mask/profile 表和 6 个越界输入；不调用候选函数。对 16 mask 的四张固定期望表与先前 Rust 第一例的顺序一致，越界 mask=16、u64::MAX 与四个 score=max+1 均要求返回 0。

artifact source.text 接原字全文，不把占位对象送到服务；五次 retain 都不执行 workload。此包明确 0 evaluate、0 native evaluation、0 adopt、0 rollback、0 model tokens。原 80 次工具执行、后来的 618 次生成器 FFI 以及未来 Rust 四例的 80 次 FFI 是不同阶段；本包不重放也不抵扣这些次数。

后继 Rust 四例/六 Owner、实际 ELF 路径与 held-fd loader 仍属于独立尚未执行的资格。前次 loader 审阅 823161d290b1e51ec95b91bb6efb0feeef61aa7f 的两个 metadata 限定继续有效：按 exact blob/inline delta 接真实 loader 文件名；五目标全文件 60,955 B 不是净增，真实树净增为 34,755 B。本次不扩大该先前审阅。

## 工作与失败边界

计划 discovery/read 上界为 256 页、每页 65,536 B、累计 16 MiB。context 所列 max_candidates=1、max_memory_bytes 字符串 268435456、max_native_wall_ms=60000、max_total_wall_ms=300000 原样保留；它们是服务合同请求，不是本次测得资源或已建立宿主隔离。失败与不确定传输只在原 request_key 和完整参数下核对原身份，不能另造 candidate/context/emit、自动重试或采用旧成功对象替换。

完整请求/回执、终态、成本账、新原 object/ELF 仍须真实获取。这里没有为安装状态或新 proof 留空字段补值。后继 Rust 环境的 ELF 字节数/SHA 只能取新实际构建原件，不能取旧 at 控制器或旧 runtime。

## 可复核产物

READS.json 给出全部 27 对象精确 blob/bytes/SHA 与首末逐字结果；STATIC.json 给出 62 个已完成的静态检查及原 F1/修订映射。原索引、旧模板及补充分别保留。本审阅没有执行 70 输入工作表、Rust 四测试或任何旧资格；所有数学/原生运行结论仍等待 Root 的实际阶段。
