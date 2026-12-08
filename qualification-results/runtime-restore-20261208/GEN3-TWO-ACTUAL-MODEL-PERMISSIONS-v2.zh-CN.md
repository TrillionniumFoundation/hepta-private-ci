# Gen3：分别记录实际 ModelUse 与 ModelUpdate

状态：PRETEST，未执行 Rust gate、神经前向、程序或训练。

本阶段以已经真实准入的 `IssuedContinuedReadoutSourcesV2` 为唯一产品入口。Registry 来自该对象持有的原 Memory 管理者，不接受外部 Registry、caller 布尔或描述性来源哈希作为权限。两个不同的新 lease ID 分别绑定 ModelUse / ModelUpdate、完整父 Artifact / readout、同一 authored root / frozen basis、新 native Dataset、累计来源意图及实际返回、完整训练意图。两者均只允许原 1–60 秒边界；不改变数值训练预算。

在任何 Registry 写入前保存 create-only 意图及两份声明 lease。实际 `put_lease` 返回先进入捕获对象，再序列化、持久化和核验；失败可能代表受限或未知写入，保留其原返回而不自动重派。每项原 dispatch witness 只覆盖本地持久 admission 写入，不能把它当作未来训练的通行证。声明 lease 文件不等于成功授权，最终 admission 需要两项真实返回、全部持久回执及当前来源检查。

数值入口顺序为 ModelUse 实际 verifier consumer → ModelUpdate 实际 verifier consumer → 原 opaque source-entry 的真实 Memory / Replay / protected clock / 两 Dataset cut /角色 / session /父祖先时间门 → 有界计算。`with_verified_use` 先返回 owned witness 再进入 consumer，不持有 Registry mutex，因此最后的同 Registry 来源检查不形成递归锁。这里证明的是重新校验后的调用入点，不是计算期间不可撤销。

两项真实 Registry 机制测试已写：分别撤回两种模型权限与来源权限均不得再进入标量；错误角色 binding 拒绝；合法标量已经返回后发生的真实 ModelUpdate 撤销仍保留该标量和单独的后置失败。它们没有构造 native Dataset、模型训练结果或收益标签，尚未运行。

同时保存累计来源的完整 original return 原字节、session archive 摘要与 transaction 身份，供下一训练/Artifact 阶段精确回读；这一阶段本身不会启动拟合，也不会发布、选择或采用模型。
