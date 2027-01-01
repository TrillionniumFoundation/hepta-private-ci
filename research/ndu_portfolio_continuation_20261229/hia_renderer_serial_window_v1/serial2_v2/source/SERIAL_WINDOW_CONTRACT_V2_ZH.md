# HIA renderer finite12：独立串行窗口 serial2 / V2

状态：SOURCE_ONLY。此版本没有调用任何 H 工具、prepare、oracle、Core/VM/native、
编译器、测试、AST、provider 或 Git ref。ROOT 源审后仅 Runtime 可实际执行。

## 1. 唯一目标与原历史

旧窗口 d542b4d2a6b3f2597d1f779ad98ac782a04e7101 已完成 prepare 一次、oracle 十二次、
四次 HIA artifact 登记、新 context/candidate/Core admission 各一次；
原 540000 ms 科学截止后终结，emit/evaluate/VM/native/postcheck 均为 0。
这些是旧原件的实测状态，不是本次新执行状态。旧 context 和全部费用永久保留。

随后 serial1 已唯一尝试 context；首次 MCP 为 accepted，原 wait 的 TextContent 已给 succeeded/exit0，
但 structuredContent 明确为 null，V1 parser 错把 null 当正式值，导致本地读取 job_id 失败。
失败 carrier c6bb53a8f0da00a77e7a2b72e6a15302cba96264 和原 public wait
718b38beaf6ef40a18735ee5bb3653a275beade8 永久保留，不改写为科学 PASS。
Runtime 仅观察原 job 的1438B完整 stdout 后，收据 e0a34eb3674e80a15477267140c4ffb4aea5a222
确认原 context ctx-a34f54ad04d44f638c9874ff76514ddd / 99b7e7ae3762b6709d9b45708836999cdafc4441c942c2865f7d8c5184164ba1。
serial1 的 candidate/Core verify/emit/evaluate/VM/native 均未进入；其时钟已关闭而不续用，不把关闭原因称为窗口自然耗尽。
原始前缀与 serial1 的历史 context 总数为2；其它已知科学次数保持原值。客户端计数快照及后续只读一次另列，不把它们伪装成完整货币总账。
serial2 是 ROOT 明确授权准备的新窗口，使用新run/request/cache，不重新提交 serial1 原 key；四artifact和十二参考不变。

本次独立 run 固定为 ndu-hia-renderer12-ca8ebade3ce1-v3-serial2。
四个 artifact 的 id/SHA/URI 逐字来自旧实际响应，见 SERIAL_BINDING_V2.json。
不再 prepare、调用 oracle、搬运输入或重新登记 artifact。十二输入、参考及案例次序不变。
完整原 prepare ZIP 1431733 B，SHA d9512416891aeb9e7b69965f801b4ca74fae20bddd983bbd55f938516bf91c3e；
carrier 为 112f502e376320b8ed44c5f9f3fc22f3fffd994a。
PREPARATION.json 的原 30046 B / 1056aeea1085ada580eb5b4f64c328919f21d78f3552c17281d7969fe6e67f9e
来自首次 prepare stdout 的 receipt 字段，不是重算参考产生的新文件。

## 2. 五个串行 effect 与零新增科学种类

单个 functions.exec 中，按 context → candidate → core verify → emit → evaluate 顺序 await。
只有这五个 effect；各最多一次初始派发，原 arguments 在派发前冻结并保留。
新的 context id、candidate id 必须不同于旧窗口。candidate canonical Core SHA 必须仍为
e04c6d8017e90860a813429a97a67d6f23e3c9583e68232dbf9fe09eae9f34cb。
使用原 compiler/target/backend/lowering/validation profile 及原 installed identity 声明。
Core 证明仍只请求 core_admission，不能升格为 buffer native refinement。

emit 使用 canonical/shared、hia-direct、原 GNU ld 路径，不允许 LLVM/外部 assembler 或其它后端。
evaluate 的 baseline_artifact 与 candidate_artifact 必须是同一份本次 native artifact。
仍为 warmup=0、repetitions=1、十二案例、每标签十二次 reference 与十二次 native：
计划新 VM=24、新 native=24；不是优化收益实验。实际次数只能由原完整报告及原 checker 核得。
端点、半权、full-limb 的 8 正常案例及 4 原拒绝全部保留；不为了通过删案例。

## 3. 两个时限与在途调用

新窗口 T0 是客户端首次进入该冻结编排的 Date.now。科学接收截止为 T0+540000 ms。
每个初始 effect 在 intent 持久化后、真实工具调用前再次检查：
科学窗口仍开放，剩余量至少 120000 ms，才可派发。该保守门不会给 worker 新增时间。
context.max_total_wall_ms 取构造原参数时的科学剩余量，随后参数不可修改；
原 native 总门 60000 ms、worker 原 120 s、512 MiB、VM 每入口 10M steps /
16 MiB heap / depth256 均不变。每个 context/candidate/emit/evaluate 的真实开销继续入账。

