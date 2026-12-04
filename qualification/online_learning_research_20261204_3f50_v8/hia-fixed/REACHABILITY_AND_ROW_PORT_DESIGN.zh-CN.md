# HIA 固定实现可达性与真实 CellHead 行端口的最小设计

## 1. 本次可交付的结论

同一 HIA 安装快照的 selfhost guide、support、lowering profile 和旧 Core proof evidence 已完整取得并重算正文 SHA。由 support 能精确指出应读哪份实现；仍没有该版本实现正文的已观察安装根、仓库位置或 source artifact URI。因此本轮能完成**发行接口分域、真实 Rust caller 和可实施补丁位置**，不能把编译器、slot 并发恢复或 signed native refinement 写成已经通过。[D1–D4,G1]

目前最小实际接线位置仍是 `CellHeadV1::evaluate` 的逐行数值体，且已经找到它的真实 `FrozenCellActionHeadV1::execute` 和 batch owner caller。这里有两项必须保留的语义：每行范围失败立即停止后续行；新外部执行的未知终态不能变成普通算术错误。现 Rust head 是同步纯计算，没有外部未知结果，不能据此反称它存在运行漏洞。[R1–R3]

本报告是源/文档审查和补丁设计。没有编辑生产、构造 live provider、生成新 Core、编译、emit、invoke、运行 Rust/原测试/模型。旧 candidate emit `1a23fc0978a-e37d-81db` 与 Core 文档读取 `1a2423bcaef-e37d-ad69` 都保持 UNKNOWN；后者只留同一精确请求的再次观察，没有换请求规避未知作业。

## 2. 新正文身份及证据范围

| 正文 | 完整字节 | SHA256 | 本次保证 |
|---|---:|---|---|
| SELF_HOSTING_GUIDE.md | 33,427 | dfd8a17190f3c134050030f5f90a425373d94ecd454894c77f88025fdaa174ae | 三页正文完整拼接和阅读 |
| SELF_HOSTING_SUPPORT.json | 31,336 | 69202c3ecc52b0783cd3a73335c91d13adb50f1880390193e5278322c0e472ea | 全 JSON 身份与声明字段读取；源清单只作 metadata |
| LOWERING_PROFILE.json | 582 | d13a846da4b85467a82d2bae42d57bc452f9bc0c468aa945d2f4443cb7a50f29 | 完整规则声明 |
| ORIGINAL_PROOF_EVIDENCE.json | 3,224 | 9abb1e5a8f995ede0bce30edcc41f2f7514c17a695022b6cac8b04c809fa4be7 | 旧 whole-program Core admission 的原证据范围 |

这些对象来自原 server-issued artifact refs，所有分页请求、初次受理及同请求完成响应保留本目录。它们均属于 catalog `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`、backend `929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe`、worker `7f767953145e722f4cf62cbb4e3617fa2f9b388f3940ad926b5bb9a7309ae642`。本次没有取得新的 B0/B1/B2/B3 实际 native run receipts。

新 lowering 声明按固定 stack slots、scratch registers、源 block 顺序与显式 control transfers 工作；profitability passes 列表为空，selection authority 只处理语义实现。它没有承诺自动发现 Cell fusion 或把图调度优化成训练加速。[D3]

## 3. 三种 profile 不能互相代用

| profile | 可见数据/控制边界 | 对当前 Q24 的限制 |
|---|---|---|
| 原 direct Agent backend | 所选 external scalar ABI；Core 内部可有 buffer/borrow/owner/chain | 内部聚合值不自动成为跨 Rust/Cell 的借用 ABI；`self_hosted=false` 只属于此 profile |
| 原 independent SafeCore/Agent scalar 证明 | 特定 unsigned、结构/算子/参数限制；Agent 投影又窄于 raw borrowed profile | 旧 signed、多函数、65 参数 row64 不在现声明的适用集合 |
| 新 selfhost-core-linux-x86_64-v9 | 独立 compiler subset、borrowed 三 buffer successor entry、自己的容量与信任条件 | 不接受 signed；每函数/边/调用至多 16 参数；旧 row64 不能只改标签进入 |

v9 输入 header 固定为 HIA assembly 的 program.v8 selfhost，函数/块/SSA 名受限。支持 unsigned u8/u32/u64/usize、bool 和 borrowed readbuf/mutbuf；f0 固定 `(readbuf,mutbuf,mutbuf)→u32`，SysV 展开为三组 pointer/length。host 必须提供 live/disjoint allocations，source 不可并发改变；这些不是一般上传任意指针执行接口。[D1,D2]

