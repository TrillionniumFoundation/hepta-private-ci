# 原 Native MCP 投影接入 Cell 单行训练

## 当前结论与精确版本

源码基于统一冻结提交 `f8835a1b7e1d07cae491a54484ba62fa2eeba337`，独立分支
`feature/native-mcp-cell-row-20261230-b949`。可审查源码头为
`265aa8996815c114fe7421e628677b918fc81b36`，tree `b319b4e989dc2ed02be824a3d2522c6e9fe6c072`。
三个阶段分别是有界 Neuron 解析、原 opaque Replay 接线、真实宿主回归准备。
13 个源码/测试文件的 Git blob 列在 SOURCE_SCOPE.json，均逐文件全文读回相同。

**这是已发布、尚未运行新 Rust 的后继源码。** 没有改动根代理正在验证的 f883
分支，也没有派发新 CI。不能将旧 source 的通过日志转记为这些新增路径已经通过。

## 可用入口与保持的原合同

`NativeCellReplayProfileV1::new` 仍声明原来的终态全文标签。新增
`new_with_label_mode(..., NativeCellReplayLabelModeV1::SingleSuccessfulMcpCall)`
显式选择新标签模式，action map 必须使用
`native_mcp_single_call_schema_v1()`。每个标签是
`native_mcp_single_call_label_v1(server, tool)` 返回的规范 JSON 二元素数组字符串；
标签仍受原 256 字节上限与 64 别名上限约束，不能以空白、别名归一化或截断绕过。

宿主必须原先就启用 `with_public_mcp_projection`，再持有原
`NativeStoredTurnV1` 与该 Memory 所有者实际发出的 Replay grant。
新接线只调用原 `NativeReplayTurnV1::read_observation`，从返回的 opaque
`NativeObservedTurnV1::mcp_projection()` 读取。序列化 DTO、调用者自己写的 Memory
正文、工具名称字符串或非零摘要都不能产生该原观察能力。

标签解析器本身是数据验证 API，不是捕获/权限证明。其私有解析值不可反序列化，
保留原声明并在生成训练行时精确核对声明，仍返回 DENY_ALL。
真实宿主路径负责把它限定到前述原 Replay。没有复用或伪造旧 JSON-RPC MCP
轨迹入口的 transport、server session 或协议元数据。

## 唯一调用与来源绑定

完整原 TurnStartParams 请求仍作为唯一 Encoder 输入，每字节按原 Q24 byte profile
编码；不读取工具结果或终态文字作为特征，不裁剪/改写原请求 ID、输入摘要或代际。
现有真实选中 base/adapter 字节、CURRENT 与 selection 复验、独立 FinalUse、物理
两矩阵算术、metrics WAL 和 SharedEncoder 输出校验全部保留。

解析器接受原 public projection 的精确 schema/coverage/已知字段排除声明。
上界是 64 KiB、256 个事件。它检查连续 ordinal、原 Native thread/turn、唯一
started、同 call ID/server/tool/arguments 的 completed，可允许该调用期间的
原 progress。零调用、多调用、失败 status、不完整或漂移生命周期明确拒绝。
不会从多调用轨迹取第一条或筛掉失败项。successful 在这里仅指原 app-server
的 completed 协议状态；不从业务文字推导收益或任务成功。

原 Native durable record 仍必须成功、Released、没有取消/停止/派发拒绝，所有
原 binding 校验保留。新 source digest 使用独立域，包含完整原 record digest、
原投影长度及**原投影完整字节**；既有投影 provenance 另含原 observed digest、
Replay binding 和完整请求 digest。相同 occurrence 的 sample ID 不因更换标签
模式、空白重编码或 teacher 声明而变成新数据。

单调用与有限 action map 检查均在唯一 Encoder owner 调用之前完成。未知映射
明确拒绝，不能回退到终态标签。成功行复用原固定 contract generation、实际
SharedFeatureBatch、one-hot Q24 target 和双目标门：
连续原 ridge 目标下降与真实整数 head 输出目标下降。随后仍需可写 Cell owner、
明确 publication admission 与原 source revalidate，不自动采用候选。

## 成本与失败

新增 `NativeMcpProjectionAttemptV1` 记录本次解析实际尝试：

