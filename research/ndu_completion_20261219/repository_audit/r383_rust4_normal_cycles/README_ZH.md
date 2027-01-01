# 四个 Rust 包的实际 test → fix → fmt

| 包 | 通过 | 测试提交 |
| --- | ---: | --- |
| codex-state | 221 | e594fc07199d80de12e114fc900f4e7fd5964bb7 |
| codex-rollout | 125 | e594fc07199d80de12e114fc900f4e7fd5964bb7 |
| codex-thread-store | 235 | a8fa52711b3e31df2aee7eb5b1f30d43debb1a25 |
| codex-hooks | 159 | 7713f2e9dd9900845136197f3fd33f501b53e520 |

共740项通过、0跳过；是各源码版本的独立包门，不是最终HEAD的全仓CI。锁、feature、正常构建profile不变。随后正常fix及scoped fmt成功；遵守仓库要求，fix/fmt之后没有再启动测试。两次fmt已发布24c63bef与0a1c917f并全文回读。

行为覆盖分页Git字段显式清空、旧记录缺项补齐、迁移恢复的目录同步，以及hook stdin与wait共享deadline。真实1 MiB输入阻塞回归约2.050秒超时；读完后挂起约2.006秒；原BrokenPipe/输出保留回归通过。时间仅指本次日志。

thread-store首次测试断言编译失败、首次fix磁盘额度失败均保留。断言修为等价序列化比较；只清理本任务可再生构建缓存后重跑fix，未删除回归或降级环境。hooks原静态156行估算有误，Git compare实际126行，原记录与勘误均保留。

COMPLETE.json含45件完整原日志、请求、终态、失败与缓存回收、源状态、fmt和Git回执；每件独立bytes/SHA256。旧门的NOT_YET_RUN保留当时含义，后续fix/fmt终态另行接合。

先前app-server的20项失败和3项跳过没有被这740项覆盖；缺失fixture二进制、im-config stderr与V8预编译404仍需闭合。全仓审计未因此宣告完成。
