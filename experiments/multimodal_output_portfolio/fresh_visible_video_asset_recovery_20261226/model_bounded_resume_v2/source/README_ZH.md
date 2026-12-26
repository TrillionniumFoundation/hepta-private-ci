# 固定模型资产：官方入口、四连接、有界续接

本候选只恢复固定 `google/embeddinggemma-2@f9972ac22e696a105c482202646979e33e4b5a1e` 的十五份原始资产。它不导入模型、运行编码器、安装依赖或执行科学计算。原 V3 的 HTTP 403 和 477,237,522 字节失败前缀保持原件；旧 403 正文未保存，不能断言是签名过期。新 HEAD v2 的实际成功只证明固定 endpoint/长度/强 ETag，不能替代整个权重 SHA。

## 真实前置身份

新程序先核当前 source/正常 root authorization/解释器与实际资源，随后只读已成功 HEAD v2 的完整 public archive、所有 public controls、8 条 journal、normal start/status/streams、两份 private HEAD API 原件。私有 URL query 不输出到公开记录。HEAD commit 为 `b066437990dae3b4950ac2711bcf3f7ac8f54d08`，job 为 `1a2b34e49c1-d253-31a5b`。新消费者在任何新网络请求之前从旧前缀读完整 477,237,522 字节，复制进独立输出的 model.safetensors.partial，实际 SHA 必须为 `ddce8f7d35f4cb48cf49792907ea7aa5226478c63eb532ff3c00d0dcadcb1f01`。逐块写全/读回、源前后 stat 与整段 SHA 都属于这次真实准入；不能拿旧 runner 的报告替代。

## HTTP 与失败规则

每个新 GET 都使用固定官方 revision URL，正常 redirect 在同次 opener 内进行。不是重放旧 403 query，也不把新 HEAD query 缓存数小时。每跳只允许已声明 HTTPS authority、同一固定 asset/cache path，CDN 路径绑定该仓 object ID；model 另精确匹配成功 HEAD 的 CDN path。GET 保留 Range/If-Range，HEAD 在 redirect dispatch 前显式保留 HEAD。所有返回的 API headers 先私有持久化，redirect/error 的可用 body 前缀另存；它们不是完整 wire 抓包。

模型用已准入强 ETag；另两份 tokenizer 大资产各一次正常官方 HEAD，并把新强 ETag/CDN path 保留为当次范围身份。模型 483 个窗口，tokenizer.json 16 个、tokenizer.model 3 个；每窗最多 2 MiB，最多 4 个 outstanding worker/HTTP 连接。每次只请求该窗口尚未实际保全的后缀。新请求的 206、单一 Content-Range/Content-Length、总长度、强 ETag、identity encoding 全部严格匹配。五个小资产各一次全 GET，最终核原 Git blob SHA。

只有显式 TimeoutError/reset/abort/broken-pipe/IncompleteRead/RemoteDisconnected 及受限对应 errno 可进入窄重试；每窗最多三 attempt，全局最多十六次重试决策。所有 HTTP 状态错误、身份错误、协议错误、本地保存错误和期限都不重试、不换入口。HTTP 错误一旦被识别，全局禁止后续请求。已在途的返回仍保全，排空至已有 worker 退出。原失败 attempt 不覆盖；成功后续请求从实际保全的正前缀继续，只有零进度才可同 offset 再试。未向 Python 返回的内部接收字节不冒称已取得。

## 原件与计数

每个 body 返回先完整 write-all、fsync、逐字读回；之后才解释长度、异常和下一次 deadline。每次 attempt 有独立 raw 文件、分块 SHA/offset、完整实际返回/耐久字节数、fault 与 seal 状态。正常 read 返回与 IncompleteRead.partial 分开计数。每 attempt 最多十七次 body read（正常整 2 MiB 为八次数据 read 加一次 EOF read）。每个逻辑 window 的全部 attempt 被记录，最后按精确连续 coverage 拼接；不使用稀疏洞或计划计数冒充完成。

线程共享 RLock 的顺序 journal、单调计数和 global stop；metadata 返回不会因为期限或已知 stop 在保存前被丢弃。cap 是后续操作的准入门，已完成返回先保存。普通文件系统失败、硬杀或未返回的 library 内部字节仍只能保留实际前缀，不声称绝对保全。

新完整模型只创建一份，不归档第二份大模型。原始 Range parts 全留在 owned 输出，完整模型在 assets 中。CONTROL_MANIFEST 逐文件完整 SHA 覆盖这些大原件与所有私有 HTTP 原件；公开 ZIP 只放 source/controls/window/attempt 描述，排除 private query 与 assets/returns 大字节。PROCESS、manifest、ZIP、receipt 分别独立封口；实际成功需无 finalization 错误、最终 receipt/normal exit 0 与完整十五资产身份共同通过，孤立 RESULT 不是终态证明。

## 固定总规模与资源

| 项目 | 冻结值 |
|---|---:|
| 原模型前缀 | 477,237,522 B |
| 模型尚缺 | 1,011,677,766 B |
| 另七缺失 tokenizer/config | 36,864,581 B |
| 七份现存小资产 | 30,758 B |
| 新资产有效字节总量 | 1,048,542,347 B |
| 十五份完整资产 | 1,525,810,627 B |
| 无重试 Range 窗口 | 502 |
| Range opener 准入上限 | 518 |
| 小全 GET / tokenizer HEAD | 5 / 2 |
| 全部 opener 准入上限 | 525 |
| 每 opener 最大正常 redirect | 4 |
| HTTP request-intent 上限 | 2,625 |
| body read 上限 | 8,891 |
| work / normal outer | 14,400 / 15,000 s |
| CPU / memory / 单文件上限 | 1 CPU，600 CPU s / 1 GiB / 2 GiB |
| owned 目录准入上限 / 初始空闲 | 4 GiB / 8 GiB |
| control 操作准入 / 已返回 metadata 预留 | 64 MiB / 256 MiB |
| public archive 上限 | 128 MiB |

有效 asset 字节不包括 TLS/HTTP protocol bytes、redirect/error body；这些 API 可见 metadata/body 原件单列。有效字节之外预留最多四个 read-buffer 的已返回异常余量，越界即保全后失败。私有 header 最坏余量基于实际固定 Python HTTP parser 的 100 行、每行 65,536 字节准入，允许 JSON 编码扩张；并不把 64 MiB control 门说成从不跨界的返回峰值。

预算由 V3 新取得 452,984,832 B / 3,617.4605 s 估算，剩余全部有效字节按该串行观测速率约 8,373.5 s。14,400 s 不假定四连接一定提速，额外 600 s 留给封口/normal 终止。网络可能更慢或拒绝，所以仍非普遍完成保证，不能到期换 key 重试。

## 保存与执行状态

这次交付只写源码和字节清单。没有新增 AST/资格矩阵/网络作业；遵从根要求，实际 normal 启动才编译入口。旧源不改。根独立读审、发布并绑定真实 commit/source manifest 后才有一次新实际角色授权。成功只证明固定资产准备完成；新的 desktop encoder profile 仍需按其独立合同准入。

## 继承说明

`origin_io.py` 与已执行 HEAD v2 原字相同；`MODEL_API.original.json` 与 V3 原十五资产官方响应相同。run_model_resume.py 沿用 HEAD v2 的 source/auth/limits/独立封口流程并加入线程计数和大资产 manifest；resume_admission、resume_http、resume_assets 为本候选的必要新增逻辑。V4 已成功环境不被修改。
