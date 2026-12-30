# Rollout 写入与压缩：源码修复及运行门

状态：源码已独立复核，正常编译、测试、FIX、FMT 均未执行；本提交不作为运行通过或数据丢失复现记录。

## 问题与修改

固定源码中，恢复已存在的冷 JSONL 不刷新 mtime。后台压缩使用维护锁，线程写入使用另一套线程锁；压缩最后一次 metadata 检查与删除原路径之间仍可发生追加。这是已核实际调用链中的可达顺序，尚未执行故障复现。

新增永久保留的同路径 .access.lock：写入、直接 metadata 追加及解压使用共享持有者，压缩从第一次状态检查到发布/删除使用独占持有者；独占忙时正常记为 skipped_in_use。保留原线程层写入顺序。共享模式避免存活 recorder 与旧式直接 metadata 追加之间的自等待。

AppendFile 的 Arc 同时拥有文件及锁，每个实际 spawn_blocking I/O 都持有该 Arc。取消等待者不会提前释放仍在执行的 I/O 所需锁。文件字段先释放，锁字段后释放。原 write_all/flush 完成语义保留；没有加入磁盘断电持久性承诺。

## 独立核验与适用范围

Root 用独立严格 unified-diff 实现逐段核对原行、hunk 偏移、长度、完整输出和摘要：7 文件精确复原，294 行增加、32 行删除，共 326 行。这个保存文本检查没有执行 Rust。

接入前，分支 7471e1c4f39e3fc7358a269ee335a50bc9d35d18 的五个原文件全文与审阅基准相同，两条新增路径在完整目录中不存在，整个 rollout 子树仍为 8f5e5b9d94ae342a4c5b5d03a08268373233631d。根 AGENTS.md 完全相同，codex-rs、rollout、src 没有额外 AGENTS.md。

已核生产入口、旧式 metadata 直接追加、实际写入释放顺序及压缩/解压发布流程。完整材料及早期修正保留在源码包 c84662c75029971e16f35f2bb401ff4750653ddd。原包的 SOURCE_ONLY 状态描述其封存时刻；本提交只推进源码接入，不改变执行状态。

测试源码覆盖真实 recorder 与真实 worker 的冷文件交错，以及取消等待者后真实 blocking I/O 继续持锁。二者均未运行，不把定义的测试算作通过。

## 正常验证顺序

从本提交的完整隔离 checkout，按原 AGENTS 执行 just test -p codex-rollout -p codex-thread-store；实际通过后执行相同两包的 just fix，随后 just fmt，保留完整日志与最终差异。按仓库规则，FIX/FMT 后不重跑测试。不得改原重试、超时、特性、锁文件或 sandbox 行为来取得结果。

当前本地 exec-server 在进程创建前返回 502，HeptaRuntime 的请求审计不可用并拒绝派发。正常门保留 UNRUN。没有通过其他通道绕过该拒绝。

父目录持久化、跨路径 archive/revert、外部非合作写入者与网络文件系统锁语义仍需独立验证；本次同路径合作锁修复不自动解决它们。
