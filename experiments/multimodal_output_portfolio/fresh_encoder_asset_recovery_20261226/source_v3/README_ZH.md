# 固定编码器资产恢复 V3：从实际失败前缀继续

## 状态与唯一目标

本候选只修复下载/安装准备，不导入模型、不执行 encoder、Hepta、SMT 或任何科学计算。V1 与 V2 的源码、实际失败、原目录和所有旧 partial 全部不改。V2 resolver 的 39 行已成功并由 root 核准；V3 没有 resolve 入口，不再读取任何新包索引。

V2 model 的原正常作业 `1a2b2c7c737-d253-30360` 是 exit 1、非外层 timeout：第三个 8 MiB Range 的 socket read 抛 TimeoutError。两段完整返回与第三段已返回字节构成 24,252,690 字节前缀，不能把未交付给 Python 的 socket 内部缓存当成已保存字节。
V2 environment 的原作业 `1a2b2ceeeaf-d253-30486` 也是 exit 1、非外层 timeout：Pillow HTTP 200 声明 7,144,542 字节，正 EOF 仅返回 6,585,546 字节。此前 21 个完整 wheel 已保存。未创建 venv、未执行 pip、未导入模型。两次失败都没有 RESULT.json；不能补造成功结果。

完整原始控制交接位于：
`/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-recovery-20261226-v2/ACTUAL_EXECUTIONS_COMPLETE_HANDOFF.original.json`
240,976 B / SHA256 d30279bc986576d93569bc0961e2470c8349a6fa0783bf0036d48fb357de58dc。
其中保留 resolver 首个只读验证器 MemoryError 与后继修订验证器 PASS；不把验证器失败改写为 resolver 失败。

## 固定身份和复用

- 模型仍为 google/embeddinggemma-2，revision f9972ac22e696a105c482202646979e33e4b5a1e，15 个原资产、总 1,525,810,627 B。
- 模型全文件固定 SHA、15 资产原官方 API、原七个小文件、原 Python 3.12.3 字节均不变。
- V3 模型从 V2 的 24,252,690 B 精确前缀复制到一个新 partial；原 V1 的 5,837,074 B 和原 V2 partial 均保持不变。
- 环境继承 V2 已完整的 21 个 wheel（55,320,282 B）与 Pillow 的 6,585,546 B partial。39 包的版本、精确 URL、总长与 SHA 均来自原成功 RESOLVED_WHEELS；不得再次 resolve 或换版本。
- V3 环境入口要求新 root 授权中的 prior_success 与原已归档 V2 environment root 授权逐字段相等，再完整核原 resolver 的结果、来源 commit/MF 与成员。原正常终态/CRC 的 root 实际审查仍是授权事实，不能由 inner RESULT 自证。
- 原完整 wheel 或模型前缀都只读；新 role 使用全新 `model_v3` / `environment_v3` 目录。完成后再次核旧字节未变。

## 分段、有限重试与停止

大于 1 MiB 的新资产使用本版统一 Range 下载器。每个逻辑窗口最多 2 MiB；续取从实际写入并 fsync 的 offset 开始。一个逻辑窗口最多 3 次 opener 尝试。HEAD 也最多 3 次。model 全角色最多 32 个 retry decision；environment 最多 16 个。回退等待固定为 1、2 秒，且仍须通过绝对 work deadline。没有角色自动重启。

只对发生在网络 open/read 内部的封装错误允许重试：TimeoutError、ConnectionResetError、ConnectionAbortedError、BrokenPipeError、IncompleteRead、RemoteDisconnected，以及 URLError 内部恰为这些错误或 ETIMEDOUT/ECONNRESET/ECONNABORTED/EPIPE。HTTPError（包括 401/403/416/5xx）、DNS 失败、证书错误、头部/长度/ETag/Content-Range/SHA 不一致、本地写入或保全失败、SIGTERM、work deadline 均立即终止，不尝试更换端点、凭据或身份。

正 EOF 被记录为实际短返回，然后只从实际新 offset 继续。只有零进度才可能再次请求同 offset。IncompleteRead.partial 若由标准库实际返回，先完整写入，再保全异常。任意重试之前必须完成本段前缀的 fsync 与事件保存；失败保全或 close/fsync 出错时不能继续。

