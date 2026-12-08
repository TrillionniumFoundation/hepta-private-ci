# 最后一次真实来源检查之后的模型时间门

状态：PRETEST。独立审阅指出两个窄边界：Memory 的原时间方法在取样后仍检查 Registry；两模型 consumer 进入后，来源刷新自身也可能等待到模型到期。

本阶段依赖 cells 的 `503c7c342` opaque Replay immutable-time 接口。只增加封闭 `final_current_unix_milliseconds`：先运行原 actual current/cut/Registry/Replay 检查，再从同一个真实 `RegistryMemoryAuthorityV1` 自身 protected clock 取得最后时间，最后复核该实际 owner 原窗口、每个原 grant/Memory 时间和真实 Instant Replay deadline。没有 caller 时间、外部时钟注入、旧 view fallback、续租、重签或期限延长。旧 API 保持。

原冷读、已签 source-session 和 gen3 累计来源的三处 numerical-source callback 均使用此窄方法，所以不依赖另传 owner.clock 与 Memory 的相同性假设。完整 receipt/Artifact 哈希没有在最后取样后重跑。

ModelUse 与 ModelUpdate 的实际 Registry consumer 之后调用该 source-entry，再以其最终真实时间核两份原 lease 的 issued/expires；只有这以后才进入数值。权限撤回仍遵循原 bounded consumer-entry 语义，并不声称计算期间原子不可撤销。

新增真实时钟机制测试分别让 ModelUse、ModelUpdate 在 source 刷新内跨过原 5 秒窗口：明确断言 source callback 恰好进入一次、实际 source lease 仍通过、最终错误确为 Expired、数值 callback 为零。原同 Registry 实际撤回及数值返回后撤销保留测试继续有效。测试尚未运行。