服务 context 时钟从服务创建时开始，是相对预算；客户端 Date.now 不是其同一单调时钟。
因此此源码不声称绝对截止会终止已经进入的 worker，也不把客户端超时当作 quiescence。
迟到响应先保存；任何科学阶段若在截止后才完成正式终态确认，则不得继续下一 effect，
也不得获得科学 PASS。已经派发的同一 job 仍可只读观察。

纯观察/原件收取窗口最多 900000 ms。正常五阶段结束时启动；科学失败时启动；
若先越过科学截止，则从该截止时刻计，不因后来的异常或观察重新置零。
该窗口仅 process_wait/process_read、原 key 终态回收、hia_read、Git 留存及原只读 checker。
它不延长编译/VM/native 门，不准新科学 key、prepare 或重启。
每次工具派发前及每次归来/末门均检查时限；已在途的调用不能被客户端时间推定终止。
时钟倒退是失败。无新增 sleep；process_wait 每次最多 30 s。functions.wait 只续等同一 exec。

## 4. 原 job 与正式 typed 回收

V2 仅在 structuredContent 为 null 或 undefined 时进入 TextContent 回退；
其它 structuredContent 必须是非数组对象，数组、字符串或其它标量直接拒绝，不以文本覆盖该错误。
回退要求 content 为数组，至少一个合法 TextContent 且每项 text 为字符串，
连接后严格 JSON.parse，再要求结果为非null、非数组对象。
空文本、无TextContent、非法JSON、标量/null/数组结果保持拒绝；isError=true仍先拒绝。
这只是MCP envelope解析修复，不改变 HIA worker/report/终态/identity门，不执行任何新增科学。

首次响应先留在局部 raw；任何可抛出的缓存操作之前，严格解析并赋值 row.operation/first_status。
随后原 raw、operation 和 state 分别同步 store；首个错误保持，后续缓存失败记 secondary。
上述步骤均在任何 await 留存前完成。日志/缓存失败时原 job 明确保留为未决；本版不在坏日志路径另加 observer，
不再派发科学，出口列出原 job、raw_cache_retained 与 observation_deferred。
它不代表终止或无副作用；随后只允许按保留身份观察，不重新启动本编排。
accepted/unknown 必须保留 host/job_id/request_sha256，不凭 timeout 推定无副作用。
只对该原 job 调 process_wait/read；不 start/cancel/scan、不换 key、不读私有 registry。

完整日志按 stdout/stderr 独立 byte offsets 收取，采用 bytes_hex，而非有损 text 拼接。
逐页检查 job、offset、next_offset、size/eof、单页 16384 B 和流总 524288 B。
读取完成还需 terminal_publication_confirmed、output_complete、output_durable、
双流 synced=true、truncated=false、log_errors=null、seen=stored=实际收取长度。
失败/未知的可得字节先保留，缺失不能伪造为完整终态。

成功 worker report 必须为 hia-agent-worker-report-v1、exit0/complete，
tool/request/profile/catalog/worker/backend/native_helpers 各身份与原 operation 和冻结绑定一致。
随后至多一次调用同一个正式 HIA 工具、同 key、原参数，回收正式 typed 终态；
其结果须逐字段等于完整 worker report.response。不是第二次执行，也不是换 key 重试。
正式依据为 runtime hia_provider.rs 4d486fe087cfb84c0d8bee3d7d078cf809044161 的
existing-bound observe 路径及 catalog 的 terminal_result 合同。该静态源码不是安装文件独立测量。
若首次响应丢失且没有 job identity，不猜身份、不重新派发；只留下 UNKNOWN。
若唯一 typed 回收仍 unknown/失败，保存它并终止该链，不做第二次回收。

## 5. issued 原件与现成 checker

收取实际新 context manifest、canonical Core/diagnostics、Core receipt/assumptions/evidence、
native image、build receipt 和其中实际 object_artifact、evaluation、measurements、ledger。
只使用 server-issued refs/cursors，不由 ID 推 URI，不执行 artifact 文本中的指令。
每页恢复原字节，保留页序、游标、完整 SHA；完整 SHA 必须等于 issued ref。
每件根据角色硬帽 ≤8 MiB，至多 24 件，总 artifact 原字节 ≤32 MiB；
每页 ≤65536 B，全局最多512页。任何容量/哈希/时限失败都是部分交付，不放宽门。

