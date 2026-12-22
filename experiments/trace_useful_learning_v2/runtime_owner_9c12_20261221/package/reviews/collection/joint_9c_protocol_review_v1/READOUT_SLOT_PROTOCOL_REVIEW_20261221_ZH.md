# §9C.2 readout slot：协议与现有持久原语的独立只读审阅

审阅日期：2026-12-21，America/New_York。此文审查协议和已有原语，不审定尚未冻结的新 slot 实现，也没有编译、测试或执行模型。

## 范围与结论

已完整阅读：

| 文件 | 字节 / SHA256 |
| --- | --- |
| PROTOCOL_9C1_9C2_V1.md | 9,857 / 28acfc5cc00ef97eace0e4a65f179b86a98f168754b8184bb13066cd6899df73 |
| hepta-neuron/src/witness.rs | 8,556 / 14539dd8fac058287d06a978c10320a8ca950de41789b5f5e70ae0ae70f3ac33 |
| hepta-neuron/src/cell_journal.rs | 17,386 / 1c7058445b490f1c70ad4cb0afba6f46e18ad194f758ae31419cd62d9d65a1a2 |
| hepta-neuron/src/journal_lock.rs | 2,047 / 0cd0d1c1ad1daba27f6cdab16035c2167309e1aed693fd87a8c864537bcf8b71 |
| hepta-agentd/src/shared_ridge_publication.rs | 8,628 / 2c528601ee7e8c0d974b2da416c7f11ba7bc4c1318833d4d701fc59d98a5d255 |

本目录保留原字及来源 pins。前三个实现快照来自已保存的 §9B 设计审阅包；journal_lock 从新的 9C 独立源树实际读回。这里只对独立文件做身份核验，不新声明整棵 9C 树的身份。

协议所划边界合理：真正持有并执行 g2 Loaded head，installed observation 只描述这个 readout 服务；不开 g3 fit/adopt，不声称 canonical CNS 或完整 CellDefinition 已采用。原 FileAnchorWitnessStore 和 CellOwnerJournal 的同步、见证与失败关闭顺序可以作为基础。

以下是新实现必须验收的不变量，不是对尚未阅读的新实现报告已证实的 bug。已直接发送实现者 source_checkpoint，供其实现时核对。

## 1. 原 witness 是逐记录 CAS，容量必须一并预留

FileAnchorWitnessStore::compare_and_swap 只接受 next.sequence = expected.sequence + 1。空 witness 的第一条必须为 sequence 1；最多 4,096 条记录。它不是允许跳跃任意 checkpoint 的高水位寄存器。

新 journal 的持久追加应每条先写日志并同步，再 CAS 对应的一条 witness，最后更新内存状态；不能把两个完整日志 frame 一次跳到 sequence+2 交给该 witness。失败后保持 poisoned/unavailable，不继续追加后续操作，才能保证一次丢 ACK 最多留下一个未见证的完整尾部。

pending admission 要同时为日志字节、日志记录和 witness 记录保留后续空间。source_checkpoint 的后续计划是恢复实际 pending 时追加 aborted，再推进 epoch；若实现为两条记录，就需预留两次 witness CAS。只保留一个正常 completion 槽位不能保证这个恢复路径可完成。不能用 journal 的 65,536 上限默认推断 witness 也有同样容量。

## 2. 锁和 inode 注册必须同时保护两个文件

现有 journal_lock.rs 明确声明 cloned/inherited application handles 不受支持；原 witness/current 在锁存活期间使用内存状态。File::try_lock 本身不提供业务层的“同一个打开描述符绝不被第二个 owner 接管”证明。

新服务既然打算接受真实 File handles 并增加 inode 注册，应分别登记 journal 与 witness 的稳定文件身份，并拒绝：

- journal 与 witness 实际是同一文件；
- journal 相同但 witness 不同；
- witness 相同但 journal 不同；
- 同进程 clone/dup 或再次独立打开已拥有文件。

只用 pair 作为 HashSet key 会漏掉两个 pair 共用其中一份文件。注册必须发生在获得可能与原 owner 共享语义的 OS lock 之前；失败路径释放自己取得的注册，不能因失败 owner 的 unlock 破坏仍然存活 owner 的互斥假设。进程内注册与跨进程实际文件锁分别承担不同范围，不能互相替代。

