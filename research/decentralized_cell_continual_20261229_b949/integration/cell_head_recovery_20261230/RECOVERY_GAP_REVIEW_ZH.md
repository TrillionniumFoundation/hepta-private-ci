# CellHead 两 owner 采用的持久中断／恢复边界

状态：**只读源码审查；没有新增 Rust、没有运行恢复控制、没有改变当前资格对象。**

固定生产源：`1c8fd07d2ebb044cb909b44277afbf24723068c4`，树 `46af7dacc3263299623b727ed9628d871983ccc6`。当前独立资格源码 `715eeac661dd2f7ecabdb610117ea41c7b3f591c` 仅增加 CI 文件，未纳入本报告提出的任何实现。原始来源及全文身份见同目录 `SOURCE_PINS.json`。

## 结论

当前代码确有真实的 Artifact 发布持久化、Memory 持久化，以及固定定义下的 Cell journal 冷恢复；**三者没有组成已采用 head、bundle、Cell state 的跨进程恢复协议**。现行 adoption 成功表示两个真实内存 owner 已完成同次切换。它不会留下可用于冷启动重建该切换的 bundle 操作日志、state adoption 帧或训练观察重载许可。

这不是发现一个能绕过权限的路径。当前原 owner 的历史匹配和 current-use 校验会拒绝缺失历史／错误版本；缺口是崩溃后的恢复能力与持续服务，而非可把任意 JSON 当作已采用模型的权限。

## 实际状态与恢复接口

|对象|已经实现的真实边界|本次采用能否在进程退出后直接重建|
|---|---|---|
|学习 Artifact payload、完整 V2 manifest、registry、CURRENT、ACK|原 `LearningArtifactOwnerService`／Host 的分阶段文件发布、CURRENT、独立 witness、精确 ACK 恢复|可以按原 publication 协议恢复发布；这只说明候选已发布|
|Memory Source、Memory revision、共享策略及撤回|实际 SQLite durable pool／事务；`read_shared_experience` 可从当前 owner 重新读取许可|可重读真实 Memory 与许可；不重建“原 driver 实际观察”或 adoption history|
|CellParameterBundle owner|有界 Vec／BTreeMap，真实 CAS 与精确 operation receipt replay|没有文件／witness／open-from-history 接口；记录和 receipt 都仅内存|
|CellPartitionOwner 的 definition adoption|真实独占可写 owner、精确前代、无 pending、epoch/revision 加一、状态 reset、保留历史 ACK|adoptions Vec 与新 snapshot 仅内存|
|既有 CellOwnerJournal|实际独占文件、sync、witness CAS、冷回放、截断未完成尾部；原消息／决策／reset/fence 恢复|定义表冻结；没有 head definition adoption 帧或该 ACK 查询接口|
|Native／external 的 Adopted wrapper|真实回执加原 opaque Replay，源和实际 owner 在每次使用前后再验|显式 process-local；没有把冷存文档恢复成该 wrapper 的生产入口|

### 1. 采用路径的准确提交点

`hepta-agentd/src/cell_head_adoption.rs:151–205` 先实际重验 Source／Artifact，克隆并调用原 bundle owner 的 `publish`，再调用原 state owner 的 `prepare_successor_and_reset`。最后一次 source/current/time 检查之后，仅执行：

- `prepared_state.commit()`；
- `*bundles = staged_bundles`；
- 返回 `CellHeadAdoptionReceiptV1`。

两次安装在同一独占借用范围，二者之间没有 await 或额外存储提交。这里的 `commit` 不进行文件 I/O。原代码已明确限制为 in-process，不能把函数名误读成磁盘事务。

`acknowledged_receipt`（同文件211–243）读取实际两个内存 owner 的历史；只有两份精确历史同时存在才返回。它不回滚后来状态，不重装旧 bundle，也不从 public receipt 创建 history。

实际绑定和使用入口仍是 `cell_head_adoption_binding.rs`、`cell_head_adoption_session.rs`、`cell_head_adoption_use.rs`。后者88–121还要求实际 state adoption history、writer epoch、revision、bundle current/replay receipt 与原 Artifact CURRENT／完整 V2 内容同时匹配。冷读一个正确 head payload 不能替代这些条件。

### 2. bundle owner 的“journal”只是内存历史

`hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs` 保存 `records`、`by_id`、`receipts` 三个内存集合。公开 API 是 new/publish/append/current/replay_receipt/rollback，没有持久 open、checkpoint 或 journal export/recovery。

