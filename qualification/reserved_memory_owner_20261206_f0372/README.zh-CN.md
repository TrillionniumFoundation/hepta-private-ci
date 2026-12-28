# R7 单原始 owner 组合：实际实现与 native 结果

## 结论

本次已实现并验证 **配置中的单个原始 Policy/Ledger owner 与异步 Memory owners 的安全组合入口**。新增六条真实组件测试、九条既有回归测试，合计 **15/15 通过，0 retry，262 条非本次范围测试明确跳过**。最终产品源码与受测源码完全相同；没有用快照、相同 owner 标签、缓存的 current-authority 或新 journal 替换原 owner。

这关闭 R7 的库级单 Ledger owner 组合缺口。它没有关闭 daemon 实时生命周期接线、生产 R4/R5 签发服务、多 Ledger owner 调度或全部端到端自主训练，也不构成 PoUW 有用性、训练质量或 foundation model 的证明。

## 代码与行为

受测代码 commit：`bbd47aa05c2a181898ee953fdc8ae3b8b5a1619d`，父 commit：`5978026634ab21f1544b4b9d4df8e31f1348078e`。七个产品/测试/构建输入文件中，新模块是 `codex-rs/hepta-agentd/src/cell_head_reserved_memory_owner.rs`，对应六条测试在同目录 `_owner_tests.rs`。

公开入口 `with_policy_owned_cell_head_reserved_memory_replay_v1` 先核对 host 固定配置的 agent/generation，以及 `require_learning_sink` 已有的 **Arc 指针身份**。随后等待真实 Memory 写入排他；只有进入 Memory 的同步 consumer 后，才对配置中的原 Ledger sink 执行 `try_with_writer`。Busy 与 Poisoned 分别返回，没有阻塞等待该 mutex，没有 poison fallback，也没有跨 await 的 Ledger guard。

调用方不能传入自己的 Ledger writer、快照或声称的 current-authority。所有描述组都在局部借用内绑定实际 writer。原 reserved binder 提取为同步私有函数，沿用真实 relation checker、原 owner/receipt 作用域校验、fresh authority clock、authority window 后检和 Memory 预算复查。原外部 async API 保持其签名和行为。

两阶段流程真实执行为：第一轮进入原 Memory/Ledger，创建原 witnessed journal 的 preview；返回并释放 owner；锁外取得精确绑定的 ModelUpdate grant；第二轮重新进入原 owners，重新检验当前 source，再对同一 journal 执行 `admit(...).run()`。结果仍区分已经发生的 `outcome` 与之后的 `source_postcheck`。

新增 `LearningLockBusy` 是 Rust 错误枚举中的新变体；仓库调用点已经检查，没有新增 wire tag、daemon 消息或自动训练分支。Bazel 明确声明四个复用 fixture 编译输入，避免只有 Cargo 能看到测试源文件。

## 实际测试

Native Nextest run：`c359985d-14bf-414d-bd90-b0ab5948b6c6`。完整输出保存在 `native/gate-test-v1/stderr.log`，82,352 bytes，SHA-256：`f239506a5abc69d6bb6b7136163917958c664d737441b2cc7b31857e6efaaa67`。

| 新增真实场景 | 结果与关键不变量 |
|---|---|
| 两阶段 fit、丢回复、cold reopen | 通过；锁外等待时双方 owner 已释放；两次 journal CAS 都观察原 Ledger busy 与两个原 SQLite writer 排他；实际完成后 oneshot 投递失败；冷开同一 journal 拒绝重复 fit |
| 相同标签但不同 sink、错误 generation | 通过；相同 trust digest 不替代配置 Arc，callback 未进入 |
| Busy 与 Poisoned | 通过；实际并发持锁和真实 mutex poison 分别在 callback 前拒绝，无 fallback |
| 原 Ledger correction | 通过；preview 后向同一 Ledger 追加合法签名 correction，第二轮拒绝旧关系，journal 仍为空，无训练 receipt |
| acquisition 取消 | 通过；实际 SQLite writer 占用期间取消 future，Ledger 未被持有，callback 没执行；释放后新调用正常 |
| 完成后 source postcheck 超时 | 通过；真实 fit 与 journal 完成后消耗同一个 committed budget，历史完成 outcome 保留，postcheck 单独失败 |

另外运行 `reserved_decision_memory_replay` 的五条既有测试和 `cell_head_memory_source_owner` 的四条既有测试，包括原始 ancestry、原 owner cold reopen、未来签发/消耗期间过期、原 Memory source/预算变化、ModelUpdate 撤销和完整 fragments 校验。它们均通过。

精确命令：

```sh
just test -p codex-hepta-agentd --lib --test reserved_decision_memory_replay --test cell_head_memory_source_owner -E 'test(cell_head_memory_source::reserved_owner::tests) or binary(reserved_decision_memory_replay) or binary(cell_head_memory_source_owner)' --locked --offline --test-threads 2 --retries 0
```

## Native 资源、源身份与最终一致性

