# Active455 原六项 ordinary 执行绑定

状态：SOURCE_AND_PREPARATION，BUILD 与测试当前均为 0。

## 原件与入口

完整 455 件冻结源码来自 c8444cc05bfe2654095eb9a081baee5b3a22f332；455 行对象原字段与全文均保留。原 ROOT 接受 7873c8038ec9d099e1a2325dfec39d0177e7a94d。
入口是 MODULE_UNITTEST test_active_contract.ActiveContractTests，原 6 方法与 3 import roots 来自 06e0c05a4c7070e0288a51116fbcf02df95dfb9a。不导入 Torch/NumPy，不创建 ActiveSession，不运行模型或 provider；三个 owner 用例是原测试自有 TemporaryDirectory SQLite 事务，测试自身清理临时 DB，不能称真实生产 owner 交付。
全路线最多一次原测试，已有实际 0；任何失败或 UNKNOWN 保留，不自动重试。AST/BUILD 是元数据，不增加测试次数。

## 最小运输差异

以已实际原 ordinary6 launcher d4bbf4cc99aadd55ae98dc9a3b4f79e1ca9bc9cb、builder a78859ee4f118111798c148ac629041eee57d802 和 supervisor 4d631fc1e7190986d2f28c96ec6970544e095f9e 派生。完整 literal delta 单列；sup 原文不变，6 方法及生产源码未改。
source = 455 原件 + ROOT 接受 + launcher + supervisor = 458 件 / 6985881 B。
输入 7771575 B，明确上限 8 MiB；源单件 2 MiB，最长 archive path 325 UTF-8 B，以 384 B 为有限接收门。
普通成功新增 9 actual 原件，manifest 前 467 / 含 manifest 468；硬门为 469 originals /470 total。
展开含 manifest 32 MiB，ZIP 32 MiB，parent FSIZE 32 MiB。保守失败界 6985881 + 11×2097152 +2097152 = 32151705 B <33554432。压缩大小仍以实际门判断，没有压缩率保证。
launcher 在原 ECHILD 之后遍历完整 ZIP，逐成员 CRC/SHA 验证，并留在当前 owned host root；借用已实际 Bank6 表示仅移除 stdout 的重复 base64，完整 ZIP 仍保留。

## 真实本地资源

当前只读 probe 7cfc8c/0：Python3.12.16、可执行 SHA ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796，SQLite3.55.0，CPU0 在 affinity 中，fresh 根均不存在，/tmp 可用3416899584 B。BUILD 固定具体解释器与完整 sys.version，再验证 CPU0。
测试父/子沿原 512 MiB RLIMIT_AS、CPU20 秒、tree wall20秒、cleanup5秒、outer45秒；这是 per-process AS，aggregate_memory_bound=None，不能声称树级 cgroup 内存帽。原 child FSIZE512 KiB；stdout 正常接受另按原 binding163840B 拒绝超限，stderr512 KiB。128 MiB free-space 门保留。
新根 /tmp/ndu-active455-ordinary6-ca8ebade3ce1-v1；prep 根 /tmp/ndu-active455-preparation-ca8ebade3ce1-v1。create-only，源码/RUN 与 actual/host 分离。

## 云优先选择依据

正式 installed router 当前71368B / e54d1078ae64dec2cf1337c4bca52d7904eb37004f2450a3128a12936691b1ca，原 parser 与 evaluate/probe 链已只读绑定。一次 CPU evaluate 原 job1a2d0e58f88-5600-486 succeeded/0，完整3477B stdout：三 Colab 身份/CPU/profile 可用，但原账户记录 ACCOUNT_RESERVED/RECONCILIATION_REQUIRED；三 Kaggle 返回 HTTP_ERROR 并有原保留记录。没有可用于本任务的新 owned cloud route，因此使用当前本地有限 stdlib 路线。此为本次观察，不是永久无云；没有释放/接管他任务，也未 plan/execute provider。该 evaluate 的本地 Store/锁/过期元数据可能写入，不能写成纯文件只读。

## 同编排收取

唯一调用返回后先保存所有 tool response/权威 exit、完整原 stdout/stderr。只读 byte collector 固定 O_NOFOLLOW、owned regular file、前后 stat stable，64 KiB/块、最多512块、32 MiB ZIP、900 秒累计窗口，不重置计数/不科学重跑。
原 ZIP 完整块全部进入 immutable Git carrier 并 exact 回读，随后原 ZIP 与控制载体保存 Library；Library 未成功时明确 TRANSFER_GAP。不要把远端路径当本地，不手动 signed URL 上传。
数据 reader 从原 ba81aea… 最窄变更：完整 stdout JSON、无重复 base64 时读同一路径 ZIP、470 members/32MiB/384B，其他 duplicates/hash/CRC/source/method/ECHILD 门保留；它不导入科学源，失败不得回头重跑测试。
本 RUN 的 actual/source/manifest 原字全部保留。原 stderr 与 TERMINAL 内 archive_pending 历史字段不回写；后置收取 receipt 单独闭合交付。
