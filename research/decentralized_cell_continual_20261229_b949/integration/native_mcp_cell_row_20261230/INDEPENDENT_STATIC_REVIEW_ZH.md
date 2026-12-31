# MCP 原轨迹到 Native Cell 单行：独立静态复核

固定源码：`265aa8996815c114fe7421e628677b918fc81b36`；作用域文档：`c921f48130ec0e41812590e3097de9ef2679bffc`。复核者为本会话独立 Chain/MCP capture 代理。实际计算本地 13 个改动源文件的 Git blob 与冻结清单逐一相等；完整记录见 `VERIFIED_SOURCE_PINS.json`。本次没有编译、执行 Rust、调用教师、派发 CI 或更改任何受测源。

## 结论

在显式的“原完整请求 → 唯一成功 MCP 服务/工具分类 → 一条已有 one-hot 轨迹行”范围内，未发现需要阻断的确定来源绑定、生命周期、兼容或成本记录缺陷。该结论是静态审查，不能替代后续同源 Linux 原生资格。

## 已核对的实际路径

- `trajectory_native_mcp.rs` 以原 Native record 的既有成功、Released、未取消、完整 dispatch/terminal 绑定为前提；调用原 `validated_native_label_v1`。新域把原 record 摘要、完整 public projection 长度和字节一起绑定。解析结果仍是非授权数据类型；不能单独授予来源使用、训练、发布或采用权限。
- 事件序列要求连续 ordinal、相同真实 thread/turn、唯一 started/completed、相同 call ID/server/tool/arguments。progress 必须位于这对事件之间。零、多、失败、缺失、重复和改变参数拒绝；不截取一个成功子集，也不把最终文字还原成工具事件。
- 实际 app-server 投影的 typed result 没有 `isError`；MCP 失败已经由原 driver 映射到 `status=failed`。适配器正确依赖这个实际状态，而未解析业务文字猜测成功。
- `NativeCellReplayProfileV1::new` 保留旧 FinalText；新增模式有独立 schema 和 canonical `[server, tool]` 标签。对有限 action map 的未知标签和不属于当前 contract 的 action，实际 `observe_cell_head` 在 Encoder owner 调用前拒绝。
- `observe_cell_head` 只从已有 opaque Replay 的 `read_observation` 取得原 projection；仍读取实际 durable original record、完整 request input、真实 encoder identity/generation 和同一 contract。没有改旧 feature generation，没有新增旁路来源许可。
- Parser 完成后，在 Encoder 前再检查原 opaque 来源时窗；Encoder 后仍经 CognitiveStore 的真实 sharing policy/revision 重验，并在返回行前再验时窗。后续 `propose` 使用原 `CellHeadObservationHostV1`、Writable Cell owner 和已有来源重验。
- `TrajectoryHeadSampleV1::from_native_mcp_projection` 重新核 source 相等并调用原 `from_label`；原行生成器仍检查 schema/action map、units/objective、feature/input/record 摘要和 generation。原 batch 去重仍用既有 occurrence ID，不因 projection 空白或新的内容摘要获得新的事件身份。
- 新解析 attempt 在解析失败、映射拒绝、Encoder 失败和 update owner 拒绝时可读；`AfterProjection` 与 `AfterEncoder` 包装保持原工作成本。proposal retry 留存的解析 attempt 标明是历史工作，不能当一次新解析。该计数不涵盖全部 Native/Memory/预处理成本。

## 回归源码复核

四个 Neuron 控制明确是合成 Native-record/feature fixture，使用原轨迹行 API；核查了 `Fixture`、`Q`、`must` 和 crate-private helper 的真实可见性。未把这些控制当实际教师调用。

两个 Linux 顶层回归新增四个独立 Native turn 场景：single、empty、multiple、failed。夹具从实际 DriverHost、真实 manager/HTTP MCP server、原 capture owner、durable control、Memory save 和独立 purpose grant 构造 Replay。没有注入观察 DTO。实际成功场景要求同一次 selected base/adapter、FinalUse/WAL、两次数值投影、单行训练、双目标严格门、原 Writable Cell owner、发布读回和来源撤回；unknown map 先拒绝，再使用同一个尚未执行的 Encoder。零/多/失败场景检查原 driver 未进入、WAL 无新执行记录。

取消覆盖沿已有真实 capture 取消后无可训练 capture 的回归，以及新 Neuron 取消 record 拒绝；本轮没有另造第五个教师 turn。预期调用数量不是执行收据。

## 保留的边界

该单行标签只学习选择哪个服务/工具，不学习参数生成、结果使用、多个工具的策略前缀、错误修复或完整 agent 轨迹。工具成功/教师标签不证明任务收益。业务 arguments/content/structuredContent 仍可能包含敏感文字；原 capture 的有限已知字段剔除不是全内容脱敏器。本轮不新增默认 CLI 接线、预训练表示质量、在线全系统收益、PoUW 奖励、生产部署或完整训练预算结论。

编译、四项 Neuron 控制、两个新增原生回归及既有取消回归的实际执行仍待统一资格；本文件没有将未运行项目写成通过。
