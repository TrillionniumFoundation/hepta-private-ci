# 共同前向与独立梯度资格：首次封存 v1

此目录保留第一次 source-only 云资格的四个原执行文件。
冻结 backend 为七个原 numerical-v5 文件，完整 hash 见 `BACKEND_SOURCES.json`。

v1 已实现唯一 forward-only primal、显式梯度请求、先保留 primal 再尝试表示、
数值拒绝的精确来源分类、未知异常传播、bit parity 及完整路径更新资格门。
固定用例检验 scalar 原六参数导数、两种旧数值域差异和真实两步 32 维 core
状态。它没有测试全部 recurrent 参数梯度，也没有在最后一步到更新门之间
重新验证模型参数/配置；这些是后续审阅识别并在独立 v2 中修复的范围。

原 v1 不因后续改进而被覆盖。新增 v2 位于相邻
`law-consistent-sampler-v2-f5db`，其 README 给出完整接口、语义证明和边界。
本次工程资格使用固定数值创新，0 optimizer 更新，不是自然任务或模型性能实验。
