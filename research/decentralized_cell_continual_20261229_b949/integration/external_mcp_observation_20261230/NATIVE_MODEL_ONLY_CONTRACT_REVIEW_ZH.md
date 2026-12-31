# Native model-only 与旧 MCP 回归的合同审查

审查基底：`3c3f6e5d33ebc24fe9e3347aceacf2fe3a135707`，
tree `567eaf3f307458c704233ea5f994e9f074ecbf75`。
当前实际资格对象 `403ef008873aa0f728e5ba6f09f5d4c7a6066481`
保留此生产源和原测试，run `52900804993` / job `163774846522`。
本审查没有改它们，也没有追加运行。

## 结论

旧 Native MCP 正例与生产 model-only 合同冲突。正确修复对象是新写的测试设计，
不是生产 Worker 的名称、工具 registry、FinalUse、治理或副作用权限。
错误预期曾导致真实失败；这些失败仍是原版本的事实，不能删除或事后改称成功。

“模型提出一个 function call”“模型 turn 正常终止”和“实际 MCP 工具执行成功”
是三个不同事件。该 Worker 可以收到模型提出的调用，并把 unsupported 输出送回模型，
随后得到正常 final text；这并不表示工具执行了。

## 固定源码证据链

1. `hepta-infer-worker-host/src/native_app_server.rs` 第563–574行：
   实际 AppServerModelDriver 连接名是 `hepta-infer-worker`。
   同文件第710–722、888–890行用既有最终使用能力进入模型 turn/start。
   此能力未被变成任意 MCP 工具授权。

2. `core/src/tools/spec_plan.rs` 第116–125行：
   该名字明确是 deny-only 身份，只能减少能力；返回
   `ToolRouter::from_parts(ToolRegistry::default(), Vec::new())`。

3. `core/src/session/turn.rs` 第1969–1982行：
   `built_tools` 在 MCP、connector、dynamic/core/extension 规划之前
   调用该门，并直接返回空 router。因此不是遗漏某个工具名、额外下划线或服务器配置问题。

4. `core/src/tools/registry.rs` 第561–580行：
   registry 没有对应工具时，产生 `FunctionCallError::RespondToModel` 并返回；
   后续实际 handler / effect owner 路径不会被执行。
   第1066–1070行确定普通 function payload 的文本为
   `unsupported call: {tool_name}`。

5. `hepta-infer-worker-host/FINAL_USE_AUTHORITY_PORT.md` 第95–105行
   写明相同权限上限；模型 turn/start 授权不等于工具 effect 授权。
   `core/src/tools/spec_plan_tests.rs` 第236–253行已有直接单元控制，
   检查此身份既无可见工具，也无注册工具；它不能代替新的完整宿主回归，但确认合同有意如此。

各原件精确 blob 在相邻 `NATIVE_MODEL_ONLY_SOURCE_PINS.json`。
代码搜索仅用于定位，结论均使用3c3固定原件，未将已变化的main搜索结果当受测源。

## 冲突测试的具体位置

`tests/support/native_q24_mcp_live_fixture.rs` 第21–27行将模型 SSE 提议数量
当成 expected_calls；第65–71行要求真实 service.calls、projection.call_count、
failed_call_count 和 event_count 都满足这一数量。Single/Multiple/Failed 三种场景
在 model-only 合同下不可能满足这些前提。Failed 的负数参数尚未进入工具，
不能叫作一次真实 failed MCP lifecycle。

`tests/native_q24_encoder/mcp_training_tests.rs` 的正例随后要求训练一行，
Failed 负例又要求观察到 UnsuccessfulCall；两者都错误地假设工具已经发生。
零调用拒绝是有效训练准入属性，仍应保留。

`tests/native_public_mcp_projection.rs` 要求真实3次MCP调用、6个lifecycle事件、
fast先于slow完成，并在第4次物理工具调用后取消。这条启动路径使用同一个
AppServerModelDriver，因此上述实际调用先决条件同样不成立。
`DriverHost::start_with_mcp_fixture` 只是给真实宿主配置MCP服务器；
它不改变 Worker client identity，也不取消 model-only 合同。

