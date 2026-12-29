# 固定公开资产 Range V3：独立首片源码准入

## 结论

**ADMIT_SOURCE_ONLY_FIRST_SEGMENT：所审冻结入口未见阻止首次固定 segment 0 的确定执行缺陷。** 根在零 HTTP 源安装实际成功、保存其完整 normal 后，可使用原 `NORMAL_FIRST_SEGMENT_0000_REQUEST.json`。本结论只批准源码与固定请求的条件闭包，不声称已下载、已核完整 wheel、已安装环境或已执行 F/R。后续 Desktop 前缀核验、跨主机运输、拼接与零网络安装不在这份首片包中，仍须另封并独审。

冻结来源：SOURCE_MANIFEST 360 B / `82210a22b14901c88cb8677b9d99b8102585b39e0872e110d9dace457fd2c15f`；HANDOFF 2119 B / `dbe1a6c02c5b996bdc7b31047675963f63702eed2e063afb609a92b090d4e303`。worker 17351 B / `65bb6e4f8e11600eb245cb4157ba1fcbbd21521a9df451e74fd7a45bc3292c94`；安装器 8081 B / `044f342e4c2681c715f2d5d600c3e694ec07d360ab80df9fc108d5ca8206309a`。

本次已全文读两 Python（共 637 行）、协议、HANDOFF、source MF 和控制请求；对全部 44 对象、75 段、75 正常请求做逐字段来源及覆盖核对。独立纯元数据脚本实际 exit 0，357 检查；2 AST/compile-only，无候选导入或网络调用。3 成员 source ZIP 与 19 成员完整交付 ZIP 的全部成员、命名空间、CRC、长度、完整原字与 EOF 均核同。

审阅者最初的元数据辅助脚本把 `model.assets` 的 list 当成 map，实际 TypeError；失败输出保留在 `PLAN_METADATA_FIRST_FAILURE.original.json`。修正只改独立 checker 的字段解码，没有运行或改动作者的 worker、安装器、数据计划或其它候选。最终结果在 `FROZEN_METADATA_RESULT.json`，不将早次失败重标成功。

## 1. 首请求及计划覆盖

首请求已固定为 AI395 `/usr/bin/python3.14`，新独立根 `/home/qq/HeptaRuntimeTasks/ndu-exact-wheel-cache-29c21622-v3`；key 为 `ndu-exact-wheel-cache-29c21622-v3-segment-0000-first`。它是 75 请求表的第 0 项，完全同字，不另加测速。

| 项目 | 精确值 |
|---|---|
| 原 URL | `https://download-r2.pytorch.org/whl/cpu/torch-2.14.1%2Bcpu-cp312-cp312-manylinux_2_28_x86_64.whl` |
| 请求 Range | `bytes=33229122-37423425` |
| 半开区间 | `[33229122, 37423426)` |
| 本段字节 | 4194304 |
| 原完整 Torch 字节 | 196253677 |
| 原完整 Torch SHA256 | `5a6363570c753812540a05eb82380e329469cbe668643e88111414c12627711f` |
| 未来原件输出 | `segments/segment_0000/{REQUEST,RESPONSE,RESULT,RECEIPT}.json` 及 `segment_0000.bin` |

固定计划 SHA `c2f20052f2dd3c47b513028b8c450b279249b0e8364bd8562a8070de946823aa` 与原 Desktop 环境合同、V2 实际报告的完整 pin 相连。独立逐行核对得到：39 个 wheel 的 name/version/URL/size/SHA/METADATA pin 全继承；5 个小模型资产沿原 revision 与完整 SHA；16 个完整 cache 无请求，5 个 prefix 对象从原保存长度接续，其余从 0 开始；每个对象内部区间连续、无重叠/缺口，终点恰为原完整长度；75 个 segment ID 恰好各消费一次。

16 个完整 wheel 共 2518003 B；4 个 V2 prefix 加 V1 hf_xet prefix 共 60598966 B。70 个 wheel suffix 加 5 小文件，共计划 body 226687266 B；最多 75 个额外 body overrun 检测字节。4 个 V2 prefix 的历史 SHA 明确 null，旧 hf_xet 的 prefix SHA 单列，均未冒充完整 wheel 准入。未来拼接前必须稳定完整读取各 prefix，最终全部 39 个原 whole SHA 才决定内容成功。根可以先获取公开 suffix，但不能据此提前承认旧 prefix 或环境。

## 2. HTTP、计数与内容边界

`range_worker.py:153–220, 279–334` 的固定请求和响应门一致：只有一次 opener 调用，无重试、HEAD 或失败后的 whole-GET fallback；最多五次 HTTPS 白名单 redirect，并核 Range 原样保留；禁止 URL 凭据、非 443 端口和 fragment，TLS 沿标准验证。

206 必须精确匹配起止与原 whole 长度；200 只允许本请求本身覆盖整个小对象。Content-Length 若存在须等于该段长度，重复歧义头拒绝；Content-Encoding 必须 identity/缺省。每次 read1 ≤ 64 KiB，总成功 body 必须长度精确且消息 EOF。对 overrun 最多读取和保留 1 字节后失败；不会无限读取服务器忽略 Range 的大正文。

