# 精确公开资产分片恢复 V3：首片可执行交接

本包只获取已冻结 39 wheel 与 5 份缺失小模型资产的缺少字节，不安装包、不导入候选、不读取媒体或目标、不调用模型。Desktop V1/V2 的失败、完整 wheel、未完成前缀和环境目录不变。AI395 是新的公开资产获取主机，不是 Desktop 的 Python 环境，也不冒称 Colab provider。

## 固定来源与字节计划

`provenance/DESKTOP_V2_ENVIRONMENT_CONTRACT.original.json` 保留全部版本、URL、完整大小和 SHA。V2 原 REPORT 为 45,702 字节，SHA `5b2621dbf138ebb7a74a36171c301f8cdd5bd3ee65a129dcd2c87d93c17516d8`。旧 16 个完整 wheel 共 2,518,003 字节；四个 V2 前缀共 59,550,390 字节，另有 V1 hf_xet 的 1,048,576 字节。四个 V2 前缀没有历史完整前缀 SHA，不能把大小当内容资格。后续 Desktop 装配前须重新稳定全读这些原文件，所有 39 wheel 装配后均须匹配原完整大小和 SHA。

`data/FIXED_RANGE_PLAN.json` 是完整 44 对象计划：39 wheel 和 5 小资产；70 个至多 4 MiB 的 wheel suffix 请求及 5 个小资产请求，共 75 个初始 GET，计划正文 226,687,266 字节。原 1,488,915,288 字节模型权重不下载、不复制。正常 HTTP 消息 EOF 检查最多额外读取一字节，全部 75 请求的额外正文上限为 75 字节。HTTPError 的正文明确不读取、不记作已保全；状态及允许的响应头先保全。TCP/TLS/HTTP 头字节没有伪装成正文计数。

首片就是固定 segment 0，不另加测速请求：Torch `[33,229,122, 37,423,426)`，4,194,304 字节，HTTP Range `bytes=33229122-37423425`。Root 此前 1 MiB 探测没有 dispatch；本包不制造其运行记录。首片 actual 用于确认真实通道和传输吞吐，不改变后续固定字节范围。

## AI395 源安装与唯一首片

真实 host 为 `ai395`，入口 `/usr/bin/python3.14`，Python 3.14.4；cwd `/home/qq/HeptaRuntimeTasks`。新根为 `/home/qq/HeptaRuntimeTasks/ndu-exact-wheel-cache-29c21622-v3`。`metadata/NORMAL_INSTALL_REQUEST.json` 通过 stdin 携带三成员原 ZIP，create-only 物化 worker、固定计划和 MF，实际 AST/compile 一份 Python，完整源前后读回；零 HTTP。已有文件仅允许同字且 0444，不覆盖。源安装工作 30 秒、关闭 15 秒、normal 60 秒，CPU 10/15 秒、AS 256 MiB。

安装正常通过后，Root 可原字执行 `metadata/NORMAL_FIRST_SEGMENT_0000_REQUEST.json`。它的独立 key 是 `ndu-exact-wheel-cache-29c21622-v3-segment-0000-first`，输出只在 `segments/segment_0000`。`metadata/ALL75_NORMAL_REQUESTS.json` 给每个计划 segment 的精确独立请求，首片也在其中，不应重复执行。

每个 worker 工作 90 秒，关闭至 `min(entry+100, work_end+10)`，normal 120 秒；CPU 5/6 秒、AS 128 MiB、normal MemoryMax 256 MiB、单 CPU。绝对关闭计时始终武装，最终 `_exit`；截止时 `_exit(124)`，可能留下无 receipt 的真实失败前缀。最多四个 worker 并行；完整计划的单进程 CPU 硬限额之和为 450 秒、每进程内部总 wall 上界之和为 7,500 秒，非性能预测。首片后由 Root 依已授权固定计划继续，当前包不包含自动调度或重试器。

## HTTP 与保全门

固定 HTTPS URL，禁止凭据 URL、非 443 端口和 fragment；最多五次白名单 HTTPS redirect，Range 必须原样继续。只发一次 opener 请求，无重试，无 Range 失败后的 whole-GET fallback。206 必须有精确 `Content-Range` 和 whole object 长度；200 仅允许该请求本身是完整小对象。Content-Length 如存在必须精确；Content-Encoding 必须是 identity 或缺省。TLS 使用标准验证。代码不修改系统路由或 SSH 设置。

`REQUEST.json` 在网络调用前 fsync 并全读回。响应状态/选定头写 `RESPONSE.json` 后才做头准入。正文每次 `read1` 最多 64 KiB；已返回但尚未完全写出的 pending 块在同一关闭期限内保留。已写前缀 fsync、父目录 fsync、稳定全读、SHA/EOF，再封 RESULT/RECEIPT。回读失败、内容超长、超时、源变化或任一异常均不得成功。所有 source/plan 前后身份明确。保留状态、ETag、Last-Modified 等但不打印 Set-Cookie 或带查询凭据的最终 URL。

worker 的 passed 仅表示一个公开字节区间通过；`whole_object_verified` 永久为 false。它不证明完整 wheel、原 prefix、环境安装或 F/R 成功。每段 whole SHA 是本次实际接收原件的身份，后续整 wheel 的原冻结 SHA 才是拼接内容的最终门。

## 根执行后的完整收取与后续门

Root 保存 request/start/status/logs 四份完整 normal 原件，收取每段 REQUEST/RESPONSE/RESULT/RECEIPT 和 body。同 job 的观察失败不重发；未知 START 先按原 key/job 正规对账，不另换 key 自动重复下载。任务非零时保留前缀和成本，停止新片并审原因。

传输仅含这些公开 suffix 和小资产，可按现有 H binary_read 的同一 immutable version 分块读、逐块 SHA、single upload ID 顺序提交到 Desktop；完整 size/SHA commit 必须真实。传输工具与最终 Desktop assembler 是后续独立入口，本首片包不伪称它们已执行或已封源。

Desktop 后续必须：稳定核 16 个旧完整 wheel 的原 SHA；稳定保全五个旧 prefix 的当前全 SHA；按计划无缝拼接每对象所有区间；核完整 39 wheel 的原 bytes/SHA；仅向新 cache 写入。五小资产按原 SHA 补齐，已有大模型留在原路径。然后才可进入独立离线 prepare（`pip --no-index`）和原 39 包/15 资产/11 源资格；两 F/十 R 的数学、源、原费用与输入门不由本包改变。旧网络成本和失败不能被新 suffix 成功抹去。

## 作者资格范围

作者只做保存原元数据的加减、源码 AST/compile、ZIP CRC/EOF/SHA 和请求字段校核。没有运行 worker、安装器、HTTP、模型、FD、H 或科学函数。正式首片仍由 Root 唯一执行，独立源 peer 的结论另附，不预填成功。
