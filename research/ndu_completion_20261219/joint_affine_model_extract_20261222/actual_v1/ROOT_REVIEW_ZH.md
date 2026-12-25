# fit11 affine 原模型字节恢复完成

一次实际 H `1a2aef6b366-d253-2980e` 正常退出 0，stdout/stderr 均完整 EOF，终态与日志已持久化。十个固定 HTTPS part 全部 200、各一次，无重试；14,316,376 B 归档的完整身份相等。

原归档全部 3,550 个普通成员、33,750,980 B 均逐项 SHA256 核验，gzip 读至 EOF 并通过 CRC。仅保留原 `fit_11/model_affine_markov/model.json`：413,193 B，SHA256 `18945a192089b98a85570fe0e1337458d73ebc1754684bc3e9b1ea09fd7c245d`。Root 已完整读回该模型和两份报告，另独立核了宿主归档完整文件 SHA；没有重复传输整归档。

八个源码/AUTH/Python 首末身份相等，无 first_error 或 cleanup_error。程序至写 RESULT 前耗时约 25.83 秒。目标模型元数据为 affine family、6,436 参数；本次没有模型 forward 或训练。

该结果闭合的是原模型取得与字节一致性。接下来才执行 NumPy 14 状态输出及 Rust 一致性检查，不能把本次归档恢复计为数值测试通过。