v9 文档补了 unsigned checked multiply/divide/remainder/negate。unsigned negation 仅零返回，不能用它替代有符号负数。checked 错误先于后续效果 trap，早先 store 仍可见；任意程序没有事务回滚。编译器对 invalid/unsupported/capacity error 不改 output 是该编译协议的特定保证，不应扩成所有 HIA 函数效果原子性。

直接调用须完整签名匹配，非自调用图无环；特定尾自调用允许同 frame 跳回，普通 loops 和尾自调用仍可能不终止。它既不是“不支持循环”的语言，也不是内建有界 Circuit 调度器。函数/块/SSA/指令/relocation 和 source/output/workspace 均有硬结构限额；运行阶段 CPU/wall/address-space/stack guards 与 all-input termination proof 是两回事。

文档称 successor compiler 的 scanner/parser/verifier/emitter/relocation writer 由 selfhost.hiaasm 实现，Python loader 只负责加载。这里没有其正文与本次实际固定点 receipts，不能独立核完该实现。support 自身明确 whole HIA self-hosted=false、compiler correctness not formally proved、support declaration not execution evidence、native not security sandboxed。这是正面受限实现声明的边界，不是否认它存在。[D1,D2]

## 4. 源码正文缺口已精确到固定路径和哈希

关键缺件列表与完整 SHA 在 EXACT_IMPLEMENTATION_BODY_GAPS.json。包括：

| 固定相对路径 | 当前缺的实际证明 |
|---|---|
| examples/hia_bootstrap/selfhost.hiaasm | v9 parser/type+CFG checker/emitter/relocation 的正文 |
| hepta/hia_core.py、hia_program.py、hia_opcodes.py | signed arithmetic、shift/bit semantics、完整 admission 具体实现 |
| hepta/hia_agent_service.py、hia_agent_store.py | 真实 provider 安装者、slot epoch/lease、持久采用和恢复 |
| hepta/hia_agent_exec.py、hia_agent_worker.py | invoke 生命周期、结果分类、取消/子进程退出/UNKNOWN 处理 |
| hepta/hia_native_byte_abi.py | scalar/byte ABI wrapper、实际内存与错误映射 |
| hepta/hia_safe_core.py、hia_safe_core_elf.py、hia_safe_core_x64.py | 所声明 independent refinement 的实际覆盖和可信基 |

support 给这些路径的 SHA，但没有安装根或正文 artifact URI。原 proof evidence 只有既有 canonical Core/installed checker 绑定，没有提供源正文替代物。已观察工作区与固定私有 repo 中没有这些正文；这不证明所有机器上都不存在。下一次恢复必须从真实发行方/已观察位置取得同 SHA 的实体，不能按路径猜 host、把任意新版同名实现拼来，或从 hash 派生未经发行的 hia URI。[G1]

## 5. 已核真实 Rust caller 与数值合同

本次四件原源都来自固定 `113391e5bb2a6e11f70c9f3fd8f470ab622f3acc`，逐 bytes/SHA/Git blob 对照原完整索引与 actual readback。目录为 source-113391；完整范围见 SOURCE_READ_SCOPE.json。

| 原源 | Git blob | 阅读内容 |
|---|---|---|
| cell_head.rs | 262a6c05683efccb30f416cda614493c39a5bec8 | 完整定义、参数校验、evaluate、digest |
| cell_action_head.rs | 48e4dd5d265799514f03e46f862d3157a77f2221 | 完整 binding/request/owner/attempt/error |
| cell_action_head_batch.rs | 4e1fe9743e397746911eba636ac5d249665729ea | 完整 compatible group/load/one-encode/execute |
| cell_head_tests.rs | a2b43bd976247aed846924d00aab0d5090d033d1 | 三个原测试完整定义，未运行 |

新 cell_head.rs 相对前次 8456 原件只增加四行 partition module 声明/导出，移去恰四行后全文等于旧 body，evaluate 没有变化。不能借此声称全部 113391 与 8456 相同。[R1]

原 evaluate 严格先检查 encoder digest、generation、membership、width，然后按 action rows→value→uncertainty 的顺序计算：

\[
Q=2^{24},\quad M=8Q,\quad N_r=b_r Q+\sum_{i=0}^{d-1}x_iw_{ri},\quad s_r=\operatorname{trunc}_0(N_r/Q).
\]

当前用 i128 checked arithmetic。每行立即 i64 转换和 ±M 范围检查；错误后不再算下一行。通过的分数留在私有 Vec。所有行通过后检查 uncertainty 非负，按原严格大于阈值计算 abstain，最后做完整 action digest。这里不是每乘积截断，不是饱和输出，也不对 action argmax 或外部行为授权。[R1]

