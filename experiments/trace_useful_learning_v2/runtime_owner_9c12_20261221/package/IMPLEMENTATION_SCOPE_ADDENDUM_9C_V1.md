# §9C.1 / §9C.2 实施边界补充（冻结门槛输入）

日期：2026-12-21，America/New_York。此文补充原 PROTOCOL_9C1_9C2_V1.md，不覆盖原协议、首版缺陷记录或任何真实执行结果。生成时第一项 Rust 门槛正在运行，本文不宣告通过。

## 实际交付范围

9C.1 新增精确一次 g2→g3 Replay 目标及双授权输入编译。目标绑定固定原始 g1 零 prior、原合同和 lambda、顺序化 feature/action 坐标、action-only 更新掩码、真实 published g2 manifest/payload/head，以及实际 Ledger/consumer/workspace/principal。Target 只是请求描述；它不签 grant 或 Generator relation，不授权 fit、publication 或安装。

原 V1 grants 和 g2 来源闭包继续有效才可使用 g2；全部累计语义成员另外需要新精确目标的真实 Memory grants 和 exact 原 Generator 新关系。旧 Decision 字节不改。验证使用现有 verifier，不把现任另一 key/epoch 当成原 Generator。原 actor 不提供新授权时失败，不自动补权。逐行比较完整语义 key、sample identity、features、targets，随后核固定 g1 moments；相等 Gram/RHS 本身不足以替代成员完整性。相同 Decision 换 wrapper 不新增成员，不同 Decision 即使数值相同仍保留。依赖 union 的 64-source 边界保留。

9C.2 新增实际持有 owner-loaded g2 head 的持久 readout 服务，并通过该持有 head 的 native evaluate 产生输出。它是特定 readout slot 的真实消费 owner，不是 canonical CNS、完整 CellDefinition/bundle、已有 population run 或全系统 Cell 参数采用。它没有生产 g3 fit/publish/adopt 入口。公开 Version 是 CAS 观察；历史 Binding/Receipt/Summary 都不是安装授权。

## 原首版问题及修订

独立审阅发现 C1 首版仅在 await 返回 Err 后关闭 parent。内部旧闭包成功会暂时恢复 loaded；后续 await 被取消时，Err 分支不会执行。修订新增 RAII guard，在 take/任何 await 前建立，只有完整成功末尾 disarm。Prepared 本身先 take；失败和已进入入口后的取消同时关闭 prepared 与 parent。未 poll 的 async future 没有执行函数体，进程终止不执行 Rust Drop；二者不能混同为已测试的取消路径。

另一个首版缺口是 receipt 值相等不能证明同一 Memory 实例。CurrentPublishedRidgeParent 从真实读取时保存 Arc<CognitiveStore>，新 factory/collector/Prepared 复验通过 Arc::ptr_eq 固定同一进程内 composition。跨冷开重新读取真实 owners，构造新的对象。指针不序列化，不被描述为持久授权或文件身份。

readout 首版在 current source 拒绝历史结果时虽保留日志，但错误未携带该已完成提交。后续小修使 readback 返回 CommittedUnavailable 并携原 receipt，输出继续不可用。旧 candidate 与修订 diff 保留。顶注另作 comment-only 校准：Memory 的时间来自其内部墙钟，Ledger/artifact 继续使用调用者提供的当前 now；没有跨存储共同原子时刻。

## 持久调用与恢复

公开 begin 在真实 owner 检查后先持久写入 pending，再交付 opaque ticket。complete 从已保存 request/features 和同一 held head 执行 native forward，前后复验实际 Memory/Ledger/artifact，再写 Complete。外部调用者不能提供 completion 向量。readback 仅按完全相同 operation/request/features 返回已完成原结果，并重新检查当前 owners，不重新 forward。所有 await 使用路径均先 take parent/loaded，错误或已开始 future 被 drop 后 consumer 关闭；历史日志保留。

日志事件依次为 Bootstrap、Begin、Complete 或 Aborted，以及同模型 EpochAdvance。模型 generation 在本片保持 g2；epoch 是 readout writer fence。pending 存在时不允许手动 epoch 前进。冷打开首先核整个日志与真实 witness：完整 lost-ACK Complete 先补足允许的一步 CAS，仍是原提交；只有重放后真正剩余 pending 才写 Aborted，随后 epoch+1。旧 ticket 和旧 version 不能因模型字节相同重新有效。

每帧写入并 sync 后才对独立 FileAnchorWitnessStore 做 +1 CAS，成功后才更新内存状态。出现 I/O/CAS 不确定失败，当前 consumer 关闭；不在同一对象继续后续请求。一个完整未确认帧最多恢复一步；多帧未确认、完整坏帧、已确认前缀缺失/冲突均拒绝。只有真实 witness 对应的完整前缀成立后，才允许截掉不完整且未确认的尾部。历史 recover 可以确认原完整尾帧或修剪该部分尾部，但不加载模型、不推进 epoch、不赋予使用权。

