# Q16 固定 64 词：V2 独立正常链准备协议

状态：PREPARED_NOT_DISPATCHED。只有 JavaScript 源文本的语法编译；协调函数和 retained-result checker 均未调用。没有新 H 请求、context、编译、VM、native 或模型执行。Root 完整审阅并确认连接稳定后才可单次调用入口。

## 1. V1 完整历史与 V2 的独立范围

V1 原准备树 d3e053fb3d6ddd43c877f25954e4691bc72214e0 原字节不改。实际结果完整树 a382f909cdc0c0bc352f8d3f936f76cfa30be880 有59文件，均全文回读匹配。其八个唯一 mutation 中，四 artifact、context、candidate、core_admission 成功；emit 在原 context 总 wall 超过300秒后返回 E_HIA_BUDGET，phase=context。encoding/evaluate 未请求，VM/native/adopt/model均0。V1 不是 UNKNOWN，也不能把H durable job exit0误读为HIA emit成功。所有字段误预期、暂停、Root语义补记、失败和未知CPU/RSS均保留。

V2 是 Root 另行要求准备的独立正常有限观察；不是重启或延长 V1。它复用 V1 已颁发且完整读回的四个 immutable artifact，不重新登记、不更改字节。新 context/candidate及四后续阶段采用新的固定v2 key，一旦执行便只沿这些原身份观察，绝不因为失败重启一个v3。准备完成并不授予本入口自动执行。

Core仍5120B/1f16db92b53c6229d996513abd1d06cfb6b71298f4b80f43811114580aac594e；仅去最终LF所得canonical5119B/a0ba00a6552c48e8c1a47903f359e8765711eb9ac6fa33bcf5fe3fec6fc42f04。原始source artifact、context.baseline_program和candidate import核raw；candidate和diagnostics.input_sha256/core_sha256、proof及native build核canonical。两份原件与对象等价均在context创建前验证，不能再把diagnostics字段误作原始文本摘要。

## 2. 不变的科学对象

原2函数/42source op、checked-shift trap声明、1export、64word、独立literal expected、0warmup/1repetition、objective/core_admission+encoding_check、same-artifact baseline/candidate全部不变。profile使用原服务颁发的compiler/target/backend/lowering/default validation完整id+SHA；四installation SHA仍冻结。已知独立scalar-call verifier仍不支持该checked-shift子集；本任务不添加白名单、不请求或声称全输入lowering_refinement。

如果完整结束，计划2参考batch/128次VM入口、2native batch/128次native入口，0model/adopt。原生两角色使用同一个实际ELF；只验有限正确性和路径可达性，不声称优化加速。encoding_check仍会第二次真实emit/link；必须分别保存两次native_build及成本。它是同实现重导出字节一致性，不是独立机器语义证明。

## 3. 固定请求及入口

REQUEST_SEQUENCE_V2.json为唯一请求模板。四个旧artifact引用已是完整原issued refs；其余$completed_result只能替换为本轮先前已验证completed结果的完整field。六个新mutation：
context → candidate → core verification → emit → encoding verification → evaluate。
稳定前缀pft971240-q16-native64-v2-。预算保持max_candidates1、max_model_tokens0、max_total_wall_ms300000、max_native_wall_ms10000、max_memory_bytes268435456。

RUN_NATIVE64_V2.js只定义runQ16Native64V2(rt)，不自动调用。rt由functions执行环境提供tools/load/store/notify和files字典；不能把服务器artifact内容作为代码执行。Root先核整个freeze/driver SHA，再将六份固定JSON/text作为rt.files交入。函数在任何H调用前核六份文件的bytes/SHA、raw/canonical关系、64个literal与workload逐项相等、所有预算与引用。Git、discovery、源码审阅和其他研究任务都应在此之前结束。

原V1调用没有被此函数使用。store键q16_native64_v2_actual_state在入口必须不存在；存在即拒绝，不能自动清空来重跑。若会话或store中途丢失，也不能据此声称未派发，应按冻结v2 key和服务原durable绑定恢复证据，由Root判断下一次只读观察。每次唯一请求的完整已替换参数在tool invocation前持久到会话store；实际发起标记/计数在rpc内、紧邻调用前登记。会话store是暂存，不冒称独立于环境重置的永久归档，服务器durable job和已冻结Git参数是恢复依据。

## 4. context内只做必要接线

V2不会在新context建立后停下来编写/审阅源码。主循环连续处理六步，必要client只读仅有：
1. context manifest：核raw输入、workload/objective/cost/budget、canonical、compiler/target、installation及Linux x86_64观察；
2. candidate diagnostics：核已知canonical字段、whole_program_checked；
3. emit build receipt：核candidate/context/安装、canonical/shared/codegen、实际object/final SHA、无LLVM/assembler/fallback与未执行状态。

core/encoding的完整checks在typed结果中已包含，下一步前逐一核claim/status、准确subject/context/candidate/native/build/profile/installation/native-selection身份；其单独retained receipt、evidence、assumptions留待链终态后收取。这不是删除验证：服务emit/evaluate照原合同消费相同receipt refs，客户端也先校验typed检查结果。后续完整原件必须字节收齐再完成最终交付。

