# C revision 02：F1 最小修订独立复核

结论：原脚本 RECORD 覆盖缺口 F1 已在源码层闭合；本次差分及元数据范围未发现新增确定阻断。没有执行安装或证明实际 C/D 通过。原 materialization_review_v1 及其 F1 审阅保持。

## 完整读取与差异

完整读取新 10 件、54,128 字节，并逐项核 9 个 payload 与 SOURCE_MANIFEST；首末全文、SHA、bytes、版本均同。新 MF 为 1,710 B / 4a26c41d1d502ff682727574dadc5ef2792b3fb674843542576c06b7ead5939f。REVISION_02.patch 为 7,259 B / c393cdc989b286ebce7721008e6abddee05924a999e54cc5c5943d59833d8b48。源码两组实际 402、369 行。

对已完整审阅的 v1 原字节作精确文本重构，4 文件、4 hunk、4 增/3 删与新全文一致：
- recovery_record_check.py：在完整 original 脚本读取后、首行分割与改写前，增加唯一 matches(pin(original), digest, size)。
- recovery_install_io.py 与 materialize_runtime.py：只把 SOURCE 固定目录 v1 改 v2。
- REQUESTS.proposed.json：只把两个阶段 argv 中的 source 目录改 v2，属于同一 JSON 行。

AUTHORIZATION_TEMPLATE、SOURCE_BINDINGS、PROTOCOL 三原 payload 逐字未变。新 7,748 B RECORD 核 SHA 为 c5c85ddcd435efc505f11856f21010297df4be8e47e03987d9eeb5e9444815eb。完整旧/新映射与首末身份见 READ_IDENTITIES.json；没有以行数代替字节对比。

## F1 修复语义

新增调用先将已读取 original 的 bytes/SHA 与原 wheel RECORD digest/size 比较，之后才允许原 #!python/#!pythonw 首行重写，并继续核 installed 字节和 installed RECORD。因此原记录、原脚本、允许变换、已安装文件四者闭合；原 RECORD 自项空字段例外保持。

新增校验不重读或再解压脚本，不改变路径与权限；仅增加对已在内存原脚本的 SHA 计算。成员仍受原 1 MiB 上限，总阶段时间/内存/输出/读取帽未扩大。拒绝走原 first_error 与 cleanup/最终化流程，没有把坏记录当可忽略项。

## 不变边界

沿用 v1 完整审阅所列：固定 12 档案、11 个安装包及 pip 仅作安装器；原 B2 v2 complete 实际 H/RESULT/MF/档案 pins 准入；新 venv 两阶段、无网络/子进程、Python 可见写域、完整 base/installed RECORD 并集、源/输入末次全 SHA、最后库存/输出身份/截止与 stdout 后门。source publication 仍由 Root 核实；AUTH 未来字段不因本修订自动有效。

两个阶段 key 和物理新 root 保持，是原尚未派发阶段的最小源码更新，不是旧失败重放。原 H127/下载失败/v1 F1 保留。C 仍不构成 D 的新 703 闭包/实际导入与合成资格，更不能替代端点 96 字、p/4、24 槽首过或原五门。

本次只读取与文本/JSON/哈希对比；0 import/AST、解包、pip/安装、HTTP、H、模型、资格或 Git。未读取控制载荷。实际通过仍须 Root 真实派发后的 H 0、完整终态、双 EOF 与完整原件核验。
