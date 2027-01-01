# HIA Q16 fixed12 gate：两例正常原生链已完成

本次唯一正常链完成，冻结的 retained checker 一次执行得到 **62/62 检查通过**。两个手算案例在 baseline 与 candidate 两角色下，各有一次 VM 和一次 native 观察：合计 **4 次 VM、4 次 native**，全部正常返回预期的 1 / 0。原 Core 未修改，0 adopt、0 model，旧 fixed64 V1/V2 和旧 UNKNOWN 没有重启。

## 1. 固定输入与实际结果

query 为 128 个原始 F32 词 C3000000（−128）。12 个中心均为 +128，wire 中以 Q16 的无符号偏置 3·2^23 表示；query 负量化值先经合法 u32 wrap 加偏置，再扩宽为 u64。每个坐标的绝对差为 2^24，平方为 2^48，128 项总和为 2^55。

| 案例 | 每个半径平方 | 预期及两角色实际返回 | 每次 VM 步数 | 每次 VM loans |
|---|---:|---:|---:|---:|
| A：闭球等号 | 2^55 | 1 | 37,990 | 256 |
| B：每球末项排除 | 2^55−1 | 0 | 71,903 | 1,664 |

A 在球 0 完成 128 项后命中。B 对全部 12 球分别完成 128 项后拒绝，覆盖全部 1,536 个距离坐标。这里没有通过执行生产函数生成 expected；预言在准入前由整数幂和闭球比较手算冻结。

最初 ±256 / R=2^57 的提议超出原 Core 半径输入 cap，已在任何派发前纠正，属于静态合同发现，**不是一次运行失败**。合法坐标的距离数学上界仍为 ≤2^57；原半径准入范围仍为 ≤2^55，本次实际和为 2^55。

## 2. 来源、准入和真实终态

准备 tree：288097cabc587885cc7005abc9df715e2b5b5eba。原 Core 22277 B / SHA256 66a7f83192865b82df680ba29b99af0e3f1356e008eb1ab938cda8ca279a7291；canonical 去最终 LF 后 22276 B / 064d00e820a4826b6c948a63d5c2ada9569b315e0e606169767ec6a4675c0772。workload 52562 B / ea01d9652495fda0342b2aad82ac799e95573f79aaf61997e29ee9429ac744dc，满足正常 inline 上限。

Root 准入记录为 d797e3e8468155c042dc9fbba650df244b33ec19；原六输入和 driver/checker 都从 Git 原字节恢复并核 SHA，没有再次构造字面 workload。唯一新 context：
ctx-dd528d6013b84aefa0a1f7b5d9fdbac5，
manifest SHA 4c6f36ef2f5712a0d3df40a7438835139eeecccfb8e34258decfd65e189166bf。

原 8 mutation 是 2 artifact、context、candidate、core verify、emit、encoding verify、evaluate。它们与 3 次关键 JSON read 共 11 个逻辑操作，实际 22 RPC，均 accepted 后沿完全相同参数/原 key 得到 completed；没有换 key、context 重开或 science 重跑。context 内客户端 wall 为 133.012 s，预算保持 300 s / native 10 s / 256 MiB。原 artifact 登记位于 context 时钟之前。

whole-program Core admission 与正常 encoding_check 均取得 proved。后者由同一实现再次 emit/link，实际保留了第二份 build evidence；它证明原件一致性，不是独立的 Core→ISA 语义定理。

## 3. 原件验收与资源范围

retained checker 原源码 SHA 990699832779a62ef1e23d45da420a45fcb2b0db811e046f03688972951ca417，仅调用一次，62/62 通过。它核对两份 proof 的精确 subject/profile/installation、所有角色的 expected、case 顺序及原始 arguments、两个 readbuf 的完整长度/SHA、全部 planned/completed 数量、退出和终态。

每次 VM allocation_attempts / allocations / frees / owners_created / owners_dropped 都为 1；peak_bytes 为 1024；live owner、bytes、local loans、chains 和 chain nodes 均为 0。A 的 loans_started=loans_ended=256，B 为 1664。external snapshots 的 12896 B 分属两个外部 root，另列而不冒充内部 heap。native 返回的两份 buffer 快照与原输入一致，mismatch 均 false。VM 的资源账本不能被改写成 native malloc/free 已被逐次观测。

共有 14 个必要 artifact 完整保全，含一个私有全局 ledger；累计 42 页、1,967,919 个解码字节，低于 16 MiB / 512 页 / 64 artifact 预算。后收取实际 84 次 RPC：42 accepted、39 completed、3 次原 read-job wait，三个 wait 都 succeeded。没有新科学调用。

## 4. 两次构建和最终二进制

两次构建的 object 和 ELF 身份一致。object 为 9472 B / SHA256 09be9b19ac6ff180d4d793e7dab9e27dd74cb2262767bf5cbfeb20b4570f12fe；shared ELF 为 18120 B / SHA256 1a9706de94e4cff87d61a9d3041d68c7acbd25ea744a8d174476017e7a696556，machine text 8095 B。

