# CPU wheel overlay v1 失败与最小 v2 修正

## 已保存终态

v1 原事件 `1a29da22996-d253-a0ef` 是 durable exit 1，非 UNKNOWN。`INSTALL_RESULT.json` 完整 1,192 B / SHA256 `d55dea913427d90f592d5b40a9fbf7bef66e9c0e62d0fd3388b5ab49abaf33ac`，原日志 772 B stdout / 633 B stderr 全字、hex、长度及 durable 状态已互核。失败为 `WHEEL_METADATA_AXIS`。已开始并返回 24 个 wheel 读取，核 13,769,844 B；声明 2,273 文件 / 45,229,683 B，实际写 1,761 文件 / 41,087,468 B。pure-Python packaging 入口、目标原生扩展、Torch、模型、网络及 pip 均为 0。实际 CPU 0.308114378 s、post-fsync wall 2.026836156146601 s；旧目录及全部部分文件保留。

唯一只读 ZIP 中央目录检查 `1a29da416dc-d253-a12b` durable exit 0：固定 setuptools wheel 1,201,486 B 的 SHA 未变，共 512 成员。旧 suffix 匹配对 RECORD/METADATA/WHEEL 每种各找到了 17 项；其中 16 组属于 setuptools 内嵌的依赖，顶层 `setuptools-80.9.0.dist-info/` 三项均存在。只读检查 CPU 0.017148519 s、main wall 0.002296122955158353 s；0 包导入、0 安装、0 模型。完整原字在 `SETUPTOOLS_CENTRAL_DIRECTORY_RESULT.json`；这不构成新的数值或模型实验。

## 修正范围

新 `install_wheels_once.v2.DRAFT.py` 仅两处改变：独立 event/root 改为 `wsp0b80-pocket72-rog-cpu-wheel-install-v2`；固定 wheel 文件名的 distribution/version 组成唯一顶层 dist-info 前缀，精确选择该前缀下的 RECORD、METADATA、WHEEL。锁内全部 wheel 名称此前已按官方 wheel 规则验证；本次字节锁不变。

根 RECORD 的完整 namespace 等于全部文件成员的断言、逐文件 CRC/SHA256/长度验证、全部 vendored 文件写入与清单均不删除、不跳过。32 版本及 wheel 原字、两次下载来源、依赖/实际 interpreter tags 校验、资源合同及失败保留保持原样。v2 不读取或覆盖 v1 部分 site，不重取任何 HTTP 对象，也不修饰旧失败。协议中的旧失败与中央目录 identity 明标 provenance-only；运行器不会把这些字段冒称额外执行检查。

v2 仍只有全部 wheel 验证之后的 packaging 25.0 工具导入；不是目标 ABI 或模型资格。源码已 AST 解析，未导入、未安装、未执行。CPU 六前向的后续唯一路径变更在 `PENDING_CPU_INSTALL_ROOT_ONLY_DIFF.txt` 供审，目前原 source-approved controller 尚未修改；须 v2 真正完成后再把实际 34 METADATA、manifest、RESULT 与源 pin 机械绑定。

## 资源与下一步

安装保持 30/31 CPU s、45 s Python alarm、55 s H、384 MiB AS / 512 MiB H、单核 nice 15、最多 20,000 文件与预扣 256 MiB 解包量、单文件 32 MiB、metadata 每文件 8 MiB。目录数仍为 mkdir 后检查，不能称写前目录预留。部分安装、超限或校验失败均终止并保留；没有自动继续或第二轮候选轮子。等待 root 审阅这份 1,632 B 源差分及新协议，然后仅机械冻结状态，执行这个独立 v2 一次。
