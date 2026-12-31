# 外部 MCP → 原 Q24 / 双门 Cell owner：独立静态复核

## 固定对象与执行范围

审查对象为 `ba680890dbabf350cd16af612afdc0a3bc13a591`（tree `921ccc5ae6d52204ab23905e25c12d611512ddfa`），直接父 `2273472c87119079e7336029fbca75867feaf78e`。普通来源/Memory 前置读取固定于该父提交；旧 Native 对照固定于 `42ca0e2085d1f8cfda258dd8b2ff43e20a647a8c`。本复核只读源码及已知差量，没有运行 Rust、测试、MCP、模型或数值控制，没有修改生产源。它不替代后续实际编译与受控 ordinary-host 集成资格。

全文读取 ExternalMcpCell 的 replay/observation、encoder、profile、proposal、error；Native Q24 plan/driver/backend/source/error；Neuron 外部文档 parser；Phase3 范围。Agentd host 的 `requires_dual_q24` 及两个 lib 导出按提交完整差量审阅。父提交的 capture/effect/public/replay/types 作为真实调用链对照，不重新声称父提交的独立资格。

## 主要结论

在这些具体入口中未发现确定的新权限放行、完整输入替换或 generation 改写缺陷。此结论限定于源码级结构和已读调用链；未作编译通过或实际外部工具调用通过的结论。

1. `ExternalMcpCellReplayV1::from_replay` 必须从原 opaque `ExternalReplayMcpTurnV1` 读取完整 owner-backed 文档；consumer、Replay purpose、namespace 同时匹配。外部 JSON parser 虽公开，但自身 `DENY_ALL`，不能据 receipt 中布尔字段制造该 opaque Replay。父 `admit_replay/read_observation` 比对原完整文档与 Memory revision，并调用真实 `revalidate_shared_experience`。
2. 输入来自原 TurnStartParams 完整 UTF-8 bytes（每字节左移16），经4096字节上限、原输入摘要及实际 `SharedEncoderRequestV1` 全对象相等检查。调用不把终态文字当输入，不改旧 SharedFeatureBatch 的 generation，也未从矩摘要补造原始训练行。
3. 新 `BoundSource` 与 `freeze_bound_source` 保持私有。旧 Native 入口仍先调用原 `read_observation`、`original_record(original_control)`、`complete_request_input`；原 Native domain、purpose、request ID 和 generation 不变。外部入口另用明确 domain/purpose，且先重新读取原 opaque Replay。公共 `SharedExperienceUseV1` 或任意非零 digest 均没有新增直接进入这个构造器的公共入口。
4. 原 source 执行边界的结构抽取保持相同语义。42ca `native_q24_encoder_source.rs` 实际调用原先就是 `store.revalidate_shared_experience(replay.source_use())` 和其时间窗；新代码传入由相同入口取出的 source。前后检查次数、实际 Memory owner、deadline、current binding/readback 均保留；没有为了复用而删除原 Native durable-record 的准备阶段检查。
5. `PreparedExternalMcpQ24EncoderV1` / `ExternalMcpQ24EncoderV1` 的字段不可由库外任意 DTO 构造，实际观察入口只接受这一个具体物理句柄。selected base/adapter/current head、独立 signed FinalUse、真实 worker 与 WAL 仍走原实现。driver 单次 attempted 门、实际执行后的历史 ACK 保存与随后 current/source 拒绝也保留。
6. `propose` 显式要求 host 的两个下降门都开启，并核 consumer、parameter scope、request scope、dataset digest/bytes、原输入 profile；之后进入原 `CellHeadObservationHostV1::propose` 和可写 CellStateOwner。这里没有新增发布、采用、MCP effect 或奖励授权。
7. parse、Encoder 与 solver/双目标检查费用分别保留。observe 已产生的 Encoder 工作在后续拒绝中仍通过 AfterEncoder 可读；parse 已产生工作通过 AfterParse/Parse 保留。反复读 proposal 的历史计数不是新有用工作；这些计数不是完整模型/工具/网络成本。

## 一个准确性修订建议

父 `external_mcp_public.rs` 首行的“no … _meta”范围比实现大。实际投影省略 typed result 顶层 meta，并去掉 content block 根对象的 `_meta`；arguments、structuredContent 及业务字符串仍原样保留。本建议只收紧注释，不能将它改写成对任意秘密、嵌套业务 `_meta` 或整个 Memory 文档的自动过滤保证。既有 content/Source/Memory 准入仍由原 owner 决定。

## 真实回归的重点

应在后续冻结资格中覆盖 prepared 之后的真实 source 撤回、同 owner 的 source/policy/revision 变化，以及 legacy/单门 host 拒绝双门入口。成功分支应比对完整原输入、原 generation、实际两矩阵算术 oracle、独立 FinalUse/WAL 与真实 Cell update 成本。已有父回归如已覆盖，不应为了计数另造模型 turn。

当前窄适配明确只接受单个成功、完整匹配的 MCP 生命周期和有限 canonical `[server, tool]` 标签。多调用轨迹、任意工具组合、默认安装、真实 pretrained 表示质量、独立任务收益、去中心化奖励和整体 foundation 优势均不由此静态复核成立。Shadow 普通 effect 历史不能写成 Native worker 获得工具执行权限；历史 effect 完成也不能被后续 source 撤回当作可回滚。
