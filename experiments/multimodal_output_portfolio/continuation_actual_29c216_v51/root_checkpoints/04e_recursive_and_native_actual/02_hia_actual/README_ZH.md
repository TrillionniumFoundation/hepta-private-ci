# HIA NDU 词选择器：实际机器码与保存原件审计

## 交付结论

这次实际交付覆盖一个有限候选选择函数：57 个 Core 操作、同一原生文件的固定 58 案执行、Core/encoding/native 三种正式验证返回，以及完整成本 artifact 的保存读回。实际评价为 **unchanged**，baseline 与 candidate 是同一个 13,720 B 原生共享对象；adopted=false，net_optimization_benefit_proved=false。

成本账本的 22 页已按原始 content 拼接到 EOF，完整 1,403,457 B / SHA256 a60bf0dc063e826bb0e836b552c70907a6eb6bf0457732942151e2faae7f5d1a 与正式评价返回相符。完整下载并不表示所有成本已知：模型 token、模型耗时和发现耗时仍为 null，full_search_cost_complete=false。

本次审计只读取保存文件、解析原 content[].text、核完整字节身份及整数关系；没有重新执行 HIA、模型、NDU、VM、Core、原生函数或科学 reader，没有修改生产接受规则。Git ref 和发布由 root 单独处理。交付 ZIP 的完整性以外部 HANDOFF 和 ARCHIVE_READBACK 为准，不由本 README 预填。

## 函数、非法输入、掩码与平局

签名：ndu_choose3(u64 current, u64 tau512, u64 tau8192, u8 eligible_mask) -> u32。前三项是上游已经计算和准入的 binary64 原始字。Core 只作整数位操作和比较，不执行浮点加乘、硬输出评分、NDU 反向或状态推进。

| 返回代码 | 意义 | 与 e668 编号的关系 |
| --- | --- | --- |
| 0 | 保留 current | 不是 e668 候选 0 |
| 1 | 选择步长 1/512 | e668 selected_choice=0 |
| 2 | 选择步长 1/8192 | e668 selected_choice=1 |
| 3 | current 或 eligible 候选非有限 | 错误结果，不是第三候选，也不是进程 trap |

current 永远参加比较。current 为任意 NaN 或无穷时返回 3；eligible 候选非有限时也返回 3；未 eligible 候选的非有限字被忽略。只消费掩码低两位，高六位不参与定义。+0 与 -0 按同一数值比较。平局优先级为 current、1/8192、1/512，因此零收益平局保留 current，两个相同的严格改善候选选择较小步长。

eligible 是调用方已完成准入的声明。函数不证明同输入、同 current W、fresh bar、完整候选生成、输入漂移、目标评分、固定费用、ACK 或 owner 合法性；这些仍是原调用方责任。它没有因返回某个代码而授予执行权限。

## e668 三词的实际关联

| 保存端点 | 原 F64LE 字节串 | 传给 HIA 的 u64 十六进制 |
| --- | --- | --- |
| current | 2b30b42cb8dde73f | 3fe7ddb82cb4302b |
| 1/512 | 5febb844bbdde73f | 3fe7ddbb44b8eb5f |
| 1/8192 | d5919f5fb8dde73f | 3fe7ddb85f9f91d5 |

三词来自原 e668 RESULT 的 current 和两 closed endpoint 报告，与选择器前五个固定用例逐字一致。两候选 eligible 时实际 HIA 结果为 1，对应 e668 choice 0。该选择的已实现 J 词差为 3321966285 / 2251799813685248。原目标没有四个 H 同时不降的接受条件，且存在下降诊断；不得把 J 选择扩成四 H 单调性、实数目标定理或全局最优。

selected/upstream 保存三份小原报告：e668 RESULT 123,494 B / 676285b700cf7563f018f2e2fb13ea8ec9e9aa667cb871bc3b62ace46d038eab，11826 独立 reader RESULT 25,081 B / 576aa090766336c9e5cfc5c5096a0033f5db27c2d29977fbe87dca3edd604da5，以及 root 准入原件。此次未重读上游 284 MB 科学档，也没有把本次 HIA 调用追写成旧 e668 的生产调用。精确映射见 derived/UPSTREAM_WORD_JOIN.json。

## 程序、实际安装与构建身份

Core 为 hepta.hia.program.v8：单函数、单基本块、空 effects。57 ops 为 11 const、8 bit.and、3 bit.not、3 bit.xor、10 select、7 eq、3 ge、2 ne、2 gt、5 bool.and、3 bool.or。没有循环、内存访问、浮点 opcode、除法、变量移位或外部函数调用。

实际服务是原整数/布尔/缓冲区后端；独立实验的 F64 后端不是这里的现网能力。最终文件为 Linux x86_64 LP64 ELF64 ET_DYN，导出 ndu_choose3，未解析导入记录为 abort，foreign buffer exports 为空，函数帧记录 576 B。构建回执记录直接机器码与 GNU ld 2.42 链接，没有 C/Rust/LLVM/assembler fallback；本次审计没有重跑 linker。

