# LocalThreadStore 字面元数据更新串行化 — SOURCE_ONLY v1

## 结论与当前状态

固定研究基点 54cd8f04b0dd636f3e4b416f91b9867b5ef682f9，完整 Git tree a75bb944a1a973df234de945c32836c1a4fe9c97。两个修改前像与该提交目录实际 blob/size 一致，两个新路径在该固定目录中不存在。本包保留完整前像、最终源码、精确补丁、实际调用与规则原件。只完成源码审阅和 88 项保存文本/差分接合；Rust 编译、三回归、正常 just 门、H 与普通 refs 写入均为 0。不得将这些保存检查写成测试通过。

问题位于同一 LocalThreadStore 及其 clone 的 update_thread_metadata：无 staged pending entry 时，两次字面补丁分别读取旧 SQLite 行，再各自 upsert 整行；后完成者可以覆盖另一补丁未涉及的字段。这是依据真实源码构造的可达交错，未执行数据丢失实验。tokens_used 是 SQLite 元数据投影，本报告没有把它认定为 RolloutBudget 授权账。

## 最小改动

4 个源码路径，333 additions、0 deletions，单个逻辑改动小于 500 行。两个原大模块仅增加入口/字段与测试握手；新锁模块 38 行，新回归模块 263 行。没有改 SQL、schema、Cargo 依赖/锁、费用、权限、更新字段规则或既有错误枚举。

每个 LocalThreadStore owner 的 clone 共享一个弱引用锁表；同 thread_id 持有 OwnedMutexGuard，覆盖完整字面补丁的读取、合并、写入和原后续工作。不同 thread_id 使用不同锁。锁表查找在等待单线程锁前释放；空闲弱项在下次获取时清理，不扩张原 live-writer 永久协调表。HashMap 的容量高水位并非新的总内存上界。

新增锁不替换 writer/lifecycle/OS writer 锁。原 compatibility-history 路径会在内部获取 live writer 锁，所以不能在入口复用该非重入 writer 锁。详情见 LOCK_AND_CANCELLATION_ZH.md。

## 精确有效范围

本候选闭合同一 LocalThreadStore 及其 clones、共同 thread_id 的完整字面 update_thread_metadata 调用相互覆盖。独立 LocalThreadStore owner、直接 StateRuntime 写入、backfill、archive/unarchive/delete，以及 live_writer::sync_materialized_rollout_path 的另一整行读写路径，不自动加入这把锁。没有声称数据库级或跨进程串行化。

调用 future 被丢弃时，owned guard 释放。测试中的取消固定在真实 get_thread 返回后、upsert 前；未承诺已向 SQLite 提交的操作会回滚或已经静止。后者是原实现与驱动的取消边界，不以锁释放推定数据库 quiescence。

## 下一步正常门

Root 在独立、完整、固定提交 checkout 应用原字补丁后，依次运行 just test -p codex-thread-store、成功后 just fix -p codex-thread-store、just fmt；保留全部结果与最终源码。不得在 fix/fmt 后自行复测，不改原 runner、features、锁或超时。详见 NORMAL_GATE_PLAN.json。没有要求新增全仓测试：本候选不修改 common/core/protocol。

本包为独立修复，不增加 canonical 语义覆盖计数。此前 local3 审计包 3e897bccfe47a6c98804b7233b13f2301f871890 原样保留。

## Root 源码接合

本次将四个固定最终源码应用到研究分支 f570b48a00c441b2c7f38abd0288865d5221d038。两个现有文件已从该提交完整回读并与封存前像逐字节相等；两个新增路径按本次提交的实际父树检查不存在。完整原件包为 7489bc11791f562036f81a1438982d8dee45f6e1（2036078 B，SHA256 3d0a59ecf624ef3da4947c889e4e7f0fb4a72bf4a2cf9d63109ae7f703086827）；独立复核原件包为 68ec6995c18f97399ccb914518fdfcb2dd5d9d10（115575 B，SHA256 5a6700100a66b8a4cc31d1fb8db37d8e80aa28a776840241023343026d4c0ef4）。

此提交的 Rust 编译和回归状态仍为 UNRUN。下一步在已准备的独立正常 worktree 中执行 codex-thread-store 包门；实际结果将另行保存。早前 codex-hepta-neuron 的 403 passed / 1 skipped 不包含本修复，不能转用为此修复通过证据。
