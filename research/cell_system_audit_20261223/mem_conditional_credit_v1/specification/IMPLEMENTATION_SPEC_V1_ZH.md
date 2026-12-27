# MEM–LEARN 最小真实接线规格 V1（设计，未实现）
## 0. 冻结依据
生产源码固定 PR8792 head `ae3eabdeea4cd5cb2df8d5667d0cbff3ff7c4862`。本文只有源码读取与设计写入，0 新资格/模型/正式数据读取。
S1–S18 的准确路径、Git blob 与 HIA 原件 SHA 见同目录 SOURCE_PINS_V1.json；“新增”名称是建议 API。
第一片范围：真实选定参数→受限 direct write→已提交 first/latest→实际 READ→迟到条件信用→数值候选。
不把原 MEM/220+6 trace 资格自动继承为组合资格；不实现祖先梯度、任意 writer、自动采用或净任务收益。

## 1. 已有可执行 API
| 来源 | 已有字段/调用 | 缺少的部分 |
|---|---|---|
| S1 cell_mem.rs | CellMemStepInputV1 含完整 scope/definition/frontier/epoch/revision/checkpoint/op/sequence/Write 值 | 参数来源、灵敏度、loss use |
| S2 cell_mem_native.rs | run_cell_mem 消费一次 admission，验证完整实际返回，H/W/R 调用为 2/(5 首写、4 后写)/4 | 写入器不是该核的一部分 |
| S3 cell_mem_journal.rs | prepare_mem→admit_mem→run_cell_mem→seal_mem_result→commit_mem_readback | 信用材料与提交状态的关系 |
| S4 cell_mem_result.rs | HPTAMR01 含原 input/Commit/CJ04 header，≤16KiB，exact duplicate 不重派发 | 不能静默增字段/改变原 schema |
| S5 cell_mem_export.rs | witnessed_mem_checkpoint 验 receipt.after==当前 checkpoint、无 pending、原 witness | 历史 READ 对 origin 的持久引用 |
| S6/S7 intelligence_mem_{cell,readback}.rs | managed worker 原件冷提交；scorer 得 AgentdCommittedMemFeaturesV1::checkpoint() | scorer 无事后信用日志 API |
| S8 cell_parameter_reader.rs | AgentdCellParameterReaderV1::load/head_bytes/bundle/require_current | 受限 writer 的明确数学定义 |
| S9/S10 worker-host artifact/parameter reader | LoadedSequenceHeadV1 从 owner 原字节解码，原 owner/clock 保留 | 新 profile 的标量消费适配 |
S1 的 generations[2] 是寄存器 ABI generation；writer_epoch 是 owner epoch，不能改称学习参数版本。
S11 SequenceCellHeadV3.parameters 私有；需一个 crate-private bias getter。Agentd 不反向依赖 worker-host。
S12 EligibilityTraceSampleV1 只从 Sparse checkpoint 构造；不能造假 Sparse checkpoint 转接 MEM trace。

## 2. 最小数值合同
新 profile 建议 `mem.direct-bias-quarter.q24.v1`：实际读取所选 head 的 bias θ，Q=2^24，|θ|≤Q 且 θ∈4Z。
新增独立小 HIA forward 核实际计算 m=θ/4；无舍入/饱和，m∈[-Q/4,Q/4]。宿主从原参数 owner 取 θ，不能接受调用者裸 θ。
该核不是原 SequenceReader forward；非法域/格式须在任何 output store 前拒绝，原两库不改。
新 profile composition 绑定完整参数 bundle/head、bias 坐标、参数 scope、MEM scope、数学/量化域及三核身份；旧 composition/schema 不改义。
参数与MEM scope 的 agent/run/principal 必须来自实际 owner/宿主并相同，cell_id 可不同且关系由固定 profile 声明。
writer 用原 require_current/clock/deadline 校验取值；冻结后引用原参数，不把后来的 CURRENT 当原参数，也不声称跨 owner 原子取样。
连续扩展 m_real=θ_real/4 的条件灵敏度为 1/4；合法格点变化精确满足 Δm=Δθ/4，不声称整数映射处处存在这个普通导数。
每个写入来源新建 trace context，从实际零 genesis 做真实 BIRTH(1)→ADVANCE(b=Q/4)，取得实际 E=Q/4。
对应原方程 x'=3x/4+bθ+u 的子域是固定 x=0、u=0、一次推进；本 profile 的真实写入 m 恰为 x'。
仅使用八槽 ABI 的一槽零出生链；每个材料的局部 version=1 由完整参数/写入身份区分，不称八版本递归 writer。
原核只算 eligibility，没有 forward；扩展持续 x 时必须另外绑定真实 forward/初态/外生输入/schedule。
冻结实际 576B trace state 及 BIRTH/ADVANCE 的完整输入、status、输出。MEM HOLD 时不再 ADVANCE 它。
q=.75 属于声明动态状态；MEM HOLD 保持写入值，不能借 q 淘汰仍被 READ 引用的写时信用。