真实单 owner 执行顺序是 request.digest_for → SharedEncoderRequest → `encode_for_cells` →保存 genuine feature evidence → `artifact.head().evaluate(&batch)`，最后保存 attempt，authority 仍为 DENY_ALL。批量 owner 先核所有 artifact/spec/兼容性、唯一 Cell IDs 与产品预算，只 encode 一次，然后每 head 记录独立 outcome；一个 head 数学拒绝不被改写为整组已采用或外部动作。[R2,R3]

旧 spec 的 input recipe 是 witnessed sparse activation。后来 A/D numerical profile 的不同 authority、receipt 和 cold replay 不在这四份旧 caller 文件中；不能把旧 `for_head` 绑定 retag 成新 numerical family。HIA 行内核只能保持相同数学函数，不能补出 source、target、训练来源或 model-update 许可。

## 6. 最小补丁切片：沿现调用点落下，而非新 facade

以下是设计，尚未改源。建议分两个自然阶段。

**阶段 A：原实际 caller 的私有行计算抽取。** 在 cell_head.rs 内将现 row i128 循环抽成私有函数，输入只来自通过原门的 batch slice、同一 immutable head 的对应 row 与 bias。公开 evaluate 仍调用这个 reference 函数；所有预检查、每行拒绝顺序、后检查、head/action digest 全保留。新模块若有，也仅 private，不提供从 JSON 或任意 Vec 还原 SharedFeatureBatch 的构造器。这个阶段可机械审、可跑原门，但本身不是 HIA 加速或 HIA 实际调用闭合。

**阶段 B：真实 runtime owner 的显式 row executor。** 先取得 §4 精确服务正文和 actual provider caller，再在同一 owner 内注入其真实 typed capability。新 executor 的私有 request 至少绑定 head/artifact identity、encoder/generation、feature digest、row index/layout 和本次实际 immutable inputs。不得用公共 digest 或冷 result 来 mint provider；不得把 head 内核塞进代表 encoder 的 SharedEncoderDriver。

原 Rust reference path 继续按旧返回错误合同工作。新 external row path 应有自己的结果类别，并由现 owner 的真实持久 admission/recovery 协议消费；只有那条调用链与适用验证一起闭合后，才能说 HIA 接入。不能先写一个无人调用的 executor trait/JSON reader 就报告完成。

### 6.1 窄形状和适用算术

可先限 d=64、action≤16。一般合法输入/参数绝对值均≤M 时，任意直接累加前缀满足：

\[
|bQ+\sum_{i=0}^{j-1}x_iw_i|\le (8+64j)Q^2.
\]

j≤511 时右侧严格小于 2^63，所以 64 维不需要 split 余数算法来获得 i64 累加可表达性。wide split 原构造解决更大维度的边界，不证明它在 64 维更快。这里只引用既有已审的整数界，没有运行新算例。generic Rust 4,096 维的接受范围不因该窄 executor 缩小；明确要求 HIA 的调用应在任何外部 dispatch 前拒绝不适用形状，而不是未知结果后悄悄 fallback。

所需 signed multiply/add/div 的实际 lowering、trunc0 与错误行为仍须验证；当前 unsigned 小 proof profile 不能替代它。若另用 unsigned 二补码显式实现，应新建完整数值/ABI profile 和证明，不能直接套 v9 标签。

### 6.2 完整 head 与版本不变量

一次 head 至多 18 行。在目前 external scalar 方案中，旧 row64 是 64 feature+bias 的 65 参数、每行一个 i64 result；旧权重常量是 boundary pattern，不是当前模型。真正实例化必须把每行实际权重/row mapping 与头部完整参数 identity 绑定，并对 exact Core/native bytes 得到相应证据。不同 head/新参数不能只改一个外层 model hash。

同一次 head 必须持有同一 actual slot lease/epoch 和 backend/native/entry 集合；不能半个 head 来自旧代码、另一半来自新代码。每行返回马上验原范围，失败就停止下一行。只在完整 head 成功后形成原 action digest；批量接口仍维持其原 per-head 结果集合。跨行融合或 buffer ABI 可未来减少 invocation 次数，但需要显式版本、借用生命周期和证明，不是当前 scalar 文档已经授予的行为。

## 7. 必须先闭合 UNKNOWN 的真实 owner 处理

原单/批 owner 的持续 fence 匹配的是 `Encoder(Driver(Indeterminate))`。当前 head 完全同步纯 Rust，不会产生另一种外部未知终态。未来 native row executor 若在实际调用后超时、连接断开或终态不明，不能映射成 `Head(ArithmeticOverflow)`：现 owner 会把它当普通已知拒绝处理，后续调用不具备该类持续 fence。这是新接线的必要条件，不是现路径漏洞。[R2,R3]