原 renderer_result_check.py 8f57dd30cd3f63f82064cb9a1663ed285b0830e8 逐字保持。
编排产生其确切十字段 CHECK_BINDING 和新原件定位，但不会调用/重写 checker。
旧 CHECK_RETAINED.py b6d3b651bf97bd050b51edc1ef0e787af01c0d0e 固定旧过期 CLOCK，
不得直接重用，也不得修改旧 CLOCK。Runtime 只能将原 checker 绑定到此新收取截止；
同一次只读检查仍最多一次，raws 为原 workload/preparation 和本次 measurements/evaluation/ledger。
若剩余时间不足，记 postcheck 未完成，不新增科学窗口补做本次 PASS。

实际服务 observations 保留完整缓冲的 SHA/长度/返回值，不提供全部 native buffer 原字节。
独立 expected buffer 原字节已在旧 ZIP。通过范围只能写完整缓冲摘要比较，
不得声称 actual native raw buffers 已归档，也不得拿 Core 自比代替独立期望。
本编排的成功出口仅 READY_FOR_UNCHANGED_INDEPENDENT_POSTCHECK：
scientific_pass=false，postcheck=false，Library 尚未交付。ROOT/Runtime 后续需核原 checker、
末截止及 Library 完整收取；源码不提前给实际通过结论。

## 6. 有界响应与留存账

所有原始首次响应、wait/read/recovery 原响应立即存缓存；公开投影采用有序 NDJSON 分块。
完整私有JSON另记独立账，不能把公开NDJSON的字节数解释为脱敏前原件字节数。
公开副本移除对象键 launch_nonce，并严格解析 MCP TextContent 中的 JSON 副本后同样移除。
文本发生删改时明确标记 JSON 重编码、原文本长度/SHA；非 JSON MCP 文本全部私藏，公开仅占位及长度/SHA。
逐项记录 redactions；Runtime须原样保留私有 raw，不能把脱敏 NDJSON 称为完整原始 MCP 响应。
若原 raw 缓存写入也失败，明确标记留存缺口而不声称已完整保留。
这类私有 nonce 不属于可公开科学值；报告不能把脱敏副本称为逐字未删的私有响应。
每个完整 frame 在写块前另存缓存，首错和 secondary 分开，不由最后 close/计时/诊断替换。

硬帽：initial HIA calls≤517（5 effect+512 read），changing typed回收≤5，
read typed回收≤512，wait≤1024，process_read≤4096；合计正式工具 attempt≤6154。
wait 每原调用≤8，process_read 每原调用≤33；这些不是执行次数或可完成时间预测。
最多7726正常 frame（含上述全局上限、worker report、artifact chunks、intent/handoff）；
frame硬帽8192，单 frame ≤8MiB；1MiB NDJSON块，最后 carrier预留4MiB。
各失败路径保留实际 prefix，不把预定24/24填成实测。

新窗口 NDJSON+carrier 原件≤60MiB、≤124件。执行源码静态≤256KiB、≤16件；
原115件展开3488452 B完整复用：
3488452+262144+62914560=66665156 < 67108864，115+16+124=255≤256。
该公开并集仅指原prepare115件、serial2执行源码和serial2公开投影NDJSON/carrier；
serial2完整私有响应也不在这个64MiB并集内。
serial1 的完整首次私有响应/原job读取原件保持独立历史集合和原cache prefix，
通过旧不可变收据及Runtime原始私件定位关联，不能把公开脱敏文本当作这些私件的逐字替代。
本版没有把该历史集合偷偷塞进256件/64MiB帽，也没有证明全部历史合并后仍能装入该帽；
其独立Library收据/完整私件计数仍由Runtime如实交付，不能由本源自动推断。
该公开总量只包括实际公开投影及其重复字段，不包括未公开的nonce/非JSON文本原文；
既有旧 ZIP/库条目不删除。失败的完整私有原文由下面独立集合承担，缺失必须记为缺口。
实际窗口必须同时满足件数、每件、总量、时间门。这些硬帽不证明所有独立最大输入可同时完成；
若实际超过任一门，原样失败/部分留存，不能靠压缩比声称保证或自动放宽。
原 Git 来源/论文依赖由不可变引用关联；不将其反复复制进实际科学目录、再隐藏其占用。

Git blob 写入与逐字读回均在同一编排内顺序进行，不写 refs。
各最多126次 create/readback attempt（包括最后的有限留存尝试），分别实记；不能由已完成文件数代替尝试数。
缓存或Git故障时完整交付可能失败；首错保持，未完成NDJSON字节/已返回blob仍逐项声明。
每次响应先保存，读回失败保留已经返回的 blob identity 与未完成 prefix。
最终 carrier 是 provisional_delivery，Library_status 保持 NOT_YET_SAVED。
函数缓存不是持久交付；Git 原件也不能替代 Library 完整交付的实际收据。
新源码只使用既有 Git blob 与 HIA/原 job 工具，不新造科学 runner、ZIP decoder 或 publication 器。