Native host 显式给出 record_capacity（3..=4096），同时固定在日志 header 与 witness，不能恢复时加大。begin 预留三条：begin、completion-or-abort、恢复 epoch；已有 pending 冷开预留两条：abort、epoch。也核日志字节上限 16 MiB 和帧上限 4096 B。capacity 3 可 bootstrap，但没有足够容量完成一次可恢复 begin，不能被称为已承诺的可用调用容量。容量不足的打开不能只在内存推进 epoch。

## 实际身份与限制

journal 和 witness 使用 host 交付的真实 File handles，不解码路径或 trust。每份文件按真实平台身份分别登记，登记先于 flock；不能仅按 pair 登记。Unix 使用 dev/ino，Windows 使用 volume/file index。新 slot 家族的同进程重复/单文件重叠在尝试 flock 前拒绝，避免 rejected dup 的 Drop 解锁现有 owner；跨进程依赖真实文件锁及 host 的独占句柄合同。该注册不是其他任意文件 owner 的全局注册。

实际 file pair 进入持久 scope。字节相同但 inode/文件身份不同的副本不能直接作为原 slot 恢复；跨机器/文件迁移尚无新的合法 owner 契约。独立 witness 必须由 host 维持其独立持久域；本片不声称可侦测 host 同时回滚 journal、witness 与其独立可信历史。

持久 Memory 域附加绑定实际 native owner 的 ownerID 和已打开 owner 给出的数据库 path namespace；它不从 journal 取路径打开 Memory。这个 namespace 不是 SQLite 底层文件描述符证明，也没有增加既有 Memory 自身的 rollback 保证。进程内另有 exact Arc 约束，每次实际使用仍重新读当前 grants、Memory、Ledger 和 artifacts。

Memory 使用内部墙钟；Ledger/artifact 接口的 now 由当前 host 提供，不能从旧 publication request.now 或 journal 保存时间恢复。前后读取是各 owner 的顺序观察，没有跨 Memory/Ledger/artifact 的事务 fence。实际 native grant 撤回、Ledger correction/unlearning、祖先到期会关闭使用；当前 registry 独立 Revoke/Quarantine 提交能力仍按已有接口范围，不被本片扩展。

## 测试与身份口径

新增 C1 七个 integration 声明、C2 十个 integration 声明，实际选择、通过、忽略和失败只以原 Nextest 日志/终态为准。新测试建立真实 Memory grants、正常签名 Ledger 事实和真实发布 Artifact owners；fixture 签名只限定测试权限，不是用户/远程 actor 的实际授权。g2 fixture 使用既有 g1 数值 fitter；本片生产接口不产生 g3。

取消用真实 SQLx source-policy 查询完成事件作阶段观察：C1 先测相同原闭包查询数 N，随后在新目标读取的第 N+1 次完成事件处取消；C2 在 forward 后第二次当前源查询完成事件处取消。若真实事件不可观测或未来已完成，测试必须失败，不用固定 poll 次数、外部 flock、SQLite 写锁或 skip 代替。它们不声称覆盖所有 possible await 或真实进程被杀。

冷打开测试是同进程 drop/reopen 真实 owners/文件；Ledger fixture recovery 会重建固定测试 trust 签名。lost-ACK/损坏/截断通过关闭后的真实文件故障镜像注入，不是任意生产权限接口。没有未报告的真实跨进程 A/B、Linux 或 Windows PASS。

第一组 source freeze 为 gate-source-attempt1，随后仅时钟 comment 校准导致 gate-source-attempt2；attempt1 启动工具 aborted-before-dispatch，没有 Rust job。首个实际 Rust gate 为 main 1a29c21bd22-d253-7e38，normal just test，独立新 target，Rust 1.96.0、just 1.58.0、实际 PATH 的 nextest 0.9.146，nice15、Cargo jobs2、requested test threads2（不使用 --nocapture）、locked/offline、原 local retries/watchdog。完整 source manifest 13,603 路径；树 8e967f72fd7cae571becd20b0abcdbfc4538b421，codex bb2494854e2b5f13d4e9d622445e3dc349321ceb，manifest SHA256 9d14a8773297898dfa285bd1b8c15cdcfe5dcaa9e07a71a65d38624ed728a95b。此条是输入身份，不是通过结论。

旧 ROG 被取消门槛和 Mac 旧9B retired target 均保持原状。已读实际 main marker 与当下工具/资源，使用新的 main 9C 构建目录；不将这个新代码资格冒充 Linux 旧门槛重跑或已通过。任何后续 g3 adapter/publication/采用都必须在独立 overlay 另行组合验收，本片测试不为它们背书。
