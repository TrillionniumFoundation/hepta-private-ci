# Native Replay 到 Cell 更新的真实入口审计

本后继基底：`37d9dfa6d032a1a324ead3c2e4ffa88ef61af3b4`，保留 canonical trajectory units 修复。这里分开记录已有生产机制、这次新增接线和仍缺的实际配置。源码发布和静态读回不计为原生执行、模型质量或训练优势。

## 现有调用链与权限

| 实际位置 | 已有机制 | 不能推定的行为 |
|---|---|---|
| worker `native_run_control.rs::run_bound` | 真实 App Server 调用；先由 DurableInferenceControl settle，再由显式 observation owner 捕获 | replay journal 不重建原 observed capability；默认 CLI 未开启训练 |
| `native_turn_capture.rs` | 真实 request、typed terminal 和完整 settled output 的进程内 opaque cap | 不代表全部中间 token/tool/MCP 轨迹，不证明教师正确 |
| `native_turn_replay.rs` | 源 owner 实际 Source/Memory 创建；独立 exact-purpose Replay grant；consumer/workspace/parameter_scope/revision 复验 | 保存或 Replay 不授予模型更新/采用权限；DTO 不重建原 observed cap |
| Agentd `state.rs::start_canonical_intelligence` | durable RunStart/objective 相等后，统一预算内 build_published、selected_evaluation、runner prepare | 七阶段仍为 Sparse neural 与 calibrated intuition；无自动 CellUpdatePort 安装 |
| Neuron `SharedEncoderOwnerV1` | 校验请求、actual driver 输出和真实不可重贴 generation；一次调用共享批次 | 构造器的非零 encoder digest 不是实际模型加载或源权重证明 |
| Agentd `cell_head_semantic_owner.rs` | 独立选择、CURRENT/full V2、真实 bundle 三部件/current head/prior、batch 身份 | selection 只授权 exact load；不是训练、语义真值或 adoption |
| Neuron `propose_cell_update` | 真实 CellStateOwner writer fence、scope/definition/frontier、角色/mask/budget 及完成后重验 | 数值候选不更新 live weights，也不代替来源许可/独立评价 |
| `CellHeadRidgeUpdatePortV1` | 真实 ridge 求解、完整 request/receipt、retained exact candidate、失败成本 | 不拥有 durable source exposure/permission ledger |
| Agentd `PreparedCellHeadPublicationV1` | 真正 artifact owner publication、ACK、冷载、每次使用重验 | publication 不自动成为 active-head adoption 或效果权限 |

## 当前最小观察接线

新增 worker 的显式 `NativeReplayTurnV1::observe_cell_head`，只接受 opaque Replay、同一实际 DurableInferenceControl、明确宿主 profile 和真实 SharedEncoderOwner。它把原 observation 与 owner 中的原 record 逐值核对：principal、worker generation、request ID、thread/turn、payload/request digest、source admission、home/session/connection、protocol/version、deadline、model 和完整 settled output。已取消、未完成、非成功或异值记录在调用 Encoder 前拒绝。

来源准入仍是实际 Memory owner 的 Replay consumer/workspace/parameter_scope 和原 revision，不生成新许可。请求绑定通过一个独立明确的 profile 完成：完整原 TurnStartParams UTF-8 序列化每个 byte 对应一个 Q24 byte/256 输入，最多 4096 bytes，超界拒绝。不截断、不散列成伪特征、不读 terminal label 作输入、不重贴 generation。这个 profile 不是自然语言 tokenizer；只能由明确接受该 profile 的已选择真实 backend 消费。前向前和后均校验来源，严格旧 trajectory parser 才能产生 one-hot 样本。

projection provenance 额外绑定 actual request bytes、原 observed digest、原 Replay use 和完整记录。实际 feature request_id/input_digest 由该调用生成并复验，不能把其他调用的 clone batch 作为本次请求。sample occurrence 使用原 source occurrence，不随目标 head 代际改变。

所有 source/Encoder/parser 失败保持失败。已进入 Encoder owner 后失败会保留 owner-call 次数与实际 elapsed micros；这些不是 GPU kernel 数、provider账单、整次工作成本或 RSS。dataset bytes 指保存的原 Memory document exact bytes；模型/feature/统计内存须另计。

## 仍需闭合的后续接线和真实资源

正在新增的 Cell 更新 owner composition 必须使用 actual current artifact/bundle/semantic/head 和既有 writable CellStateOwner，再把这一 opaque observation 交给原 ridge update port。不得只转发 DTO、把 activation_index 当 action row、把非零 digest 当语义授权、或用旧 selected action/context 评价代替新权重独立 qualification。

完整生产 encoder 仍缺明确装配：当前 CellSequenceReader 只解已经 admitted 的 Q24 sequence；PinnedQ24Projection 明确不加载 pretrained weights；population binary 的 IdentityEncoder 是 identity。HCSN research bridge 有真实固定数值/生产 frame 资格，但它不是普通 Native 文本请求的已安装模型 provider。不能以测试 Echo/数值 driver 声称这一资源已到位。

本分支未安装 CLI、未生成用户来源许可、未自动发布/采用候选、未修改原 source grant 或旧 parser、未新建 Cargo/Bazel 依赖；没有重新投递四 seed 或 Mac 未知请求。原生集成回归将在后继完成并交统一资格队列，当前阶段**尚未运行 Rust**。