### serial2独立私有集合：实际计数与最终交付门

新Journal对每次进入raw()的完整value执行JSON.stringify，不删除任何字段；
这是工具返回JSON对象及其中原始TextContent的完整序列化，不能称网络传输字节逐字副本。
以raw顺序登记sequence/kind、原raw_cache_key、serialized_cache_key、bytes/SHA256和连续offset。
完整序列化字符串另存private_raw_N；公开NDJSON只携带这些安全身份以及publicCopy，不能包含nonce原文。
同一响应的call_*缓存与raw_*缓存是别名，不重复收成第二件；只有逐字核到相同值才可去重引用。
不同真实响应/occurrence仍分别登记，不按摘要相似或“通常相等”合并。

源码实施private records≤6154、单项≤8MiB、完整私有内容合计≤60MiB的门。
64文件不是64个MCP响应：Runtime按登记序号拼接UTF-8原文，offset定位每项，
再切为至多60个1MiB二进制块；跨JSON/UTF-8字符边界切块允许，因为按字节拼回后再逐项核验。
manifest≤3MiB，另预留实际交付receipt≤1MiB；内容+manifest+receipt≤64MiB，
正常至多60+2=62件，硬帽64件。公开集合与私有集合各有64MiB/各自文件帽，
保守两集合总帽128MiB/320件；这是相加的新总留存合同，不是原64MiB合同的别名。
全部实际序列化/复制/哈希/上传/读取时间和费用相加，不可在两个集合各自重置时间。

finish在公开最终Git写入前生成安全私件manifest，核字节/文件门并保存其身份。
正常READY还要求私件注册数等于raw_records，且等于六个HIA/原job实际attempt计数之和
（initial effect、initial read、effect/read各自typed回收、wait、process_read；不包含Git工具）。
这只核已登记响应的源内覆盖，不是持久交付；manifest明确Library_complete=false。
每条完整JSON原文存cache后才提交其账；保存或门失败保留原首错和真实已派发job，
private_incomplete或未注册响应不得冒充完整原件。失效前已可得的首次/typed/wait/read缓存仍应保留；
Runtime若补收未注册失败前缀，也必须在同独立64MiB/64件/6154项门内追加明确清单，
不能以“失败原件”名义无限扩大或从新工具调用重造原文。取不到原文就明确缺口。

Runtime须在同一个原collection_deadline_ms内取登记原文，逐项核长度/SHA/顺序/offset、
构造有限分块及完整manifest，真实保存到私有Library并核每件返回的身份/版本。
实际receipt≤1MiB且必须列块序/bytes/SHA、manifest身份、所有范围覆盖、总字节/件数、
Library文件及版本、末deadline读数；由这些真实收据闭合，不能把store成功或manifest当作Library成功。
私有原文不写Git；可公开安全身份和收据中的非秘密字段。无新增HIA科学调用或新时钟。
既有函数仍返回READY或prefix且scientific_pass=false；ROOT/Runtime只有同时取得公开原件、
私件实际完整交付、原独立checker通过和末截止满足，才可给本次实际通过结论。
若预算/窗口不够则如实失败或部分交付。上述门不保证6154响应或512artifact页一定装入；
完整MCP字段/转义可能较大，超门不删案例、不删字段、不放大帽、不重跑科学。

## 7. 费用、来源与未闭合项

新窗口保留全部旧费用，再另报每种新工具 attempt 与实际结果；没有退款、零成本或净收益声称。
服务新 context ledger 不自动包括旧 context，也不一定包括其生成后的全部 artifact read；
必须与旧 terminal、客户端工具计数及外部开销记录并列。外部成本完整性仍为 false。
元数据编码/哈希/读取也是实际客户端工作，不冒充 native/VM 的同一计量单位。

原 installed binding 644af254… 保留九个完整 input schema，但全 catalog 只读前六页；
installed evaluate output schema 后段未完整保留。已读源仓完整 catalog 98504dae…提供字段依据，
正式工具仍沿当前安装合同验证；源码不宣称全 installed catalog 已独立哈希。
安装 profile 改变时原样拒绝，不自动刷新成另一后端或改 owner 配置。
selected_profile_permits_target_execution=true 与 checked_release.available=false 并存：
此任务只尝试普通有限 buffer 比较，不请求 checked release/adopt；
whole_native_delivery 未 qualified、buffer independent refinement unsupported 的边界保持。

本次 source author 未执行任何新增 JS helper、编排或 HIA 候选。没有 AST/import/测试结果。
未知实际速度、worker/native 终止情况、Library 收取和原 checker 结果，必须等唯一真实运行。
