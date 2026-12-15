# R12 第二阶段：将同代延迟反馈接入真实 durable driver

第一阶段 Agentd 提供 `refresh_native_terminal`，本阶段使现存
`run_intelligence_with_durable_learning` 调用它。原 Observer 请求及响应不可覆盖；
刷新后的提交前驱通过原有 `DurableInferenceControl` 文件及独占 writer 单独同步。

## 顺序与不变量

1. 实际 native driver 完成一次原动作，Agentd 在原 run 槽位仍存在时 Prepare。
2. 原 Observer 请求先落盘，再 Submit；收到的原始签名字节先落盘。
3. 同一存活 owner/generation 内，Refresh 先查原 intent 精确历史，再核验当前授权和原终态。
   它不追加 learning、不重新执行动作。运行槽位可已释放，ledger head 可因其他调用推进。
4. 若返回新 preparation，追加一个 `CommitIntent` 事件，绑定原 attempt、request digest、
   response digest 及新 predecessor，完成 flush/sync 后才发 Commit。
5. 新 predecessor 仍可能遇到下一次 CAS 竞争。此阶段仅允许一个显式 intent；收到明确的
   pre-append/CAS 拒绝返回 `AppendRefused`，不修改已同步 intent，不重新签名或自动重试。
6. 超时、取消、I/O 不确定和未知回复继续保留 `SignedIntentStored`。后续仅查询该 intent 的
   精确历史，绝不因为暂时查无回执就重跑动作或重建新前驱。

`NativeCaptureCommitIntentV1` 不是新许可。原请求和响应逐字节保留，ledger/Observer/Memory
权限仍由同一现存 Agentd owner 验证。Core journal 仅保存有界声明；它不认证签名，也不发起学习。
原 `outcome_signing_payload_v2` 与 `native_terminal_outcome_relation_payload_v1` 绑定用途事实和
原终态关系，不含 append 的 CAS predecessor。改变提交前驱因而不要求重签同一事实，但仍必须
单独记录新 intent；run、action、output、来源与 Observer 签名字节不能借此改写。
同一 intent 的完全相同重放不写文件；第二个不同 intent 无论前一次是否成功都拒绝。

## 容量与完成条件

`begin_native_capture` 原有预算不仅预留有界 response，还要求留下两个最大日志行的空间，
共 16 MiB。实际 `capture_prepared` 从 Begin 到 response、Refresh、CommitIntent 持续持有
同一个 `&mut DurableInferenceControl`，原控制文件也有独占 writer 锁；这段调用内没有其他
控制事件写入。response 的编码上界已由 `256 KiB × 6 + 4096 bytes` 的独立预留覆盖。
CommitIntent 只有最长 128 bytes 的 ASCII native request ID、四个 64 字符的十六进制摘要和
固定 JSON 字段，含日志前缀及换行最多 544 bytes。因此，只要新的 Begin 成功且这段调用不中断，
该路径的逻辑日志容量足以容纳新 intent；不需要为此扩充权限或修改现有预算。

这个证明只针对上述持续独占调用。`begin_native_capture` 对相同既存请求只读返回，不重新
预留余量；它不提供中断后再入的同等保证。通用 core API 允许调用方在 response 和 intent 之间
追加其他事件，且尚未为每个已返回 response 单独锁定 intent 容量；那种调用顺序可以耗尽
余量，返回 `JournalUnavailable` 并在 Commit 前停止。实际 I/O 失败、进程中止及第二次 CAS
竞争也仍可能阻止完成。多次明确 CAS 重试与跨进程 fresh 补交需要后续独立状态机，不能从
本阶段的安全性和容量证明推导出无条件活性。

## 冷恢复与兼容性

`reconcile_capture` 优先查询已保存 CommitIntent 的 predecessor。没有新事件的旧日志仍用
原 Observer 请求的 predecessor，旧 Begin/Response 记录可照常重放。存在未完成 Observer
响应时仅 Query 原 attempt，响应一旦保存也只查历史。

重启后没有 opaque preparation，不能重新证明当时 Agentd 的终态检查，也不能跨新 generation
继续 fresh 补交。本阶段不假装解决这一点。恢复一个已提交 Outcome 的历史回执仍不声称认证了
调用者后来提供的 relation 签名或重新发放当前执行权限。

新 journal 事件是一项追加格式扩展：新程序能读旧记录；不知道 `CommitIntent` 的旧程序不能
读取包含新事件的日志。降级前应保留兼容读取器，不能丢弃新事件来强行恢复旧行为。

原非 durable `NativeTerminalLearningV1` 接口保持原语义。它没有持久化刷新 intent 的契约，
因此本阶段没有在其中偷偷替换前驱。需要可靠晚到反馈的调用者使用 durable 路径。