| 身份 | SHA256 |
| --- | --- |
| worker | 66cafa9be89f637b5cff3ac4d66430d2282c16830399542db4920a44426d7498 |
| backend | b657c65daaf6932af8847853e0952514b5ea973421d827917ef54504b2f52e98 |
| catalog | e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9 |
| native helpers | 7989f17fd12929886b3dc33c00a51efbc42fe886bffd9d5850e1fed090f7f9cc |
| native selection | 1162fcfbafda6b1633d6b732fa8a33c0f8e3c17fb046c4b730457cab69224959 |

Checker Python 为 CPython 3.12.3。格式化 Core 为 20,042 B / b59a6a98d4dd21ed5dcd1511b39494fb4c498a2657aa2805aaf2d3db7d6fbad1；服务接受的 canonical Core 为 6,443 B / 0abd5c05452bbbaf6f5d5b1aa0ead03d27ceec266add3bd0636b157f3ed2c819。审计核了有定义的 JSON 规范化关系，派生 canonical 字节另存，未把它冒称下载原件。

BUILD_RECEIPT 的 machine_text 为 1952 B / 91c2b791b01d676ce7f259bcbd4ec9f3b812d037219b1b456b4d46ee338cff39；最终 ELF .text 为 1952 B / 8b282d8c807b8ef9ff5b25154e3787caf62f5ebb8e96c860fc86661a5cda7aaa。这是不同阶段记录，不强加两者 SHA 相同，也不猜未下载 object 的 relocation。最终 ELF 全文件与构建、验证、评价的同 artifact 关系已逐字核同。

## 三种 proved 的精确范围

| 正式检查 | 证明对象与方法 | 不应扩大的范围 |
| --- | --- | --- |
| core_admission | 已安装 whole-program checker 接受精确 canonical Core | 不是行为等价、机器精化或整个语言 soundness |
| encoding_check | 已识别实现重新发码、链接，并核精确保留 artifact、符号与 ABI | 同实现可能保留共同缺陷，不是独立语义证明 |
| lowering_refinement | 独立 Core/x86/ELF 模型与已识别 Z3 对此精确单函数 ELF 给出全输入精化 | 不是完整语言、任意程序、硬件整体或资源/侧信道证明 |

第三项 profile 为 hia.agent.safe-core.scalar-supplied-elf.x86_64.v1，method 为 independent_safe_core_machine_validation，checker 为 hepta.hia_safe_core.validate_safe_core_artifact。该精确无符号、无环、无 borrowed/foreign entry 的程序，所得结论覆盖模型内 return/abort、内存界、SysV 保存状态与终止；它不是从 58 案外推出的全输入结论。

Auxiliary SHA 为 bb1c19e4c4f71555b2902d06c39bc0994142f9149bfc8675cc3dd13152f49160；Z3 4.15.4 binding 为 47a3218e5e032a0d5b3ea0fdd581a721d1cb64f2ab7b7320549a8e2f41c86f61，library 为 56d9977b9276bcb8cda9973a14058fcaa9f3bfee14ed57408b9faacd76d4d8f3。

假设包括真实 caller 遵守 SysV、有效不回绕的栈及 RSP 下方 16 KiB 可用空间、正确 loader 与不可返回的 abort 解析、模型/verifier/Z3 忠实执行。未证明模型到完整硬件 ISA 的 kernel-level refinement，不覆盖并发、信号、故障、恶意 interposition、资源耗尽、时序或侧信道。原返回 global_safety_proved=false、execution_authority_granted=false 均保留。

部分 proof evidence/assumptions/object 正文仍仅有正式 artifact id/URI/SHA。这里保存完整验证返回和已下载 ELF/build/evaluation/measurements，不宣称已下载所有 proof body 或独立重跑 checker。

## 58 案实际执行

Workload 为 58 案、warmup=0、repetitions=1。范围包括实际 e668 三词与掩码、两种平局、正负值、正负零、次正规/正规边界、有限极值、高位掩码、非有限 current，以及 eligible/ineligible 非有限候选。

MEASUREMENTS 保留每案 baseline VM、candidate VM、baseline native、candidate native 四路结果。参数与原 WORKLOAD/CASE 一致，四路返回均等于已保存 expected。总计 116 次 VM 观察和 116 次 native 调用；没有新 warmup。每次 VM 59 steps、source_used=false，owner/loan/allocation/heap 计数为 0。原生均 returned、mismatch=false；非法字返回 3 而非 trap。

完整 MEASUREMENTS 218,835 B / a95de89c20ba48b730c6931a67f1738e1ae65b780faab91cb076fd1ad2a9c4b1，由四份原始 content 分页拼接并核 EOF。审计只比较保存返回，没有重算 expected 或再执行 Core/native。root 先前保存交叉核也原样保留。