二者均经正常 hia_read 完整取得、解码并核原 SHA；Git 保存原二进制 blob，另提供可逆 Base64 文本供全文读回。只做 ELF magic 与字节保全，不把这些动作写成反汇编或机器证明。使用 direct HIA codegen 和被记录的外部 linker，没有 LLVM/C/Rust codegen 或外部 assembler fallback。

同一 ELF 用于两个角色，artifact_bytes 皆为 18120，outcome=unchanged。它是固定输入的功能对照，**没有优化收益或速度提升结论**。

## 5. 成本：分别报告，不能叠加重叠口径

| 观察范围 | 实际 wall / duration |
|---|---:|
| 本链 22 次客户端 RPC 累计 | 199.565 s |
| context 时钟内客户端 wall | 133.012 s |
| 精确归属于本实验的 10 条已入账 handler 合计 | 7.681374062 s |
| evaluation 到 report 的单独 enclosing wall | 2.691697749 s |
| 上两项不重叠的已观测 handler 口径合计 | 10.373071811 s |
| baseline VM 批完整 wall | 1.013454397 s |
| candidate VM 批完整 wall | 1.003703570 s |
| baseline native 批完整 wall | 0.214340796 s |
| candidate native 批完整 wall | 0.206933257 s |
| baseline 两次 FFI 调用计时合计 | 141340 ns |
| candidate 两次 FFI 调用计时合计 | 136257 ns |
| 后收取 84 次客户端 RPC 累计 | 1037.587 s |
| retained checker 客户端 wall | 1.605 s |

VM/native 批和 FFI 时长嵌套于 evaluation，不能再加进 enclosing handler 合计。FFI 计时包括调用开销，buffer reset/完整 hash 在该小计之外、在 subprocess wall 内。长时间的原件收取也不是 gate 的执行时间。

原 ledger 捕获到 evaluation report，尚未把本次 evaluation 的最终 ledger 行和后续收取费用全部纳入同一快照。全局非归属历史 aggregate 没有转嫁给本实验。完整 server CPU/RSS、客户端 CPU/RSS 仍为 null；external_costs_complete=false、full_search_cost_complete=false 保持原值。本报告没有声称全生命周期成本已经完整测得。

## 6. 私有账本和公开边界

原全局 ledger 为 1826124 B / SHA256 fb3e911213dcf31e3c902848933b5eab030836766e62f091c3b1b25598dde5e1。完整 ledger 和全部后收取原工具回执已分别保存到个人 Library，并完成本地原字节 SHA、0600 权限及 Library xattrs 核验。

公开 COST_PROJECTION 仅选 entry.context_id 等于本 context，或 entry.request_id 精确属于本次返回 request_id 集合的 10 行；不按模糊前缀抓取历史记录。完整 ledger 和含其正文的分页 raw 没有上传公共 Git。公开原件收取文件排除了对应 private read 记录，私有保存位置由 PRIVATE_CUSTODY_REFERENCES 给出。

本地第一次 metadata process 在创建前返回 −32603 / No such file or directory；原错误没有确定具体缺失对象。随后 apply_patch 正常写入新私有目录，Library 保存与两次 metadata 核验成功。没有据此重做 HIA 科学链。

## 7. 已闭合与仍未闭合

本次闭合的是：原固定 12 球 Core 经当前正常准入、direct emit、encoding 检查及 readbuf ABI，在两份预先冻结的手算字节输入上，实际 VM/native 返回一致，并完成原件保全。

没有闭合：140 个真实 raw hidden workload 的执行；所有 F32 输入、所有非法 body/alloc/trap 路径的原生正确性；独立 lowering refinement；多机部署或模型效果。140 点所需的管理员配置 capture 根路径仍未取得，本两例不消除该权限信息缺口。旧 fixed64 V1 过期失败和 V2 有限成功继续保留，不合并成一次首轮全过。


## 8. 可复核原件索引

准入与实际链见 [ROOT_ADMISSION_V1.json](ROOT_ADMISSION_V1.json)、[ACTUAL_STATE_V1.json](ACTUAL_STATE_V1.json)。完整检查项见 [CHECK_RETAINED_RESULT_V1.json](CHECK_RETAINED_RESULT_V1.json)；原 VM/native 观测见 [measurements.json](retained/measurements.json)。构建与第二次 encoding 构建分别见 [build_receipt.json](retained/build_receipt.json) 和 [encoding_evidence.json](retained/encoding_evidence.json)。范围化成本见 [COST_PROJECTION_V1.json](COST_PROJECTION_V1.json)，全量保全清单与私有原件位置分别见 [RETENTION_MANIFEST_V1.json](RETENTION_MANIFEST_V1.json) 和 [PRIVATE_CUSTODY_REFERENCES_V1.json](PRIVATE_CUSTODY_REFERENCES_V1.json)。以上是本次原回执与对它们的明确投影；不引入新科学执行。
