# §9C.1–§9C.2：root 独立审阅与实际门槛核验

日期：2026-12-21（America/New_York）。本文件记录本次源码审阅和实际结果，不把待实现的 g3 发布或运行采用记为完成。

## 结论

实际 `just test -p codex-hepta-agentd --test decision_replay_binding --locked --offline --test-threads 2` 第二次执行通过：62 项运行测试全部 PASS，2 项既有 helper 保持跳过。root 独立读取原始日志中的逐项结果与汇总，并读取 durable process 的权威终态：job `1a29c370495-d253-7f6c`，exit 0，未超时、未取消、输出完整且已持久化。62 项包含 §9C.1 的 8 项新增用例和 §9C.2 的 10 项新增用例；不能把同一次执行的日志、JUnit、作者总结重复计算为多轮验证。

测试时完整源码树为 `3de7cedf61f1988001d000e78bec445c3bb45427`，codex 子树为 `23d4d28a90d8e2a42df03806e33b820880fbe118`，共 13,603 个路径。作者返回的 RESULT SHA256 为 `b5d8e509871764cde994b527efce84601ed78dd5c9ce2caaf79cca38025c0c40`，并报告 source_mismatches 为空；最终发布还须核对封存包内实际 RESULT、源码 manifest 和格式化差分。

## 已独立检查的源码关系

root 完整读取 §9C.2 五个冻结模块、§9C.1 原始实现及前次独立静审修订，并完整读取本次 `gate-repair-v1.patch`（15,898 字节，SHA256 `0d8e6f4710672d5f846db2cb611e18fa82dbef5be7c85067d6e7774b54fb9dcb`）。另全文读取 `INDEPENDENT_9C2_DURABILITY_REVIEW_20261221_ZH.md`，该报告是静态审阅，不是另一次测试。

1. 新 descendant scope 要求显式授权，并保留每个原始样本在旧 scope 中的独立授权义务。真实 Memory Arc、Ledger owner/scope 与来源身份均参与绑定；相同字节的 receipt 不能单独替换实际 owner。
2. 在跨 await 的操作中，RAII 消费护栏和移出实际 loaded parent 的顺序使取消或错误关闭消费者。此次取消测试进入真正的 SQLx worker 阶段，随后丢弃真正的公开 Future；没有把计数达到某阈值或固定 sleep 当作已完成数据库读取的证据。
3. 正常生产代码新增的两个 tracing phase 不含敏感字段，不暂停执行。等待、通知与有界释放只存在于测试私有 subscriber 中。原 state SQL statement logging 仍关闭；已锁定的依赖版本和来源未改，Cargo.lock 只增加 agentd 对既有 tracing-subscriber 的 dev dependency edge。
4. 原 g1、当前 g2 的保留 manifest 现在按调用传入的 `now` 重新校验，随后继续真实 registry、Ledger、Memory 与 loaded artifact 检查。原有效性合同允许 `now == expires_at`，只在超过终点时过期。
5. readout slot 持有真正的 loaded head，实际执行 feature encoding 与 native head evaluation。持久 Begin、Complete、Aborted 与 epoch 记录绑定真实文件对和外部 witness；readback 复用原输出与 receipt，并重新读取当前授权，不重新 forward。

## 第一轮失败原样保留

第一轮 job `1a29c21bd22-d253-7e38` 的结果是 61 项中 58 PASS、3 FAIL，并非当前第二轮的 62 PASS。两个取消测试误以为 SQL statement 事件可观察，但实际 SQLite 配置关闭了这些事件；第三个测试错误地要求在恰好到期时拒绝。修订保留实际 SQLx 观察点，纠正到期边界，并增加准备成功后跨越祖先有效期的实际用例。

因此，原失败轮本身不能被描述为已实证“到期终点漏洞”。补入祖先 manifest 显式重验属于从代码关系中识别并完成的防御性加固，第二轮同时证明包含终点的合法调用成功、超过终点的调用失败及消费者关闭。原失败输出、原源码、修订差分和更正说明均应随封存交付。

## 实际通过范围

日志中包含真实 old/new grant 独立撤回、原始 Decision 去重及冲突拒绝、另一实际 Memory 中相等 receipt 拒绝、Ledger 与 artifact owner 不匹配拒绝、跨 await 取消、真实 native forward、冷 owner 重开、原结果精确读回、epoch ABA、完整 Complete 的 ACK 丢失恢复、partial tail 与真实 witness 前缀检查、重复文件描述符及部分文件对重叠、pending 冷恢复预留容量，以及已存在的独立进程原始 owner 恢复测试。

本次不是 Linux/Windows 全平台运行资格，也没有新增宣称“任意崩溃位置均可自动恢复”。某些 witness 损坏会按现有合同关闭。Memory 使用其实际 host wall clock，而 Ledger/artifact 接受显式 `now`；这些观察并非跨存储的原子撤回事务。

## 发布条件与后续工作

当前测试证明 §9C.1/§9C.2 的真实 owner 读取与持久 readout 路径。scoped `just fix`、`just fmt` 后应核对仅有机械格式调整，再封存实际源码和证据；纯机械调整不另造一轮功能 PASS。

§9C.3 的固定原始 anchor 数值拟合及实际 slot wrapper、§9C.4 的原始签名/payload 发布与冷加载、§9C.5 的原生注册 owner 和持久采用由后续独立片段继续实现、验证。它们尚未由本次 62 项测试证明，公开的 selection receipt 也不会因本报告自动获得执行或模型替换权限。
