# WeightCode SCAN：官方执行路径独立静审

固定来源：Gen-Verse/Weight-Intelligence@401fe225f9553156a6f34bfa723dc965ee33a096。本目录记录源码审阅，不是实际复现结果，也不授予科学执行许可。审阅范围和 17 个原始文件的 Git blob、字节数、SHA-256 全列于 JSON。

官方流程先重建并验证固定 SCAN 分割，再以底座重算给编辑程序的 primitive/old 经验预测。之后只执行一次 update，将返回 delta 转成 add_dense patch，并按原 session 的 limits 应用。父参数不变，子参数是新数组；这与同一目标缓冲区的原生事务恢复不是同一个检验。

计数需分层：默认 batch=1024、原经验为1条 primitive 加64条 old 时，宿主共6次 predict：父经验2次、父测试2次、子测试2次。实际 forward 批次为2+4+4=10，序列行合计7201。这里还未计最终程序内部的任何 forward；必须在读到该完整程序后确认。SCAN 输出是一次前向的逐位置分类，不是逐动作自回归生成。

宿主在 replay 前已读取公开原文本并重建测试标签；update 参数只含 primitive/old 经验，没有 composed-jump 测试标签。默认 UnisolatedRunner 不提供文件系统或网络隔离，因此不能仅凭参数列表宣称测试数据不可见。官方固定程序仍须完整审读。预训练底座及原始 LLM 搜索成本不能计作这次编辑的零训练成本。

两个入口应区分：replay_session 和 examples.scan.run 在 child hash 不同后仍可能返回 exact=false 并继续测试；官方 CLI reproduce 最终按 matches_paper 返回0或1。使用自行封装的入口时应显式保留该成功门。canonical child hash 绑定张量键、dtype、shape、原始位，不是 NPZ 容器字节哈希。

官方 update 子进程默认300秒wall，超时后最多10秒回收、8GiB AS、每文件256MiB、4线程；没有本层 CPU 硬限，也没有包住下载、分割、经验核验和最终测试的总wall。CLI 的顶层 --threads 不改变 reproduce 内部硬编码的4线程runner。后续若使用预下载输入或不同线程/批次/外层资源限，应如实记为执行适配，并绑定实际环境和独立总期限。

当前未运行 Python 上游代码、update、模型、优化器或任何科学任务，未更改 Git ref。等待实际 final program、forward.py、准备冻结和外层来源完成最终执行审查。
