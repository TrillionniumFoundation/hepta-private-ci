# EPIC16 原视频 HEAD 元数据门 v1
## 固定输入
原 manifest Git da04c042773e088f0e6a4d17b158d497e5c135c6，37741 B，SHA256 0314e1f1ddef85a20be36131f64d56b3260a69198ade64211c5bbb7a0161f4ed。
完整原字节作为 H stdin；只读 selected[0..15] 的原 original_url，恰 16 个互异 URL。source 为 8013 B / c7959db97d93b45584656bd25011fb52f61cf865be9dc5359351b2b17b21810e。
当前为静态准备；作者未运行候选、未 AST、未 HTTP 请求、未获取视频正文、未调用 H 或写 ref。
## 正常操作与范围
ROOT 先按 BINARY_WRITE_REQUEST create-only 写入新平铺 source，核回执 SHA，再独自使用完整固定 PROCESS_REQUEST 一次启动。
使用既有实际 CPython 3.12.3 的精确解释器；不修改其 venv、环境依赖、系统 limits 或 runtime profile。
仅匿名 HTTPS HEAD；所有初始和重定向 URL 都限制 data.bris.ac.uk、无用户名/密码、query、fragment。
最多 2 个元数据线程；每候选一条逻辑请求，无 retry、Range、GET fallback 或镜像。
同主机普通 HTTP 301/302/303/307/308 最多 3 跳，全部明确重新构造 method=HEAD，禁止重访 URL。
自定义重定向处理仅关闭响应，不调用默认重定向的响应正文 drain；本源没有任何 HTTP response.read 调用。
保留 normal urllib TLS/代理环境行为，不写 route，不读取账号、凭据、浏览器、缓存或 DB。
wire_request_open_calls 记录本源调用 open 的次数，不冒称已成功发包或接收。
## 时间和空间
每次网络 open 的 socket timeout 为 8 s；它不是 DNS 或整个候选请求的严格墙钟上限。
95 s 是开始/重定向/完成等检查点，不是后台线程或 DNS 的独立硬取消器。
ROOT 的 H 外层必须实际施加 120 s、256 MiB、CPU 100%、nice 5；硬取消可能没有完整最终 JSON。
每条候选选择保存的 header 累计至多 4096 UTF-8 B，最终完整 stdout 至多 262144 B。
不下载媒体；本源不写文件，不预留视频容量，也不证明任何媒体现在可完成下载。
## 原件与验收
保存状态码、最终 URL、所有已观察跳转及 Content-Length/ETag/Last-Modified/Content-Type/Content-Encoding/Accept-Ranges/Date 的原 header 值。
只有 HTTP 200、唯一一致且 ASCII 十进制的 Content-Length、缺省或 identity 编码，才记录 size_known=true；否则值为 null、unknown 原样保留。
这个 advertised size 不是实际视频 SHA、MD5、完整性或下载成功；publisher MD5 留在原 manifest，不在 HEAD 阶段伪验。
16 个候选都有完整无异常元数据、全部 200、全部 size_known，且最后检查点通过，metadata_gate_passed 才 true / exit0。
普通 HTTP 拒绝、缺 Content-Length 等完整阴性观察保留为 exit2；来源/结构/异常为 exit1。
所有分支的 media_admitted/model/science 事实不由 HEAD 提升；media_downloaded 和 science_executed 始终 false。
ROOT 必须按实际 H 终态、完整 stdout 游标/eof 与 SHA 收件；stdout 大于单次读取限额时连续取原后缀，不截断或重序列化原文。
ROOT 据真实 16 个 size/unknown 决定下一独立 GET/派生预算；本门不自动启动后续工作。