## 复验与证据

- infer-core 的 `refreshed_commit_intent_is_single_exact_durable_and_preserves_observer_bytes`：
  无 response 时拒绝 intent，错误 attempt/request/response 拒绝且文件长度不变；保存后完整
  请求/响应和 physical record 不变；精确重放不写；第二前驱拒绝；关闭重开恢复；篡入第二 intent
  的磁盘日志冷重放拒绝。
- Agentd `native_feedback_second_cas_race_reports_refusal_without_append`：实际共享 ledger 在
  Refresh 后再被推进，Commit 得到确切 CAS 拒绝，完整记录列表不变。
- 原真实 daemon/driver 测试在 Observer 持久化响应后暂停，释放真实 Agentd run 槽位并由另一个
  已授权 Decision 推进 ledger。恢复响应后断言新 intent 已保存、Outcome 仅出现一次，关闭重开
  caller journal 后用新 predecessor 找回相同 ACK。原 pending 响应场景仍只 Query，不再次 Submit
  或追加，不再执行 provider 请求。

新 predecessor 的已知 ACK 后重开与同一次 Commit 回复丢失后的重开，在 caller journal 中
拥有相同持久状态：日志不记录是否收到 ACK。若 ledger/witness 也相同且 cold history 仍可读，
恢复函数输入一致，因此走相同查询路径。已有 actor 丢回复测试另行验证 caller drop 不撤销已
入队提交。这是组合推导；本阶段没有对新 predecessor 的真实 driver 做提交后丢回复定点注入。

```sh
just test -p codex-hepta-infer-core durable_control::capture
just test -p codex-hepta-agentd native_feedback
just test -p codex-hepta-agentd --test native_terminal_capture_durable_driver
just test -p codex-hepta-agentd --test native_terminal_capture_durable_history
just fmt
```

实际 driver 测试使用受控本地 provider/Observer 及测试凭据；它证明调用、持久化和归属机制，
没有证明真实用户任务的 usefulness 或跨代 RSI。执行结果应以 R12 主协调者保存的测试日志为准。

## 本次验证结果

- Core 定向命令：8 项全部通过、89 项未选，nextest run ID
  `a1722c8f-cb2c-46e1-b46b-8cbb3d8abc6c`。初次 `native_capture` 过滤器未匹配测试，退出 4；
  该次只证明编译成功，不计为测试通过。
- Agentd 焦点组：12 项中 11 项通过，1 项的测试断言错误地要求历史回执仍标记 `Appended`。
  历史回执正确返回 `IdempotentReplay`，其 sequence、event、chain 完全相同。修正测试的完整
  预期对象后，单独复验该项通过。两个 run ID 分别为
  `fe0b19f4-15dd-4c44-a2f1-cbb52c81e6a7` 和 `e47777ec-9ae6-4084-9677-4671988a9c00`。
  这是 11 + 1 的分批通过证据，没有声称修正后重跑整个焦点组。
- 真实 source-built `codex` CLI 构建成功，耗时 18m43s；两项 driver/history 目标随后编译成功。
  在本云 Linux 执行时，两项均在原 Agentd 启动的 Unix 控制套接字处返回 `EPERM`，未进入捕获
  路径；nextest run ID `7665d438-b38e-4262-b4f4-fb935d798554`，0 项通过、2 项失败。
  最小探针确认 `socket(AF_UNIX, SOCK_STREAM)` 的创建就被环境拒绝，尚未选择路径；不是 `/tmp`
  目录权限问题。没有跳过测试、替换真实 driver 或放宽运行权限。

因此两项真实进程集成仍是 qualification-pending，须在支持 Unix socket 的 HeptaRuntime Linux
执行上述原命令。编译成功与单元测试通过不替代这项待完成的运行证据。初次编译还移除了测试中
没有声明为依赖的 `pretty_assertions` 导入，沿用已有标准断言；没有为此增加依赖或放宽校验。

已执行 `just fix -p codex-hepta-infer-core -p codex-hepta-agentd -p codex-hepta-infer-worker-host`，
9m29s 后退出 0；存在警告，不能表述为零警告。包含已有大错误类型、未用成员，以及本次内部
`Operation` 包装的 `large_enum_variant` 提示；队列仍按原请求容量有界，没有把该布局建议
改成新的权限或执行行为。Clippy 自动触及的两处无关 compaction 方法引用替换已还原。
随后 `just fmt --base 7f467abbd6d64bf4c939010d2f0863499f3fd09c` 与 `git diff --check` 均退出 0；
格式化也包含已经提交的第一阶段源文件。遵循仓库约定，没有在 fix/fmt 后重复本云测试。
