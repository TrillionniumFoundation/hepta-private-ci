# 外部公开 MCP → 实际两矩阵 → 单行 Cell 更新：生产源码检查点

基底为 `42ca0e2085d1f8cfda258dd8b2ff43e20a647a8c`，其后先发布独立捕获与 Store/Replay 检查点 `2273472c87119079e7336029fbca75867feaf78e`。本检查点继续使用这些真实接口；没有改写原 model-only `hepta-infer-worker` 客户端身份、空工具注册表或 NativeRunRecord。

## 实际连接

`ExternalMcpCellReplayV1::from_replay` 仅接受原 opaque `ExternalReplayMcpTurnV1`。实际 Memory owner 先重验完整原文、修订、consumer、workspace 与 Replay purpose，再从原持有的文档一次解析完整 TurnStartParams、唯一成功 MCP 始终记录和真实 effect receipt。新 schema/domain 与旧 Native/MCP wire 分开；不会伪造旧 parser 的 transport metadata。标签是 canonical JSON `[server, tool]`，有限映射未命中在物理 plan/Encoder 前拒绝。

`prepare_q24_encoder` 从该 opaque 来源冻结实际选中 base/adapter、实际 current head/bundle、原始 request ID、原数值 generation 及完整输入。输入仍为原 TurnStartParams UTF-8 的每字节 `i64(byte) << 16`，上限 4096 字节，不取 terminal 内容作特征；原声明的右侧补零、长度与 payload 摘要绑定不变。`PreparedExternalMcpQ24EncoderV1` 和 `ExternalMcpQ24EncoderV1` 是这一次真实观察与物理 plan 的不可伪造配对，没有公共 DTO 构造器或任意 driver 注入口。

实际算术仍由原 `NativeQ24EncoderDriverV1` / `Kernel` 执行，实际独立签署 FinalUse、原 worker lease/generation/WAL、三组件 current/selection、时间窗口和真实 source 的前后复验仍在原检查点。共享实现的最小抽取把私有 prepared 的 NativeReplay 容器替换为其中原有的 `SharedExperienceUseV1` 与原 binding；旧 Native 入口仍先核真实原 capture/durable record，且原 domain/purpose/request 和数值生成规则保留。该抽取不让公共 SharedExperienceUse 或非零 digest 构造任意物理来源。

`observe_cell_head` 只接受上述具体物理句柄；观察摘要、Replay binding、完整请求与真正 Encoder generation/identity 必须同时相等。一次调用至多进行一个 Encoder owner 调用。实际特征的 request/input/encoder/generation 回读核验后，严格原 `TrajectoryHeadSampleV1::from_label` 接受一行，保留真实 rows 和原 action 顺序。公开解析对象自身 `DENY_ALL`，不是来源授权。

`propose` 要求真实 `CellHeadObservationHostV1::new_dual_q24` 模式，并进入原 current semantic/head、真实 Replay 来源、可写 CellStateOwner 与 CellUpdatePort。scope、dataset/bytes、consumer、parameter scope 和完整请求输入 profile 必须相等。两个原目标下降门仍由原端口实际执行。无新发布、采用、工具效果或质量资格。

## 费用和失败

公开 parse attempt 记录本次提供字节数、decode 尝试、已检查始终记录数和适配耗时；成功时是 4 次 JSON decode / 2 个 lifecycle 记录。解析失败、未知映射、后续 source 拒绝保留已发生 parse 费用。观察返回原 Encoder owner 调用、输入字节与计时；物理驱动另外保留两矩阵、source I/O、WAL 和实际拒绝。Cell update 仍返回原 solver/两个目标门的实际费用。proposal retry 的 parse/Encoder 字段是同一次观察的历史费用，不能再计为新 work。

这不是完整模型调用、外部工具、网络、排队或 PoUW 成本清单。捕获拒绝/超时/Store 容量失败不代表外部动作未执行。完整 Memory 文档另有 64KiB 上限，捕获子字段分别合规仍可能在 Store 之前被完整文档容量拒绝；真正 Source append 后 Memory 失败仍保留原 SourceAcknowledged，未声称跨 owner 回滚。

## 当前证据范围

此提交是防丢生产源码检查点。尚未运行 Rust、真实外部宿主回归、CI、模型或科学任务；不得把源码存在说成物理 MCP 调用/质量通过。下一步只准备复用原实际 Agentd/App Server owner、实际 HTTP MCP fixture、原 Memory grant、实际两矩阵与 FinalUse/WAL 的独立集成回归。原 CI11 五项失败原件与旧 model-only 拒绝保持。

持久化来源允许本次 task 的仓库目录；原权重、实际 pretrained 模型、独立收益评估和默认生产安装均没有由此产生。