拟采用的三类结果必须分清：

| 结果 | 含义 | 必须保留的行为 |
|---|---|---|
| 已知未执行拒绝 | 前置门失败，确无实际 row dispatch | 留原拒绝与零 dispatch 事实 |
| 已知完成 | actual fixed executor 的 terminal，可含明确 trap/status | 核对应输入/code/row/lease，再做原数值后检查；不能把 trap 当分数 |
| Indeterminate | 已可能开始但未获可信 terminal | 保留原请求/已知行进度与全部 attempt，fence 后续 dispatch；冷对账不自动重调 |

真实 host 需要先持久 admission，再执行；取消/drop 只终止本地等待，不证明 backend quiescence。后续恢复若不能核明旧 native invocation 已结束，必须隔离旧 owner/backend 才能重新准入。新 attempt 的 typed 序列化、unknown 状态、代码 lease 与旧 cold material 的兼容性必须明确分域；不得把新外部效果历史塞回旧 v1 JSON 并继承旧 replay 资格。

actual HIA service/store/exec 正文目前未读到，故 slot lease 的跨线程/进程互斥、terminal authenticity、epoch 回收和持久恢复还没有可审实现依据。不能现在宣称一个 guard drop 已满足以上协议。

## 8. 成本与原资格的最小验收

旧 batch 注释明确 cold load/validation 不在 execute receipt/budget 内；`head_attempts` 是逻辑 head 次数，`head_products_bound` 是保守乘积项，不是实际 CPU 工作或奖励计费。HIA 方案还需单列编译、验证、链接、装载、lease、每行 ABI 往返、后检查和持久化；expected invocation/amortization 必须来自真实 caller，不能借旧 artifact-size objective 充当收益门。[R3,D3]

未来原生验收应围绕真实入口：

1. 错 encoder/generation/membership/width 时 external row dispatch 为零。
2. 负 trunc0、输出 ±M 边界、负 uncertainty、abstain 严格阈值和完整 digest 保持。
3. 前一行拒绝后后续行没有 dispatch；完整成功前不发布部分 head。
4. 所有行同 actual code lease；已知 terminal 与 UNKNOWN 分开，未知时持续 fence、冷读不重做。
5. batch 仍只调用一次 encoder；其原 per-head outcome 和 cost 语义不被重写。
6. 原三个 cell_head_tests 定义保留；新 native 原门与相应代码身份独立绑定，不借旧 Rust/membership PASS。

这些是后续计划，没有新测试定义或执行。当前仍 OPEN 的最小集合为：固定实现正文、完整 signed Core 数值语义/适用 native refinement、真实 provider/host 恢复接线和完整成本实测。当前的精确 source seam 使补丁范围具体化，但没有消除这些依赖。

## 9. 报告修订与关联审查

原 19,872 B HIA 稿完整保存在 prior-report 的 V1；V2 只补 selfhost-v9 分域、两处实际类型名 SharedFeatureBatchV1、逐行立即拒绝和新 external UNKNOWN 的 owner 义务。早先只做部分精度补正的 draft 亦保留，不冒称它是最终版本。第一本地 metadata script 对类型名次数假设为一、实际有两处的 AssertionError 单独保留；它不是项目/native failure，四份源身份已在其前完成。

linked-reviews/hia 保存 parent 对原 V1 的独立全文审；linked-reviews/q12 保存 parent Q12 V2 单段、exact delta 和本人的静态接受 addendum。该段只将实际 execute 说明为 clamp 后 `(S,0,0,0,0)` drive 与全零 prediction，并保留 action consumer/authority 缺口。没有重跑任何原 Fraction/模型/HIA 检查。

## 来源索引

- [D1–D4] 本目录四份完整发行正文及 DOCUMENT_IDENTITY_READBACK.json；请求/分页/完成 envelopes 一并保留。
- [G1] EXACT_IMPLEMENTATION_BODY_GAPS.json：固定相对源路径+SHA，body unavailable；不是负面全仓结论。
- [R1–R4] source-113391 的 cell_head、cell_action_head、cell_action_head_batch、cell_head_tests；完整 read scope、SHA、Git blobs 和原 index/readback 身份在 SOURCE_READ_SCOPE.json。
- 原 HIA 图、数值界和 Core/old receipt 阅读见 preserved V1 及其原 SOURCE_READBACK；本次不重跑其生成器或有限算术。