## 耗时、自比较与未知费用

| 保存测量 | baseline | candidate |
| --- | ---: | ---: |
| 参考进程 wall ns | 805869411 | 800980195 |
| 原生进程 wall ns | 218582021 | 214191716 |
| 58 次 ctypes elapsed 合计 ns | 137870 | 153325 |
| 原生文件 bytes | 13720 | 13720 |

调用 elapsed 含 ctypes FFI，snapshot reset 与完整 hashing 在调用计时外、进程 wall 内。两边顺序执行且为同一 artifact，不能从时差声称加速或稳定延迟。实际 objective 是 artifact_bytes，improvement_ratio=0.0，outcome=unchanged。

完整成本 artifact 共有 6331 条序号唯一、严格递增的记录，sequence 最小 1、最大 7906，非连续序列。其声明为 observed request prefix、entries_truncated=false；这不等于全部全局历史。审计未填补缺口或追配无归属请求。

| 归属 | 条数 | wall_ns 精确合计 | 含义 |
| --- | ---: | ---: | --- |
| 本 context | 4 | 6513131373 | 账本明确归属的评价前工具成本 |
| 其他非空 context | 0 | 0 | 此 artifact 未含此组，不是全服务没有其他任务 |
| context_id=null | 6327 | 2048582816063 | 无唯一归属的历史/发现/artifact 读取费用 |

四条匹配 context 的条目依次是 candidate 696504264 ns、Core verify 711146015 ns、emit 893339951 ns、native verify 4212141143 ns；request id 与四份原返回逐项相等，合计等于 context_tool_wall_ns_before_evaluation。context 创建和其他 null 行保持原无归属状态，不根据用途猜测重分类。

null 组含 6317 completed、10 rejected，原拒绝代码为 E_HIA_OPCODE 5、E_HIA_SCHEMA 3、E_HIA_TYPE 1、E_HIA_ARTIFACT_IDENTITY 1；不能仅凭错误名称归因本选择器。全部原错误、replayed=false 均保留。

另有 evaluation_wall_ns_through_report=2427757006、native_child_wall_ns=432773737。child 是内部组成，不再次叠加。全部 prefix 行合计 2055095947436 ns 仅用于账目自洽，**不作为本实验总成本**。后续完整账本读取、保存与发布成本也不由这个已冻结 prefix 覆盖。

external_cost_source 为 caller-supplied report, independently unmeasured；discovery_wall_ns、model_tokens、model_wall_ns 全为 null。external_costs_complete=false、full_search_cost_complete=false、net_optimization_benefit_proved=false，adoption_wall_ns=null，future_execution_count="0"。此次闭合的是该服务返回的完整原账本和明确归属，未补造外部费用。

## 原字精度、目录与发布

超过 2^53 的 u64 从原工具 content[].text 经 Python 精确整数解析，未从 JavaScript Number 重编码。FIRST/RECONCILED 原封套、两次 artifact 客户端等待/恢复拒绝及纠正记录都保存；读回缺失没有被推断为远端未执行。SOURCE_CONSTRUCTION 中 native_execution=false 是当时源构造事实，不因后续实际运行而改写。

| 原件 | Bytes | SHA256 |
| --- | ---: | --- |
| ndu_choose3.so | 13720 | 9baabbd4edbe29e31f143f2566d02cb80617f7464eb13e69f6c6447884794fd7 |
| BUILD_RECEIPT.json | 8646 | 8e91e5028bd6f78d70d72b34e2941643a78f29d49fa40d5dc11d6ff1ea82accd |
| EVALUATION_RECEIPT.json | 2233 | 039925a690b8201c6833a875cb6a248d6f071c63e2be03981a72bf4940b30a95 |
| COST_LEDGER.original.json | 1403457 | a60bf0dc063e826bb0e836b552c70907a6eb6bf0457732942151e2faae7f5d1a |

selected/source 是 8 件原源码/输入；selected/actual_artifacts 是已下载实际 artifact；selected/service_originals 是实际工具封套及读回恢复；selected/cost_originals 是 22 页 FIRST/RECONCILED 和 root 全账本报告；selected/peer 是独立源审及原 ZIP；selected/upstream 是 e668 三份小原件。derived 保存明确的派生关联。historical_preparation 保留较早 13 页前缀和当时 pending 报告，不能当作最终 EOF 状态。

源审结论 ADMIT_SOURCE_ONLY_FUNCTIONAL_SCOPE 先于实际运行，未被追写为当时已执行。最终 FILE_MANIFEST 不自含其 SHA；外部 HANDOFF 固定 manifest/ZIP，ARCHIVE_READBACK 核所有成员完整 SHA/CRC/EOF。

这不是整个 encoder→NDU→codec 原生化、400-state 性能结论、浮点 C0/exp/log 内核或训练加速承诺。生产 owner/接受规则不变；本组件尚未取得调用方生产集成资格。完整成本未知项和上述证明假设均保留。
