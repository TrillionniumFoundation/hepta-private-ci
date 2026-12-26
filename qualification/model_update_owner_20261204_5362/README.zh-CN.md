# Agentd：真实 ModelUpdate 租约消费与原始调用输入保全

本阶段闭合两个具体入口：将预算化 raw Cell 训练放入真实 AuthorityLease 的最终消费闭包；在 Agentd 已验证的一次调用到达 runner.prepare 之前，保全完整调用输入并提供冷恢复读回。它没有闭合任意外部 Agent 轨迹的训练授权、严格 SourceSet 的生产租约适配、历史第一次 Decision 的因果证明、模型采用或有用工作发奖。

## 1. 精确源码与基线

发布父提交是 `61361a05ab7e5f57e301d2472ac258a83ff66c62`，父发布树为 `56200b8084bbf7c3db77c147102a39553fc69ccb`。原生资格基线是上一阶段最后修复后的树 `38da1d602349c83efaa309f92140f62c6f6b09d5`；这两棵树的差别是上一阶段测试后加入的九个证据文件，不是生产代码差异。出版材料必须继续保留这九个父提交文件，不能把原生树冒称为完整出版树。

本阶段恰有 13 个源码路径。三个通过的 gate、最终修复后以及最终格式化后的这 13 个文件逐 SHA256、模式完全相同。最终原生 Git 输入树是 `f8bd0189fb2e434fc64ff98a50123b07450ff57f`（11,777 entries），完整 Git 内容清单 SHA256 是 `4461468aa45460ff8e40d6c3e51f0dd7d0d649dfd9fcd3c391a76bee6bb310f8`。这里的完整 Git 清单表示 Git 内容身份，不冒称重新逐 SHA256 读取了每个未改动父文件。

最终 `final.json` SHA256 是 `3b94b3986e47cc1a99c40e78fd32d909d05b07e503d385e5edf05f80e75ad486`，其中明确记载 `all_overlay_bytes_equal_passing_inputs=true` 和 `tests_rerun_after_final_fix_fmt=false`。资格数据、原始失败、修复和只读对账记录都保存在本目录的分片证据归档中。

## 2. 实际通过的验证

| Gate | 原始 durable job | 执行结果 | 命令 wall / child CPU |
|---|---|---|---|
| Contracts：AuthorityLease | `1a2437622ab-e37d-c277` | 原始测试命令 17/17；其外层收集脚本因错误 JUnit 路径退出 1，随后只读对账成功，没有重新测试 | 36.626555 秒 / 58.683029 秒 |
| Agentd：Cell ModelUpdate integration | `1a24378efd0-e37d-c2a9` | 9/9，0 失败、0 skip、retries 0 | 835.539398 秒 / 1433.002189 秒 |
| Agentd：调用输入、runner 与隔离 | `1a243862e41-e37d-c3f1` | 20/20，0 失败、0 skip、retries 0 | 100.754421 秒 / 62.997649 秒 |

这是实际选中的 46 个 nextest entries，不是整个 Agentd、整个 workspace 或七个生产 owner 全链路通过。ModelUpdate 的九个 entries 中有一个普通调用的子进程 helper；父测试另启动两次真正退出码为 42 的崩溃子进程，并核对 helper 确实执行。不能把 helper 当作第九个独立业务场景。

实际命令：

```text
just test -p codex-hepta-contracts --lib --locked --offline --test-threads 2 --retries 0 -E 'test(authority_lease::)'
just test -p codex-hepta-agentd --test cell_head_model_update_owner --locked --offline --test-threads 2 --retries 0
just test -p codex-hepta-agentd --lib --locked --offline --test-threads 2 --retries 0 -E 'test(authbus_dispatch::tests::objective_input_tests::) | test(intelligence_product::tests::) | test(state::isolation_tests::)'
```

17 项租约 gate 的原始报告位于源码工作目录的 `codex-rs/target/nextest/local/junit.xml`，不是设置的 CARGO_TARGET_DIR 下。只读对账 job `1a24377c4b7-e37d-c29b` 验证原始命令退出码、前后源码哈希、日志哈希、报告时间落在原始 job 内、17 个 testcase 的失败/错误/跳过计数以及 15 个必需测试名。原始外层失败照常保留。三份 JUnit SHA256：

