# 实际有限动作教师 → ByteClass64 Cell 样本（源码候选 V2）

状态：SOURCE_ONLY；未格式化、未编译、未执行测试。旧 Provider 10034 输入 / 99 候选源、旧 worker9930 及已有资格不变。本片不调用外部模型、不发布远端分支。

## 实际闭合的关系

本片只实现显式配置的有限动作 profile。原 NativeTeacherProfileV1 已将 2–16 个有序动作 ID 的 JSON schema 放入实际 TurnStartParams；这主动约束教师返回格式。它不代表任意自由文本 agent 会话或全部工具轨迹已经可以训练。

原真实 run_once 在 durable dispatch、实际请求 material 保存之后，先计算已有 private plain lexical input，再调用新 capture_cell_input_before_send，然后才进入原最后用途校验及真正 turn_start。这个新调用直接使用已冻结请求的 ByteClass64 数值，由本 owner 持有的原 SharedEncoderOwnerV1 调用私有固定数值后端生成真实 SharedFeatureBatchV1。不是调用者交来的特征摘要，也不是 cold JSON 恢复的批次。

后端只将已经真实计算的 64 个词法统计坐标原样写入原 Encoder 协议；它没有训练权重，不是语义文本编码器或基础模型潜表示。已有 ByteClass64 的 63 个互斥 byte 类别频率和 1 个长度坐标丢失词序；合法 UTF-8 下还有不会出现的类别，64 维不等于 64 个独立信息方向。AB 与 BA 的真实统计碰撞被保留，不伪称可唯一恢复文本。

## Profile 与代次

NativeFiniteCellProfileV1 构造时验证实际 canonical CellHeadArtifactV1：输入宽度必须 64，encoder_digest 必须等本片固定配方标识，动作行数必须等原有序 ID 数。实际 canonical parent bytes 的摘要、完整 head 摘要、head generation、配方、有序教师动作、consumer agent/workspace 一起绑定。

parent 是显式配置的实际数值对象，构造器证明内容一致性；它不验证 artifact 注册身份，不授 current model/update grant。配置者对行意义的声明也不是外部权威签名。新 profile 不冒用 CellActionHeadPort 的 witnessed-cell-sparse-activation-q24-v1，也不制造 Cell journal checkpoint。

Native host generation 与 head/encoder batch generation 保持各自原意义。测试作者使用 native generation 1、parent/head generation 7；生成 batch 的 generation 为 7，始终严格等于这个实际 head 的代次。固定 recipe 的数值计算不使用 generation，但原请求/输出/batch 的代次检查完全保留。后继 head 8 不能消费旧 7 批次，必须由真实 owner 为新 context 重新生成。没有从旧 batch 改标签绕过 V1。

原 numerical head/fit 的合法范围仍不变。本片的 2–16 动作捕获 profile 不扩大任何上游 CellUpdate scalar-parameter、solver 或 retention 限额；例如 64 维、16 动作共 1040 个带偏置的动作参数，已有 1024 参数的 update learner 会按其原门拒绝。这不是本片授予 fit/update 的接口。

## 当前用途与目标

private NativePreTargetCellInputV1 没有公开构造器或 Deserialize。它保存实际 private lexical observation、完整 profile Arc、原 request ID 以及原 Encoder owner 构造的批次。后来的目标不能替换它的父对象、配方、membership 或 generation。

read_action_sample 必须接收此前真实 NativePlainTurnReplayV1，并再次通过原 CognitiveStore 当前读检查 policy/revision、Memory 内容/身份、consumer/workspace、purpose 和 expiry。private sibling helper 只将已有 Replay 关系收窄到预先冻结 profile 的 parameter_scope/artifact_consumer；它不从摘要创建 SharedExperienceUse，也不沿用 compiled Objective、provider Allow、Recall 或旧 Decision 的权限。

既有 private finite visible answer 必须匹配同一 lexical/request/payload、真实 native owner/generation、原 client_user_message_id、teacher profile 和实际 terminal correlation。target 只把该真实外部 final item 的 action_id 映射到冻结动作顺序的 Q24 one-hot；没有 value/uncertainty 占位，更不使用 parent 自己选出的动作作标签。

输出 NativeCellActionSampleV1 仅包裹原 CellHeadFitSampleV1 与关系摘要，始终 DENY_ALL；没有签名行、模型训练许可、artifact 发布许可、credit 或自动 adoption。当前 Replay 读只给这个读取 cut 的来源使用事实，不是连续权限。已导出的数值可被调用者保留，撤回无法擦除；之后消费必须重新读当前 owner，原更高级训练 owner 仍须独立批准。

## 同一物理观察的去重

row_id 绑定 actual owner、native generation、完整 request digest、实际 terminal correlation、真实 item ID、原 teacher profile 和 action ID。它不含当前 policy revision、读取次数、Memory 再读时间、数值 capture 耗时或后来的 consumer/head 声明。对同一物理观察续期一个真实 policy、再读取或在保留的 live capability 下重开 Memory，仍给相同行 ID。

