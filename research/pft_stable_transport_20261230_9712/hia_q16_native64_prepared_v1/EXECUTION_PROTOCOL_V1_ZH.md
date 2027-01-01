# Q16：现有 HIA direct 路径的 64 词有限观察协议 V1

状态：PREPARED_NOT_SUBMITTED。此包只完成源码、固定输入、接口与费用合同；尚未登记 HIA artifact/context/candidate，未 verify、emit、evaluate，未编译、执行 Core 或 native。Root 全文审阅后才可按下列单次链派发。当前新 64 保持实验与全部旧 UNKNOWN 作业不属于本任务。

## 1. 固定对象

唯一 Core 是已冻结 F32_Q16_RNE_BITS.core.json，5120 B，SHA256 1f16db92b53c6229d996513abd1d06cfb6b71298f4b80f43811114580aac594e；源树 0658e45f9a23b24effab35a5f506d012453b2e40、blob 483fd16ad078c18f2f3fa24b8a484a0e085eb72e。原源逐字保留，无 whitelist、effect、profile、runtime 配置或原生实现修改。

入口 f32_q16_rne_bits(raw:u32)->u32。raw 为 IEEE754 F32 位，不把 NaN 转成 JSON 浮点。有限 |z|≤256 返回 RNE(65536z) 的 u32 二补码；其余返回 0x80000000。合法范围 ±2^24，sentinel 不冲突。±0 的整数输出同为 0。内部 helper 的 m 范围来自 public main 的先行 sanitize，不把内部 helper 当独立全输入入口。

2 函数、2 块、1 export；42 source op、1 call site、41 expanded non-call op、1 expanded call。ret 另列。满足 64/256/4 的数目约束，不满足当前 unsigned scalar-call 独立验证器的 shift opcode 子集。两个 checked shift 类型仍保留 trap effect，数学证明 count 安全不能替代 checker 的准入。

## 2. 本轮实际读取了什么

只调用正常 hia_describe / hia_read：2 describe + 23 read，共 25 个只读调用。tool_catalog 经 7 页、451950 B 完整拼接，SHA256=e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9；所有完整资源正文逐 SHA 复核。READONLY_OBSERVATIONS_V1.json 保留这些原工具响应。没有调用 artifact/context/candidate/verify/emit/evaluate。

返回 manifest 的原身份为 a-6a52baa79b384478a0a4db9c9b1d823d / e9525cc95adda2b6a3600f56c1f710dad75708733dfd114104622cf754a68e53。其 catalog/profile 与历史相同。本轮是正常读取返回，响应不提供 fresh-observation 时间证明，不把相同不可变 ID 说成新部署。工具公开 schema 无 observation_key 字段，因此没有添加该字段。

另直接读取 scalar_call_validation 资源（0bc0d4d6…）：其中 scope.operations 明确不含两种 checked shift，且 checker.source_identity.hia_safe_core.py=fbe0eaaf… 与此前固定 Git 源逐 SHA 相同。这是服务所发声明与实际已读 checker 源的对应；不靠一般 backend opcode表推测证明能力。

所返回 backend 为 hepta.hia.program.direct-linux-x86_64.v1，列出 int.shl.checked/int.shr.checked、call，external ABI 为整数/bool scalar；manifest 的 selected_profile_permits_target_execution=true。这只是当前返回的能力合同，下一实际请求仍受服务原准入与安装身份复核，不能把 describe 当运行授权。

## 3. 正常有限路径与独立证明边界

服务实际发布的 examples 资源 0e473d21… 给出的 objective 正是 core_admission + encoding_check、allow_unchanged=true、artifact_bytes。objective schema 允许此组合；普通 direct backend 不是 scalar-call-loaded-execution-v1。

采用同一个已准入 Core 与同一个 retained native artifact 作为 baseline/candidate。执行路径为：
四份 UTF8 artifact → 一个 context → 一个 Core import → core_admission → canonical shared emit → encoding_check → evaluate。

