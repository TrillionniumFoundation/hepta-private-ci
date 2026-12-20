# F19-01 / F19-02 最小恢复设计补充（Batch20，静态）

本文件响应 ROOT 的单独要求，沿用固定 9b849 发现，保存最小修复和正常冷恢复回归需求。前批 REPORT Git 1624631353ad5583caa861412fe655bee49b1d39、REGRESSION_PLAN Git 38d982fe85448cd71c81b7d05ad75b8a94941499、DELIVERY Git 410db3d50a9e2ed4448fd5f55b54fcef07a32b0e 保持原字节。没有应用补丁、执行测试、构造利用或修改共享生产候选。当前分支是否已另修复应由 ROOT 的实际 preimage/CI 回执决定。

## 1. F19-01：显式取消必须完成同一 durable restart claim

原控制 stop/kill 只把 slot.restart_pending 清掉；canonical main restart state 的 pending 仍持久存在。exit finalization 不完成这个 claim，冷开 Supervisor 在无 runtime 时会按 durable pending 再投影为 restart_pending。现有 paired stop/kill regression 仅覆盖同实例，不覆盖其后的冷恢复。

主要证据：

| 固定路径 | 原 blob | 已读范围与作用 |
|---|---|---|
| codex-rs/hepta-supervisor/src/control.rs | 0a35de0e7e322e6b95550d4c81492fa4594511ea | 70–168，显式 stop/kill 与 restart 内部调用 |
| codex-rs/hepta-supervisor/src/restart_budget.rs | 84970b5800a14142aa6a78bf04406d8aa8a6b864 | 105–112、139–169，canonical claim 与 complete |
| codex-rs/hepta-supervisor/src/recovery.rs | 039992f36735a70d88f76937ec4152ec69e2d187 | 69–92，冷恢复 pending 投影 |
| codex-rs/hepta-supervisor/src/tick.rs | 39983cb9cf42d76e277986eb16da656aedb0b1bb | 54–77、300–352，tick/finalization |
| codex-rs/hepta-supervisor/src/supervisor_tests.rs | 6481483e862819f576c7d59e59d64ecc01d46b9c | 1738–1830，当前 paired stop/kill 测试 |

最小设计是在已有合法外部取消准入之后，持久完成或显式取消相同 canonical claim，同时保留已消耗 attempts 与 window。不要把 complete_restart 无条件插入共享 stop_slot：restart_slot 可能先创建自己的 claim，再调用 stop_slot 终止旧进程，这种内部停止不是用户取消 replacement。可用明确的内部/外部意图参数或独立 cancellation primitive，避免隐式依赖调用顺序。

持久取消与 runtime signal 是两个不同结果。写入失败就不能报告取消已经 durable；signal 成功也不证明 process 已退出。新状态必须按原 registry/lease/generation/withdrawal 条件决定下一步，不得因取消而重置 restart budget 或扩大 mutation authority。

普通回归用同一个临时目录、现有 FakeDriver 与合法 active release：

1. 合法 pending claim → 显式 stop/kill → 原 process 的精确 exit → 关闭并冷开 Supervisor。旧 claim 不再自动恢复 replacement，attempts/window 保持。
2. 内部 restart 创建 claim 后需要停止尚未 ready 的旧 process，冷恢复仍保留该 restart 意图；fresh exact replacement health 后才完成 claim。
3. cancellation journal 写入失败、重入和 crash 边界：返回 honest pending/unknown，重开不丢状态，也不因重复取消重复消耗或重置预算。
4. generation 改变、release 撤销、signed recovery-required 等原门保持拒绝；paired companion 停止顺序、peer 隔离不变。
5. 不把此前 F18-01 的 with_slot/preflight 问题混入成功证明；固定 snapshot 的其它门可能阻止实际 replacement，静态取消缺口不等于已观察到异常启动。

## 2. F19-02：spawn 与 lease 发布之间必须始终有 cleanup owner

start_release_slot 已得到真实 spawned handle，但 write_lease 失败时 best-effort kill 返回被丢弃，转换 Failed 后返回；handle 尚未安装到 slot.runtime。Unix kill 只发 signal，不观察退出。generic Adoption::Adopted 的 Failed/Stopped 分支也有安装 owner 前的 fallible signal；实际 Unix adoption 仍要求精确身份/健康，不能把 generic 分支存在当成真实 Unix 一定可达。

主要证据：

| 固定路径 | 原 blob | 已读范围与作用 |
|---|---|---|
| codex-rs/hepta-supervisor/src/recovery.rs | 039992f36735a70d88f76937ec4152ec69e2d187 | 148–190、236–282、290–322，adopt/spawn/write_lease 错误 |
| codex-rs/hepta-supervisor/src/unix.rs | 3e20677cb1644c17d0a42af9d1e4e99bf70abccc | 75–88、118–157、214–257、315–327，实际身份/driver |
| codex-rs/hepta-supervisor/src/unix_process.rs | 08bd574d700bbceda5c9625ded35604572a0f2b7 | 25–62、103–116，signal 与 observation 区分 |
| codex-rs/hepta-supervisor/src/exit_finalization_tests.rs | 65bfca10d48e95f9550b87e7efc9294467a7b263 | 107–275，已退出后的重入清理 |

最小设计首先为“已 spawn、lease 尚未确认发布”保留明确的 runtime/cleanup owner，保存当次 identity/handle 和 bounded retry/精确退出观测。发出 termination request 后直到真实 exit 前，不丢 owner，不以 Failed lifecycle 代替 stopped 证明。若操作已 adopt，同样先保留 owner 再做可能失败的终止步骤。

该状态不能未经证明复用严格已发布 lease 的 unlink 路径；区分 lease 确定未写、写入状态不确定、确定已发布，并保留原 read-only recovery 与精确身份规则。不以 absence of lease 推断 process 已停止，不改为宽松 PID 杀进程，不放松 Unix adoption。

普通回归通过接口返回可控错误，不需要网络或破坏外部系统：

- spawn 返回 handle、lease writer 返回失败、signal 成功但 exit 尚未观测：后续 tick/retry 仍拥有同一 identity，状态不是已停止。
- signal 返回错误：保留 cleanup owner 和可重试 phase，冷恢复不能无依据宣称 termination 完成。
- generic exact-adopt fixture 在 Failed/Stopped 分支 signal 失败：owner 保留；真实 Unix 的 identity/health 门原样测试，不为覆盖该分支而放宽。
- 观察到精确 exit 后才做 terminal finalization；原 registry/unlink 重入 witness、不重复 signal/poll 与 peer 隔离回归继续成立。
- 分别测试“lease 确定未发布”和“发布结果不确定”，不能只用一个 boolean 合并事实。

## 3. 验证与归档

两个修复均为普通功能恢复设计，不推断历史 OOM、遗留进程或任何已执行任务的根因。H/native/cloud 操作本批为零。生产实现应由 ROOT 在隔离 checkout 内先核 preimage，再使用 just test、just fmt；若引入依赖才触发 just bazel-lock-update / MODULE.bazel.lock。未拿到正常编译/测试/CI 回执前，修复状态仍是 proposed。

本文件不修改 F19 冻结发现、旧源或任何原失败记录。F20-01 的 critical store readiness 是另一个 owner 可用性问题，不能用修 supervisor 的结果把它一并标完成。