测试在既有 `desktop` host 的新 source `/home/qian-qi/hepta-r7-owner-f0372/source` 运行。没有修改旧 source。Rust 1.96.0，构建 jobs 2；请求 CPU quota 200%、MemoryMax 16 GiB、nice 5。测试和 Clippy 使用真实 cache lock：device 2050 / inode 55876396；实际 cache 目录 inode 55856850。完整命令、环境、资源请求、源码前后清单与子进程资源统计均在每个 `receipt.json` 中。

| 步骤 | 结果 | 墙钟秒 | 子进程 user / system CPU 秒 |
|---|---|---:|---:|
| 初始 `just fmt --base HEAD` | 通过，只格式化三处本次文件 | 2.299 | 1.163 / 0.754 |
| scoped `just test` | 15/15；编译 9m01s，测试 32.829s | 583.400 | 973.224 / 96.769 |
| `just fix -p codex-hepta-agentd --locked --offline` | 通过；本次七个文件无修改 | 293.880 | 419.919 / 53.412 |
| 最终 format 的 cache 入场 | **拒绝**：真实锁正在被另一进程持有；format 尚未执行 | 不作为 format 计时 | 不作为 format 计时 |
| 独立源码 `just fmt --base HEAD` | 通过，0 源码变化，不借用 cache | 2.006 | 0.947 / 0.774 |

Clippy 在独立 source 中对两份既有文件作了无关机械修正：`cell_split_owner_tests.rs` 去掉两处 clone，`cognitive_context.rs` 合并嵌套 if。完整差异保存在 `UNOWNED_CLIPPY_DELTA.patch`；这两份文件均按受测前 SHA-256 恢复。本次产品源码不纳入这些无关变化。

最终 format 的第一次入口真实返回 `BlockingIOError`，对应进程状态和 traceback 保存在 `native/gate-fmt-final-v1/`。只读 `/proc/locks` 观察到 holder 为 PID 1179913、`python3`，cwd 是另一个既有 native 工作目录；本次没有终止或修改该进程。随后使用只需要 source 的 formatter 入口：同一个 `just fmt --base HEAD`，使用独立、未创建的 target 路径，未请求或读取借用 build cache。该操作不替代编译/测试 gate。

Native Git object 基线是 `8663927d75e653dd1c329a25e9eed623b1a04b67`。从该基线叠加全部 66 个非 qualification 变化路径后，受测构建投影 tree 为 **`067814dabf8f38a831018d695cbca64307784980`**。所有 66 个文件的 SHA-256 均匹配受测 commit；测试前、测试后、恢复无关 Clippy 变更后和最终 format 后的清单 SHA-256 都是 **`4b49a07ad451cd663c89a67d0e2506fc9a81e8e7504030d63a66c52468b2995e`**。`TESTED_SOURCE_MAPPING.json` 和 `FINAL_RECONCILIATION.json` 保存具体映射。

初始 native overlay 没有复制相对旧基线新增的历史 qualification 证据变化；排除清单和完整压缩 overlay 输入都保留。**该构建投影不是完整发布 tree 身份声明。** 对所有实际构建输入的对应关系已经逐项验证；证据文档不参与产品源一致性结论。

按仓库 AGENTS，最终 fix/fmt 后没有重新运行 Rust 测试。最终产品源没有相对受测源的任何差异，因此这里也没有把“只审查过的机械变化”当成新的运行结果。

证据封存时 `git diff --cached --check` 对原始 Clippy 输出第 1482 行的建议片段报告了尾部空白，exit 2；该原始日志没有为通过空白检查而被清洗，字节数与 SHA-256 保持完整。产品源码差异的空白检查通过，详见 `LOCAL_INTEGRITY_NOTES.json`。

## 尚未闭合的边界

`require_identity` 只核对 host 的固定配置，daemon 当前生命周期和实际 admission queue 仍须由外层服务控制。外部 R4/R5 生产签发、原 journal 路由、多 Ledger owner actor、关机与重试政策没有由本函数自动产生。测试使用作者控制的 fixture keys/rows，不冒充真实用户生产签发。

同步 callback 的类型不能返回借用的 live entry；可信 Rust 调用者仍须遵守不在 callback 中 `block_on` 外部工作、不重入 owners 的合同。该接口没有宣称可防止任意 callback 主动调用其他公开阻塞 API。

丢回复测试是实际 durable result 的手工 oneshot 投递失败，尚非 daemon 通道端到端。已经覆盖 acquisition 取消和 completed 后 postcheck 超时，**没有注入 rollback await 中途取消**；该位置如果失去回复，必须读取同一原 journal 的 Completed/UNKNOWN 状态，不得推断没有训练、改换 journal 或自动重训。同步前缀 relation 检查和 fit 仍不可被 async timeout 强行抢占，预算仍是协作式约束。

本次研究与工程链条的其他证明、权重算法和收益结论没有因此被升级；本结果只支持上述具体 owner/锁/恢复边界。
