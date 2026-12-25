# 官方 Theta LAPE 索引：一次完整 metadata 检查草案

## 固定问题与输入

原 Neuron predict 使用小写 w1/b1/w2/b2，head_dimensions 为 [85,48,4]。四个精确查询依次是：

| key | 官方 lookup 字符串 |
| --- | --- |
| w1 | name: w1, shape: (48, 85) |
| b1 | name: b1, shape: (48,) |
| w2 | name: w2, shape: (4, 48) |
| b2 | name: b2, shape: (4,) |

来源是本地已保存 joint_deploy.py 4445B/c91ef40c…8e26；本次没有读取 checkpoint 数值。四项仅对应原 network 参数块，不声称完整 renewal-policy 已有 Torch/state_dict 适配。

官方源码固定 weightspacelabs/theta@e389fc60f3961e72bec04a58a647c07d8971f879，lape.py3595B/46190bc8…51d0。其 LAPEStore 读取 JSON 字符串数组，dict comprehension 的重复字符串语义为最后一行；本草案同样报告每个查询 occurrence、first 与 last row。不能假定全索引无重复。

HF固定 revision=f7e7f518f777035b8cb0dedf835603145c3caedf，文件 preprocessing/lape_index.json，官方 LFS pointer 声明117,610,114B/SHA256 b654ac413a57ae8324119bc1677ed066efb83c6dc8bc9f43325d25a91784d535。固定 URL 与原小工具回执 identity 在 INPUT_BINDING.json/evidence。尚未取得完整索引，不把 pointer 身份称作已独立核过正文。

## 计划一次读取

一次显式公共 GET，最多4次 HTTPS 重定向，仅 huggingface.co/hf.co 及其子域。不传 token、cookie 或认证，不用环境代理，也不保存签名 query。重定向响应直接关闭，避免 urllib 默认 fp.read() 无界排空；旧草案和修订保留在 draft_history/v1 及 REDIRECT_BODY_BOUND.diff。

最终响应必须 HTTP200/identity；有 Content-Length 时须精确匹配。正文每块最多65536B，接收总量最多固定长度加1字节用于检测超长；完整 SHA、EOF、严格 UTF8 与完整 JSON string-array 全部通过才发布 missing_keys。最多200万项、单项8192字符；超限原样拒绝，不换索引或扩大范围。

采用增量解析，不在内存建立完整117MB字符串/字典，不把正文写盘。失败仅保留前缀字节/行数/命中和固定异常类型，mapping与missing_keys均为null；任何前缀未命中都不构成缺失结论。完整成功的查询重复采用官方最后行语义。

## 资源及终态

事件 key=wsp0b80-theta-lape-index-membership-v1；固定新ROG目录create-only。Python RLIMIT CPU12/13秒、AS128MiB、单核affinity、NOFILE32；H请求25% CPU quota、nice19、192MiB/100秒。Python alarm90秒，每socket15秒。先让已冻结 fresh512 完成，不争抢其CPU。

六个metadata文件各32KiB、合计128KiB写前扣额，含SOURCE/PROTOCOL/INPUT_BINDING/START/RESULT/OUTPUT_MANIFEST。文件、结果目录及父目录fsync后输出terminal，flush后再次核CPU/wall，必须联合原H durable exit0/full日志才接受。H cgroup是请求合同，不能只凭协议说已核实际容量；硬终止可能只有部分文件。

当前仅AST/metadata准备，DRAFT状态拒绝执行。ROOT审阅后只能机械冻结状态/授权与原字pins；未知只恢复同H，不换key、main、revision、查询或自动重试。网络计数为应用正文，明确不计HTTP/TLS/DNS传输开销。

## 结论边界

若四项present，仅证实这些精确名字/shape在官方索引中的行号；仍未验证对应LAPE向量或任何神经roundtrip。若任一absent，当前bundled resolver不能直接满足原四参数块，不能改名或填零/随机向量冒充支持。

此次0目标payload、0模型/encoder/Torch、0embedding API；不下载约865MB模型或1.628GB向量矩阵，不调用Qwen3-Embedding-8B，不改候选。官方latent refinement有Adam和backward；此次metadata检查不能把它改称gradient-free或性能改进。

