# 原 nextest 上传的空间失败与自有旧缓存备份

原 upload ID hcsn_r11_nextest_0137_38fd6275_v1 已确认 8,232,960 字节；下一 491,520 字节分片由 rog-ts 返回 ENOSPC。尚未 commit。此错误证明该写入失败，尚不能凭它区别文件系统容量、配额或其他空间限制，也不能把任何原 UNKNOWN 科学或 HIA 请求改写为零执行。

当前 qualifier 已冻结并写入远端，实际 SHA 匹配，但编译/18项夹具仍未启动。当前限制与将来实际资源准入分别保留。

本次备份只包含本任务已经以 exit 1 完成的 RAW2 准备缓存中的八个最大 JSON 源文件，共 3,518,838 字节。逐文件重新读取固定 runtime Git blob，保存完整原文，并与当前旧副本的 SHA-256、长度、独立 inode/version、单链接属性核对。RAW2 原失败收据已完整归档 7c217cf；这些是可重建的旧复制品，不是运行中的服务、原请求日志或待验证的 raw6_snapshot。

RAW2_CACHE_RECOVERY.json.gz.b64 是完整八文件备份。恢复时严格 base64 解码、gzip 解压、核对备份身份和逐成员 SHA/Git blob 后，再写回指定自有缓存路径；不能将任意输入路径当作恢复目标。解码后 JSON 包含 manifest 和八个 text 原件。functions store 同时保存完整原文、压缩字节和身份。

只有在此备份的 Git 字节读回一致后，才按 CACHE_RECOVERY_PLAN 的固定八路径和 expected_version 将旧副本原子替换为空文件，逐项保留回执。它只为正常资源观察/恢复争取最少空间，不声称已经满足 6 GiB 编译门。raw6、所有原始失败/UNKNOWN记录及其他任务文件均不修改。

inspect_owned_storage.py 只观察文件系统容量、CPU affinity 和本任务六个已知源码缓存的文件大小。它不读取活 JobRecord，不跟随 symlink，不读取或更改 .hepta- 侧文件，不执行编译/模型/科学，也不重放旧请求。其结果只是时点观察，不是所有者隔离或文件系统原子快照。

另已静读固定 ee6104 的 binary_file.py：upload_chunk 追加时可能在 all_write/fsync 失败后留下部分尾部；同一完整分片若与不完整尾部重叠会被拒绝。因此只沿原输入作正常恢复，绝不手工修改暂存文件或 ledger。若正式接口确认无法恢复，应保留原阶段并由正常 abort/新传输流程处理；不把那种传输恢复称为重跑科学。
