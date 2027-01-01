# Indexed 12-Cell gate：独立 8 例正常资格协议

状态为 **PREPARED_NOT_SUBMITTED**。本包没有调用协调器、retained checker、Core verifier、VM、native 或模型。只进行一次字面字节展开、一次源适配、4 项 JS syntax-only 检查（含 journal 父目录 fsync 修订后一次）及 1 项正式 workload JSON Schema/输入哈希检查。

## 1. 固定对象与范围

被测对象是已完成源与独立静态审阅的新 `q16_cell_index12x128`。Core 保持 Git blob `495c92af20601c5ebf97877857eeb9e5b05f09c6` 的 22550 B 原字节，SHA256 `9632aed0aac9572b6a2452d37d53c2815a2a3641b81268e542459b546da5fc60`。共有 4 函数、21 块、137 op。这些是源结构计数，不是机器指令、实际时长或全输入证明。

新 namespace 固定为 `pft971240-q16-indexed8-r4-v1`，state key 为 `q16_indexed8_r4_v1_actual_state`。旧布尔 Core 和旧 inline2 均不重新派发。旧回执已经在 `04650951695c9f31ec0d35a14ff282ec7eeb4143` 的 `hia_q16_gate_inline2_actual_v1` 找回：原 context 是 `ctx-dd528d6013b84aefa0a1f7b5d9fdbac5`，原末端 evaluate job 为 x230 / `1a2cfde8d5c-17916-53e`，报告 62/62 checks、4 VM/4 native。这里仅以该原链的合同和协调代码为依据，不继承它的新 Core 执行资格。

新 workload 是 58153 B / SHA256 `0e1bdefda71f926c63d2478bce7a18261803a2982f7fd7e20e0ec721aa827bd4`。它使用正式 workload.v2 的 `bytes_hex` 和 `byte_length/fill_byte` 两种快照描述，低于 65536 字符 normal inline cap。展开每角色外部字节 77888 B，四角色共 311552 B。它是预先手算的独立有限资格任务，没有拆分 real140、修改 cap 或改变 capture 授权。

## 2. 八例和手算预言

所有有效 query 都有 128 个 F32 词；body 是 1536 个偏置 Q16 中心 u64，随后 12 个平方半径 u64，均为 little endian。S=65536，偏置=16777216。

| 序号 | 字面输入与触发路径 | 返回 | 分配/释放次数 | VM loans_started=ended |
|---:|---|---:|---:|---:|
| 0 | query 全 −256；body 全零，中心为 −256、R=0；首球等号命中 | 1 | 1/1 | 256 |
| 1 | query 全 −128，中心全 +128；前 11 球 R=2^55−1，第 12 球 R=2^55 | 12 | 1/1 | 1664 |
| 2 | 同上 query/center，12 球 R 全为 2^55−1 | 0 | 1/1 | 1664 |
| 3 | query/body 均空；query size guard 优先 | 13 | 0/0 | 0 |
| 4 | 512 B 全零 query、空 body | 14 | 0/0 | 0 |
| 5 | 512 B 全零 query、12384 B 全 0xff body；首中心词超 cap | 14 | 0/0 | 0 |
| 6 | query 前 127 词为 +0，末词为 quiet NaN 0x7fc00000；合法全零 body | 13 | 1/1 | 127 |
| 7 | query 全 +256；body 全零，每球第一坐标即超 R=0 | 0 | 1/1 | 140 |

案例 1/2 的每坐标差为 2^24，平方为 2^48，128 项为 2^55；此前各球都必须到末项才越出，案例 1 最后返回 11+1。案例 7 的第一坐标差为 2^25，平方为 2^50，12 球各读取一项。案例 6 的 body 先完整校验，query 先完整量化后才进入距离循环；因此已存 127 词、没有距离借用，并在 NaN 路径 drop owner。案例 0 的零半径被 Core 接受，虽然真实 factor codec 另有正半径约束；本固定 fixture 不冒称真实不交支撑几何。

所有正常分配例只拥有一个 1024 B 临时 buffer。每次成功返回的 live owner、bytes、local loans、chains、chain nodes 必须为零。无分配早退的 peak_bytes 为 0；其他为 1024。VM 每角色预期 loans 总计 3851，两角色 7702。五个量化路径各尝试 128 词，所以四角色内部量化函数调用预期 2560。除 retained VM ledger 明确提供的字段外，均只算预先源码工作量，不把 VM 账写成 native malloc/free 已观测。

空 readbuf 的 VM root/长度及 native backing/wrapper/hash 分支已逐段阅读，详见 EMPTY_BUFFER_SOURCE_AUDIT。每例仍有两个外部 root。空快照哈希为标准零字节 SHA，snapshot 的填充 backing 不改变语义长度。

## 3. 正常八阶段与预算

完整请求是 REQUEST_SEQUENCE_INDEXED8_V1.json。六份冻结输入及 canonical Core 身份在 INPUT_FREEZE_V1.json；RUN_INDEXED8_V1.js 内再次固定这六份输入的 bytes/SHA。Root 完整审阅源码和 SOURCE_FREEZE 后，单次调用 `runQ16Indexed8V1(rt)`。

