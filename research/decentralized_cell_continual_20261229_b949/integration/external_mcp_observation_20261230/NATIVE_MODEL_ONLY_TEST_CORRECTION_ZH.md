# Native model-only MCP 回归的合同修正

## 固定范围与状态

本补丁仅修改三个既有 Rust 测试/fixture，父提交为 `3c3f6e5d33ebc24fe9e3347aceacf2fe3a135707`（tree `567eaf3f307458c704233ea5f994e9f074ecbf75`）。生产源码、原 `hepta-infer-worker` 身份、工具路由、FinalUse、Memory、WAL、Cell 准入与 Cargo/Bazel 依赖均保持原字节。本补丁没有执行 Rust、CLI、模型或科学实验，也没有激活新 CI。

正在执行的 qualification source `403ef008873aa0f728e5ba6f09f5d4c7a6066481`、run `52900804993` / job `163774846522` 是独立不可变对象；本补丁不进入该次运行，不改写其结果。该编排对合法 nextest slow summary 的已知解析限制也不在本补丁修改；须在后继使用独立审过的解析修复。

## 原测试前提为什么不成立

固定父源的 `core/src/tools/spec_plan.rs` 为 `hepta-infer-worker` 返回空 registry 与空 model-visible tools。 `core/src/session/turn.rs` 在 MCP/core/extension 发现之前即走该门。 `hepta-infer-worker-host/src/native_app_server.rs` 实际使用这个 client name；其 `FINAL_USE_AUTHORITY_PORT.md` 明确限定模型推理权限。仅配置 MCP 地址或签发原 turn/start 许可不能给该 Worker 增加任意工具副作用权限。

因此，模型 SSE 提出的工具调用与真实 MCP handler 执行不是同一事实。原 CI11 已实际观察到 unsupported call 和物理调用 0，旧测试却期待 1 或 3；正确修复对象是测试的执行权限前提。生产合同与完整审查见同目录 `NATIVE_MODEL_ONLY_CONTRACT_REVIEW_ZH.md`、`NATIVE_MODEL_ONLY_SOURCE_PINS.json`（这些文档发布于独立证据提交 `53aa5a54b406db14687b861d574b55692f545917`，不假定它们已存在于本补丁父树）。

原 CI11（source `1526946ea08eeb388925e570ac286d2c4ae7acb2`、run `52884739967` / job `163721927327`）的 5 个失败、重试、未执行 fix/fmt 原记录仍由原证据提交 `9259b8174b97ac7763dcfdcb09c4646fb40ccb25` 保存。本次不删/skip 失败档案，不将其变成通过，不修改成功标签或工具权限。

## 三个文件的实际变化

| 文件 | 修正后的证据 |
| --- | --- |
| `tests/support/native_q24_mcp_live_fixture.rs` | 保留 single / zero / multiple / failed-service-arguments 四种原模型提案场景，仍经实际 Native driver。读取真实模型 HTTP 请求，逐请求断言 `tools == []`；逐原 call ID 核对真实 follow-up 的 `unsupported call: mcp__native_projectionvisible_add`，拒绝成功标记；实际 HTTP MCP handler 调用数为 0，opaque public projection 的 calls/failed/events 均为 0。 |
| `tests/native_q24_encoder/mcp_training_tests.rs` | 四个顶层函数继续各有独立 nextest 进程与真实 home。真实 capture → Store → Replay grant 后，选定两矩阵/FinalUse encoder 的原准备仍执行；空 public projection 在原 parser 以 `CallCount` 拒绝。保留真实解析成本、encoder attempt None、backend entries 0、projection invocations 0、execution receipt None 和实际 WAL sequence 0 的读回。 |
| `tests/native_public_mcp_projection.rs` | 保留原三个工具提案输入、真实 capture/terminal/durable record 深度相等、跨 Memory owner/目的/revision/撤销检查及原请求幂等重放。取消改为等待真实模型 HTTP 收件记录，再取消同一个 Native turn；断言 Cancelled、无捕获、物理 MCP 调用 0。 |

名称中的 Failed 场景现在准确指向负数 service arguments；在此 Worker 的权限下服务根本没有执行，故不能称其为“真实失败 MCP 调用”。旧 fixture 模型的最终文本不作为调用成功证据；其内容保持原样，所有副作用断言只读取真实 handler 与原公开事件。

取消回归使用有界 10 秒 HTTP 接收等待与延迟响应作为屏障。到达证据来自真实 `ResponseMock.requests()`，不是睡眠时长；即使接收等待失败也取消原 turn。30 秒响应延迟只用于保持该 HTTP 请求未完成，正常测试不等待这 30 秒结束。尚未执行该回归，因此不声称实际取消时延或硬实时保证。

## 数量、覆盖与后续资格

`native_q24_encoder` 仍有 18 个顶层测试：10 owner + 1 原真实 Q24/dual/publication 组合 + 3 adoption + 4 model-only MCP 拒绝。 `native_public_mcp_projection` 仍是 1 个顶层测试。四种 MCP 模型提案场景没有合并到一个 home 内；总计数不变，仅五个顶层名称按真实合同改名。

新的成功 ordinary MCP 路径由父提交已有 `external_mcp_cell` 的四个真实宿主回归承担：唯一成功调用、零调用、多调用、失败调用。它使用明确的普通 effect owner 与实际 effect receipt，并保持 Shadow 范围；本补丁没有证明这些新回归已通过。旧 Native 用例原先期待的真实并发工具完成乱序、真实 MCP 副作用之后取消，不能由本次模型取消回归替代；如需这些覆盖，须在普通外部 owner 路径另设真实回归。

资格应针对未来唯一固定后继 source，继续运行完整 target，而不以函数过滤排除不方便的测试：

```sh
just test -p codex-hepta-agentd --test native_q24_encoder
just test -p codex-hepta-agentd --test native_public_mcp_projection
just test -p codex-hepta-agentd --test external_mcp_cell
```

之后按仓库规则做 scoped `just fix --tests` 与最终 `just fmt`；不在最终修复/格式化后重跑测试。既有同源 CLI 与原始 nextest 日志/精确数量验证仍由资格编排负责。当前仅静态源码审阅与 3 原件 + 3 候选的完整字节/Git blob 核验，不把它计为 Rust 通过。
