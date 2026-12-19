# EPIC 18 单一 1 MiB 恢复后继：独立静态审阅

结论：PASS_STATIC_WITH_EXPLICIT_SCOPE。原 18v2 unknown 与更早 phase18 failed2 均保留；本结论不声称新请求已执行或自然数据已完整。
源码 f219101c32f6a76d1265359de80a530282e1d652，533 行 / 39,378 B，SHA256 26cde058c5af94335cbccee6bb549511c48a6a65ea4bdbbb6038950553f0d5f0。
基线 3b635188abb806bb553a347c40689cf29eec8c6a；协议 c600e6133f1c6a51c0d3f2ea19ab5295cff6d41b；精确差分 70911c00e91b386052648ca6805af19e41a582a0。
BINDING 1bb1089d6a4670ed897d939564dd2ffc0a8175a1；PROCESS d01d6e9d2782933aa89a8ba5c359b5ee5f4499fd；CREATE 76edf284f98aea3401e13d4da9f883bcb8f633fa。
独立纯文本/JSON/hash 记录 4772ae46291153456532246561ad6dd0391f0e63（11,263 B，SHA256 042c6693d99c7814945e0890a9e5ad94d33fecd7e0a20b1a354d1d8e870b4c29）。

## 原文与变更核对

本次完整读 533 行最终 source、56 行协议、全部 16 声明/19 单点差分与实际 BINDING/PROCESS/CREATE；未运行源码函数。
19 个保存位置的替换正向逐字得到后像、反向逐字恢复前像。need/failure/encode/frozen_producer/expected_plan/parent_originals/transfer_part/assemble_extent 八函数正文原字相同。
九件 unknown-history 原文分别由正常 Git 取回，bytes/SHA256 与源码针、binding 内原字符串逐一一致，合计 18,875 B；H 原文没有重序列化。
正常 Git 另取原 phase18 的完整 208,871 B receipt 与 732 B 权威 status，并独核 canonical 及四个旧 part record 的原字/hash/receipt 行对应。
实际父状态仍 failed/exit2；唯一未完整 canonical 为 e266，四个旧 2 MiB part 均 RemoteDisconnected、reported written=0，总 reported 网络写入仍为 125,829,120 B。
这里的零只属于这四件明确原记录，不传递为后来 unknown 恢复尝试的零成本。

## 历史门与新 attempt

原 start/reconciliation 精确绑定 job 1a28bd288f9-774e-6b14、原 key/argv/source/binding 和同 request digest；reused=true、retried_launch=false 保留。
最初 retirement_unknown 的 future fence=null 原文保留；后来 8d3d 原件才给 confirmed future fence，历史 execution 仍 unknown。
e4c6 只证明指定带 .service 后缀 unit 的 system/user 两 scope 有完整 not-found/inactive/MainPID0 观察；不推主机全局静止。
4e825 原件是精确 56 B SSH deadline 字符串，代码显式核该类型；没有把它冒充 job 目录不存在。645b 是另一份旧输出缺失观察。
新逻辑 repair_id 仍 epic18_01，但 schema、source、attempt_id、正常 key 及 create-only OUT=recovery_epic18_mib_02 均独立。
旧 recovery_epic18_mib_01 在新 GET 前与末端再检查不存在；这些是时点观察，不是排他 lease 或对未知历史已经撤销的证明。
新目录已存在即拒绝，不删除、覆盖或重放旧请求。历史 cost=null、quiescence=false、business_effects_reverted=false 明确保留。

## 固定内容、资源及失败保全

以原 canonical plan 的 e266 独立重构八段，每个 id/range/URL/ETag/Last-Modified/总长字段全同 06b6460c0933212f9d98f33fca654b1875d49db3 计划。
覆盖 218103808..226492415，八个 1,048,576 B，网络 body 8,388,608 B、parts 加 canonical 新 payload 存储 16,777,216 B；不是全失败磁盘或网络总成本。
保持每段一次 GET、最多 2 HTTP 线程、严格 206/完整范围与原服务器身份、20 s socket、840 s checkpoint，原 disk hash/stat、部分文件与失败 record 保全路径不变。
PROCESS 仍 outer900/1GiB/CPU100/nice5；此次是明确新增的一次最多900秒预算，不声称累计成本等于原一次。真正硬外层及终态由 ROOT 正常 H 验证。
PROCESS stdin 逐字等 27,397 B binding，argv 两 SHA 与真实 source/binding 一致；CREATE 只有四支持字段、expected_version=absent，base64 解回的全部 source 原字相同，host/path 相符。
SOURCE/stdin 65,536 B、receipt 262,144 B 及原总 metadata 门未改；缺原件、旧输出出现、资源或出版失败均不能据此 peer 放行。
成功仍只表示此新 e266 传输/拼接；publisher 全视频 MD5、16 视频组装、P/E/model/science 尚须各自原件与准入。
下游当前共享 graph/P 不自动接受本 successor schema，需后续显式 typed provenance 增量；不能用本 peer 覆盖未读升级。
本审阅仅正常 Git、纯文本/JSON/hash 与人工静态推理；0 AST/import/候选执行/HTTP/H/ref，没有读取媒体 payload，也未启动新恢复。