## 3. 新增封闭类型与材料
MemWriteOriginV1：profile、完整原参数 selection/bundle/receipt 身份、实际 head 字节原件、bias 坐标/θ/m、完整 MEM input。
再含三核 SHA、实际 trace context/两次完整 832B input/output/status、真实 576B state、原 clock/deadline、attempt 与费用原件。
MemOriginBindingV1：CJ04 header/table、确切 MEM receipt/after、first/latest→origin；origin 必须可解出数值与完整原返回，不能只有 ID。
首写绑定 first/latest；后写只换 latest；Hold 不变；Reset 清空当前引用，但不删既有 READ 的原 origin。
MemReadUseV1：在实际已提交 Hold/READ 后捕获 witnessed checkpoint、选定 slot、present/value、origin、use_id、consumer/context/期限/loss 规格。
第一片每个 use 只选一个 present slot；不无条件把同一来源作为两次 loss 计入。
MemOutcomeV1：原允许的独立 outcome 来源/时序、use_id/loss_id、y，|y|≤Q/4；不接受无来源的任意 g。
MemConditionalCreditV1：完整 use/outcome、实际 trace READ input/status/output、signed credit、费用；仅校验路径可构造。
MemCreditCandidateV1：原 parent bundle/head、已消费 loss 集合、实际累计信用、固定 η/投影、真实候选 head bytes；authority=DENY_ALL。
head 原件沿用≤64KiB；新信用记录/envelope 拟硬限32KiB，变长字段与编码长度先检查再 clone。超界拒绝，不以条数替代字节预算。
head 单独有界 immutable 保存；只存 digest 而丢原件时必须拒绝恢复。
第一版可固定≤8个未释放 origin、每 origin≤8个未结 use、每 scope 一个信用 pending；这是新 profile 容量，不改 CJ04 分区并发。
新预算预留实际 forward/trace/MEM 调用、原件、信用与候选空间；容量不足先拒绝，不能按年龄删除仍有引用的 origin。

## 4. CJ04 不升级：独立 profile 与恢复
MemCreditOwnerV1 独占原 CellOwnerJournalV1 与独立 LockedFile/witness 信用日志；不暴露绕过 origin 映射的 MEM 可写句柄。
新日志显式新 magic/schema（建议 HPTAMC01），绑定 profile/header/table/三核；原 CJ03/CJ04/tag5/HPTAMR01 均不变。
这是两个日志的可恢复协议，不是单个 CJ04 原子提交。旧 CJ04 仍合法，但不因此具有信用保证。
首次 attach 只接受空 MEM、无 pending；冷 reopen 验原 header/definition/frontier/epoch 与已知 CJ04 前沿。
旧 opener 绕开 wrapper 写入、未知 anchor 推进或不同定义均 fail closed；不得从当前两个值猜来源。首片不开放绕过日志的 Sparse 写 passthrough。
顺序：预算/参数校验→信用 Intent fsync→真实 forward、trace BIRTH/ADVANCE→完整 OriginReady fsync→原 MEM prepare/admit→实际 MEM→seal 原 HPTAMR01。
再 create-only 保存 HPTAMR01+OriginReady+原 input 的 envelope，file+目录同步→commit_mem_readback→信用 Bind 原 receipt/after→暴露 credited state。
forward/trace BEGIN/RETURN 必须在 MEM admit 前真正持久化；不是只存“以后可重算”的意图。
任意原生返回失败保留 attempt/原帧/pending；不以预期输出代替真实返回，不形成 credited state。
MEM 已 commit 而信用 Bind 未写：冷进程只用已 fsync envelope，经 checked_mem_result_input/commit_mem_readback exact duplicate 完成 Bind，0 新 native。
native 完成至 envelope fsync 前丢失材料仍 unresolved/UNKNOWN，不能自动重派发或宣称消除了该窗口。
重开核两个日志/witness；损坏、未知版本、跨 scope/op/table、异库/异参数/错 trace 全部拒绝。
旧 duplicate 在同分区新 pending 时只返回旧 receipt；当前 state/pending/witness 与新信用流程逐字不变。
实际 READ 时验证 current checkpoint/witness 并持久化 use；迟到信用按历史 use 结算，不要求当时全局 anchor 永远不推进。
overwrite/Reset 后旧 use 继续持有 origin；所有依赖已结/明确放弃并持久化后才释放容量，原参数 artifact 也按此依赖保留。

