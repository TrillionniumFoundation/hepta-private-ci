# Q13 全 24 批官方原件读回：独立 V3：显式容器及原字运输范围

本版逐字继承已封 recovery V2 的科学关系核对，并只修改显式输入运输边界；V2 保持原字。作者只做源码读取、文件身份与 AST/compile 检查；本包尚未执行 reader、Core、native、SMT、模型或 H 请求。根代理审阅后唯一运行。

## 两个 metadata 入口

`source/q13_capture_plan.py` 只从实际完成的 `NATIVE_PROOF`、`EVALUATE` 返回取四个真实 artifact ref，写第一页正式读取请求。输入可重复给 `--service-root /绝对路径`；已有 `batch_00` 至 `batch_23` 会被有限发现；仅两个首批等非统一目录用 `--batch-dir 00=/绝对路径`。多个历史目录有冲突时必须由根显式选择，不猜最新，不覆盖失败历史。该入口不调用工具，不授权执行，不重发未知操作。

选择 `paged_originals` 时，每类 artifact 使用 `max_bytes=65536`、原 catalog SHA、原 artifact ref。后续请求只能逐字取前一个完整完成响应的 `next_cursor`。最后必须实际返回 null，至多 128 页、8 MiB。每页保存 REQUEST、首 RESPONSE、所有 POLL 与实际完成响应。只拼接 `result.content.encode('utf8')`，不得把 JSON 解析为 JS 数字再序列化。整个拼接结果的 SHA 必须等于官方 ref；若同时保存 COMPLETE_ARTIFACT，要求逐字相等。

`source/q13_build_binding.py` 接收一个或几个 `--services` 根、`--artifacts` 根、固定 metadata ZIP/receipt、源 MF SHA，自动收集 24 批原文件 pin，生成新目录内的 ROOT_BINDING.template.json。缺项逐条记入 missing，保持授权 false，不创造占位 PASS。不能把 plan 生成成功解释为 actual 通过。根唯一检查缺项、填 readback 授权、计算实际 binding SHA 并执行。

## 完整输入闭包

显式选择 `original_full` 时，固定 metadata 原 ZIP 为 7,649,422 B / `6343a81eb1b04af8504fecc7e958d62b878539767ccf9c404784e6ae9f036996`；receipt 为 350,130 B / `85a7e7e625477dd879509a6a4b48fd528964ea7476cca9253924d78556191791`。逐字核 2,464 成员、34,829,071 展开字节、44 源加 MF、source before/after、777 原请求/返回/检查联结、11,655 保存检查行。嵌套 2,451 与 2,408 成员 ZIP 全部读 CRC/EOF/SHA，不执行其源码。

完整 MAP SHA 为 `2f4a988e6710f90b82c917db6e3dce62c22e2a7fe8811743133b12aec78bf597`。逐个核 24 workload 原字、原 base64、单批 MAP 与原全量 MAP。每批 188、一 repetition、zero warmup。原 metadata 没有 native actuals 的标记保持。当前 metadata 创建作业的正常请求/日志不冒用更早 extraction 正常记录；本读回以已固定完整归档与 receipt 为祖先身份，不声称恢复了缺失的历史传输字节。

每批需要七阶段 REQUEST/INITIAL/所有已保存 POLL/COMPLETED：WORKLOAD_ARTIFACT、CONTEXT、CANDIDATE、CORE_ADMISSION、EMIT、NATIVE_PROOF、EVALUATE。后两阶段还必须提供原 accepted job 的正常 status 和完整两流 pages。两流 offset/next/size/EOF、seen/stored、durable、truncated 与原 bytes_hex/text 全核；stdout 中 worker report 必须同 request SHA、catalog 和 actual completed response。未要求服务没有输出的 worker PID 新字段。

初始 00 SUM 与 20 AFFINE 已实际执行，不能重新运行。恢复文件若仅有 recovered-semantic REQUEST，必须显式标注其表示性质；本包不会称它是已丢失的原 wire 字节。所有真实 service response、proof、normal 与四种 artifact 仍必须完整原件。根可通过单独 history pins 保留原 mixed/split UNKNOWN、错 baseline 和其他失败原件；本包不覆写这些记录，也不将它们改写成成功。

## V3 的两个精确输入扩展