三个critical JSON每件最多4页，每页≤65536B，合计最多12页/786432B。若页数超限、编码或SHA不合、字段不符，保留已得页与原ref/cursor并停止后续mutation；不删原件、不降低门。全量结果收取的原16MiB/512页预算另见第7节。

## 5. accepted/unknown与终态

使用已颁发tool_catalog的terminal_result合同：同一HIA工具、同一原key/完整参数再次调用，只观察已有durable绑定并由adapter验证原终态domain report，不重启作业。单逻辑操作最多：
- 一次初始调用；
- 若accepted，一次立即同参数reconciliation；
- 如仍accepted/unknown，仅对该原host/job做一次process_wait（≤30秒）；
- 只有原job明确succeeded/exit0/output_complete/output_durable，才做最后一次同参数reconciliation。

任何rejected停止后续mutation，不执行返回的correct_input/refresh_context建议。unknown若无准确原身份或上述单次观察仍不闭合，保留partial并停止，不制造新key。立即reconciliation后若仍pending，host/job/request_digest必须与首次相同。不得将超时、transport异常或缺response填为0执行。禁止cancel/kill/retire、profile切换、外部shell/native替代、自动adopt。

rpc先保存attempted和原参数，再调用；原response一返回立即完整保存，再解析/验收。普通异常保留name/message（4096字符界）和所有已得raw、最后typed response。若进程/工具中断使finally没有返回，之前的IN_FLIGHT_UNKNOWN_UNTIL_RESPONSE标记保留，不能解释成未开始。

这是一层可信客户端协调代码，不是对恶意rt.tools/store/clock调用者的安全沙箱。与数值/程序语义无关的运输附加字段不被写入伪造server原文；所有实际原包装完整保留。

## 6. 同一预算及协调界

服务器context总wall仍300秒，从服务器真实创建时刻计时；native共享10秒和256MiB不变。客户端另从发出context之前起设保守300秒“不得发起下一新操作”的窗口，因此不会延长服务预算。已经发出的原绑定操作即使跨过该客户端窗口，仍可用上述有界只读wait/reconciliation收其终态，不构成加时或新计算授权。若最后evaluate在服务期限内完成、返回在客户端窗口后到达，保留其权威原结果和真实客户端等待时间，不伪造时间。

客户端没有取消一个仍pending工具的Promise来声称工作已终止，也没有race超时后换key。每逻辑操作最多4个工具调用；六mutation与最多12个critical页总计最多72次，另有硬总80次工具调用门。这里只限定调用数和正常30秒wait；单次远程RPC异常延迟不由JavaScript强制终止，原身份/UNKNOWN必须保留。函数不会承诺300秒内网络往返一定完成。连接不稳定时Root不得先开启context再继续静态准备。

每个调用记录客户端wall、attempted/returned；它不是CPU、RSS或H服务费用。两build、两reference、两native完整费用在实际receipt/ledger中另保留；若接口没有whole-child CPU/RSS，仍null。现有外部cost policy仍不完整/null，不补造费用。完成主链仅返回CHAIN_COMPLETED_PENDING_RETAINED_RESULTS_AUDIT，fully_verified_success保持false，绝不以顶层completed代替64样本验收。

## 7. 链终态后的完整收取与检查

主函数不在300秒context内收取大measurements/cost ledger或Git发布。Root/本代理在原身份下随后使用正常hia_read，依每页issued cursor和完整SHA收：
- 所有六阶段原请求、accepted/unknown/typed回执以及原process终态/日志；
- context、candidate、两verification receipts/assumptions/evidence；
- 原build/object/final ELF与encoding rederived object/完整native_build；
- evaluation receipt、measurements、full_cost_ledger；
- 任意失败details_artifact和已完成阶段的原件。

全量只读原始payload≤16MiB、≤512页，单页≤65536B。超限保留已收原件与剩余引用/next_cursor，collection_incomplete，不重跑科学。JSON运输包装与重复引用的存储开销和原始payload字节分列，不能冒称只有payload大小的总I/O。server未提供的损坏stdout/stderr原文不得用hash复原。全量ledger可能含与本request不相干的历史上下文空项，保存原件并作归属核对，发布前由Root选定白名单，不能把未归属成本算本任务或泄露不相关内容。

CHECK_RETAINED_V2.js只定义纯JSON检查函数checkQ16V2Retained(state,plan,workload,data)，也须在context前核SHA/完成审阅；链终态后才用真实已完整收取原件调用。它重新核全部receipt/schema/subject/sha、两build对象一致、实际输入与每角色64条returned/value/mismatch、0warmup1rep、两个VM的资源观察一致、128/128计数与终态。返回有限功能观察通过仍不证明一般机器语义；同时要求另外保全object/ELF完整字节与SHA后再称交付完整。此纯JSON检查不重新执行Core、VM、native或64预言。

## 8. 准备状态与剩余风险

本包仅源文本和语法检查，未运行协调函数或retained checker，没有新的资格套件。V1当前四artifact的完整原字节与已颁发引用可复用；当前服务可达性、预算内完成、direct emit、encoding及64词native结果均仍未实际获得。Root后续决定一次正式V2调用，不因准备完毕自动派发。若安装/接口发生变化，保持真实拒绝，不在运行中修改检查器来“通过”。

现有local环境offline不妨碍以未引用Git对象交接源；不启动本地exec/H探测来重做准备。所有commit/ref由Root处理。
