# EPIC16 HEAD 元数据观察器独立静审
## 固定对象与实读范围
全文读取 source `301729001af533e01b20c22d81bc5dd179b2dc70`（142 行，8013 B，SHA256 c7959db97d93b45584656bd25011fb52f61cf865be9dc5359351b2b17b21810e）及协议 `351266b00d3315685e0af64c415e51eb232faa5d`。
完整请求 `2d919666cd84ff6520a3f4dccd3556bbb815984d` 按数据解析；独立核 source argv SHA、解释器、120 s / 268435456 B / CPU 100% / nice 5 与 stdin 身份。stdin 为 37741 B，SHA256 0314e1f1ddef85a20be36131f64d56b3260a69198ade64211c5bbb7a0161f4ed；16 个 candidate_index 顺序、互异原 URL 与冻结 schema 相符。本审查不冒领 annotation、许可或媒体内容已经验证。
## 静态结论
PASS_STATIC_FOR_ROOT_NORMAL_METADATA_RUN：在以下限定下，未发现阻止此次正常只读 HEAD 元数据观察的源码问题。本人仅作源码阅读、字符串/JSON 和哈希核对；未 AST、import、执行源码、HTTP、H、Git ref 或训练操作。
初始和所有跳转均限制匿名 HTTPS data.bris.ac.uk，允许端口省略或 443；禁止 query、fragment、凭据。至多 2 线程、每候选最多 3 次不重访的同主机跳转，301/302/303/307/308 每次显式保持 HEAD。
自定义重定向在 finally 关闭旧响应，不用默认正文 drain；源码不调用 HTTP response.read，无 GET fallback、重试、Range、安装或文件写入。正常 urllib TLS/代理行为仍保留。
只有最终 200、原 Content-Length 值一致且为 ASCII 十进制、编码缺省或单个 identity，才给出 size_known；未知值不改写成零。16 条结果按原索引排序，全部观察完整、全部最终 200、全部已知长度并通过最后检查点，才返回 gate true。
## 必须保留的实际语义
8 s 是每次 open 的 socket timeout，95 s 是检查点；二者都不证明 DNS/线程的严格整个请求上限。120 s 外层实际限制及终态需要 ROOT 原回执证明；硬取消可能没有完整 JSON。
4096 B 是每候选保存的所选 header 累计上限，262144 B 是最终 stdout 编码后的上限；这不是网络头读取、RSS 或实际媒体字节的精确上界。计时与 rusage 在最终序列化/写 stdout 前采样。
`all_origin_200` 实际检查的是各候选最后一次响应 status；正常 301 后最终 200 可通过，不能把该字段读成首次 origin 响应均为 200。
协议 exit 分类须按源码解释：完整阴性观察以及 observe 内捕获的单候选异常通常返回 exit2；main 层输入/结构/最终检查点异常返回 exit1。不能把所有网络异常一概标为 exit1。
advertised size、ETag 和 HEAD 成功不证明视频完整性、可下载性、发布方 MD5、配对内容、许可或科学准入；media_downloaded / media_admitted / science_executed 仍为 false。
ROOT 应保留原 stdout/stderr、实际 H 终态及连续收件/eof；本审查未观测真实执行结果，也不批准后续 GET、模型或资源预算。