- Contracts：`ae97d798f8eebcc2c7df538ab84e1221f1ba4184b77e9318b7a8a3fedc363512`。
- ModelUpdate：`fb2166910fec83e7aaa0f87475248bfa9e4f4fead025e1b9963c118e6bbad348`。
- 调用输入：`a7cee165efc10215b4b27ec72f1f70d9622c93770a704bfd1458687ec315da9a`。

## 3. raw ModelUpdate 的真实消费边界

新增 `cell_head_model_update_lease.rs` 连接已有 AuthorityLease verifier、不可伪造的 LeaseVerifiedUseToken 和已有预算化 raw durable training journal。新的操作名是 `cell.head.fit.budgeted-raw.action-only.v1`。它使用单独的操作、scope、destination 和 binding 域，绑定六个 owner identity、完整父模型/训练材料摘要及全部预算；旧无预算操作和其他操作的 lease 无法授权这一次训练。

AuthorityLease 的 `verify_use` 返回 opaque token；新增只读 `lease()` getter 读取该 token 已验证的同一份 lease 快照，没有发放或撤销 lease 的能力。实际数值 fit、completion 形成和持久化都在真实 `with_verified_use` 的 ConsumerEntry 闭包内。公开 admission readback 不能替代这个 token。

验证覆盖冷恢复后的真实原始 fit、无关 lease 追加、父对象和完整预算变化、独立预算材料不能复用另一次 preview、最终进入时的 expiry/revoke/reissue、错误 operation、公开字段伪造，以及闭包进入后撤销仍保留真实完成记录。后者是事实保全：已发生的训练不能因后来的撤销被抹掉；是否采用仍由后续独立权限决定。

token 被消费一次，不等于一份 lease 在整个系统内天然只能使用一次。跨进程重复训练限制仍依赖原始 journal 的任务身份与 admission 路由。闭包进入后租约 owner 不会持锁覆盖整段计算，后续撤销也不会回滚已经执行的物理行为。

本阶段源许可使用显式 fixture，时钟/受保护 frontier 也由测试 fixture 提供。它没有伪装成完整生产 Memory 权限图、不可伪造硬件执行证明或任意外部用户数据的训练授权。

## 4. 原始调用输入的保全位置

新增默认关闭的 capture 配置；开启时必须绑定原始 Objective owner。Agentd 在真实 `invocation.validate` 之后、`runner.prepare` 之前，重新验证当前 RunStart，并捕获：

- 实际 AuthBus 请求与 RunStart/context 身份。
- 完整 policy request、合法候选顺序、support。
- 完整八个预算字段。
- 请求所携带的 expected Decision ID，作为之后连接记录的键。

新 `AgentdObservedInvocationInputV1` 为私有构造、DENYALL 的观察结果。原始字节文件、独立 witness 与锁形成单独的保全协议；冷读取保留原记录，不生成新的已执行轨迹或权限。容量失败、lost acknowledgement、精确重放和回滚拒绝保留各自语义。

唯一 worker permit 在克隆大型请求与执行容量检查之前取得，并被移动进真正的 blocking closure；外层等待取消不应让仍在执行的 worker 提前释放名额。这是实际并发上界，而不是只在接收端计一个稍后失效的计数器。

两项新增测试通过真实 control socket 和 RunStart 调用实际 capture helper，并验证冷恢复精确读回、容量拒绝与 lost-ack 对账。其余已执行 gate 包括原有 Objective/Replay、runner、abort slot、signed input 和 run-state isolation。

这里的“prepare 之前”只描述当前观测到的这一次执行位置，不能证明该 Episode/Run 的历史上从未发生过更早的 Decision，也没有覆盖全部十六个 owner inputs。expected Decision ID 不是签名 Decision，不会把观察记录自动转换为 SourceUse、ModelUpdate 或可发奖证明。

## 5. 修复、格式化和资源记录

最初 Clippy job `1a243633fef-e37d-c09a` 在 1 CPU / 4 GiB、600 秒上限下超时退出 124，发生在依赖编译期间，尚未运行测试。它保留为超时；其真实 child CPU 因外层终止未能收齐，不能填造。终态确认和精确源码检查之后，才用新的、明确记录的 2 CPU / 4 GiB continuation 继续同一阶段。

