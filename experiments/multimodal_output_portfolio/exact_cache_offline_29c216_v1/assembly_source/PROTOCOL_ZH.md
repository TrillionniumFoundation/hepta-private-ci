# 精确公开 cache 的单次保存字节装配

本入口零网络、零 pip、零模型。输入是冻结 V3 Range 计划的 75 份真实成功分片、75 份独立完整 normal、16 个旧完整 wheel 和 5 个旧前缀。缺任何实际输入即拒绝；不从 expected 生成正文。

## 固定目录与资源

Desktop 根：`/home/qian-qi/HeptaRuntimeTasks/ndu-exact-wheel-cache-29c21622-v3`。每段 `segments/segment_NNNN` 保存原字 REQUEST.json、RESPONSE.json、RESULT.json、RECEIPT.json 和 segment_NNNN.bin；四 normal 在 `service_originals/segment_NNNN/{REQUEST,START,STATUS,LOGS}.original.json`。JSON 内 AI395 原路径保持不动，consumer 显式映射到 Desktop 副本。Root 单独保全 H 或已配置 Mac SCP 传输原件；此 reader 核 transferred whole bytes，不冒称重验未输入的全部传输页或 SSH wire。

源安装在 `assembly_source`；实际只写新 `assembly_once_v1`、`complete_cache_v1`。旧 V1/V2 目录和 AI395 原件只读。工作 300 秒、关闭最多 60 秒且总 360 秒、normal 420 秒；CPU120/150 秒、AS512 MiB、normal MemoryMax1 GiB、单 CPU、nice15。逐文件流式块最多 1 MiB，不将整个 Torch/wheel 集合装入堆；当前磁盘至少 1 GiB。预算不是吞吐实测。

## 每段与完整对象

75 normal 都须原 key/request/host/argv/cwd、真实 started chain、成功 exit0、完整 durable 两流、无 stderr/timeout/retry/cancel。完整请求与冻结清单规范字节比较，75 个 job 不同。stdout→receipt→result/request/response/body 的大小、SHA、原路径逐条绑定；核 206 Content-Range/小对象200边界、identity、EOF、无 pending bytes、source/plan 前后及实际 elapsed。首段只消费一次，不重下载或重复计数。

16 旧完整 wheel 重新全读并核原大小/SHA；5 prefix 当前稳定全读产生实际 SHA。四 V2 prefix 没有历史完整前缀 SHA，不能捏造；hf_xet 的已保存历史前缀 SHA仍核同。原 inode/uid/gid/mode/size/mtime/ctime/nlink 在读、复制和最后核对时不变。

按冻结区间从 prefix 长度或零无缝拼接，无空洞/重叠/缺片；每个完整对象核原 SHA 后仅对同一已验证新 inode fchmod0444+fsync，再全字读回。39 wheel 共289,775,794B，5小资产28,441B，全部写新 cache。1,488,915,288B 模型权重不读、不下载、不复制。历史网络成本保留，本次装配网络计数为零。

## 保全与后续

所有被消费 JSON/normal 原字在检查前复制到 evidence。新 public body 不重复进入 metadata ZIP；每输入、旧prefix、新whole对象均有全字 SHA，原 cache 文件继续存在。全输入后像、21旧文件token、完整源MF前后均通过后才写 COMPLETE_CACHE.json。

report、原源码、metadata、对象及失败prefix身份组成≤32 MiB ZIP，逐成员CRC/EOF/原字核同。receipt 仅完整归档与正常终结都满足才成功。关闭绝对截止保持武装，截止 `_exit(124)`；可能无receipt，不能补成功；任何非零停止，不自动重试。

离线 prepare 另核 assembly 的真实成功 normal、receipt/report/archive、当前全 cache；不能只信 COMPLETE_CACHE.json 的 passed。之后新建39包环境、补允许5小资产、核15资产/11源，pip必须 `--no-index`；固定F/R数学与版本/SHA不改。本包不声称环境或F/R已通过。作者仅AST/compile、元数据身份；没有执行reader/HTTP/H/模型。
