# 外置 authority frontier：独立静态复核

审查对象是 root 冻结的 `SOURCE_MANIFEST.json` 三文件 overlay，基线 `9c0dd24a40723fb1b4529530eb35d4c2bf11928f`。逐文件重算 bytes、SHA256 和 Git blob ID 与 manifest 全部一致；本审查未运行 native 测试，没有修改被审查源码。

| 文件 | SHA256 |
| --- | --- |
| `authority_frontier_file.rs` | `32b453f376e196dce744089ace13bb497c47a0e65efb3f758e99137935764a07` |
| `authority_frontier_file_tests.rs` | `18da77a9c036d4a739193c3af0d8b2f36cf34c9a6f8436627b6800c5f899cbab` |
| `lib.rs` | `43851dc0bed38a83316ef47cc63c536d0d000738cc593e196df7a3a619a028d9` |

## 发现与修正

初稿的 `open` 在验证完整尾帧后直接返回。若前次写入完整，但进程在同步之前退出或同步返回错误，重新打开时可读的尾帧仍不能直接充当已建立持久性的确认；随后 `load` 或 no-op CAS 也会接受该状态。冻结版已经在完整解析和文件/name 校验后，重新执行文件及目录 `sync_all`，再校验后才返回。保守接受完整但前次未确认的尾帧仍可能让外部 frontier 超前于 local state；原 authority owner 的拒绝/恢复语义继续适用，不能擅自回退。

初稿对文件 mode 只拒绝 group/other 位，冻结版改成精确 `mode & 07777 == 0600`，使实现与描述一致。特殊文件打开加入 NONBLOCK，之后仍要求 regular file；这属于非法路径的可靠性收紧，不把初稿宣称为已证授权绕过。序列化初始值和 next 使用借用，避免在有限 frame 检查之前复制整个泛型输入。

## 当前可确认的设计属性

在宿主诚实保管外部目录、底层文件系统提供所用同步和排他锁语义的前提下，当前实现的流程与原 `AuthorityFrontierStore` 合同一致：仅 absent 文件允许 create；open 不初始化、不截断、不修复损坏；同一实例用 mutex 串行化 CAS，原文件保持独占锁；expected 不匹配返回 Conflict；写入/同步不确定后原实例永久 poison；每次 load/CAS 检查文件描述符与固定名称的 inode/device、单链接、owner/mode/size，并重新验证有界历史的 owner/sequence/hash 链与内存 snapshot。

frame 上限 16 KiB、文件上限 16 MiB；超限不增加隐式轮换或丢弃旧历史路径。固定文件名代表每个目录容纳一个 owner，调用方必须为独立 authority 分配相应目录。`lib.rs` 仅增加带 `cfg(unix)` 的模块和导出，未把 Unix 文件 API 暴露给 Windows 编译。

七项测试设计覆盖并发单赢家、owner/排他/no-op/reopen、损坏后的 poison、拒绝不完整尾帧且不修复、替换/硬链接/权限变化、absence/超大初始输入、实际 `AuthorityLeaseRegistry` 对 local snapshot 回滚的拒绝，以及主动违反外部 custody 后旧完整历史仍可被读出的能力边界。这里记录的是源码覆盖；实际通过数、编译耗时和格式化后的精确源应由单独 native receipt 证明。

## 结论与边界

上述具体初稿问题已在冻结源码中修正；在声明的外部 custody 范围内，没有发现新的阻断性语义缺陷。该组件不会产生 lease、签名、受保护时钟或 ModelUpdate 权限。hash 链不是新鲜度认证；同时回滚 local authority 与其外部完整 frontier、恶意外部管理员、磁盘硬件不兑现同步的场景，不在这次审查所建立的保证内。测试目录分离也不能自行证明真实部署确有独立 custody，实际宿主部署仍需明确该边界。
