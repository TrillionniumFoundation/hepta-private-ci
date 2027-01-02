# 原始 379 约束优化 Core：21 固定病例独立资格协议

## 1. 唯一研究对象与分期

新 source 根为 /home/qian-qi/HeptaRuntimeTasks/wsp-original379-qualification-bd719729-v1。
执行根只允许该根同级后缀 .qualification_once。metadata_once 也只允许首次创建。
本包不生成 Core、不改安装、不读取旧 SDK store、不采用参数。Root 单独完成源运输、
静态独审、真实 metadata、一次资格 admission 与一次 supervisor 调用；各阶段失败不自动重试。

被资格化的实际 Core 来自独立生成根 wsp-original379-fuel-bd719729-v1/generated_once：
585692 B，SHA256 08b38cda3be5ed105db70e87a699a9030a3362ca0f29617d1a56cb711daadafe。
其原 Core 为 449248 B，671d8b2aa779b0eb3e794e567949a519250e72071a8b6568374c57a5f9bae4c8。
生成 source freeze 464933ddea54a3b156aa9de7a1e8d36ab4bbfb47ac09e789d9501d3391fff77b
及 43 个原文件必须重新逐字核对。新资格 source freeze 另立，不借生成许可派发 SDK。
新实际生成结果、静态形状报告、独立派生 Core 审查与原始外部 exit 也分别绑定。
24 个函数中 17 个原对象不变，3 个替换、4 个新增；没有 Core exports。
foreign_buffer_exports 只是原官方 workload v2 的四个明确借用 ABI 入口。

旧 Core 的固定燃料超门证据和既有生成失败、成功均保持历史状态。新静态上界
cap-composed 8,396,239、保守 source 9,218,350、声明 9,250,000 均低于官方每次
10,000,000 步。这个静态结论不保证实际 Python VM 能在总墙时内完成。
实际时间是否足够由本次保持原上限的实验回答；不得删病例、增加 fuel 或重新分批试探。

## 2. 固定 18 个 field 病例和 3 个 helper 病例

inputs/CONSTRUCTIVE_CASE_PLAN.json 是原 11554 B 计划的逐字副本。
原顺序为 10 个完成状态 0、6 个不支持状态 2、2 个格式状态 1，再接三个 helper 溢出状态 3。
完成状态 0 的十例各运行一次原 reference_original379.complete_reference，共 10 次；
每例包含 354 个原序保护行、原 parent 预算，以及 24 个结构逻辑约束。
参考函数源码完全不改。177500 次 checkpoint 是该固定十例的解析调用计数，
不是额外模型或 SDK 调用。每个 case 和 reference 的尝试与返回分别计数。

范围边界：这些是人工固定的合成包，不是实际 TRAIN 的 354 个数据行。预算必须用
独立原 parent；original_parent_old_cost_not_rebased 的费用是 2 而非重锚后的 0。
signed_zero_raw_custody 只在 old48 上交替正负零；posterior48 保持计划默认 +0。
current/candidate old48 原字相同，parent old48 可以相反零符号。
另外包括最小 subnormal、最大有限权重/RMS、最大 margin、负 sign、TINY 严格失败、
F32/F64 非有限拒绝、q 负值、RMS 零值、header 和长度错误。

18 个 field 参数为一份 readbuf 与独立 mutbuf。输入长度通常148864；截短例148856。
输出231296字节，全部以官方 {byte_length:231296,fill_byte:165} 表示初始化。
这样保留0xa5哨兵，同时 workload 的实际路径字节必须≤6MiB，仍在原 profile 8MiB内。
输入保持 bytes_hex，不压缩、不增加 SDK 表达式或改 profile。

三例 helper 保留原 mul2432_u64/add2432/shl2432 函数及参数，完整手工字节预期分别为
乘法低位 2^2432−2、加法 destination 全零且 source=1、左移溢出全缓冲区不变。
这些 status 3 结果只供溢出拒绝资格，不作为可消费数学结果。

完整独立输出预期共15例：十个参考完成、两个格式未写哨兵、三个 helper 手工输出。
六个 status 2 不定义完整 scratch 输出；planned case 故意不含 expected。
不能以实际 VM 结果冒充它们的独立算术 oracle；raw 输出保存后仍必须 discard。

## 3. 真实正常 SDK 路线与精确次数

固定 Hepta commit 329f2fa161091262ae6f24bff91256a66047e4f5、原492文件及198资源、
426B pyproject marker、原92个关键运行库文件与真实 GNU ld 身份全部前后核对。
这不是整个 OS/stdlib 的完整闭包。任何非空 HEPTA_HIA_*_MANIFEST 或已选 selector 均拒绝；
不清空环境，不改 installed profile，不替换 service 或 runner。
artifact 路径只增加本次新目录下两份明确 Core/workload 文件。audit 方法直接继承，
不包一层改变 descriptor-relative loader 调用深度。

使用原 Session + HIAAgentService，真实新私有 store；正式 hia_artifact capture，
context、candidate import、verify、emit、encoding_check、evaluate。
1 emit + 1 encoding_check 共2次 _compile；same artifact 作 baseline 和 candidate。
两次 reference batch ×21=42 VM；两次 native batch ×21=42 native。
warmup0，repetitions1，lease0，adopt0，参数 owner0，模型0，gradient0，RNG0。
构造 service 自身包括既有 discovery 示例的 parse/verify/assembly；不声称所有 HIA parse 为零。

