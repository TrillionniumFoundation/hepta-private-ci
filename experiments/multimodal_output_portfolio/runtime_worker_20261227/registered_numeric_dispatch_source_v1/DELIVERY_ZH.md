# 固定 N2 数值调度器：可执行交付

已完成真实 Rust 调度器编译、原始 learned22 输入恢复和真实制品准入。新的数值调用尚未启动。接下来只需要根代理审阅并发布这份固定 host source，写入实际 publication/authorization 的 SHA 后，按唯一 normal 模板运行。

## 已发生的三次成功

| 阶段 | 实际 normal job | 已确认结果 |
|---|---|---|
| 真实类型编译 V3 | `1a2b5c30a1d-d253-3980a` | exit0，完整持久 598/0；真实 main hepta-types，0 stub；新 dispatcher 8,240,080 字节 |
| 原字恢复 V3 | `1a2b5cd329c-d253-39981` | exit0，完整持久 507/0；230 个保存检查均通过；22 原块、829,263 参数词、36 份 CAS；0 模型/目标 |
| 物化与真实制品准入 | `1a2b5d992de-d253-39b92` | exit0，完整持久 515/0；10 源码、3 AST；真实 Rust 准入 835,449 张量词、84 叶词；0 Python 科学子进程 |

三次 normal 的完整 request、START、终态和两流均已落本地。`artifacts/PREPARATION_SAVED_EVIDENCE_REVIEW.json` 是只消费这些保存原件的 40 项复核；不重复模型、native C0、FD、VJP 或原 17 项接口资格。宿主准入中的实际 Rust 调用耗时 0.219633 秒，whole preparation 1.150783 秒；这些不是 NDU 吞吐测量。

## 输入不是重造的旧参数

原 isolated journal 和旧归档的缺失记录保留。替代来源是后来已验收 hardNDU journal 中 `hard_ndu_000011` 的完整 baseline 根请求。它保存了同一旧输入、head、initial 和 learned readout 原词。恢复只投影其中 22 块，弃用独立 actor72 残差；源 23 块 owner `62b3c726…` 与目标 22 块 owner `4723a504…` 没有混称。

恢复逐项核了 20 块原 F64 SHA、两个 learned readout 原 NPY SHA、四个原 subowner identity，以及原 learned22 总 identity。没有调用 owner 工厂或重封 Tree。N2 compact 原件、8 份历史 encoder JSON/向量对、两份精确 F32→F64 对照和 8 个观察 TIAV 原 payload 共同固定输入。费用仍取原资格记录中的两字，G 与 M 仍是分开的历史保留输入。

恢复 V2 的失败也保留：实际 GROUP_CLOSE 是 7,152 字节，CLOSE_RETURN 原件是 9,372 字节；两者 JSON 语义相同，但字节 SHA 不同。V3 只修这处分别绑定，未改科学数值。恢复 V1 的缺件和 dispatcher V1/V2 的启动/编译错误均未改写。

## 实际执行接口

新 host 包在 `source/host_profile_v1`，MF `19988c237b6a345670fb42d4e74dbbe46e53c4cb8301d8214975c7e9bfb558ef`。ROG 原字目录是 `/home/qian-qi/work/ndu-numeric-dispatch-profile-29c21622-20261226-v1/frozen_host_profile_v1`。已发布 V4 worker 的 225 个非 self 成员在准入前后逐字保持，新增 source 不覆盖它。

调用链是：完整 CAS/固定 profile → 已编译 Rust 原生 invocation → 真实 RuntimeToolIntentV1 → BoundedNumericWorker → 固定 Python 数值入口 → 固定 native C0 → 完整数值数组和 typed journal → 原生 RuntimeReceiptV1。没有直接 Python 旁路、替代 worker 或自动重试。Runtime 操作目录按原实现 SHA256(tool_id || NUL || idempotency_key) 构造；这项接口边界在新 outer 中已正确绑定。

research 输入顺序是 Text/Image/Audio/Video 与 F64。产品 MP1 的 Text/Audio/Image/Video、Q24 不在这个调用中注册或转换。真实类型编译和这次准入不等于完整产品接线，也不等于 latest-main CI。

## 首次科学调用的精确范围

一棵 fresh N2 dynamic21 树、20 条边，每边 16 tick，即 320 q_step；一个完整 VJP，20 q_pullback、唯一根 initial 与 input pullback。native session 为 HELLO×1、fresh LINEARIZE×20、VJP×20、QUIT×1。仅 8 个观察输入 decode；0 输出 codec、0 新 encoder、0 target、0 hard score、0 FD、0训练更新。所有实际返回、22 梯度块、direct+encoded 合并检查、全数组和完整 typed readback 均保留。

G/M 是已保存的独立诊断输入，一次新 base 产生一次局部 STRENGTH=2^-6 anchor；叶条只附加一次。返回 recursive-NDU 梯度和 external CE 值，不返回 external CE 梯度。跨请求的新 anchor 不构成共同目标 FD；这一轮不提供新的自然质量、动态优势或训练采纳结论。

## 预算口径

`metadata/FIXED_RESOURCE_SCOPE.json` 把 CPU 范围分开：**450 CPU 秒仅是数值 Python 425 秒 + 一个 native 子进程 25 秒的限制和**。Rust supervisor 另外有 soft60/hard450；外层 Python 的保全/归档不计入这 450 秒。整个 normal 还受独立 900 秒、100% CPUQuota 和 4 GiB cgroup 约束，不能报告成整个作业已满足 aggregate450 CPU。

数值 wall600 秒含其自身完整归档/回读；Rust dispatcher 外层超时780秒，normal900秒。数值地址空间总预算3GiB，其中给 native 128MiB。完整数值数组包的源上限64MiB之外，还必须保存逐返回的 owner/state/tape/gradient 原字、native 原协议、完整 journal、输入副本和原件 ZIP。因此不能拿旧的接口描述符/打包测试预算代替这次 full tree+VJP 保全。

6GiB retained 是固定上限，不是已测消耗；group raw 上限2GiB，数值原件加内层原 ZIP 一同受 retained 约束。独立 outer 再把它们归档，故采用13GiB空闲准入和12GiB outer cap。7GiB 只是未执行 draft 中不够覆盖最坏双归档的估计，冻结前已修正。既有 9 树 isolated outer 原 ZIP 实际 1,302,523,165 字节，仅用于说明全原件保全量级，不按九分之一预测新任务成本。新的实际 CPU、RSS、存储和时间必须等待唯一科学调用结果。

## 根启动与验收

`metadata/NORMAL_SCIENTIFIC_REQUEST.template.json` 是唯一新科学 key。根只填实际 publication、authorization SHA 和发布 commit/布尔授权。输出固定 `first_numeric_dispatch_v1`；未知 START 只查原 key。成功必须联合 normal exit0/完整持久日志、真实 Completed RuntimeReceipt、科学 RESULT/完整 return index、所有实际/recorded/durable 对齐、GROUP_CLOSE、全 typed 与原件回读、sourceafter 和两层归档 SHA/CRC/EOF。

远端完整 ZIP 全成员 SHA/CRC/EOF 是实际 normal 产生的证据；本次本地复核完整读取了选定文本原件并独立调用 file_info 核两份新准入 ZIP 的整文件 SHA。没有把“未下载展开全部 ZIP”写成重复的本地全档审计。`HANDOFF.json` 和 `ORIGINAL_FILE_INDEX.json` 给出精确路径、大小与 SHA。
