# 相关主干增量复查

在原固定快照审计和实验进行后，再次读取七个相关远端 refs。完整原响应、两个新增合并的父节点、tree、文件身份与 diff 在 `evidence/head_refresh.json`；观测时间以其中 UTC 区间为准。

## 确认的新变化

`hepta-private-ci/main` 从 `b49ecb2b7b88c95a855572b815bc514ac8413ca2` 到 `7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6`，合并 [PR #8556](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8556)。只有 `shared_encoder.rs` 和相应测试变化。它为接收同一共享特征的 Cell ID 建立排序位置索引：不改公开 Cell 顺序，也不复制共享特征向量。重复检查由二次比较改为排序加相邻检查，成员查询改为二分查找；每 Cell 多保存一个共享索引位置。

排序以 ID、原位置为序，再取所有重复组中最早的第二次出现位置，因此保留旧实现从左到右报告首个重复 ID 的行为。请求、数量等校验仍在 encoder 调用之前。新增测试覆盖乱序成员、共享分配、第一重复的错误优先级、最大批量和超过上限。这里是源码差异审查，未重新运行整个 Rust 测试矩阵；复杂度变化也不是实测多机训练加速。

`Hepta/main` 从 `dafd797f12c3175241d5977166a243db51b2cea7` 到 `1f42d962952a9ab76ac9d09be453d074e587b7fb`，合并 [PR #1305](https://github.com/TrillionniumFoundation/Hepta/pull/1305)。变化涉及 ARM64 object proof 的主机捕获身份：在适用平台把 Windows/Darwin capture helper 纳入 owner 身份，并让 bounded capture 沿用既定环境继承路径，更新测试和来源清单。

这个补丁改进 ARM proof 的证据绑定，没有新增本轮 signed-i64 x86-64 内核的独立语义证明。我们的 native 结果仍绑定实际服务返回的 backend/worker/catalog SHA，不能用后来 GitHub main 的身份替换原映像身份。

## 复查未变的 refs

| 仓库与 ref | 复查 commit |
|---|---|
| hepta-papers / revision/pft-jmlr-field-20261211-5f46 | `df82092f0b28a920c3b2406ed936624dad94f1cc` |
| hepta-runtime / main | `8da8ca25a59c186c155d9456ae17bd3836e53dd5` |
| heptatrader / main | `ffec655e69c610e0c4af41c00e3565e84edeb940` |
| Trillionnium-Chain / main | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` |
| HeptaTorch / main | `e9444902df9878060ab389a70ee957c1b7f4a887` |

Trader 的原主干已是 `ffec655`；与 `c3195ff` 的差异是主干和 WSP 研究分支的区别，不是本轮新增提交。早先进度消息把这两个 ref 混比，现按原审计清单更正。

本次主干增量不改变三项研究结论：给定边界不自动识别历史权重；固定特征下的解析子问题可以确实求解和分布式聚合；当前没有完整系统相对匹配训练基线的速度优势证据。新检查也不把原来的固定相关源码审计扩大表述成所有仓库每个历史版本的逐行审计。
