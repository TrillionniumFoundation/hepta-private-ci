# InferenceOnly Cell 更新合同：实际回归验证

在固定主线 `a8119162d689c9b5ee950ff85bad29226a501c78` 的隔离检出中，
`InferenceOnly` 角色绑定 Cell 的更新提案现会在 learner 调用前被拒绝。
修复覆盖普通 Temporal V2 与 mixed 分区，并在真实文件 journal 重开后保持。
`OutcomeProposal`、`OnlineConstrained` 与 `BatchCandidate` 仍可提出候选；提案本身不采用候选。
本次关闭更新模式与提案入口不一致的具体缺口，不把合同回归等同于学习收益或完整 RSI。

## 实际执行

HeptaRuntime 配置的 ROG 执行，Rust 固定为 `1.96.0`。新隔离源码由 GitHub 获取，
逐字节核对三份基线文件；复用既有构建缓存，未覆盖旧工作树源码。
真实 durable job 为 `1a2c1e2a977-49c7-161c7`。

| 阶段 | 实际结果 | 命令耗时 |
|---|---|---:|
| 原始更新入口配合两个新回归 | 两项均失败，退出码 100 | 9.382 秒 |
| 修复后 `just test -p codex-hepta-neuron --locked --retries 0` | **368 通过，0 失败，0 跳过** | 13.938 秒 |
| `just fix -p codex-hepta-neuron --locked` | 退出码 0 | 11.301 秒 |
| `just fmt` | 退出码 0 | 0.184 秒 |

反例阶段使用 `-E 'test(inference_only_)'`，保留新测试，仅将生产更新入口还原为
基线。确认两个指定测试发生断言失败后，恢复候选源码并执行全目标 crate。
编译失败、未发现测试和启动错误均不能满足此反例检查。

三份源码在测试、fix 和 fmt 前后字节完全相同；远端收回源码已与本地待提交源码
逐字节比较。依仓库 AGENTS，fix/fmt 后没有重复测试。此次没有运行全 workspace，
也未将此前消费者编译或 HIA 运行计入本次结果。

## 保存证据

- [VALIDATION_RESULT.json](VALIDATION_RESULT.json)：固定基线、命令、耗时、三文件前后身份及测试汇总原行。
- [FINAL_STATUS.json](FINAL_STATUS.json)：成功终态、完整且持久输出、终态发布确认。
- [LOG_MANIFEST.json](LOG_MANIFEST.json)：原始与公开日志字节数、SHA-256。
- `*.stdout.log.gz` / `*.stderr.log.gz`：完整输出，仅替换验证目录与 operator home 前缀。
- [COLLECTION.json](COLLECTION.json)：32,205 字节原始 bundle 的单次完整读回与校验。
- [RESOURCE_OBSERVATION.json](RESOURCE_OBSERVATION.json)：资源发现范围，readiness 与实际分配执行分列。

原始 bundle SHA-256 为
`f4c0a1ca8f5b3031ff0740e237f43e3bdf030702a442489df78b3a75723d1037`。
公开日志经过上述路径脱敏，不将公开日志摘要写成原始日志摘要。
