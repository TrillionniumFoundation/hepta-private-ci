# 真实 Colab event-time primitive 结果复核

研究请求 `ndu-event-reset-b388-colab-v1` 已完成。`cloud-v1/` 保存从独立 runtime 收回的原字节结果；本次复核重新计算两个科学输出文件的字节长度和 SHA256，均与 `CLOUD_EXECUTION.json` 一致。执行对应的 source manifest 为 `1677b15e2dc64e220419bac74f1100a8ac90a312f3b0423e0b9259f62f0bae29`，事件源码为 `c91f2a7b4a3a038b6d055940bcc75f438b11483f2aac5f5f7509f0226ac9b147`。

确定性复算的 15 个 density mass 对照最大差为 2.220446049250313e−16，计数半群复合恒等式差为 1.6653345369377348e−16。真实仓内固定 scalar 参数下，区间末次重置核与事件即时重置核的精确 TV 公式数值为 0.3082800857846035。半群本身的论证来自 `PROOF_AND_INTERFACE.zh-CN.md` 的路径构造，不依赖这些数值对照。

采样资格使用三组参数，各含 direct 与 two-half-step 两个 phase，每个 phase 32,768 个样本。24 个预定有界观测量对照全部通过其 alpha=1e−4 的同时检查，零时长下 state 和 RNG 都保持不变。采样执行约 4.98 秒；整个请求约 6.84 秒。两条命令均退出码零，stderr 为空。

本结果仅资格化固定 drift、sigma、barrier、reset 的 scalar primitive。它没有 event-time neural adaptation 更新，没有 state-dependent 系数的通用 sampler，没有自然媒体评价，neural calls 与 optimizer updates 均为零。有限 PRNG 与浮点尾部的所有情况也未被样本检查证明。来源于 fixed terminal 的 Q 值差异不能转述为多模态模型质量提升。

这项证据关闭了“明确限定常系数 reset law 的可执行采样与复算”子问题；完整神经事件模型仍须采用真实 first-passage/reset renewal 接口，或明确采用保留旧固定 tick law 的 clock augmentation，然后另行检验完整状态和成本。