encoding_check 是同实现重发射并重新链接后比较完整 object/final image；它增加一次真实构建成本，不能称整个链只有一次构建。它不提供独立机器语义证明。默认 evaluate 在两次独立参考子进程和两次独立 native 子进程中按冻结 workload 对照。相同 baseline/candidate 的观察不能单独证明人类规格，所以每词还冻结独立手算 expected。

本协议不请求 lowering_refinement，也不宣称已有该证明。这是公开合同已提供的有限观察任务；不是先有一个必须 formal-refinement 的任务再删除要求。若原服务实际安装要求更强声明、选择 checked scalar execution、或拒绝 checked shift，必须保留拒绝并停止，不修改 objective、安装选择或 checker，不经其他 shell 路径绕过该拒绝。所有未来使用仍要分别满足其执行/发布合同。

固定 Hepta 2c9b23acfc4d25293797acc22221b1cf0e3e443c 的 targeted source 支持该区分：hia_agent_service._examples、_hia_context、_required_claims、_hia_evaluate；hia_agent_runner 的 reference 与 native 分支；hia_program_native 对 checked shift 的 count check。SOURCE_READING_COVERAGE_V1.json 列出精确 blob、SHA 和已读范围。该 Git checkout 不是已证明等于 live worker 的完整源闭包；真正执行绑定 manifest 的 installation 四身份与实际 receipts。不得用 Git 代码解释覆盖服务的拒绝。

## 4. 固定 64 词

WORKLOAD_BOUNDARY64_V1.json 是唯一 workload，64 cases、warmup_iterations=0、repetitions=1。LITERAL_ORACLE_BOUNDARY64_V1.json 列出精确 raw/expected hex；JSON u32 数值均可精确表示。每个非负 word 后紧接符号位对应 word，固定顺序，不根据结果换样本。

52 合法（18 零、34 非零）和 12 sentinel（4 有限越域、2 Inf、6 NaN）。覆盖 ±0、数种 subnormal、min normal、半格邻点、0.5/1.5/2.5/3.5 ties-even、1 的相邻 F32、±256 邻点、Inf/NaN。预言为手算字面值并经另一代理独立数学复核；没有通过执行生产 helper 生成 expected。

若全部完成，计划 128 次 VM 入口调用（两角色各64），128 次 native 入口调用（两角色各64），共256。无 warmup。每入口中内部 helper 调用仍发生，其费用含在该调用，不另称额外 public workload。任一 unexpected trap 或 sentinel/数值不符均失败。64 不是全部 2^32 词，也不是 9728 个真实旧锚点。没有读取旧锚点数组。现 workload schema 每份最多512词，9728词不能偷塞进同一 workload。

## 5. 精确请求与身份流

REQUEST_SEQUENCE_V1.json 冻结 10 个 mutation 请求、稳定 key 与所有静态参数。$file_utf8 与 $completed_result 是准备格式，不是可直接提交的 H 参数。Root 只能替换为固定文件全文及先前原 response 的完整 issued field；不得填写假 ID、零摘要、旧 example 引用或猜测 URI。每条完全替换后的请求原文须在派发前保存。

四 artifact 先于 context，以免网络预处理消耗运行 context 的时间。Core artifact 必须5120 B及原 SHA；另三份与 source freeze 对齐。context.baseline_program 绑定原 Core artifact，服务将重新准入其字节。context manifest 必须核原 installation、compiler/target、workload/objective/cost、预算及 baseline canonical Core hash。

candidate diagnostics 的 input_sha256 应为原源 SHA，canonical Core SHA 应为 context baseline。原文本 hash 与 canonical hash分开，不能因格式化不同误绑。core verification 只准入这一 candidate/context。emit 固定 canonical、shared、hia-direct、原 backend/lowering profile，不传 machine plan；不调用外部编译器替换。encoding receipt 必须绑定同 native/object/final build。evaluate 两 artifact refs 必须逐字段相同，并消费原 core+encoding receipts。

