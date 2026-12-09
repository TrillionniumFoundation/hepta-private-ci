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

## 首次云执行及原产物回收

Kaggle kernel `150798168` 的首次科学执行完成，原 `RESULT.json`、19 份 primal
NPZ、完整归档及源码清单均已通过官方通道取回。11 个固定 case 行的断言执行
通过，参数更新为 0；本地独立读取核对 244 个 primal 数组和 7 组应相等的结果。
完整记录在相邻 `observable-control-f5db/compute/law-profile-v1/`，汇总说明见
`observable-control-f5db/SAMPLER_CLOUD_QUALIFICATION.zh-CN.md`。

v1 的导数相等断言在原云程序中真实执行，但没有单独保存两侧导数数组；
因此下载后的独立读回不能重算该导数对照。完整生成器后续资格另行保存两侧
完整梯度，不会回写或扩大此次 v1 结论。
