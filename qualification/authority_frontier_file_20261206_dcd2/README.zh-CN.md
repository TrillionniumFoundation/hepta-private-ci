# 宿主权限状态的独立持久 CAS frontier

本阶段新增 `FileAuthorityFrontierStoreV1<F>`，供正式 `AuthorityLeaseRegistry` 与 `FinalUseAuthority` 构造器注入。它保存既有权限 owner 的完整 frontier，不签发权限，也不提供时间来源。

## 行为

- `create` 只接受真实新作用域的初始 frontier，以及已经私有化的目录 fd；已有文件（包括空文件或残缺文件）一律不覆盖。
- `open` 读取原始文件与全部校验帧，拒绝缺失、截断、错误 owner、损坏内容和被替换的目录条目。恢复出的完整尾部先重新 fsync，随后才允许 `load` 或无变化的 CAS 返回成功。
- 同一原文件使用排他锁；每次读取或 CAS 核对 fd/目录条目身份、实际 UID、0600 权限、单链接与保留的历史。只有完整 expected 相等才追加 next。
- 追加文件与目录均完成同步后才确认 CAS；未知持久化结果使本实例不可用，不能用新文件或新身份掩盖原状态。
- 单帧上限 16 KiB、整个历史上限 16 MiB。达到上限会拒绝，当前实现逐次重读整个历史，不能声称是无限高频存储。

## 适用边界

宿主必须把此目录放在本地 authority 状态目录的回滚范围之外，并真实保留其 custody。它可以发现本地 authority 的旧快照恢复；它不能发现 external frontier 自身与整个宿主一起被回滚，也不是远程、硬件或第三方 attestation。最后一个新测试明确保留了外部历史自身回滚的反例。

实现使用已有依赖，不更改权限协议或默认 runtime 接线。Unix 文件所有权、目录 fd 与文件锁是其显式平台条件。当前实际原生执行发生在 Linux desktop；尚未凭此声明 Mac 部署通过。

## 验证

基线 `9c0dd24a40723fb1b4529530eb35d4c2bf11928f`。原生测试材料化的 11,434 项源投影已先逐项核验 Git blob 与模式；随后只安装本阶段 3 个产品/测试文件。

原始作业 `1a24b3e9e18-e37d-13d12`，Nextest run `58faba93-3e9e-4754-8661-c8368ae7a466`。完整 `codex-hepta-contracts` 包 **185/185 通过、0 跳过**，其中新增 frontier 测试 7 项。测试本体 34.703 秒，包含构建的测试步骤 87.272 秒。

执行顺序为 `just fmt` → `just test -p codex-hepta-contracts` → `just fix -p codex-hepta-contracts` → `just fmt`。fix 仅删除一个测试最后消费处多余的 `Arc::clone`，产品实现字节保持不变；没有在 fix/fmt 后额外重跑。原实测测试源与机械修正 diff 一并保留，可精确重建，不能把后处理字节说成另一次实跑。

`MANIFEST.json` 列出每项源与证据的字节、SHA256。`native-evidence.tar.gz` 保存全部原步骤日志、原始 receipt、runner、最终源码以及实际测试时源码；`ARCHIVE.json` 给出压缩文件摘要。没有真实用户轨迹、生产密钥或独立收益签名。

时钟、首次真实训练的 owner bootstrap、artifact adoption 与 FinalUse 接入仍按各自边界实现，本阶段的包测试不替代它们的验收。