`--metadata-kind verified_compact_recovery_v1` 明确选择已发布的 144 成员 compact ZIP：1,065,133 B / `13399046e633bbb8c75390fd25c87c8243f8c17424c0fbe52bbaea9b65f1a87b`，Git blob `558dffb9738a027adf7de752e245ad62f6d03ce9`。全部成员流式 CRC/EOF/SHA、143项交付索引、原 receipt、45份 frozen source、source before/after、固定全 MAP、24 workload/MAP/base64 及75保留 role 成员均完整核。每份消费原字还与原 2,464 成员 receipt 中对应 pin 相同。返回同一 `(mapping_cases, workloads)`，不改4,512 actual词或3,760边逻辑。

Compact 不声称本轮重新读取777请求全文、11,655检查行或两层旧ZIP；保留原完整独审报告，并将 `upstream_full_archive_reaudited` 等字段明确置 false。它不是缺失官方normal、实际返回或历史wire的替代品。不在原 full 模式失败后自动降级。

每类 artifact 可在所选目录放 `TRANSPORT_MODE.json`，显式声明 `source_kind=git_complete_original`、完整原件pin及Git原件pin/40位blob/commit/repository/path/encoding。仅支持原字或单成员gzip；核Git blob身份、gzip CRC/EOF/无尾随字节、完整原件逐字相等和真实official ref整SHA，随后执行同一 proof/measurement/receipt/ledger 关系核查。Git路径/commit由root绑定，离线reader核blob内容，不冒称新网络查证。此模式明确 `historical_page_custody_reaudited=false`，不重造页请求；20原四档可直接使用。缺声明时仍按完整分页门，不默默把缺页当全档。

完整分页或服务观察链可以保留一个初始或中间 `unknown`，仅当它明确是 `HIA_OBSERVATION_UNAVAILABLE`、`runtime_observation`、`observe_original`，且request_id与原operation三元组job/host/requestSHA完全一致。原字保存后仍须同操作终态completed；native proof的check本身必须proved，EVALUATE必须完整。最终unknown、E_HIA_BUDGET或其它rejected绝不通过。原正常worker exit0并不能覆盖其内部rejected response。

V3输出逐类运输统计、保留的临时不可观察次数、实际metadata模式及是否所有历史页均重验。初始已成功00/20不重跑，任何单独新资格由root明确决定并保留旧失败，reader不调服务。

## 正式 native 关系

逐字段联结 source Core → official canonical Core → Core admission → hia-direct emission → 固定 scalar-calls lowering proof → exact self-baseline evaluate。validator、backend、compiler、target、lowering profile 与 60 s native 上限、1 h context 预算均固定；没有 workload override 或内部 strategy。

四类完整 artifact 是 native_evidence、measurements、evaluation_receipt、cost_ledger；每类明确选择完整分页或已保存 Git 全字节来源。核 native 五个原 proof obligations 的 sat/unsat 和 query SHA，保留完整 assumptions、源码身份字典、未证明的 checker/ISA/时序/调用者假设。本 reader 只核原证据关系，零次新 SMT 查询。完整 ledger 的每行/序列与原 failure/unknown 历史仍在原 bytes 中；external_costs_complete、full_search_cost_complete 只按真实字段报告，不由 reader 填 true。

候选唯一值源为 `/observations/i/candidate_native/values/0`；baseline 唯一值源为相应 baseline_native 字段。两者分别与 actual native child report 的完整 188 observations 相等。Python 严格 int 排除 bool/float，检查 0≤u<2^64，输出一律十进制字符串。保存 expected 只用于对照，绝不代替 actual。

全局索引必须用 `g=6c+s` 和显式 MAP：sum 的角色次序为 `5c+s`（s<5），affine 为 c。禁止用 batch×188+local。完整 4,512 candidate 和 4,512 baseline 分别 join；核每类 5 条实际 producer 返回 → 实际 consumer 参数，共 3,760 条，含 792 条跨批边。baseline 亦独立核这些实际边。原 sum 任意 f1 不加 affine alpha 门；只有 affine 的 f1∈{21203,32768}。

## 一次运行与失败保全

`python3 -I -B -u source/run_reader.py --source-sha SHA --binding PATH --binding-sha SHA --output /绝对新目录`。