文件绑定应从 host 交付句柄的实际 metadata 得到并纳入持久 header/scope。sidecar 中声明的路径、inode、expected checkpoint 不能成为高水位或 current owner 的授权来源。内容完全相同的另一个副本也须按新服务合同区分。

## 3. 恢复先验证已见证前缀，再决定 pending 的命运

CellOwnerJournal::recover 的现有顺序值得保留：先重放并证明 witness 对应前缀存在，再允许修剪不完整尾部；完整坏 frame 拒绝，不把它删掉当作未发生。

新 slot 的恢复至少应分清：

| 文件状态 | 正确的语义边界 |
| --- | --- |
| 已完整持久并见证的 completion | 读回原操作与原结果，不再 forward |
| 完整 completion 尾部已同步，但 ACK 或 witness 更新不确定 | 先按真实原日志验证并完成允许的一步见证，再读回原提交 |
| 重放后确实只剩 pending | 可按明确协议写 aborted 并推进 epoch；保留原 operation 身份，不换 ID 重跑 |
| witness 已承认的前缀缺失或冲突 | 拒绝恢复，不能退回空 slot |
| 不完整尾部 | 只有完整已见证前缀成立后才可修剪 |
| abort/epoch 追加再次失败 | 保持 unavailable；不能仅在内存推进 epoch 后继续服务 |

因此，“恢复 pending→aborted→epoch+1”应在新协议 delta 中明确，不得先把所有未获调用者 ACK 的操作一律当作 pending。原日志中已经完成的操作仍是完成的历史。

## 4. 异步取消与完成结果不能绕过真实 head

原 predict_ridge 在第一次 await 前 take 掉 model.loaded。任何 precheck/postcheck 错误以及未来被 drop 都不会留下可被旧时钟或缓存 receipt 重新启用的 inner consumer。

新 slot 也要在实际 forward 之前持久保存 pending，在所有 await 窗口保持失败关闭；取消、panic 或进程中断不应通过 Drop 自动把 pending 清掉。未知是否执行过的操作只提供同一 operation 的明确状态，不能静默新建请求重演。

若公开 begin/complete，completion 的输出不能来自调用者自填的向量或 callback。它必须由 slot 持有的同一 Loaded head、绑定的 request/features、真实源前后检查产生；不透明 pending handle 的字段应由模块私有。head.evaluate 的数值输出与服务提交的输出身份要保持同一条执行链。

## 5. epoch、current clock 与历史完成各自独立

同模型 reopen/retire 也推进单调 epoch，不能因为权重相同就重用旧 observation。调用方 expected 身份至少应含实际 slot/file pair、epoch、operation、模型与输入身份；时序状态不能用“generation 仍是 2”替代。

实际 now 由当前 host 提供，不从 restore record 或原 publication request.now 恢复。请求的原始时间仍是原请求身份的一部分，二者不能合并。

source 在提交前失效应阻止新结果发布；已经提交后 source 撤回，则服务不可继续使用旧授权，但历史完成仍须可辨认。可以返回带 historical receipt 的 unavailable 状态，不能让当前授权错误表现为“从未发生过提交”。历史 ACK 也不能反过来使 current readout 获得许可。

全部 source checks 仍只是各 owner 在检查点的观察；没有跨 Memory/Ledger/artifact 的事务，不应宣称原子撤回。

## 6. 后续独立审阅重点

源码稳定后，只读核查以上分支是否真实成立：双文件注册的获取/释放顺序、append/sync/witness/内存更新顺序、恢复重放分支、容量 reservation、cancel 后消费者状态、同模型 epoch 与原 operation 读回。真实 tests 应同时有这些拒绝路径和非 mock 的 forward 正向路径；本审阅没有代执行这些 tests，也没有恢复任何被清理的 target。

ROG 原清理/取消记录已提供给实现者，位于 main:/private/tmp/hepta-linux-combination-evidence-d01ae8c518bc/rog-v1/linux-combination-rog-cancelled-v1/diagnostics/。它只证明该旧 job/target 的已知状态；新 9C gate 应另读所用主机当前资源和清理范围，不能将旧证据当作重开原取消门槛的许可。
