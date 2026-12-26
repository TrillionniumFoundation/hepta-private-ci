# 固定官方入口的单次 HEAD 准入

本片只回答：在新的、根审授权的单次 HEAD 中，原官方固定 revision 入口是否仍正常授权并返回同一资产长度与强 ETag。它不下载模型，不刷新旧作业，不运行编码器、安装器、SMT 或科学代码。

## 已保存事实

V3 原作业 failed / exit 1，非超时。689 条原 journal、222 次 Range 意图及对应返回、216 个完整逻辑窗口已独立核对。原 runner 最终 full_identity 为 477237522 B / ddce8f7d35f4cb48cf49792907ea7aa5226478c63eb532ff3c00d0dcadcb1f01，含继承的 24252690 B。本片不再读取该大前缀。未来新续接消费前须另行验证原前缀。

原官方 HEAD 经正常重定向返回 200。末次 403 位于原先保存在内存中的 CDN endpoint；该响应声明 32 B，但原程序未保存正文。不能据约一小时的时间差推断签名过期，也不能声称新的官方入口已获授权。原失败、前缀与源保持不变。完整证据身份在 PRIOR_FAILURE_BINDING.json。

## 正常网络合同

一次 urllib opener HEAD 调用，始终从固定 huggingface.co/google/embeddinggemma-2 的 f9972ac22e696a105c482202646979e33e4b5a1e revision URL 开始。最多四个正常重定向，最多五个 HEAD request intents；无 GET、无网络重试、无替代 endpoint、无 Cookie/Auth handler。沿原 V3 使用 ProxyHandler({})，不读取或搬运凭据，不改任何系统鉴权或持久化 guard。

准入仅允许原官方 URL 和原已观察的同一 us.aws.cdn.hf.co 资产路径。临时 query 只能来自当前正常响应，不能从旧日志重建；任何新 host/path、403 或其他 HTTP 错误、长度/ETag/编码不符均失败。一个新的合法重定向目的地如果超出此固定窄合同，也须停止并另审，不能自动扩名单。

成功必须是 200、唯一 Content-Length=1488915288、唯一强 ETag="47a68c5b4bb3b43eb611ba512b8a0830e80ce08dfddedd5ba391a4835cbb9abd"、identity/无内容编码以及 Accept-Ranges: bytes。该 HEAD 不证明文件 SHA；完整模型仍须最终 SHA256=197a32965d4b1105faf060417baa899e193fb73cd401f42ec9295234d5553d79。

## 返回先保全与隐私

每个 request intent 先写入；每个已返回 HTTP API header 对象先完整保存并 fsync/readback，再做重定向/身份/deadline 检查。responses_observed 与 responses_retained 分开，意图不冒称网络写入或成功。原始 URL（包括临时 query）、完整 header 列表和可读 HTTPError body prefix 仅写原 host 的 private/，0600 文件、0700 输出目录。它们不是网络线缆原字；记录精确 urllib 可见的 API 数据。

公开材料只含固定 host/path、query 是否存在、已审核语法的少量 header 值及原件长度/SHA。PUBLIC_CONTROL_ARCHIVE 不含 private/；不准把 private/ 内容抄进 Git。未知 header 值及外部错误消息只作长度/SHA 投影。HTTPError 可用 body 最多读 65537 B并先保存，不声称完整 wire body；HEAD 的 urllib 语义可能根本不暴露服务端正文。

所有写入处理短写、fsync、完整读回。硬杀、磁盘/内存/文件上限等仍可能只留下失败前缀；不得把未确认完整的 private record 计作 retained。最终源、job、journal、PROCESS、manifest、公开 ZIP 与 receipt 分别尝试保全，后一步不因前一步失败而跳过。最终 exit 0 要求无 finalization error。

## 执行与验收

源 3 Python；只允许 root 发布后填真实 commit/MF 与授权。60 s工作准入、25 s socket、90 s normal supervisor、1 CPU、512 MiB、30 CPU s、64 MiB单文件、256 MiB输出门、1 GiB free。deadline是准入/socket accounting，不能声称父文件系统 I/O 是硬实时中断。公开 ZIP 16 MiB 门；原始大模型字节不进入本片。

资格不是新实验矩阵：本片只做源码/AST准备，实际唯一 HEAD 是独立的网络身份准入。root须直接核正常终态 exit0、完整两流、RESULT/PROCESS/RECEIPT PASSED无error、CONTROL_MANIFEST全闭包、JOURNAL_CLOSE与完整公开 ZIP。单独残留 RESULT 不足以授权续接。

HEAD成功也只产生“当前官方入口授权且同资产身份”证据，不产生 GET 授权。后续 ≤4连接的有界 Range 续接必须另冻结/另授权；任何403不自动换入口重试。V4已成功的环境完全不再读取或运行。
