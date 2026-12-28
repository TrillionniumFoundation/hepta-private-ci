# 固定 75 段运输层：独立源码与耐久性修订审阅

**结论：ADMIT_SOURCE_ONLY_TRANSPORT。** 对最终 `transport_once.py` 14,782 B / `0cdc11f41fb162341acf4eeb79c5faba6acbeab3d64d57074ea6adabdbc67982`，本轮未发现所审范围内必须先修复的确定阻断。准入只涵盖冻结来源的 build/receive 运输程序；不证明 75 个下载、运输作业、组装或离线环境已实际成功。Root 仍是唯一执行者。

## 原件和审阅范围

完整读取旧 299 行运输源、真实已执行的 `claim_desktop.py`、首片 SCP 请求及保存的正常返回，再完整核最终 322 行源的差分。旧源 13,835 B / `0403e8afa36584ca76ed7f9b3f465712e2bf1acb73a4988cd64f493fa8b4a44b` 原字保留。真实 claim 源 1,394 B / `4fac35bbd105dd0f5be984f058e7ddbe0cc0e42696328dcb445fdf47bd33f797` 未被修改或追认成修订版。输入逐文件身份见 `INITIAL_IDENTITIES.json` 和 `METADATA_RESULT.json`。

本地只执行独立标准库身份检查器：28 项元数据关系通过，3 份 Python 只做 AST。逐函数 AST 比对确认：旧函数除 receive 外全同；仅新增 sync_original，receive 增加目录同步与收到 TAR 的同 inode 同步。顶层常量、预算和主入口未变。没有导入作者模块，没有运行运输、SCP、下载、安装、模型或其他候选函数。

## 两项修订已闭合

旧 claim 曾创建 `segments/segment_0000..0074`，但只同步 root 与 root.parent；各接收文件的父目录同步不能替代 segments 中 75 个子目录项的同步。最终 receive 第 242–245 行先验证 owned、无 symlink 的 segments/root 并同步两级目录，然后才创建成员；每个成员已有文件 fsync、完整原字读回和 segment 目录 fsync，补齐这条祖先链。

旧 receive 对 incoming TAR 只做 SHA 读取。新增 sync_original 使用 O_NOFOLLOW/O_NONBLOCK，只接受 owned、single-link、bounded regular 文件；同一描述符 fsync 后，fstat/path token 必须仍与 before 相等，再同步 incoming 目录。其返回 token 必须等于首次完整 TAR SHA 读取的 token。接收结束仍要求整个 TAR 的完整 SHA 及前后 token 相同。因此本版可在完成这些门后声明收到的 TAR 副本及已完成成员的相应耐久保全。达到硬截止时仍只保证已经完成同步的前缀，不能承诺新 receipt 必然产生。

## 完整字节与来源链

build 固定读取 75 段各 REQUEST、RESPONSE、RESULT、RECEIPT 和 body 共 375 件，源根、plan 和 worker 的 whole pin 固定。每段要求保存结果成功、原请求计数为一次、retry 为零、EOF、pending_unwritten 为零，并核 body 原字 SHA 同时等于保存 result/receipt；全部 body 总计 226,687,266 B。以固定顺序写 USTAR，最后附完整 TRANSFER_MANIFEST，共 376 个 regular 成员。一次仅保留约 4 MiB 段正文；不会将 226 MB TAR 全读入内存。

receive 在读取任何成员前核完整 TAR 大小/SHA。成员必须与固定 375 名称加 manifest 的顺序完全相同，不接受目录、链接、sparse、PAX 或任意扩展名称。逐成员核长度、完整 SHA 和原 AI395 绝对路径，create-only 到既有 Desktop 的 75×5 布局，完整回读后才计入 written。末尾再次全 TAR SHA/token 核验。首片试传 `.scp.part` 在 incoming 目录，与这 375 个目标路径不冲突。

这不是新的 HTTP 获取器，也不凭传输成功取代下载来源资格。固定 assembler `668a3f8172b3d857487446d6dc16f4d4ec4a2ed943a4a84e10e428cdae9921a8` 仍须独立核每段完整正常四原件、原 REQUEST、响应头、body、75 个不同实际 job 及完整 44 对象原 SHA。此运输 TAR 不包含 service_originals 的正常四件；Root 必须另按原 assembler 布局保全这些真实控制原件，不能从 receipt 合成 START。

## 预算与失败范围

保留 120 秒 work、最多 30 秒 closing、绝对 150 秒；关闭期限只锁定一次。work alarm 先武装同一硬截止再抛异常，closing 到期直接非零退出。CPU soft/hard 60/70 秒、AS 256 MiB、单 CPU、TAR 上限 300 MiB 没有因修订放宽。普通失败保留已写结果与 type/message；源码没有承诺完整 traceback，也没有自动重试、恢复覆盖或重新选择片段。Root 的 normal 应给既定 180 秒，实际吞吐及系统 I/O 延迟须以实际返回为准。

## 实际与条件结论分开

已保存首片 SCP 正常 job `1a2bc8c752c-49c7-7fc9` 为 exit 0、完整空两流；目标 file-info 保存 4,194,304 B / `3b4b9b456e379cee050a1a09f7d5edab8335e700c1b21e75f3a02bdabcbf7fcd`。本审阅只读取这些原件，没有重新访问主机或完整 body。全 75 段、完整 TAR、最终 receive 和 assembler 的实际结果均由 Root 后续绑定；本报告的源码准入不提前给这些步骤 PASS。