continuation `1a2436ec620-e37d-c1cc` 正常完成，wall 423.624910 秒，child CPU 724.076986 秒。本阶段自有代码的 Clippy 改动仅为 `predecision_input_wire.rs` 中四处等价的方法引用简化。两个无关基线文件上的机械修复，经完整预像检查恢复；原始机械差异与恢复 receipt 均保留，不能把它们混入本阶段审计范围。

最终 job `1a243894a6b-e37d-c455` 正常退出 0：

```text
just fix -p codex-hepta-contracts -p codex-hepta-agentd --locked --offline
just fmt --base HEAD
```

最终 fix wall 104.735168 秒，child CPU 95.837071 秒；最终 fmt wall 0.604318 秒。fix 再次触碰的两个无关基线机械变更同样按已知预像恢复，自有 13 个测试输入文件没有变化。恢复后最终格式化没有任何源码变化，之后没有重新运行测试。

上述耗时含首次依赖编译和链接，并不是模型训练速度实验，不能拿 835 秒 integration 命令墙钟作为训练耗时，也不能用缓存存在推导加速比。所有这阶段工作均无 GPU、无付费 teacher 调用、无长时模型训练。已发生的缓存复制上限失败、部分复制和超时记录也在原始证据中保留。

## 6. 会话执行环境恢复与证据身份

会话临时环境在这些 gate 完成之后断线并重建，原本位于 /tmp 和内存盘的未出版工作树不再存在。本阶段所有受测源码、原始输入 packet、runner、日志、JUnit、最终 Git 清单一直保存在独立原生主机上；出版材料由这些原件重新逐字校验构建，不重新运行旧测试、不沿用丢失工作树身份。

尚未上原生主机的研究草稿和 Circuit 草稿不属于这份已通过资格。重构稿需明确标注为新版本，并进行新的审查/验证。已发布的前序分支仍是独立可读原件。

证据归档第一版有一个补充 orchestrator Clippy receipt 的文件名误写成 Contracts wrapper。第二版只修正补充文件名称，并附原归档 SHA 与更正原因；原始 native evidence、源码和测试数据完全没变。出版使用第二版归档，保留这一更正记录。

## 7. 与整体目标仍有的距离

真正跨 Agent 在线训练仍需把用户同意、Memory revision、每一原始 grant 与撤销、完整源 lineage 连接到实际训练的 SourceUse owner；输入观察不能替代许可。严格 SourceSet 的 durable profile 已在另一个独立阶段验证，但与本阶段的真实 lease 消费适配合并后仍需要新的组合资格。

历史首次 Decision 需要 original-writer reservation 与后续签名 completion 的新协议，不能把既有 presigned Decision 当成未来 input anchor 的签名。Circuit 需要在相同冻结输入下重放父路径、直接路径和带边路径，明确排除训练/优化 retention 数据，保留拒绝与弃权分母并独立测量成本。真实价值需要独立任务分布上的收益和成本判据。

仓库主分支、既有未合并基线及所需 CI 的失败状态不会被本地 gate 改写。本阶段出版仅增加可审查的候选分支，不修改 main、不自行批准、不绕过 required checks，也不触发奖励或链上支付。

## 8. 本次附属研究的审查入口

- [Chain 实际记账消费者](CHAIN_USEFUL_WORK_CONSUMERS_AUDIT.zh-CN.md)：固定 main 原件，完整调用链与资金条件；不是链上支付已执行。
- [Q24 与 HIA 精确边界](Q24_EXACT_RETENTION_AND_HIA_BOUNDARIES.zh-CN.md)：整数保留、逐步量化反例及保留 IR 的真实接口限制。当前脚本配套结果是 [v2 结果](q24_retention_kernel_proof_v2.json)；[v2 独立审查](Q24_INDEPENDENT_REVIEW_v2.zh-CN.md) 已关闭推理截断与参数冻结舍入混淆。第一版脚本/结果保留为明确历史版本。
- [首次 Decision 输入预约设计](FIRST_DECISION_RESERVATION_DESIGN.zh-CN.md)：尚未实现的原 writer、live permit 与两阶段签名协议，不是已有物理执行证明。
- [严格来源与 Circuit 下一层接口](SOURCESET_DURABLE_AND_CIRCUIT_NEXT_SLICE.zh-CN.md)：设计时固定源和许可边界；后续组合测试须另提供实际证据。