## 5. READ 后的真实数值消费
固定 L=((m−y)/Q)^2，以实际 READ 值和合法后到 y 算 g=2(m−y)，故 |g|≤Q。
对该 origin 的冻结 trace state 发实际 ABI READ(b=0,g)，校验完整返回/state 不变；取实际 active 坐标 credit。
该子域 E=Q/4 精确，返回 RNE(g/4)，信用误差≤1/(2Q)；不把一般5/(2Q)上界称为这里必达的误差。
持久消费键=(完整 scope,use_id,loss_id,原参数身份)；exact duplicate 返回原 credit/candidate，0 新 trace f0、0 重复累加；同键异 outcome 拒绝。
BEGIN/实际返回先留存，再一次追加“已消费+累计值”；冷恢复只用已存原返回；缺材料 pending/UNKNOWN，不重新 READ 掩盖未知调用。
消费者以 checked i128 累加实际 credit；固定 0≤η≤Q 后算 θ'=grid4_clip(θ−RNE(η·credit/Q))，生成实际新 head bytes，仅改 bias。
不同 parent 信用不混加，不转送已推进 CURRENT；祖先/后代信用另需采用映射 Jacobian 和额外直接项。
候选不是 CURRENT；采用仍需原参数 owner 的提议/验证/独立效用门。首片到真实数值候选及原 decoder 可解码，不私自改变参数 owner。
不伪造 EligibilityTraceSampleV1/Sparse；新增 typed consumer，避免给旧 Sparse 统计入口开任意 trace 构造口。
一般 scorer 输出不自动成为此 L 的梯度；首片是明确 delayed squared-loss consumer，原 policy/scorer/evaluator 合同不变。

## 6. 最少文件面
| 准确 crate/research 相对路径 | 必要改动 |
|---|---|
| research/cell_system_audit_20261223/mem_conditional_credit_v1/hia/（新） | 小 forward 源生成器、声明 ABI/数值域；先文本冻结，不能提前构建/执行 |
| hepta-neuron/src/cell_version_trace.rs（新） | safe port 与原832/576 ABI完整校验；宿主显式装载，core 不引 unsafe |
| hepta-neuron/src/cell_mem_credit.rs（新） | 封闭类型/数值域及新 forward host port |
| hepta-neuron/src/cell_mem_credit_owner.rs、cell_mem_credit_codec.rs（新） | 伴随日志、预留、恢复/幂等 |
| hepta-neuron/src/lib.rs | 最少模块/导出；旧 MEM 状态/codec/result 不改 |
| hepta-infer-worker-host/src/mem_direct_parameter_v1.rs（新） | 持有真实参数 reader、head decoder；消费实际 forward/trace/READ，生成候选 |
| hepta-infer-worker-host/src/model_worker_sequence_v3.rs | crate-private bias getter |
| hepta-infer-worker-host/src/sequence_reader_artifact_v1.rs | 受检 replace-bias 编码 helper，保留其它字段，重 decode 验证 |
| hepta-infer-worker-host/examples/mem_conditional_credit.rs（新） | 三核+真实参数+原 owner 的纵向出口 |
各新模块保持≤500行；扩大旧 schema/opcode 已超出此片，需另列版本。
首片不替换 Agentd 默认 stage；下一片才加 intelligence_mem_credit.rs，在 managed 原窗口消费已 seal use。
AgentdMemReadbackStageV1 独占 journal、completion 私有；不能把现有 scorer trait 描述为已允许写信用日志。