每个资产先向原固定官方 URL 正常 HEAD。只接受 200、固定全长、identity 编码、唯一强 ETag；model 必须与旧实际 ETag 相同。Pillow 旧响应未记录 ETag，明确不伪造历史 ETag：本次 HEAD 建立当前 ETag，继承前缀的内容正确性最终只能由固定全文件 SHA 确认。

仅可在内存复用这次正常 HEAD 实际返回的、白名单内 HTTPS endpoint。签名 query 不落控制文件；不读取 token、不增加 auth header、不换账号。后续 GET 带 If-Range，逐次要求 206、唯一精确 Content-Range、固定总长/长度和同强 ETag。HTTP 拒绝不会刷新签名 URL或改到替代入口。最后全文件 SHA/Git blob、完整读回和目录 fsync 全通过才把 partial 命名为完成资产。

小于等于 1 MiB、没有旧 partial 的剩余小文件沿用原单次完整下载合同；它们没有隐式重试。完整字节已复用的 21 个 wheel 不发 GET。剩余旧 wheel 若仍存在且固定 SHA 相同，则复制，进一步减少请求。

## 可核的请求、容量和时限

模型缺失的 Range 字节为 1,501,522,121 B：weights 1,464,662,598 B / 699 窗口，tokenizer.json 32,170,510 B / 16 窗口，tokenizer.model 4,689,013 B / 3 窗口；共 718 个无重试窗口，另最多 32 个重试 decision。原七小文件不联网；五个新小文件共 5,058 B。模型 opener GET 上限 768、HEAD 上限 9。正常 HTTP 重定向逐次另记，不能把 opener 次数冒充全部 HTTP 交换次数。

环境在不额外利用旧 wheelhouse 的最坏固定成员范围内，剩余网络字节上限 227,869,966 B；9 个大 wheel 至多 113 个无重试窗口，9 个小 wheel 单次完整 GET。环境 opener Range GET 上限 144、HEAD 上限 27、重试 decision 上限 16。任何额外旧 wheel 复用只减少此上界。39 个完整 wheel 总共 289,775,794 B；安装前 ZIP 声明展开总量门 4 GiB，安装后完整 venv 文件门也为 4 GiB。

model：4200 s work / 4380 s normal 外层、1 CPU、nice 15、1 GiB 地址空间、2 GiB 单文件、2 GiB + 64 MiB 输出门、8 GiB free。
environment：沿原 1200 / 1380 s、1 CPU、nice 15、2 GiB 地址空间、2 GiB 单文件、8 GiB 输出门、16 GiB free。
每次 socket open/read timeout 上限 30 s；剩余 work 更短时用剩余值。父进程 I/O 和调度不是硬实时，最终外层正常 runtime deadline 保留失败前缀。

预算根据两次成功 8 MiB 原 Range（各约 15.3 s，网络正文约 9.6/10.4 s）及实际剩余字节预定。2 MiB 窗口与同次 HEAD endpoint 复用减少单次风险及重复官方重定向开销。4200 s 是有限资源选择，不是下载带宽保证、不是普遍完成性证明。原失败 181.187 s / 167.545 s 全部仍计入总成本。

## 环境安装与成功门

只有 39 固定 wheel 全部返回、SHA/完整字节/展开量合法后才创建全新 venv（--copies、--without-pip）。pip 仅使用已核本地 wheel，--no-index --no-deps --require-hashes；不修改系统 Python，不清理 HEPTA_RUNTIME_JOB_ID。原 39 版本、十个 transformers 源文件、Python bytes 和完整 venv 清单均须再次相符。准备成功仍不等于 encoder 运行资格。

每个 role 由 root 单独授权。实际 operator 原请求必须先保存和读回，然后正常 h_process_start 一次。成功需正常 terminal exit 0、完整 durable 两流、RESULT / PROCESS / RECEIPT 均成功且无 finalization_errors、完整 source / manifest / ZIP CRC/SHA。模型成功与环境成功分别报告；不得因一个成功替另一个背书。

## 本地资产发现范围

正常只读精确 Hugging Face 目录检查：ROG `/home/qian-qi/.cache/huggingface/hub/models--google--embeddinggemma-2` 与 AI395 `/home/qq/.cache/huggingface/hub/models--google--embeddinggemma-2` 均 ENOENT。只查了指定目录，不能推断全主机没有模型，也未测两主机的模型下载吞吐。继续使用已有 desktop 的固定 Python、wheel 与模型前缀；不扩展扫描或下载第二份完整权重。