恢复材料也不能只存 `records()`：`CellParameterBundlePublishRequestV1` 的 `operation_id` 可以不同于 `bundle.bundle_id`（`cell_parameter_bundle.rs:301–305`）。只保留 bundle 序列会丢失原 operation 与 predecessor CAS，不能重建相同 ACK／幂等语义。未来持久化必须保存并回放原完整 publish request，不能推断 operation_id。

### 3. 现有 Cell journal 为什么不能直接接进来

`hepta-neuron/src/cell_owner.rs:1–2` 明确是内存 owner；`cell_owner_adoption.rs:1–5,125–130` 明确 adoption 不属于 durable journal transition。实际 adoption history 存于 partition 的 Vec。

`CellOwnerJournalV1` 已有真正存储机制，值得复用：

- `cell_journal.rs:169–207`：从原 log 和独立 witness 恢复；只有完整已核历史之后才修复未完成尾部；完整丢 ACK 帧被保留。
- `cell_journal.rs:266–304`：有界帧写入、sync_all、witness CAS 后才向内部 owner 交付新状态。
- `cell_journal.rs:63–71`：恢复依赖原定义、frontier、初始 epoch 的冻结表；改变表要求 host lifecycle transfer 与 journal replacement。
- `cell_journal_codec.rs`／`cell_journal_transition.rs`：真实回放通过冻结 definition 校验原输入、model binding、bundle 与状态；没有 adoption tag。
- `CellStateOwnerV1`（`cell_types.rs:291–347`）没有 definition adoption 或 adoption-history 契约；Agentd 当前入参进一步固定为 `CellPartitionOwnerV1`，不能换成 `CellOwnerJournalV1` 就获得恢复。

直接把旧 journal 用 successor definition 重新 open 会改变 header 绑定；保持旧表又只能恢复旧 definition。两种方式都不能代表原切换。

现有 `open_with_split_genesis`／`fence_split_genesis` 也不是可直接借用的 head reset：它们限定 `TemporalTraceConfigV2` 的真实 split，冷重开需要2至上限个 children、原 source/target 定义和完整 Q61 checkpoint。不能用一个虚构 child／checkpoint 把 head-only adoption 伪装成 split。

### 4. 发布和 Memory 的既有恢复应保留

`owner_service.rs:105–153,393–411,475–593` 已实际恢复 registry／pending publication，并能独立读精确历史 ACK。ACK 回放不等于当前准入：源码把“历史已完成发布”与“当前可用候选”分开。配置里的当前 withdrawal registry、trust、lease、required-current-head 仍由宿主提供；不能由采用回执自行生成。

`CognitiveStore::append_source` 和 Memory revision 各自经真实事务提交；external save 的 Source ACK／Memory 失败是已定义的部分提交，不是回滚。该现象和两 owner adoption 是不同事务边界。

`shared_experience.rs:274–370` 可由真实 consumer／purpose／policy ID 重新读取当前许可，并检查 Memory 当前 revision、内容摘要、撤回与到期。因此冷启动不必伪造 `SharedExperienceUseV1`。但它只证明当前内容使用许可，不证明 JSON 来自一次实际工具调用。

Memory 的普通 `open` 明确不具备独立 current-cut 防旧备份保证；要求该保证时，已有 `open_with_recovery` 需要独立保留的精确 cut、有效 production authority lease 与实际 verifier。不得在 recovery 拒绝后回退普通 open。

### 5. 原始轨迹的第二个恢复缺口

`NativeObservedTurnV1` 与 `ExternalObservedMcpTurnV1` 的私有构造刻意绑定实际 driver／真实调用。现有 Store JSON 和 `SharedExperienceUseV1` 不能反向创建原 observed capability。

`external_mcp_replay.rs:88–125` 的 replay admission 与 read_observation 都要求已持有原 observation；不是冷 JSON loader。Native 的 `native_turn_capture.rs:1–7` 与 `native_turn_replay.rs:1–6` 明确同一边界。

Worker `external_mcp_cell_adoption.rs:10–16` 把采用回执与原训练 Replay 同存内存；后续 `predict_adopted` 还会重验训练源与下一源。若只持久化 adoption receipt，却没有原 source-owner 支持的历史观察重载接口，不能恢复这条当前消费路径。此处不能把两个 Memory owner 的新许可拼成未被见证的旧 driver observation。

## 中断位置与目前可观察结果

下表是按已读代码的静态推导，**没有执行这些崩溃场景**。

