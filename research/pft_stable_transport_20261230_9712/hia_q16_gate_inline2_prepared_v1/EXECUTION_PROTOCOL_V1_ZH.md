# HIA Q16 完整 gate：恰两例 inline 有限验证协议 V1

## 状态与独立范围

当前仅准备源码、固定字面 workload、请求和 retained checker。没有调用新 hia_artifact/context/candidate/verify/emit/evaluate，没有运行 Core、VM、native 或模型。原 fixed64 V1 过期失败与 V2 成功均保持原件；140 raw-point workload 的 capture 根缺口也保持，不通过拆分它来绕过路径权限。

本协议验证同一未修改 Core 的两个手算输入，属于独立有限资格。即使全部通过，也不能写成140点运行、全输入机器证明、真实模型通过或优化加速。

Core 原字节为22277B / 66a7f83192865b82df680ba29b99af0e3f1356e008eb1ab938cda8ca279a7291；canonical去最终LF为22276B / 064d00e820a4826b6c948a63d5c2ada9569b315e0e606169767ec6a4675c0772。原4函数/21blocks/135source ops、所有半径/域门及resources不改。

## 1. 执行前合同更正，不是运行失败

最初拟用query全−256、centers全+256、R为2^57或2^57−1。静态读原body_word后确认它把2^25左移30得到radius_cap=2^55；该最初提议会在body检查返回3，无法进入距离循环。因此在任何派发前由Root明确改为下列两例，原源不变。

一般合法域的完整距离数学上界仍是≤2^57；这是“距离范围”，不是当前允许输入的“半径范围”。本实验覆盖最大获准半径的闭球边界，不能说已经实际累加至2^57或最大u64值。

## 2. 固定字面输入及独立预言

两例query都是128份raw-F32字C3000000，即每词little-endian 000000c3，精确实数−128。每个中心都为+128，共12×128词。中心先按原规则Q16=2^23，再bias为3·2^23=25165824，其wire u64 LE为0000800100000000。

| 项 | Case A | Case B |
|---|---|---|
| query原始词 | C3000000×128 | 同A |
| 12中心 | 全+128 | 同A |
| 每球R | 2^55=36028797018963968 | 2^55−1=36028797018963967 |
| R的u64 LE | 0000000000008000 | ffffffffffff7f00 |
| 预期Core结果 | 1 | 0 |
| 预期距离坐标次数 | 128 | 12×128=1536 |
| 球次数 | 1 | 12 |

独立手算：query量化值为−2^23，其u32位模式FF800000；u32 wrap加2^24后是2^23，再widen为u64。中心偏置为3·2^23，因此绝对差2^24、每平方2^48。前k项和k·2^48，k<128时均≤2^55−1；第128项为2^55。A等号命中球0，B每球均恰到末项才严格超过R并拒绝。预言没有调用生产量化器、Core、VM、距离函数或旧140重放。

WORKLOAD_INLINE2_V1.json为52562 bytes/characters，SHA ea01d9652495fda0342b2aad82ac799e95573f79aaf61997e29ee9429ac744dc，严格小于65536字符inline上限。它按正常workload.v2给出两个readbuf：query512B、body12384B，每case外部12896B，总25792B；不是共享本机指针或未声明别名。

所有query/body SHA和固定字节pattern在LITERAL_ORACLE_INLINE2_V1.json。只进行了一次字面字符串展开和3个原字节SHA的准备，没有执行数值gate。期望readbuf返回的长度/SHA必须与原输入完全一致。

## 3. 已存在的正常合同

使用同server-issued默认artifact/compiler/target/backend/lowering/validation profiles；安装身份和native-selection身份精确绑定REQUEST_SEQUENCE_INLINE2_V1.json。workload唯一foreign export为q16_distance_gate12x128、extent12384。borrowed参数扩展成4个SysV物理字；Core返回u32，normal wrapper另有ABI状态位，正常观察必须是returned且无mismatch。

不使用scalar-call独立checker来假称它支持checked shift/循环/resources。whole-program verifier负责新Core准入；normal encoding_check重新emit/link一次，保留第二build成本和原件。它不是独立Core→机器语义定理。

当前Core不声明module.exports；正常scalar entrypoints还暴露q16_bounded_magnitude和f32_q16_rne_bits。新工作负载只调用fullgate。driver严格核实际signatures与三个导出名集合，其中只有fullgate具有两个readbuf参数；不假称这两个helper被隐藏。

## 4. 唯一请求顺序与预算

固定新namespace pft971240-q16-gate-inline2-v1。现有old上下文和UNKNOWN均不触碰。