- payload_bytes 是传入的完整字节长度，不冒充 serde 提前失败前实际消费的字节数。
- decode_attempts 为是否进入 JSON 解码；原 Native/大小拒绝可为 0。
- events_decoded 仅在 JSON 成功解码后记事件数组长度。
- events_checked 包括导致生命周期拒绝的那一事件；schema 或零事件拒绝可以为 0。
- elapsed_micros 覆盖解析器内的原 Native 数据核验、序列化摘要、JSON 解析及标签
  验证；不是整条 Replay/观察/更新路径的延迟。

解析失败保留自己的 attempt。未知映射、解析后到期、Encoder 失败、后续来源
拒绝和 proposal 失败都保留已经发生的解析 attempt；发生 Encoder 调用时仍保留
原 encoder_attempt。观察和 proposal 的 projection_attempt 是原观察的历史成本。
精确 proposal 重试不再解析，也不再编码；不能把重复返回的历史成本加算新 work。

这些计数没有覆盖 capture/模型/MCP 网络操作、Memory 读取、profile 配置校验、
解析后的映射扫描、全部分配/RSS、发布或全系统能耗。原工具调用即使最终拒绝
训练也可能已经执行。没有以这些局部计数宣称完整 Proof-of-Useful-Work。

## 回归准备与数目

Neuron 新增 4 个独立测试函数，复用原合成 Native-record 与 Echo driver 的实际 SharedEncoderOwner
数学夹具，覆盖单行 one-hot、固定代际拒绝、原字节/record 摘要绑定、同 occurrence
去重、零/多/失败与错误生命周期、容量/JSON 错误计数及 Native 取消状态拒绝。
它们是 decoder 控制，不能当作真实捕获授权证据。

Linux 的现有 `native_q24_encoder` target 新增 2 个顶层测试，计划从 13 项到
15 项；没有增加新的根级 support target。

1. 一个真实 Native turn 让原 MCP manager/HTTP server 执行一个 visible_add。
   终态文本故意不是工具标签。先用未知有限映射拒绝并保留解析成本，再用同一
   原 Replay、同一尚未进入的真实 Encoder 接受；仅一次 Encoder owner 调用、
   两次矩阵 projection。原 current semantic、双目标门、可写 Cell owner、
   候选发布/CURRENT/ACK/冷载/来源撤回检查全部复用已有组合。
2. 三个相互独立的真实 Native turn 分别产生零调用、两调用和一个 failed 调用。
   每个都先准备真实 selected 参数/FinalUse，再检查解析拒绝、无 Encoder
   attempt、零 backend/projection、无执行收据和冷读 WAL sequence 0。

上述两项若实际执行，合计四次独立 Native capture、四次真实 MCP HTTP call、
七次模型响应 HTTP 请求、五次解析尝试（正例含一次未知映射拒绝）、一条接受的
训练行。它们现在只是夹具设计数，不是运行回执。取消行为沿用既有
`native_public_mcp_projection` 的真实 cancel-after-transport→无 capture/
无可构造 Replay 控制，并由新 parser 的取消 record 控制补充；没有再复制一个
慢调用作为新实验证据。

## 后续唯一资格入口

依原仓库 just 入口和根代理唯一队列执行：

```text
just test -p codex-hepta-neuron
just test -p codex-hepta-agentd --test native_q24_encoder
just test -p codex-hepta-agentd --test native_public_mcp_projection
```

需要现有 source-built Codex CLI 与原真实 owner 夹具。完整 queue 仍可运行已有
其他 owner/source/取消门。仓库最终 fix/fmt 按 AGENTS 在测试之后进行，之后
不重复测试；若有实际错误需按新的明确 source 记录，不伪称已过。

## 仍未关闭的研究与部署范围

当前是“完整一次请求→唯一成功 MCP server/tool”的有限分类。它不模仿多步
工具参数、完整中间条件轨迹、工具结果生成或任务收益。多步模仿需要真正的
prefix encoder 与相应来源/时序合同，不能给所有中间调用复制同一完整请求特征。

没有安装默认 CLI/provider，没有制造真实预训练权重、独立泛化评估、Ready、
PoUW 奖励或新的采用权。数值 tensors、模型 SSE、owner keys 与标签映射是明确
夹具。源素材授权、当前模型采用、跨 owner 持久事务与系统效用仍须各自实际
owner/研究证据，不能由这条单行接线推断。