source_digest 另外绑定完整 pre-target/context、原观察与实际 final answer；它可以保留具体父对象/输入/输出关系，而不把一次 policy renewal 变成新工作。真实测试会用更新后的 private Replay read 取得同 row/source，再由原 action-only numerical fit 的 duplicate-row 门拒绝把二者算成两行。

## 默认路径、容量和失败

新字段默认 None，原默认发送/命令/FinalUse 检查不变。显式安装要求已有 lexical capture、同一原有限动作 profile、非 passive profile，以及 1–256 records 和限定 numeric-payload budget；错误配置在 driver attachment 前拒绝。

新 Cell capture 的容量/来源匹配/Encoder 错误只拒绝可选新输入，不抛出新错误影响原教师发送，也不重发或自动训练。与旧代码相同，已有 lexical/material/authority 路径自身的错误语义保持；这里没有承诺所有旧 capture 故障都无影响。

每个 retained Cell record 保守计入两份已有 lexical 数值向量和独立 64 维 batch：3080 个 payload bytes。计数上限与 payload 上限均独立；parent、bounded metadata、容器/allocator overhead 和调用方 read/take 后保留的副本分别说明，不把这个数字称进程峰值/RSS。旧 lexical owner 有它自己的 map budget。取走或回收 Cell record 不会自动授予/撤回 Memory 用途。

相同 request ID 的精确重试复用已保存的输入；内容变化拒绝且保留原输入。原 durable native replay 返回旧结果而不重新进入真实发送 hook，不能用冷 replay 生成新 pre-target capability。已记录但未拿到完整标签的 turn 可以只有输入，不能单独成为训练样本。

## 实际测试接线（全部尚未运行）

1. 两个新组件测试：通过真实 SharedEncoderOwner 生成 private batch；验证 64 维、精确 parent membership、host/head 不同代次、原 generation 拒绝，以及 AB/BA 碰撞的不同原输入身份。独立 numeric-byte cap 留有第二 record 槽仍拒绝、take 后可继续，精确重试/changed request、default-off、合法不同 action order 和 encoder recipe 控制。
2. 扩展现有 real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone，保留所有原授权、tombstone/correction、durable material、teacher schema、plain Replay 与超限断言。没有新增外部/模拟教师请求数。
3. 复用该函数现有 cfg(test) pre-send barrier，仅把选择条件扩至显式 finite Cell 配置。正常 plain turn 到达原真实 pre-send cut 时，另一个 future 从同一个 owner 读到 batch，确认 mock provider 请求数仍为零且没有完成观察；释放 barrier 后才沿原 transport 取得 private teacher answer。这不是用时间戳声称先后。
4. 该真实观察进入新独立真实 SQLite store：真实保存、无 policy 拒绝、显式 grant/current Replay、合法不同 parent generation/action permutation/consumer workspace 拒绝、另一个真实 batch 请求拒绝、有效但不同 Replay scope 拒绝、续期旧 Use 失效、同 row 去重、保留 live capability 下冷重开、撤回后再读拒绝。仅一个小原 action-only 数值调用验证样本合同/value+uncertainty 参数冻结，不发布模型或声称质量改善。
5. 原较大 plain 请求因旧 lexical/cell cache 容量而无新 batch，但原 turn 仍成功且只有一次 provider 请求。原 serialized document 64 KiB 拒绝控制保留。

测试使用真实原传输/owner，但 provider 回复、canonical 初始数值 head 和显式 Memory policy 都是 fixture。它证明运行关系，不证明生产 issuer 已配置、教师答案正确或主目标的自由文本能力已经闭合。

## 阶段与资格

自然 A：default-off ByteClass64 context + actual pre-send Encoder batch +其容量/代次测试。自然 B：从已有 current Replay 的 private finite answer导出 action-only sample +真实传输/SQLite控制。最终源先固定，由唯一执行者用原 formatter 展开后再评估精确自然行数；不压行、不为 800 指导值造不完整中间权限合同。

当前仅有编写完成的最终组合 snapshot，没有给中间 A 单独原生资格，也没有把旧 e3 数值、Memory PASS 或 worker source资格挪给本片。后续完整组合时需保留已有 Provider/B25/Plain 等同路径 hunk，不能整文件盖回旧 baseline。

## V1 → V2 收尾

V1 源和 manifest 原件保持。V2 仅在原组件测试追加实际 driver attachment 的 builder 重配控制：先安装 finite Cell context，再换 teacher 动作顺序或启用 passive 必须拒绝；匹配配置仍可安装。没有新教师调用、生产代码变化或数值/权限放宽。另记录四个 before 文件均逐 SHA/blob/size 等于原实际 worker24 表；其 upstream_reference 是 e3b801afa2f6d8db3bdef847a99c1c5fa012a3cb，V1 manifest 的“main494 plus”描述不准确，已由独立 metadata correction 明确纠正，未改旧记录。