## 7. ABI 与可信宿主边界
MEM 库 SHA256=22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8；f0→u32，source/command各68B，成功status/output=88。
trace 库 SHA256=160c7044eadcf84925ee2488e5bfd1042c8e76558ddfb5d340e07f60ce1a9668；f0→u32，input/output832B、workspace0、state576B。
新 forward 拟 f0(read,mut,mut)→u32，input/output各128B、workspace0；成功128，失败非成功 status 且 output/guard 原字节不变。
拟 input 十六个64位小端 word：magic HPMDWI01、version1、signed θ、reserved0、context[4]、binding[4]、reserved[4]。
拟 output 回显除 word0=HPMDWO01、word3=signed m 外的全部字段；校验完整长度、magic/version、reserved、非零 context/binding、|θ|≤Q、θ%4=0后才 store。
宿主重建 context/binding 的实际参数/原 operation 含义；核的非零与回显不是来源认证。新 ABI 仍需完整源静审/实际构建资格，不借旧核通过结论。
三核 ABI 分开；不套编译器 packed-u64 合同，不把 trace output 直接当 input。
旧研究 wire.encode 的 artificial context 不能当生产 provenance；新适配器绑定实际 profile/scope/op/参数/state。
新 transport 在 dispatch 前留 attempt，之后留 bounded 原 status/buffers/guard；无 reply 是 UNKNOWN，不能用成功数覆盖尝试数。
S15 原 mem_pair_journal/native_port.rs 在成功验证后才计 calls；可复用真实 bridge 思路，不能原样声称满足新失败计费。
hash/host provenance 不等于硬件证明；可信 host、独立 witness、原参数 owner/clock 条件保留。
29,232B 是 trace ELF 增量栈，不是总 RSS；宿主、冷恢复、材料保存、各核时间/RSS/未知都计入新出口。

## 8. 实施后的实际出口与完成标准（当前0执行）
复用 S13 mem_pair_journal.rs 的分进程原件模式和 mem_pair_native.py；新 worker-host example 把参数 owner 与三核接入同一条真实链。
produce：真实 owner 两份不同合法 bias→实际 forward 两个 m→两次 W；first 留旧 m/latest 为新 m，原参数、trace、MEM 完整返回逐项对应。
cold-read：退出后只用已存 material 冷恢复提交，再实际 H/READ；选择 first/latest 的值、origin、参数必须匹配，不从进程缓存补来源。
delayed-credit：后续 W/Reset 后交旧 ReadUse 的合法 outcome；真实 trace READ 信用改变原 parent 的候选 bias，而 current MEM/CURRENT 不变。
cold-duplicate：重开重复同 loss，候选/累计值相同、0 新 native；同键改 y、同值换 origin、异参数/异库/跨 scope 拒绝。
断点仅覆盖真实窗口：Intent、OriginReady、MEM结果fsync、MEM commit、Credit Bind、READ结果fsync、consume-commit；有原件可冷完结、缺原件保 pending。
坏 forward θ/域、坏 trace E、坏 MEM 返回、错 slot/参数在重新编码绑定后仍要抵达数学/owner 校验，零 credited commit，不能只测 hash 不同。
容量满在第一 native 前拒绝；多次 HOLD 不降低冻结 E；valid zero、first/latest 后写与 Reset/旧 use 的依赖必须覆盖。
S14 cell_mem_result_tests.rs 已有 exact-capacity、old-duplicate/new-pending、witness-reject 结构，可补新 wrapper 相关回归；不重跑旧220+6来冒充组合验收。
第一次 W 的计划 native数为新forward1+trace2+MEM5=8，后写为7；H为MEM2，迟到信用为trace READ1；每个实际失败/unknown另记原件，不只报成功数。
按新源码冻结后的必要定向出口→受影响 crate 门→scoped fix/fmt；不改正式 HAR/V4 方法、参数、预算，不增加长时占位实验。
完成定义：真实参数、实际写值/灵敏度、已提交 READ、独立后到 outcome、原生 credit、真实候选字节和冷恢复/幂等连成一条可核对因果链。
此片不证明一般 recurrent gradient、八版本持续 writer、自动采用、策略信用、RSI 或同信息全成本下净收益。