两份完整 VM 原返回先保存。只用本次 baseline VM 的官方 _value_observation 生成
21个 prepared expected；函数、参数和顺序保持计划原字。candidate VM 须逐个核
value projection、first trap 与 ledger.resources。两个 native 入口均逐字要求这份 prepared，
包括六个 unsupported 的真实差分预期。不会删除 expected 检查，也不会用旧失败 VM 摘要补造。
每个 runner entry attempt 在检查之前记录，accepted/planned 与实际 returned/reported 分开。
未返回、未确认、未写盘、字段缺失均不能默认为零工作。

## 4. 原始返回、缓冲区与流保管

继承的 RunnerCustody 保存四份完整 Python runner 返回及官方 measurements exact join。
为避免四次复制5MiB参数，entry 保存完整已观察 cases JSON 的字节数/SHA和指向已fsync
workload或 prepared文件 /cases 的引用；每次先完整比原字，不是仅相信引用散列。
这是无损参数引用，不是缩减输入。

额外的被动 profile 只观察被冻结的原 run_native_batch 和它直接调用的原 stable_read：
核同一 CodeType、模块 globals、原函数对象、原 source SHA、同一 accepted frame、
原 native 模式、原 snapshot_files 中的 record 身份、argument/kind/extent、
原 limit 与 dir_fd=None，并要求原子进程已返回且原 PGID absence 已确认。
不调用 runner、不重读 backing 文件、不启用原仅支持单例的 capture_buffers 参数。

stable_read 已返回的 immutable bytes 先在内存保留（每role最多39项/6847880B）。
同一次 runner return 到达后，先保存原完整返回和 stdout/stderr，再提交这些原 bytes；
每文件 O_EXCL/O_NOFOLLOW、os.write循环、fsync、逐字读回及父目录fsync。
全成功需78 backing files /13695760B，分别与原 runner buffer_snapshots 及 report
中的每一字段、SHA、长度一致。截短例每role少8B已计入。
两份 VM stdout、两份 native stdout、四份 stderr 均保存原 bytes。
stdout≤2MiB、stderr≤65536，沿原 SDK 上限；超限只保留有限前缀并使资格失败。
VM stdout 是原 VM JSON report，不是 VM 的原始内存 backing bytes；本包不作后者声称。

原 runner wall_ns 在函数 return 前确定，不包括随后 observer 的返回对象/文件fsync；
这些实际宿主成本仍消耗同一个 240秒 absolute owner deadline，另报进程 CPU/IO，
不能把 SDK wall 当全部端到端成本。若途中被杀，内存 pending 不是持久证据；
只有fsync/readback返回的descriptor计为durable，失败回执保留attempt/returned/durable差异。

全成功有84返回码检查、72 readbuf完整性、60独立完整输出hash比较、
78 VM/native缓冲区parity、24 unsupported discard observations。
成功输出 scratch 全清属于十个完成例的完整参考字节比较；不能扩展到 unsupported。

## 5. 原限额和失败边界

资格全流程：success240s，cleanup4s，provider245s；1CPU，nice≥15，物理MemoryMax≤1GiB。
worker CPU soft200/hard241，virtualAS4GiB；owner CPU soft5/hard241、初始AS256MiB，
子进程AS提升只能在相同既定hard4GiB之内。原 source/日志/封包/后核时间均在success窗口内。
SDK context max_total_wall_ms240000，max_native_wall_ms10000共享给两个角色，
max_memory_bytes536870912；不把每例10秒误写为独立或可重置额度。
每文件8MiB、最终整树64MiB/4096件，owner stdout/stderr各65536。
全部新小写入使用原预算，未上调任何科学上限。

Supervisor只启动一个worker，spawn登记屏蔽ALRM/XCPU/TERM，child恢复原mask；
PDEATHSIG，WNOWAIT→owned PGID kill→direct reap。SDK自身子进程沿原守护和PGID终态。
失败保留完整原目录、日志、SQL与artifact及所有partial文件，不自动release/retry/退休原identity。
成功terminal内容不是实际外部exit；必须与权威provider exit0/full/durable/terminal合取。
内存计数不能充当任意partial I/O失败的物理整树大小证明；外部字节回收与最终库存为准。
若硬限中止，缺完整raw buffer或VM记录就保持未完成，不能编造剩余返回。

Metadata：45秒异常触发/CPU30,31/AS256MiB、H50s；只source/原运行库字节、Core JSON元数据、
Python AST。无SDK或fixture导入，无reference、compiler、VM、native。Core JSON读取两份
（旧/新），另读取shape和证明review等JSON元数据；不是HIA admission。
Root分别冻结metadata成功外部观察与科学许可，不让source PASS直接变执行许可。

## 6. 结论范围和后续

完整成功仅证明固定21例在此compiler/runtime/profile下的有限一致性与完整raw保管。
不证明任意Core或所有输入的机器级精化，不证明实际两候选379全部通过，不证明质量改善、
实际 NumPy/Torch 浮点后端、金融NDU、收益耦合误差或生产接受。任何后续真实字段需另行准入。