75 次初始 opener 加每次最多 5 redirect，计划上界 450 次。counter 明确是 opener/redirect handler 计数，可能在失败路径上对尚未实际发出的 redirect 计为保守尝试；不能据此声称每个计数都是服务器已接收请求。计划没有自动调度器；至多 4 并行、首片失败/UNKNOWN 停后续、同 key 对账而非重发，仍由根实施。

ETag、Last-Modified 只是保留的观察，**本版不提供强 ETag/If-Match 的跨段绑定**。这不构成首片内容的错误准入：worker 明确 `whole_object_verified=false`，段 SHA 只是收到原字的身份；一致性最终依赖固定 URL/长度与整个对象的原 SHA。若下游把段 `passed` 或 ETag 直接当作 wheel 成功则越过本准入范围。

HTTPError 的 body 明确没有读取，状态和选定响应头有保存；不声称保全所有 HTTP error body、所有头、TLS/TCP 字节或查询凭据。此范围与协议及 RESULT 字段一致。

## 3. 有界收尾与失败保全

`Budget` 在工作到期时先锁定并武装关闭 deadline，再抛 `WorkExpired`。关闭期限固定为 `min(entry+100, close_start+10)`，重复进入不延长；关闭 SIGALRM/SIGXCPU 直接 `_exit(124)`。最终 stdout flush 后再次核同一期限并 `_exit(0/1)`，没有取消定时器后执行隐式长收尾的窗口。

| 门 | worker | 源安装器 |
|---|---:|---:|
| work / close / 内部总 wall | 90 / 10 / ≤100 s | 30 / 15 / ≤45 s |
| normal wall | 120 s | 60 s |
| CPU soft / hard | 5 / 6 s | 10 / 15 s |
| AS | 128 MiB | 256 MiB |
| normal MemoryMax | 256 MiB | 256 MiB |
| 单文件 FSIZE | 5 MiB | 2 MiB |

worker 主体仅持一段 ≤4 MiB、≤64 KiB pending 及关闭时完整回读，不累计 75 段到同一 Python 对象。source/plan 约 68 KiB，metadata 每件 ≤1 MiB。源码给出固定有限上界；本审没有把它说成实际峰值测量或传输速度保证。

REQUEST 在网络前 create-only、文件及父目录 fsync、完整回读。响应元数据先保存后做头语义断言；已返回 pending 在同一关闭期限内尝试补写。成功前要求 body 稳定整读、SHA、`len(body)==observed==returned`、EOF、源/计划前后同字、无任何 error、RESULT 与 RECEIPT 完整落盘，再给 exit 0。

截止、文件 I/O 失败或异常不能保证完整封档；只能保证此前已经持久化的原件或失败前缀。异步中断发生于读/写计数更新附近时，不得仅凭部分文件长度把它认作可信 Range。failed/UNKNOWN 段不能进入成功拼接；最终 whole SHA 和正常来源准入不可省。这里没有承诺保存内核或 TLS 缓冲区中尚未返回给 Python 的数据。

## 4. 安装器与真实入口

安装器的 stdin 原字解码恰为 16962 B / `77c470dd119cbe18ca4b817f8fab937587c0c6c8e6cc039c9706beb0de31f032` 三成员 source ZIP；normal 的内联 `-c` 源与 8081 B 文件完全一致，base64 stdin 未超过 32768 B。固定 source MF 再逐成员校验 CRC/SHA，严格 namespace，无新 URL 或候选代码注入。

仅在新 AI395 根 create-only；已有源须逐字相同且 0444；单链接、无 symlink、稳定 EOF 门保留。新目录链和文件均同步，真实 Python 3.14.4 做一份源 AST/compile、0 import/0 HTTP，source before/after 相同后才写正常通过。原 Desktop V1/V2 目录没有可写路径。

`ALL75_NORMAL_REQUESTS.json` 全部 key 唯一，host/cwd/executable、源 SHA、segment ID、独立输出、120 s/256 MiB/单 CPU 字段与首片原请求一致。安装正常成功后，根应保留唯一首片的四 normal 原件和全部五件输出（四 JSON + body）。如果 START 不确定，按同 key/job 观察，不能把创建新 key 当恢复。

## 5. 明确尚未准入的下游

本包没有 Desktop assembler、跨主机传输执行器、offline prepare、39 包环境验收或 F/R。后续独立包应真实校验 prefix 当前完整 SHA/稳定属性、所有区间原 normal/body、完整 wheel SHA 与固定 5 资产；仅新目录拼接。`pip --no-index`、固定本地 wheel 列表、环境网络隔离/无隐含下载、39 包/15 资产/11 源最终身份和新环境到原 F/R 的显式来源桥仍待全源审阅。

首片 `passed` 不提前关闭这些门，不覆盖旧网络失败成本或修改旧 source MF。此次审阅没有发 H、下载、导入候选、安装包、读取模型内容、调用科学函数或写 Git ref。
