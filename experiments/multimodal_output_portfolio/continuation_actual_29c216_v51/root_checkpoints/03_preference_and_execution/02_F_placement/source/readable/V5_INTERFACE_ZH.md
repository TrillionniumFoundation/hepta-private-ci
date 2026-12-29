# V5：实际 V4 环境复用与完整元数据表示

本版是新的 desktop F/R 执行源码与 namespace。V4 两个 F 的 normal 都是 failed / exit1，保留为失败；它们不作为成功 F，也不用于本版 R。V4 preparation 的真实 success 是单独的资源来源，不因两个后续 F 失败失效，也不被改写成 V5 preparation。

## 已证实的失败链

V4 `_open` 直接 capture `observed_preparation`，`_finish` 经 `Calls.keep` 保存 `portable_after`。后者使用原 `fresh_tensor_words.tensor_words`，把任何 list/tuple 递归变成 tuple。`current_record` 的 `model_assets.files` 与 `missing` 原为 list，故直接保存与投影保存的读回类型不同，原 `same` 正确拒绝不相同的表示。实际 traceback 到达这个 gate 前，运行内 `portable_after == observed_preparation` 已先通过。不能据此排除或删掉环境字段。

## 唯一表示修复

`desktop_environment.metadata_capture_words` 只接受 plain metadata：None、bool、int、float、str、bytes、字符串键 dict 和无环 list/tuple。标量对象原样返回，float 不转文本、不改位，bytes 不解析、不重编码；字典保留全部键值，list/tuple 统一为递归 tuple。其域正是 `current_record` 返回的环境元数据，不含张量、模型或类实例。

在该域上，这与原 `tensor_words` 的转换完全相同：对叶子逐字相同；对每个序列逐项递归成为 tuple；对字典逐字段递归。归纳得到 P(P(x)) = P(x)。V5 在 `current_record` 返回前就应用 P，因此 before 的直接 capture 与 after 的 `Calls.keep` 都保存 P(x)，原严格 `same` 门保留。此论证同时覆盖 F 的 `projection_actual_python_binary` 与 R 的 `projection_replay_actual_environment.portable_preparation`。原 9 个 ep 模块、9 个 encoder helper 与 NDU pins 均原字；没有弱化一般 tensor、float、bytes 或类型比较。

## 明确的实际环境来源

`PREPARATION_SOURCE_SHA` 固定旧 V4 MF `026960b99e20e2b119a199a05901fd688774eaf6765454339e42415f5801c145`；来源是实际 job `1a2bcb607c7-49c7-8869`。`V4_PREPARATION_BINDING.original.json` 固定 1787 B / `384ca5b2517d9a290f1840133ded59aa521ad4e66d7a74761f046cb2cb922bbb`，含全部四 normal 原件以及报告、库存、receipt、原 ZIP 的完整路径/大小/SHA。

每次执行分别核新 execution MF 与旧 preparation MF，原 preparation 全正常/完整档/前后源码仍全部核验。再依原 current_record 完整读取当前共享环境库存、实际 Python、39 distributions、11 Transformer 源和15 assets，并保留所有原件。共享解释器仍是 V4 的 `/shared_environment_v1/venv/bin/python`，既不重 pip，也不复制模型或伪造 Colab attestation。V5 不提供 `prepare` action，旧 preparation 可执行入口不装入本版；仅保留只读验证旧正常请求所需的原路径。

## stderr 与资源

F completion 新声明只允许空 stderr 或完整的固定 `Loading weights` 进度显示：1376 总数、初始0、末尾1376、精确十列分块、单调计数/耗时、有限合法百分比和时间/速率、CR分隔且仅最终一个LF。所有其他字节（包括 warning、traceback、ANSI、额外行）拒绝。新 F 的真实时间/速率不硬编码为旧值；它们仅作原始诊断保存，绝不作为数学成功。正常服务 success/exit0/full/durable、完整 receipt/typed/ZIP/source/计数门仍在此前或之后独立满足。R 仍要求严格空 stderr，原日志一字不丢。

资源不扩张：每个 F/R work1200 + closing180，总1380；CPU1260/1320；AS16GiB；1线程/1核；normal1440；原归档96MiB。桌面入口按行使用启动允许集合中第0/第1个逻辑核，允许集合不足2核明确拒绝。每个进程始终单核、cpu_quota100；这不是独占租约，也不停止其他任务。原 ep_entry 在其已有单核集合上取 min，所以不会回到两行共用 CPU0。

## 调用与后继

新两 F 各4真实 foundation forwards /12 named calls /42 captures /44 frames；新十 R 每个4 Linear +4 pooling +1 shared-W VJP /29 captures /29 frames。两 F 与十 R 的数学输入、W 未更新、F64 seed→F32 数值语义、费用和目标范围不变。旧失败 F 的已发生调用成本额外保留，不从新预算中抹除。

samepoint58b6 固定的19源码身份可以保持；其 whole provider MF须明确绑定新 V5，真实两 F、root flags、原 ACK/票据与十 R 仍要逐项实际生成。旧point/ten-R metadata中 V4 root/MF及空stderr假设不能默默沿用，需独立新版本。本文不声称本次作者阶段已执行任何 F、R、classifier、归一函数、资格或 H 调用。
