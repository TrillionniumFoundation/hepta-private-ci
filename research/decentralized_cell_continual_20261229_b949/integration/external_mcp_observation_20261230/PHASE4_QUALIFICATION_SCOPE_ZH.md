# 外部普通宿主回归源码与待执行资格

本批基于生产检查点 `ba680890dbabf350cd16af612afdc0a3bc13a591`，由 `42ca0e2085d1f8cfda258dd8b2ff43e20a647a8c` 的真实客户端 API 与现有仓库依赖接成。以下是待执行断言和静态接口检查，**没有运行 Rust、CI、模型或科学任务，不得写成通过**。

## 实际外部正向路径

新的 `tests/external_mcp_cell.rs` 是独立 Linux integration target，4 个顶层测试，每个由仓库 nextest 在独立进程运行。共用原 `native_capture_driver_host.rs` 启动真实 Agentd、同源 App Server 和已配置 MCP HTTP fixture；不调用或改名其中原 `AppServerModelDriver`。另建的 ordinary client 从真实 Agentd session ingress 接入，保留原 client owner 配置和实际工具路由。生产 capture 本身接受用户原有连接，不新建或改变客户端身份。

正例断言同一次真实调用满足：HTTP MCP 实收的 call ID/arguments 与公开始终记录一致；完整原 TurnStartParams 与 opaque exchange 字节相等；原 home 治理库只读打开，原完整 receipt、sequence 与 ActionId 实读相等。此真实配置安装的治理模式是 **Shadow**，不称其为 Enforce、评价收益、来源许可或物理编码 FinalUse。

随后单独通过实际 Memory owner Store/Replay grant，把原 opaque Replay 交给有限分类 profile。未知映射和错 parameter scope 在 Encoder 前拒绝。实际 base/adapter/current semantic 由真实 artifacts owner 加载两份同一 current head 句柄；新外部 opaque plan 接原签名 FinalUse 与 worker WAL。独立整数标量表达式校对两矩阵输出，不使用 Echo 或预先算好的 hidden 充当输入。原 request ID、完整每字节输入、generation 与 encoder identity 对应真实 batch。

同一行先证明 single-gate host 不能接受新入口，再进入原 `new_dual_q24` 与真实 writable Cell owner。空分区拒绝、两个原目标严格下降、原 dataset/head 身份、初次 solver/双门成本、精确 retry 零新 solver/门检查和实际 WAL cold readback 都保留。重复物理观察必须拒绝，总计仍仅两次矩阵投影。实际撤回 Replay 后观察/候选来源复验失败；原 CellState snapshot 保持不变。本批没有自动 publication/adoption。

三个拒绝用例分别使用新的独立 ordinary host：零 MCP、多个 MCP、失败 MCP。多个/失败时继续读取原外部 terminal，校验外部动作确已执行，不把 capture 拒绝当作效果撤回。它们没有构造可训练观察、Memory grant、Encoder plan 或 Cell candidate。原 CI11 Native MCP 失败测试没有删除、改成 skip 或放宽断言。

## 有界解析与成本

Neuron `trajectory_external_mcp_tests.rs` 新增 4 个 parser-only 控制：完整输入与公开结果字节的不同绑定、namespace/request/effect identity 不符、失败/变更/多余 lifecycle、容量/JSON 失败成本。合成 JSON 明确只是无权限解析 fixture，不能创建原 observed/Stored/Replay；真实正向测试才从原 owner 原件进入。Neuron 使用既有直接 dev dependency 的 `pretty_assertions`；Agentd 使用已确认的 `std::assert_eq!`，没有为宏加依赖。

解析成本为提供字节、decode 尝试、始终记录检查与适配时间；成功 4 decode / 2 lifecycle。观察和 proposal 的 parse/Encoder 字段保留同次历史成本，不能重复计为新 useful work。prepare 的失败返回原物理准备错误；已有解析成本仍在借用的 `ExternalMcpCellReplayV1::parse_attempt()`。准备文件/owner I/O 和完整外部工具/模型/网络成本不在这些计数内，不称完整 PoUW 账单。

## 待执行资格

当前新增 4 integration + 4 unit 测试，数量只是源码计划值。没有新增第三方或内部依赖、Cargo/lock、Bazel lock、权限开关或任务。新 support 均在 tests/support，避免被 Cargo 自动识别为空 test crate。原 Agentd BUILD 的 `codex_rust_crate` 已支持 tests/support、原 native_terminal support 与 source-built CLI；本批没有新增 include_bytes/data。

根代理统一冻结实际源与原生队列后，至少执行：

```text
just test -p codex-hepta-neuron --lib -E 'test(trajectory_external_mcp::tests::)'
just test -p codex-hepta-agentd --test external_mcp_cell
```

实际 App Server 必须来自同一固定源的 CLI。测试后根代理按仓库要求统一执行 scoped just fix 与最终 just fmt，之后不重复测试冒充同一冻结资格。本分支没有运行这些命令。

取消/未知 transport、审批交互、来源变更和完整文档容量拒绝保留生产 fail-closed 路径；这 4 个实际宿主测试不声称覆盖取消/每个执行时点的并发撤回，也未验证 pretrained 模型、跨任务收益或部署。完整 Memory 文档另有 64KiB 上限；capture 合规不保证后续 Store 容量合规，失败/部分 Source append 必须按真实回执保留。