预声明单进程、1 CPU affinity、CPU soft/hard 200/240 s、AS 1 GiB、work wall 300 s、finalization 60 s，外层正常请求最多 390 s。原件/单 JSON 上限 8 MiB，normal stream 4 MiB，原 artifact 128 页。新输出 32,768 件/512 MiB，ZIP 576 MiB；不自动提高，不保证一定足够。只有根运行，作者不执行本矩阵或 reader。

源码先完整核 MF 再导入明确只读 helper；不 import archived candidate。输出独占 create-only，文件及目录项 fsync，原 request/response 全字保存后才检字段。所有输入末尾重新核 SHA，来源与输出源码前后相同。每个失败保留已收前缀和真实异常；完整输出 ZIP 流式读 CRC/SHA/EOF。最终 receipt 的 passed 还要求归档成功。任何缺页、丢失实际返回、源变更、限额或归档失败都不是 PASS。

所有 24 批是 same-native self-baseline，原 outcome=unchanged；不产生性能改善、全图原生、F64 替代或模型收益结论。费用、训练、窗口、N7 与旧实验均不改变。

## V3R1：终态 envelope 的真实身份边界

冻结 V3 原字保留。此次静读真实 09/PAGE008、11/PAGE005 与 20 原件发现：accepted/UNKNOWN 的 request_id 为 hia_<dispatch SHA> 且携 operation；completed 使用独立 r-<backend id> 且不携 operation。不能要求两种 request_id 相等，也不能补造终态 operation。V3R1 对实际存在的终态 operation 严核同 job/host/request SHA；所有终态 request_id 原字保留。中间 UNKNOWN 必须仍为原 operation 的 observe_original，不接受 native proof UNKNOWN 为通过。

页链范围是原 request/initial/polls/terminal bytes、cursor/EOF、完整官方 SHA。未另取页面 normal 时，不声称以 normal 独立重证其最终 job 身份；完整 body SHA 不等于该身份门。NATIVE_PROOF 和 EVALUATE 的 complete normal 原流与 worker response 精确绑定保持原要求。该改动不增加服务调用、不补 wire、不降低 scientific word/MAP 要求。

## V3R2：固定绝对收尾截止时刻

V3R1原MF6b811b9d保持原字且尚未执行全reader。原alarm60若在after阶段被捕获，一次性闹钟已经消耗而旧逻辑仍会进入归档。本版仅run_reader.py及本协议改变，十个Python helper及科学/MAP/normal/运输关系逐字不变。输入binding继续显式兼容v3r1 schema，source_manifest_sha256须绑定新MF；输出schema单列v3r2。

只建立一次deadline=min(entry_started+300+60, closing_started+60)。最后1秒预留轻量失败receipt/正常流发布，源码/输入/ZIP重阶段截止为deadline−1。每次重臂只使用同一绝对剩余时间，绝不刷新60秒。收尾SIGALRM/SIGXCPU永久锁存expired和首次过期阶段；after捕获后仍由入口及逐成员/流式循环守卫禁止进入后续重阶段。

正常路径完整保留所有原件及SHA/CRC/EOF。最终通过合取error为空、secondary为空、expired未锁存、完整归档、receipt发布和正常exit0/完整两流。RESULT.passed_before_archive、单个stdout或receipt不能脱离正常终态独立当作通过。若重阶段超时，可在原deadline剩余1秒内留失败receipt；若终态发布也来不及，则保留此前前缀/partialZIP/partialreceipt并非零退出，绝不再归档或追加60秒。不能承诺操作系统/磁盘阻塞时仍可写完整失败文件，390秒外层及原CPU硬门仍独立有效。

work300+close60、outer390、CPU200/240、AS1GiB及全部文件/字节/ZIP上限不变。作者仅差分、AST/compile和字节身份核对；0reader/定时fixture/科学执行。

## V3R3：仅 workload 上传的 terminal-only 原件模式

本独立修订继承 V3R2 closing runner 完整原字。新增的是保管范围模式，不更改原官方profile、预算、验证或执行流程。只有 WORKLOAD_ARTIFACT 可显式声明 custody_kind=terminal_only_original：必须有真实原 request 和 completed；initial 为 null，polls 为空；声明 initial_lost=true、initial_reconstructed=false。绝不把completed复制命名为INITIAL、补造accepted或从normal生成初始响应。其他六阶段及全部artifact页仍走原operation_response；NATIVE_PROOF/EVALUATE仍必须原started operation加完整normal，未放松。