唯一顺序：Core inline artifact、workload inline artifact、context、candidate import、core_admission verify、direct emit/shared、encoding_check verify、evaluate。共8个mutation request，其中两artifact在context时钟之前完成。objective和cost-policy复用已发行原ref；全部原文也入freeze。

预算固定：总context wall300000ms，native合计10000ms，memory268435456B，max_candidates1，max_model_tokens0；没有网络安装、模型、adopt。该预算是此独立实验事前设置，不延长V1或重跑V2。warmup0、repetition1；若完整执行，是4顶层VM+4顶层native，总8，内部128-word量化共1024次。

最大每次正常gate的静态source上界64551ops+6967terminators仍适用。按两个固定路径，A为33476ops+4129terminators，B为64551ops+6967terminators；这些是source展开账本，不等于解释器全部指令、native机器指令或实际wall。保留现有reference每调用10,000,000步/16MiB heap/256call-depth门。native没有VM tick保证，由正常子进程wall/CPU/address-space合同约束。

所有六份输入文字及new driver/checker在context创建前冻结。driver先核完整bytes/SHA，核字面pattern与期望，然后逐步保存实际替换后的参数，才派发。新实际state必须不存在。不得在context时钟开启后等待新的源码审阅或发布。

协调器沿原已实际使用V2 lifecycle：typed completed直接处理；accepted/unknown保存原host/job/request_digest，只按同key/相同参数对账；每operation至多initial、same-key reconciliation、原job wait≤30s、最后同key reconciliation。未知或非确认terminal即停止，不换key。20个operation上界（8mutation+最多12页critical read）按每operation≤4工具调用，绝对工具cap80；critical最多3件×4页，每页65536B，总12页/786432B。80次上界包括read，不能按初始8步误称8次实际RPC。已成功的phase不得重新初始dispatch。

client在第一个context dispatch前采样300s保守截止，只阻止后续新operation；不能打断已经pending的RPC。超过窗口仅收原身份，不能新开context。全部ordinary异常落state，已派发未回复保持unknown。所有各阶段attempted/returned与raw/partial分别保留。

## 5. 实际来源和有限验收

runQ16GateInline2V1只作协调，定义不调用工具。它使用独立state key q16_gate_inline2_v1_actual_state，不可能合法复用原V2状态。8个阶段正常完成后仅标CHAIN_COMPLETED_PENDING_RETAINED_RESULTS_AUDIT，不直接称通过。

必须在retained阶段逐SHA读完：
- context manifest、candidate diagnostics、两proof的receipt/assumptions/evidence；
- 首build及encoding rederivation的完整原receipt、object与ELF；
- evaluation receipt、measurements、完整私有ledger和原terminal观察。

checkQ16GateInline2Retained核原请求/workload的精确SHA，8个阶段完整，Core/input canonical/raw对应正确，原workload/new issued artifact一致，两build的object/image身份相符。四角色每例必须values为[1]/[0]且两个buffers原length/SHA相同。normal measured_calls每角色2、warmup0/repetition1；VM/native所有batch都returned、exit0、termination_confirmed，原planned/completed皆2，没有traps或缺项。

每次VM成功还有独立资源预言：allocation_attempts=allocations=frees=owners_created=owners_dropped=1；peak_bytes1024；live owner/bytes/local-loans/chains均0。A有128次store loan与128次distance loan，B有128与1536，即loans_started=loans_ended分别256/1664。两个external roots及12896bytes不计入Core内部heap。该资源预言来自源中显式borrow/loan.end/drop语义，native不会被假称拥有相同VM步骤账本。

本轮没有触发allocation失败、ABI-null/alias错误、非法query/body或其它F32边界，不把这两个正功能case扩大成这些路径已测。原理论仍依赖正式Core类型/效果/资源准入；后续服务拒绝保留为实际拒绝，不通过改变claims/profile或源来救本轮。

## 6. 完整费用、原件和公开边界

post-retention预算16MiB/512页、最多64artifacts；超过保留尚未读取ref/cursor并停止，不称retained_complete。完整数据未读完时不据aggregate outcome写成功。构建、两VM batch、两native batch、FFI调用时间、snapshot/hash、服务与客户端收取分别列。未观测CPU/RSS写null，不能由静态ops推导。

全局ledger可能含其它历史任务。checker核其完整SHA但只返回私有身份/结构与待归属标志，不把全ledger数组放结果或PUBLIC仓库；实际公开成本另按本context/request精确筛选。原服务artifact及私有store保存原ledger。Root仍独占commit/ref。

本包不消除140数据的capture根缺口；它仅使用正常inline允许范围内、与140不同的恰两例手算对象。没有新增其它case，没有调半径/顺序以匹配观测，没有重跑任何旧模型或旧140 gate。
