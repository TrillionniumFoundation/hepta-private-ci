# Network 配置提交时保留诊断状态：独立窄审

## 结论与执行范围

已完整阅读固定候选的 runtime 后像、生产差分、四个新回归定义与同 gate 的旧实现对照，并接合原 ConfigState、BlockedRequest、共同依赖和正常门合同。在这个范围内，未发现需要阻止正常 Rust 门的确定源码错误。结论为 **SOURCE_ONLY**，不是编译或测试通过：本次没有执行 Rust、AST、编译、测试、H、模型，也没有修改候选或普通 Git ref。四个新测试与正常 crate 门均保持 UNRUN。

候选完整包为 `f363b1e5751fd5b7aec718fcbcf6c62a481f787b`，276709 B / SHA256 `9c84bad298ed6938118757edc96a160f1a0cc64e3eeec725edf70acd97bd80c0`。共同来源包为 `d1ef1c5cf05a5221c743f1c03c6fcf88a5d74f30`，1495053 B / `eb6a3f203b79c267007d2810486c4c8e3b43bbb4df79a492a0b8edfd95b906ce`。研究基线固定为 `8fa45dd4e2383a6a1aafb4d6cb9cf07c77af0521`；对其它树应用前仍须核 exact before 和新路径不存在。

| 原件 | bytes | SHA256 |
| --- | ---: | --- |
| before runtime.rs | 76402 | `6468bcf3af812f7789d7ce55824a97c5d058da9590601e5f081a838ba548ad97` |
| after runtime.rs | 76916 | `5721057a66dea8166a2926820b34f9491f55950dfc66945cddc106ea024e9ca8` |
| runtime_config_commit_tests.rs | 7125 | `34eb1314f8fc6c175b6e7d3d5fff36f86a732e5f69f0439ae733fb0d7073e58f` |
| COMPLETE.patch | 12049 | `49e972e8073f97e6e41313e1a3c5e5a0e70f373818d9c639c03297a3ee2c2c92` |

## T1：原状态与真实更新入口

这里保留的是有界的 blocked-request 诊断队列和饱和累计计数，不是费用、token 或 NDU 账本。`record_blocked` 先按原规则完成 reload，写入当前 execution scope，然后在同一个 `self.state.write()` 内 push_back、对 `blocked_total` 作 saturating_add，并按原 200 条上限裁剪。外部 observer 的 await 发生在释放状态锁以后。`drain_blocked` 在相同写锁内取走当前队列，但不重置累计计数。clone 共享同一个 Arc<RwLock<ConfigState>>。

旧配置提交有三个不同的遗失窗口：`force_reload` 在最终写锁内复制当前队列，却没有复制累计计数；`update_domain_list` 在编译前复制队列和计数，最终只检查 policy/constraints 是否变化；`reload_if_needed` 也在早期读锁内保存诊断字段，随后才获取最终写锁。期间实际 record 或 drain 不必改变 policy/constraints，所以旧 policy 重试条件不能阻止覆盖它们。

原 `replace_config_state` 已在最终写锁内复制两个字段，本候选没有改变它。其它诊断入口、队列上限、饱和规则、drain 的含义和 observer 顺序保持原字。

## T2：最终写锁内的保留性质

三个受影响入口现在都在取得最终写锁后，从当前 guard 复制 `blocked` 和 `blocked_total`，随后立即替换整个 ConfigState。复制两字段与替换之间没有 await，其他 record/drain 无法在这段写锁内交错。

因此，每一次实际配置替换保留的是该替换前最后一个锁内状态的诊断字段：若 record 先完成，则其记录与计数被复制；若 drain 先完成，则复制排空后的队列，而累计计数仍保留；若 record/drain 在配置替换后获得锁，则它们直接更新新配置所持状态。这给出逐次替换的保留性质，不要求早期 policy snapshot 同时覆盖诊断状态。

`update_domain_list` 原有 config/constraints 比较及 retry 仍在同一位置；不匹配时仍释放锁继续原循环。新复制只发生在该检查通过之后。`force_reload` 和 lazy reload 的 reloader 调用、credential broker configure、policy diff 日志及错误传播顺序均未改。生产路径没有增加新的 await 或新的锁。

这不证明多个并发 reload 提案按外部版本顺序提交，也不把 credential broker configure 与 ConfigState 替换变成一个跨对象事务。原日志可能先于状态提交，取消也可能发生在两者之间；本候选只修复每次最终替换时诊断字段的保留，不扩大成这些既有语义的修复。

## T3：测试 gate 与锁作用域

