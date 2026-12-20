# Batch19 窄功能回归建议（静态、未执行）

## F19-01：显式取消与持久 restart claim

当前调用链以固定源码身份见 CROSS_CHAIN_FINDINGS.json。现有 paired stop/kill tests 证明同一 Supervisor 实例内不会立刻替换；缺少其后冷开 supervisor 的同一持久状态检查。

建议补一个明确的取消原语，完成 canonical main restart claim，保留已消耗 attempts 与窗口。它应只服务经过原有准入的显式 stop/kill 取消意图。内部 restart_slot 在创建 claim 后可能调用 stop_slot，因此不能把 complete_restart 无条件插入共享 helper。持久化失败应保持可重试、报告未完成，不能以 slot.restart_pending=false 代替 durable acknowledgment。

普通功能回归建议固定四组：

1. 已有合法 active release 与 pending restart，显式 stop 或 kill 经原控制准入，确认原进程退出后重建 Supervisor；应没有旧 claim 自动恢复为 replacement，attempts 数不回退。
2. restart_slot 自身为尚未 ready 的旧进程调用内部 stop 时，仍保留自己的 claim；replacement 成功达到 fresh exact health 后才完成该 claim。
3. canonical cancellation journal 写失败时，不返回“取消已完成”；重开能看到原 durable 状态并保持真实 pending/unknown，而不是默默重置预算。
4. generation 已变、已观察 exit、撤销 release、signed recovery-required 等原拒绝条件仍拒绝；取消意图不增加任何 mutation authority。paired companion 的停止顺序与 peer 隔离仍保持。

这些都是同进程普通 fake driver/临时目录生命周期回归，可在 ROOT 已隔离 checkout 上实施；本批没有运行，也没有提供网络触发或利用步骤。

## F19-02：成功 spawn 后、lease 持久化前的 cleanup owner

最小改动需先明确所有权状态。原 write_lease 失败前已拿到真实 handle；best-effort signal 与 Failed lifecycle 不证明 child 已退出。建议显式保留“已 spawn、lease 尚未确认发布”的 owner，并给 cleanup 请求、失败、重试和 exact exit observation 一个有界路径。该状态不能未经证明调用只适用于已发布 lease 的 strict unlink 逻辑。read-only recovery 不可由租约缺失推断 prior kill 已完成。

普通回归应通过 driver/lease writer 的可控错误返回验证：

- spawn 返回 handle 后 write_lease 失败，signal 成功但暂未观察 exit，owner 不被当作终态丢弃；下一次清理仍能取得相同 identity。
- signal 返回错误时，保留 owner 与 retryable phase，不发表 Killing 已成功或 Stopped 已证实。
- 已精确 adopted 的 generic driver 在 Failed/Stopped 分支请求终止失败，仍留有当次 runtime owner。真实 Unix adoption 的精确身份/健康条件必须原样保留，不能为了进入测试而放松。
- 最后观察到精确 exit 才发布终态；已有 exit_finalization_tests 的 unlink/registry 重入 witness、不重复 signal/poll 及 peer 隔离继续通过。
- 新状态对“lease 写入尚未发生”和“写入状态不确定”分别处理，不能把二者混为已证明的 absence。

本批只提出状态合同及回归范围，未生成或应用生产 patch。

## 数值训练与消费者回归

memory_cell_lab 的数值训练、bundle 保存、独立加载已在源码实现；应作为 qualification fixture 的正例，保留 Train/Select/FutureA 分隔与当前 revocation reader。模型比较必须保留 frozen shadow readout 的负排序。若未来声称产品训练闭环，应增加真实数值 checkpoint 输入到现行生产 loader 的一次固定合法使用，并把训练前后参数摘要、解码后参数和 forward 数值连在同一证据链；不能复用合成 task-BP receipt 或小型 hashed-word lab 的报告来代替。

现有 runtime cold recovery 要求重新构造 model port，故测试应分别断言数值参数的来源与 journal/witness 状态；不要把恢复 runtime 状态称为恢复 optimizer 或新训练权重。大 shard 的 GeneratedReader 零流只能用于读取边界测试，真实模型指标须另有真实 tensor 与运行回执。

## 执行规则

ROOT 是唯一执行者。按当前已读 AGENTS 规则，Rust 测试应走项目的 `just test` 入口；格式化使用 `just fmt`。若后续修改依赖，需要 repo root 的 `just bazel-lock-update` 以及对应 MODULE.bazel.lock。本批没有直接 cargo test、编译、资源操作或任何测试通过声明。先核实际 checkout 版本与 preimage，再实施窄修复；不可把冻结 9b849 的审阅计作新分支已有修复。
