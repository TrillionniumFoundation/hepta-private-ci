# 发布与执行记录的边界

本目录将作者的完整 source-only 包恢复到仓库路径。原始 SOURCE_MANIFEST、IMPLEMENTATION_CONTRACT、SELF_CHECK_CONTRACT 和 HANDOFF 的 null/false 字段描述作者冻结时的状态，原字保留。后续真实执行结果另行追加。

## 已完成的源码审阅

Root 已全文读取 314 行实现、最终 383 行自检、README、两个接口合同及 manifest。最终自检相对 8b3904859bf3ef1b339ff0ab83a080f2074e6c09 仅增加两条独立原方程核验，完整字符串差分已核同。独立 reviewer 的正式绑定将在 peer 目录保存。

## GitHub CI 接入

验证分支从 main 的 f1ed9b4708b50828590ca4a82996b8d679c01470 建立。提交分为实现、测试与现有 CI 接入、文档和来源三段，便于逐项审阅。原研究分支及历史原件保留。

既有 blocking-ci 的 scope job 在 exact-source checkout 后执行自检。步骤核对两个 Python Git blob、记录解释器、提交与 tree，并在执行前后检查 SHA256；子进程时限为 60 秒，TERM 后最多 5 秒进入 KILL。完整 JSON 与 source 摘要保存在 CI artifact。没有新增定时 workflow。

此处 CI 检查验证精确 Fraction 小图算法及输入边界。原 HeptaRuntime 实验、模型训练、HIA native、浮点精度与硬件性能各自需要原执行记录。工具连接复查时，本地执行服务返回 502，HeptaRuntime 返回 request audit unavailable; dispatch refused。现有 GitHub CI 是本项有限参考检查的独立执行入口。

本文记录发布设计，不预填 CI 的实际成功、运行时、断言数或误差值。执行结果须绑定实际 source SHA、job/attempt 和完整日志后再添加。