顺序固定为：Core inline artifact、workload inline artifact、context、candidate import、core_admission verify、canonical direct emit/shared、encoding_check verify、evaluate。前两项在 context 时钟开始前完成。Context wall 300000 ms，native wall 10000 ms，内存 268435456 B，max_candidates=1，max_model_tokens=0；warmup=0、repetitions=1。仍用已发行默认 profiles 与当前 installation，不重配 provider，不走 shell compiler 或其他 codegen。

本次两角色使用同一新 ELF，所以预期 outcome=unchanged，artifact_bytes 两角色相同。预计两个 reference batch、两个 native batch，各角色恰 8 次调用，合计 16 VM +16 native。encoding_check 会按原合同再次 emit/link，需完整记录两次构建成本。adopt=0、model=0。

每个 accepted/unknown 沿原工具、完全相同参数和原 request key 有界协调；最多 initial、一次 same-key reconciliation、原 host/job wait ≤30 s、最后一次 same-key reconciliation。没有新 key 重发或新 context 重开。新逻辑操作只能在保守客户端 300 s 窗口内开始；逾期只保留原身份待恢复。客户端最多 80 个 H RPC；关键原件 read 最多 3 artifact×4 page×65536 B。

## 4. reserve/persist 实桥

LOCAL_JOURNAL_ADAPTER_V1.js 只调用已有 local exec/apply_patch，不调用 HIA。它固定工作目录为本包目录，actual_v1 用一次 exclusive mkdir 建立，marker 用 O_EXCL 创建；已存在时禁止新运行。传给协调器的 rt.reserve/rt.persist 必须来自该固定适配器，rt.load/store 仍保存实时会话副本。

每次 H RPC 之前先保存请求意图，返回后保存原 raw response；一次 write 没有得到完整本地 SHA/长度读回确认时停止下一 H 调用。文件名采用单调序号，单 snapshot ≤2 MiB，整个 journal ≤32 MiB、≤192 文件；文件权限 0600，目录 0700，完成写入后 fsync 文件和 journal 父目录，再返回 ACK。结束或错误路径另保存 final state。任何适配器失败都不重启同一协调器，不把本地 journal 错误解释成 HIA 未执行。根目录及每个目标路径都核无 symlink 重定向。

这些保障针对本地副本和本 driver 的单次调用。当前环境若整体丢失，本地副本也可能丢失；所以 Root 可像旧 inline2 一样异步保存 binding-only Git checkpoint。observer 不调用 HIA，不修改 inputs/profile，不接管 branch CAS。整个 RPC/journal/归档 wall 单独记，不混入 FFI 时长。

## 5. 原件保全与末端验收

八阶段全完成仍只标 `CHAIN_COMPLETED_PENDING_RETAINED_RESULTS_AUDIT`。此后继续仅沿已返回的 artifact URI/cursor 使用正常 hia_read：完整收取 context manifest、candidate diagnostics、build、两份 verification receipt、各自 assumptions/evidence、evaluation、measurements、全成本 ledger、object、ELF。

保全预算固定 16 MiB 解码字节、512 页、64 artifacts。文本按完整 bytes/SHA 核对；object/ELF 按原 byte_length、完整 Base64 页拼接/解码及 SHA 核对。超界、拒绝或未知时保留原 URI、digest、cursor、原 job，标记原件不全，不启动新科学链。既有关键读取得的完整 artifact 可直接复用，不重复读取。

CHECK_RETAINED_INDEXED8_V1.js 是无工具的纯原件核对器。它核所有安装/subject/profile/工作量与二进制绑定，核两次构建同身份，核 16 VM/16 native、8 个 case 的精确返回、两个快照的长度/SHA、case 顺序、全部实际原始 arguments、VM 资源账、全部终态。只在完整原件具备后调用一次；失败保留所有原件，不改 expected、不重跑。

全局 ledger 包含其他实验历史时，完整正文和含它的 raw page 存在私有 custody，不复制到共享或公共 Git。发表的 cost projection 仅按新 context_id 或本次实际 request_id 集合精确筛选，保留完整 ledger digest/私有保存引用；不模糊前缀筛历史，不转嫁全局 aggregate。其余与本实验有关的原件和失败记录经内容范围检查后，Root 统一 CAS 推送研究 branch。记录 source freeze、dispatch intent、逐阶段 bindings、完整状态、原件清单、checker结果、两次build/ELF/object、费用口径和未收取项；保留所有 UNKNOWN 的原身份。

## 6. 不扩展的结论

通过只建立固定新 Core 在这 8 个字面输入上的功能观察；不声称已观察中间 Cell 2..11、return15 分配失败、裸指针/null/alias 原生拒绝或所有 F32/body 的全输入正确性。没有强制 malloc 失败。并未执行真实 12 patch body、real140、模型 hook、原子 generation/readlease，也未建立独立 Core→ISA refinement、性能加速或大模型全权重识别。真实模型接线必须另按精确 generation 身份和 normal provider 协议进入实验。
