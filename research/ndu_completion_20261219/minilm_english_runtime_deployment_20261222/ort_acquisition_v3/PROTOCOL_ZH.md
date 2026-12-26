# ORT 分段取得 v3：固定 24 段，保留两次失败

本包只取得原来锁定的同一 ORT wheel。旧 v1 的 60 秒 deadline 失败和 v2 的 ConnectionResetError 均保留。v2 收到有效 206 后成功返回 3,407,872 字节，与 1,572,864 字节种子形成 4,980,736 字节未完成前缀；这不是已通过 wheel。

## 实际前件和新路径

原件来自正常提交 `571968ddaee8d1c770d7763d241e10a7e7ed0ab0`。作者全文读取12件文本共60,162字节，核对完整hash。两个二进制只在Root的host完整SHA/metadata观测中，未称它们已镜像到Git。

新根是 `/home/qian-qi/.cache/ndu-minilm-ort-acquisition-282018167c22-v3`。运行时先重读原始39件、8件新源码及15件原Owner运行库，再复制当前完整前缀到新wheelhouse的独立 `.prefix` 文件。旧根全部只读，任何输入变化即拒绝。

## 网络协议

24个不重叠闭区间覆盖剩余12,116,795字节：前23段每段524,288字节，末段58,171字节。每段只发一个GET，必须返回206和该精确区间、完整总长度17,097,531。200、重定向、重复或错误Content-Range、短体、超体、编码变化均拒绝。可选Content-Length若存在必须唯一且精确。下一段只在上一段长度完整、观察EOF、response关闭后启动。

段内60秒是调用前后检查的monotonic deadline；阻塞socket调用上限10秒，可能跨过检查时刻，不称60秒独立进程强制终止。全部网络仍由900秒检查deadline、原930秒Owner和1080秒H限制。实测v2平均约21KiB/s只用于选择512KiB段和保留900秒总帽，不保证后续速率。24×60秒不会变成额外总时长。

原TLS验证和精确URL保持，无proxy、重定向、自动重试或替代源。新前缀始终先写，任意失败保留完整已完成段数组、当前段失败、成功返回的body/call计数、实际写入计数和累计SHA。失败read内部缓冲/TLS/物理wire字节未知，不补零。未获完整Owner groupabsence时不并发哈希target。

## 验收与费用

最终目标仍是原17,097,531字节/SHA256 `557753ec345efa227c6a65139f3d29c76330fcbd54cc10dd1b64232ebb939c13`。只有全部24段完成、整体SHA、原Owner关闭链、全输入首末以及晚期输出关闭均通过，才可记录wheel可供后继部署消费。RESULT中的passed单独不足，必须同时核H0、完整terminal summary、完整MF和全部原件。

原Owner、support、memory256MiB/CPU100、H1080、Owner930、disk64MiB/free2GiB、parent read256MiB/write16MiB、stdout64KiB/stderr1MiB均不改。新增1件旧v2源码freeze，原始输入集合8,415,512字节，超过旧8MiB集合上界，因此显式把该集合帽和child源码/两遍5MB前缀读帽各提到16MiB。parent总读帽不增。请求上限1→24；body加sentinel上界反而降到12,116,819字节。完整账见BUDGET。

本包不解包、不安装、不导入ORT/tokenizer/model、不执行forward，也不满足原13项科学资格。新实际与部署槽均为空；Root单独批准、物化、派发，不重放terminal identity。