新增 gate、字段和调用均在 cfg(test) 下，私有 sibling 模块不新增 public API。gate 通过 Arc 随 NetworkProxyState clone 共享，并在构造时初始化为 None；手写 Clone 已复制该 Arc，手写 Debug 不要求 CommitGate 实现 Debug。非测试构建没有这些字段或 hook 调用。

`pause_before_commit` 在一个以分号结束的语句内 lock、处理 poison、take 出 Option；标准 MutexGuard 在随后 send/await 前已经释放。进入 gate 时尚未取得最终配置写锁，也没有保留早期配置读锁。故等待 resume 时没有持有该标准 Mutex 或配置 RwLock。one-shot gate 在并发操作开始之前已被取走；并发 record/drain 的内部 reload 不会再次等待同一 gate。

FixtureReloader 的 maybe_reload 同样在生成 async 返回体之前同步 take 出 next。lazy fixture 只提供一个新状态：实际 current_cfg 消费它并进入 gate，后续 record/drain 看到 None。forced fixture 和 NoopReloader 的接合没有改变真实被测入口。oneshot sender/receiver、ConfigReloaderFuture 与 spawned future 的所有权从源码上相容；未发现确定借用、Send 或可见性错误，但这不能代替 Rust 编译。

## T4：四个回归的辨别力

| 测试 | 完整真实路径与握手 | 区分的原缺陷 |
| --- | --- | --- |
| forced_reload_preserves_total_after_buffer_drain | record_blocked → drain_blocked → force_reload，核空队列且 total=1 | 原 force_reload 用 fresh state 的零覆盖累计计数 |
| domain_commit_preserves_a_concurrently_recorded_request | 实际 add_allowed_domain 编译完成、最终写锁前发 entered；完成真实 record 后才 release | 原早期队列/计数 snapshot 遗失晚到记录；同时核新 allow policy |
| domain_commit_does_not_restore_entries_drained_during_compilation | 实际 add_denied_domain 在同一位置暂停；真实 drain 完成后 release | 原早期 snapshot 复活已排空记录；同时核新 deny policy |
| lazy_reload_commits_current_telemetry_after_drain_and_new_record | 实际 current_cfg 消费唯一 reload 并暂停；真实 drain old、record late 后 release | 原 lazy snapshot 复活 old 并遗漏 late；同时核新配置和 total=2 |

后三例不是用一次 yield 推测时序：entered 只在真实入口完成相应编译/读取、即将申请最终写锁时发送；测试收到它后完成 record/drain，再释放 resume。五秒 timeout 仅用于 fixture 失败诊断，没有更改生产期限。测试检查真实队列、累计计数和 policy/config，不只检查辅助 flag。

`assert_telemetry` 对事件序列使用 serde_json::to_value 的完整序列化结果比较。这个范围有一个明确限制：BlockedRequest.execution_id 带 serde(skip)，因此该断言不覆盖该字段。四例构造时它为 None，生产修复使用完整 BlockedRequest clone，未发现因此出现的确定错误；但不能把该 JSON 断言写成所有内部字段均已覆盖。当前测试也不覆盖队列达到 200、累计计数饱和、不同 execution_id 或所有并发 reload 组合。

## T5：旧实现对照、既有测试与正常门

`qualifications/BEFORE_WITH_SAME_GATE.runtime.rs` 保留原生产诊断赋值，只加相同 cfg(test) sibling/字段/Clone/构造及三个 hook。完整 FIXTURE_SUPPORT_ONLY.patch 随本审阅保留，可以纸面复算四个原反例；这不是负测试已经运行的证据。正式 before/after 的旧 inline test module 完整原字一致，封包时另做精确文本核对；不把这项字节核验称为 Rust 测试。

COMPLETE.patch 仅两个路径，239 added / 18 removed，共 257 changed lines。Cargo、锁文件、BUILD、权限、费用、阈值、schema 和 public policy API 均没有变化。共同 normal gate 仍为 `just test --locked -p codex-network-proxy`，随后 `just fix --locked -p codex-network-proxy`、`just fmt`；本审阅不启动它们，不用四个过滤测试代替正常 crate 门，不在 fix/fmt 后追加未授权重跑。

## 保留结论

该候选对“最终替换不覆盖当前 blocked 队列和累计计数”的狭窄性质有清楚的锁内依据，四个真实状态/锁回归能针对性区分原缺陷。本次未发现确定阻断，候选不需要因本审阅修改。正常编译、四个新增测试、原 crate 测试及实际运行仍未完成；外部 observer、broker、多个 reload 提案的全局顺序，以及原范围之外的取消/崩溃保证均不能据此升级为已验证。
