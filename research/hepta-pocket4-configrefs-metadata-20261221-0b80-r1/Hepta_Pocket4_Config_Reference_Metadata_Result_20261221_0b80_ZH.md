# Pocket4 配置引用元数据事件：完整失败记录与下一步边界

## 结论

本次唯一事件 `wsp0b80-pocket4-configrefs-meta-v1` 已以 **FAILED / exit 1 / SYMLINK_REFUSED** 结束，原 H job 为 `1a29c0b7367-d253-7ce6`。完整标准输出、空标准错误及 durable 终态均已保存并逐字核对；没有重新执行。

这次确认了执行服务当前引用的 **8 个唯一配置路径**，与冻结历史种子逐项、顺序完全相同：1 个服务主文件、6 个 drop-in、1 个 environment 文件。随后按 `O_PATH | O_NOFOLLOW` 打开首个固定主文件引用，`fstat` 表明其末端是符号链接，冻结拒绝条件立即生效。程序没有跟随链接、读取目标、读取任何配置正文，也没有获得目标文件大小。这个失败是元数据探针的保守路径合同被触发，不是配置内容错误的证据，更不是生产服务已恢复的证据。

证据均来自本目录原记录：`preparation/ORIGINAL_STDOUT.bin`、`ORIGINAL_STATUS_RAW.json`、`ORIGINAL_READ_RAW.json`、`probe_refs.py` 与 `SAVED_BYTE_VERIFICATION.json`。

## 原事件、版本与范围

| 对象 | 身份 |
| --- | --- |
| 执行时间 | 2026-12-21 23:38:46 America/New_York；原 UTC 为 2026-12-22 04:38:46.628434 |
| 源码 | 13,924 B；SHA-256 `58c89e03b0cab17117dcfa7f97c7b49dc1d955bd1cf98727a8d949f83127bc07` |
| 冻结协议 | 3,281 B；SHA-256 `42868440c3c522215b36164ffd8bf9950a9e2cfb3e792f6dcc537eb4a12b9403` |
| 原派发请求 | 21,281 B；SHA-256 `44dcd82f350b9d68d4b2308a5b43a7457cf88209ea20ce86eaa765e3adeba3ab` |
| 固定引用种子 | 1,986 B；SHA-256 `602414fc516edca3adb34895bcc558363df7b38a7c65f605f47a1c6f2d63fed4` |
| 标准输出 | 2,936 B；SHA-256 `87d33c816fec8f7f37ba3a4e0e6fa081a1b84f7ead295858bd6bc00d61c2cf64` |
| 标准错误 | 0 B |
| 原前序 A | `1a29bf9a45b-d253-7b95`，`CONFIG_FILE_COUNT_LIMIT` 失败；始终保留，没有重跑 |

前序 A 的复合门同时检查数量及唯一性，并未输出当时路径列表；不能把这次 8 条引用的观察反填成前序 A 的完整状态。本次是独立、预先批准的元数据事件，只提供自己观测时刻的事实。

根代理在执行前审阅最终源码、协议与种子，并批准一次执行。HIA 同行最终书面审阅文件在派发后补入交付包，其内容核对相同源码，但**不是事后修改冻结输入或准入规则**。源码保留了早期版本、最小修订差分和原草案。

## 实际读到了什么

唯一一次 `systemctl` 返回 0，捕获 857 B 标准输出、0 B 标准错误；原始命令输出不向外展开，只输出白名单属性与引用集合的安全投影。当前观察为：

| 字段 | 保存值 |
| --- | --- |
| MainPID | 0 |
| ActiveState | activating |
| SubState | auto-restart |
| ExecMainStatus | 6 |
| 引用条数 / 唯一条数 | 8 / 8 |
| drop-in 条数 | 6 |
| 未知引用 / 重复引用 | 0 / 无 |
| 与种子有序引用相同 | true |
| 已尝试元数据目标 | 1，角色 fragment |
| 路径分量打开计数 | 7 |

`SYMLINK_REFUSED` 位于源码末端 `O_PATH` 文件描述符的 `fstat` 之后、允许返回普通对象元数据之前。因此能够确定第一条主文件引用末端是符号链接；不能从本次记录得出链接目标、目标文件大小、目标有效配置或其是否导致退出状态 6。其余 7 个目标没有被尝试。

配置正文、`/proc`、HFX、OMS、journal 正文与 magic 字节均为 **0**；模型、encoder、训练、DP、broker 请求、生产状态写入也均为 **0**。`systemctl` 的内部本地系统 IPC 是已声明的唯一例外，不是 broker/socket 探针。

## 资源与成本

冻结资源为单 CPU affinity、nice 15、父/单子地址空间各 128 MiB、父 CPU hard 2 秒、子 hard 1 秒、Python 守卫 6 秒、H 外层 8 秒、输出上限 16 KiB。H 请求的 100% CPU 和 256 MiB 不能冒称已独立核实的实际 cgroup；原字段 `cgroup_actual_verified=false` 保留。

原终末前快照记录 SELF CPU 0.024253 秒、已等待子 CPU 0.002929 秒，合计 0.027182 秒；SELF 最大 RSS 21,408 KiB、子最大 RSS 10,744 KiB。守卫终末前墙钟约 0.007486 秒，唯一 systemctl 调用墙钟约 0.006622 秒。这些快照早于终末序列化及解释器退出，不等于完整进程 CPU；H durable exit 1 是本事件最终状态。SELF + CHILDREN 不计 systemd 守护进程处理成本，也不证明底层物理 I/O 为零。

## 对后续根因定位的含义

当前已经排除了“冻结历史种子不包含当前额外引用”这一种解释：本次所有当前引用与种子相同。尚未进入有效配置内容、OMS 状态、恢复 journal 或 broker 输入，因此不能定位具体 catchup INVALID 分支。

下一步只能先提出一个新的、有界链接元数据投影方案：对固定已知引用使用不跟随语义记录链接自身身份及受限目标字符串类别，不打开其目标，也不增加正文权限。中间路径分量仍需拒绝跟随；目标字符串必须先脱敏、限制长度并按允许路径类别输出。方案与资源需单独审阅，不能把本次拒绝自动改成放行，更不能调用生产 Replay、Init 或 PreparePrivateState。

这项状态调查不取代真实模型质量证据。独立 WATCH 队列已有 226 行自然成熟、16 个固定对象对照的他方固定结果，见私仓提交 `2774fcb798a41622b0f460108866a548cda38aac`；不能把全项目 future 样本数写成 0。本事件自身没有新增任何交易样本，也没有用该 WATCH 集选参或拟合。

## 完整性与交付

`SAVED_BYTE_VERIFICATION.json` 只核已保存数据：原 H start/status/read、两个流的完整 hex 范围与保存字节相等、见到/存下字节数一致、synced/无截断、最终失败码以及源码/协议/请求摘要。没有再次访问 Pocket4。

完整私有 ZIP 保存全部原准备文件、真实原请求与工具回执、stdout/stderr、前后源码和差分、冻结协议、审阅说明及交付清单。任何失败状态都未被更改为成功；本报告不声称未来输入恢复、checkpoint 改善或生产采纳。