这不是生产代码伪造了观察或测试已成功生成假观察，而是测试在错误先决条件处真实失败。
CI11的原命令、原输出与原版本身份继续保留。

## 最小后继测试设计

仅准备新的独立后继，当前3c3/403受测源不动。

### 1. 保留真正禁止工具的 Native 宿主回归

仍启动真实 Agentd、原 AppServerModelDriver、真实配置的非敏感MCP HTTP服务器，
使用原 final-use authorizer、durable control、capture、Source/Memory/Replay owners。
由模型 SSE 分别提出单个、多个、带会使服务报错的参数、以及没有调用的请求；
分别使用独立 nextest 顶层进程，保留不可重绑的全局 home 守卫。

检查实际出站模型请求无工具可见项，且每个提出的call_id在后续真实模型请求中
对应 unsupported function_call_output。不能仅断言“没有异常”。
真实 service.calls 必须为空，原 opaque public projection 的调用、失败、事件计数均为零。
初始化／列工具次数不能替代物理调用，且不把未调用工具的参数称为工具失败。

仍允许原模型 final text 正常完成；不能由 final text 自述推断工具成功。
用原 observe/save/admit Replay 入口读取同一个空projection，
SingleSuccessfulMcpCall 模式必须明确 CallCount 拒绝。
核真实新 Encoder owner 调用、物理 projection、WAL和 solver 工作均为零，
保留实际读取／解析尝试及费用。不能为通过测试重新标记 batch generation，
生成假的MCP wire，或将 JSON 反序列化成原 observed 能力。

最小修改预计涉及原 `native_q24_mcp_live_fixture.rs` 与
`native_q24_encoder/mcp_training_tests.rs`，另按需要提取独立测试support文件。
四种场景保留为四个明确命名的测试，描述“模型提议被禁止”，不描述“工具执行失败”。
所有既有真正模型推理、双矩阵、FinalUse/WAL、dual owner 和 adoption 正例仍保留。

### 2. 修正公共投影测试的起点和取消条件

`native_public_mcp_projection.rs` 应验证：在真实MCP已配置且模型确实提出工具调用时，
该 Native 路径仍只有模型活动，完整capture/Memory/Replay保留真实空MCP投影；
durable replay不新增模型或工具效果。沿原实际Source、purpose、consumer、revision、
撤销检查，不改权限语义。

取消控制等待实际模型HTTP请求被fixture收到，而非等待不存在的MCP effect。
使用可观测请求屏障／有界真实接收条件后取消，核真实 Cancelled 终态、
无完整成功capture、零工具调用以及已消费模型授权不退款的边界。
不靠长sleep推断已经发出，不注入虚构ServerNotification，不伪造工具receipt。

原“3次工具并发完成顺序”和“工具发生后取消”不能通过重命名变成新的覆盖；
原版本未成功验证这些行为。普通外部路径目前有真实单调用学习及零／多／失败拒绝，
尚不等于完整多工具并发轨迹训练或工具发生后取消的通用覆盖。须如实列为外部后续范围。

### 3. 成功 MCP 的资格归属

新增 `tests/external_mcp_cell.rs` 四项使用显式 ordinary App Server client，
实际治理／effect receipt，原独立Source/Memory/Replay以及选定双矩阵→dual owner。
它承担“真实单次成功MCP可成为训练行”的正例；Shadow仍是Shadow。
不把 ordinary client 名称复制进 Native Worker，不将普通 effect owner 的权限
推断为默认用户训练、发布或采用权限。

只读方案不先声明上述测试成功。后继实现应保留新旧源码差量与旧失败身份，
在独立固定源上运行原 Native完整目标、公共投影目标和新ordinary目标。
当前403运行仍按原断言出具真实结果，不能事后用后继设计更换它的门。

## 变更与验证边界

本文件及pins是静态审查，0 Rust执行、0真实MCP执行、0模型训练。
拟议补丁是测试合同修正，不改变生产工具上限、权重算法、训练质量门或外部权限。
若新的完整宿主回归仍出现编译／运行错误，保留原件并继续修复，不以本论证代替实际资格。