根在该服务目录创建 WORKLOAD_ARTIFACT.CUSTODY_MODE.json，按独立模板绑定request与completed各自path/bytes/SHA。builder仅在这个显式文件存在、确实没有INITIAL/POLL且原REQUEST.json存在时使用本模式；没有声明仍按原门拒绝，不自动降级。声明只适用这个非科学执行的输入上传。整个stage_chain仍逐字核原source全部188 entries、原SHA、byte_length及CONTEXT引用同一个真实artifact ref。全7阶段身份/五proof/全部normal与4512候选和baseline词、3760边均保持原门。

输出保留 CUSTODY_DECLARATION、原REQUEST/COMPLETED与CUSTODY_SCOPE，逐批CHAIN记录workload_upload_custody_kind。记录缺失初始响应未恢复、不重验原accepted job/历史poll链、不从完整bodySHA推导该job身份。该范围适用于20目前唯一上传初件缺失；00的其他六阶段缺项不能使用本模式。

输入binding schema继续v3r1以维持工具字段兼容；source_manifest_sha256必须是本V3R3。run_reader.py逐字继承V3R2，最终receipt schema因此仍recovery-v3r2，精确本版由SOURCE_MANIFEST与CUSTODY_SCOPE识别。所有metadata/actual阈值及资源不变，作者0 reader/候选/H运行。

## V3R4：异常展开仍受同一绝对截止约束

R2/R3源码只读自查又发现：ZipFile的context manager会在异常展开时执行close，可能写central directory。bulk一次性闹钟触发后，单有expired锁存不足以约束这段隐式清理。独立R4在收尾signal handler锁存后、抛出TimeoutError前，以原deadline−now重臂剩余时间；没有任何新60秒或预算放宽。这样异常展开/ZIP close也仍受原absolute deadline。最后1秒是失败清理及轻终态发布的共同余量，不能保证必定足够写完整receipt；不足就保留prefix/partialZIP/partialreceipt并非零退出。到达绝对deadline后不再重臂正时间。

除该handler及本节外，R3全部成员逐字继承；terminal-only上传模式、十helper、预算和所有actual门不变。R2/R3冻结源与未执行事实保留。最终本源身份使用R4 MF，binding v3r1与runner receipt v3r2的兼容约定仍明确保留。0reader/定时fixture/科学执行。

## V3R5：绝对截止硬退出

根独审指出：即使R4在bulk警报后重臂绝对剩余时间，绝对截止的第二次异常仍会展开隐式finally，存在越界I/O。本独立R5仅补硬出口：closing handler计算remaining<=0时直接os._exit(124)，不运行Python清理；bulk/terminal守卫若已经观察到同一绝对deadline也硬退出。deadline之前仍永久锁存expired、只重臂原剩余时间并raise。没有executing开关或仅置flag后继续执行的handler分支。

这可能留下真实已fsync前缀、partialZIP且没有receipt；exit124必须作为失败，不因已有RESULT或先写receipt单独标PASS。总300+60、CPU/AS/外层390上限完全不变，不执行新科学，也不要求未知硬截止后继续重型保全。旧R1至R4原字保留，R5作者仍仅11 AST/compile，0reader或计时fixture运行。其余十helper与R3 workload-only模式不变。
## V3R6：正常/失败终态同样直接 OS exit

R5 在最后 finally 清除 SIGALRM 后 return/sys.exit，解释器 finalizer 因此不再受原绝对 deadline 约束。R6 仅替换这个结尾：最后 closing.terminal() 守卫后直接 os._exit(0 if final_passed else 1)，不再清除 timer，不再返回给解释器。已到同一 deadline 时守卫和 handler 仍 exit124；成功与普通失败的退出仍分别0/1。先前已 flush/fsync 的正常流、receipt、完整原件保全不变；若硬截止来不及终态，则保留真实前缀并失败。

总 work300+close60、CPU200/240、AS1GiB、outer390、24输入选择、1..5型/4512候选与baseline原词/3760边及所有科学阈值完全不变。其余10 Python helper逐字继承R5。绑定仍v3r1、结果schema仍v3r2，本版由新的source MF精确识别。只做AST/compile和精确源差分，未执行reader、计时fixture、候选或H。R5 frozen原包完全保留；不追认它的最终hard终结能力。
