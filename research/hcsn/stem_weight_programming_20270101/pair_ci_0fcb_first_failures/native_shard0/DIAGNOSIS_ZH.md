# 0fcb 原生分片 0 首轮失败的只读诊断

固定 run 53258592775、job 164935116811、attempt 1；测试 head 为 `0fcb844d1ecc84c1e65a1cbf356f7e2a772c7171`。原日志记录实际 checkout 前后同一 head 和 tree，dirty=false。没有触发重跑，也没有修改生产或测试源码。

## 实际结果

原 nextest 汇总是 23,341 次测试、23,340 通过、1 持续失败、92 跳过；其中有 1 项在 CI 原有重试后通过。持续失败是 owner_service_invalid_durable_drain_does_not_acknowledge_or_reopen，两次内建尝试均在 owner_service_tests.rs:335 失败。

断言期待 Host(IdentityConflict)。原始 stderr 只打印 matches! 断言，**没有打印实际返回 variant**。不能把下面的静态路径推断冒称已观测到的返回值。

## 源码身份与静态路径

失败测试、owner_service.rs、owner_drain_control.rs、owner_host.rs 在基线 `07e5265b02853da34c97aed44e2bdeeb85c1831d` 与被测 head 全文相同；精确 blob 见 DIAGNOSIS.json。这四处不是本轮 Pair 或 cfg 修复改动。

测试先用普通 fs::write 写入不完整的 DRAIN.v1，没有指定文件权限。生产入口先停止 admission，再沿 persist_durable_drain → write_create_only_or_exact 处理已有文件。后者在比较 payload 前通过 open_small_record / open_owner_file 校验 Unix 私有文件属性。

owner_file_metadata 对链接数不为 1 或 mode & 0077 非零返回 PathBoundary。只有文件元数据先通过后，不同 payload 才返回 IdentityConflict。因此该测试同时依赖当前进程的 umask；例如 umask=0022 时普通新文件是 0644，将先命中 PathBoundary。原日志没有记录实际 umask、marker mode 或错误 variant，静态证据不能把这个条件分支提升为本次实测 variant。

## 最小修复方向

若目标是验证“不完整 payload 不确认 drain 且不可重新打开”，应把该 fixture 显式构造成合法私有文件，再保留原精确 IdentityConflict 断言。权限本身不合法的文件应有独立负例。不能为使测试通过而放宽生产权限规则，或把断言改成接受任意错误。

本轮交付仅包含原始日志、无损压缩、来源对比和静态诊断，没有运行额外测试。

## 原件

native_shard0_job_164935116811.log.gz 为 GitHub 日志接口返回的完整解码文本按 UTF-8 保存后的确定性 gzip。ANSI、已有行尾和内容均保留，解压逐字节相同；没有把它说成未取得的 GitHub 原始 ZIP 容器。完整 UTF-8 文本为 6,718,496 字节，压缩为 935,374 字节，均有 SHA256 和 Git blob。没有在 Git 当前树展开原始负控日志文本。