|中断位置|已有可靠结果|仍缺的恢复行为|
|---|---|---|
|Artifact Prepared／Payload／Registry／Witness 阶段|原 publication recovery fence 与原请求恢复|不应另造采用 ACK|
|Artifact ACK 后、采用前|已发布候选、原 registry/CURRENT 与 ACK 可恢复|bundle/state 仍未采用；发布不能自动补采用|
|两个内存安装之间进程退出|没有新持久 adoption；整个进程内存丢失|不是“两份持久状态只写一半”；缺的是联合持久采用记录|
|采用已返回 ACK 后进程退出|已发布 Artifact 和独立 Memory 仍各自存在|两个采用 owner 的 history 与 wrapper 丢失；不能冷重放该 ACK|
|采用后最后一次源检查失败|原进程的 AfterAdoption 携带真实历史回执|不会自动回滚；冷恢复还需要正式持久记录|
|用旧／新 definition 直接新建 owner|旧 history 不存在；当前使用精确 history 检查会拒绝|重新 admit 不是同一次已采用 operation 的恢复|

## 最小可实施后继范围

现有接口不足以完成“一处 adapter 修改即冷恢复”。应保留当前路径，把下一阶段拆成真实 owner 扩展；以下是设计，不是已实现保证。

1. **先补原 bundle owner 的精确可持久回放材料。** 保存完整 publish requests／预期 head 和原 receipt，对有界 canonical bytes 作实际持久写入与 witness；cold replay 必须逐次走原 `publish` 并比较原 receipts。仅序列化 Vec、公开 hash 或 receipt 不够。
2. **为原 Cell journal 增加显式版本化的 head-reset lifecycle。** 保留 CJ03／现有 split 字节。新入口须真实 fence 原 writer、持久记录原 snapshot／operation／新定义身份／丢弃 checkpoint 和 epoch，重新开放时从原见证帧恢复；后续 inference 的定义表与历史采用查询必须一起切换。不可绕开 pending、source frontier、role seal、容量与旧 writer gate。
3. **由实际 Agentd 采用 owner 持有联合提交与当前选择。** 两个真实持久 owner 的 exact successor 均准备完成后，以一个被实际 consumer 必查的受见证选择点决定当前 bundle/state 对。该选择不能借用 Artifact registry CURRENT 冒充，它不属于同一对象。若用多阶段协议，任一不确定阶段都必须 fence 使用并由同 operation 恢复；不能仅新增 shadow DTO。当前 `CurrentAdoptedCellHeadV1` 是应接入该实际选择点的消费位置。
4. **补原捕获 owner 的冷重载证据入口。** 要么原捕获 owner 实际持久化可验证 observation／调用来源并重新出具不透明观察值，要么给采用后使用设计一个不同、明确限定的历史来源接口；不能新增任意 `from_json` 构造原 opaque Replay。仍要走当前 Memory 源许可与现有 Artifact 检查，历史成功不自动恢复当前使用权。

最小独立阶段可以先实现第1项，并明确只闭合 bundle 历史的磁盘回放；完整两 owner crash recovery 必须等2–4及真实消费接线。这里没有建议新依赖、取消原准入、重新调用 teacher、重做 Encoder/WAL 或把 hash 当授权。

## 后续真实控制要求

后继若实施，应使用真实文件／原 witness／真实 Memory owner 和完整 adoption/current-use 调用，至少覆盖：

- ACK 前后各持久边界的进程退出、冷重开、同 operation 恢复；确认不再次 teacher/MCP/Encoder、不得重复采用。
- 完整丢 ACK 帧与未完成尾部区分；旧 witness、缺正文、截断已 ACK 历史、错误 operation／predecessor 必须拒绝。
- 只恢复一套 owner、错 bundle head、错 definition/epoch、旧 writer、pending inference、容量不足，全部关闭消费。
- 训练 grant／下一 grant 独立撤回及到期，重启后同样拒绝；历史 ACK 可以读回而不得继续预测。
- 冷重开保留实际权重／数值输出与 source binding；公开 JSON／自报 hash 无法创造原观察来源。
- 多 owner 源重验仍是顺序检查，不宣称跨源原子撤回或返回瞬间全局线性化。

## 验证边界

本报告只进行固定源审读与 UTF-8/Git blob 完整性核对。**0 Rust 构建、0 Rust tests、0 崩溃实验、0 新 CI、0 模型／MCP 调用。** 原31项资格依旧是单独冻结对象，运行结果另行记录；本报告不把排队或通过的其他测试计为恢复验证。