成功需要完整 terminal + report_complete + planned_workload_complete，outcome=unchanged、adopted=false；并完整检查两 VM/两 native 的64词、return/value、无 mismatch、每角色64 measured_calls、0warmup/1repetition、对象/Workload/安装身份。仅顶层 status=completed 不足以成功。结果不能表示优化加速，artifact_bytes 相同是此设计的预期。

## 6. 预算与真实成本口径

固定 context：max_candidates=1，max_model_tokens=0，max_total_wall_ms=300000，max_native_wall_ms=10000，max_memory_bytes=268435456。总 wall 从 context 创建开始，native 预算由原服务共享 reservation 管理。未新增用户可指定 CPU/affinity 字段；原 runner 自行按剩余 timeout 派生每 child CPU limit。不能把10秒 native wall 写成整个流程的10秒CPU承诺。

两参考子进程、两 native 子进程；两阶段构建（emit 与 encoding rederivation）及服务重新准入、hash、link、source checks、上下文存储等均计入实际成本，不能只报128个FFI调用计时。HIA cost ledger 的 native_child_wall_ns、reference_wall_ns、request wall 与 FFI elapsed分别保留。后者包含 ctypes 调用开销，不是纯汇编时钟。默认合同没有完整 wait4 CPU/RSS 字段；若未返回，记 null，不自行推断零。

cost policy 的 model_tokens/model_wall_ns/discovery_wall_ns 均 null、external_costs_complete=false、expected_invocations=0。准备、只读 discovery、Git 传输、代理时间、H 监督及未归属工具成本不能冒充已完整计入。服务 ledger 可能含 context=null 的其他只读前缀及10000条截断上限；必须保留 entries_truncated，并区分本请求 key 对应项与未归属总数。记录全部失败、慢结果、未知成本，无净收益/摊销宣称。

源/输入加起来不足64KiB单artifact门，各自精确上界由freeze给出。实际 image/object/proof/measurements 在服务中持久化；收取使用65536 B以内页及 issued cursor，整件SHA后才叫完整。客户端本轮收取总预算16MiB、最多512页，超限保留已有页、server引用与collection_incomplete，不删除原件、不复跑科学。此收取上限不是服务全部输出大小已证明低于16MiB的断言；若服务结果更大，应将剩余只读留存交Root另处理。

## 7. 终态、UNKNOWN 与原件

10个key固定为 pft971240-q16-native64-v1-*。accepted/unknown 必须保存 host/job/request digest、完整原请求和原 response，仅沿原身份正常 status/read/wait；按工具 transport 合同再次提交相同 HIA请求只能用于观察原绑定，不换 key 重启。不自动延长 context/native预算、改 word表、变实现、或开替代任务。旧任务 UNKNOWN 完全不动。

需收取原 artifact/context/candidate diagnostics、Core receipt及assumptions/evidence、build receipt/object/final ELF、encoding receipt/evidence/rederived identities、evaluate receipt/measurements/full cost ledger、每次普通失败或partial结果及全部工具原 responses。没有自动 adopt、slot切换、rollback、lease或发布服务动作。

默认 native runner 的公开结果保留解析 report 与 stdout/stderr hashes，不保证返回 stderr 原文及所有损坏 stdout 字节。若这些原文未在现有服务器 custody 可获取，必须如实标为原件未提供，不能靠hash恢复正文，不能宣称全日志留存或改运行器。完整解析 observations 是本样本验收所需证据。

## 8. 可接受结论及剩余缺口

最多可得：该精确 Core 经正常准入与同实现编码检查；同一实际ELF在固定64word的两次参考/两次native角色观察均匹配独立字面规格，且原服务终态/限额可核。source math解释全raw算法，但本运行不证明所有输入、dirty upper argument/完整RAX、全部ABI保存状态或机器所有路径。

unsigned scalar-call 独立 checker 的 checked shift 支持仍待真正扩展源语义、x86 SHR/SHL count mask及flags语义、trap路径和各证明义务；不能仅加白名单。此次 finite路线不需要修改它。普通机器执行、模型前向、训练、实际Cell gate调用/9728锚点、推断加速、去中心化通信和新64泛化均不在本结果中。
