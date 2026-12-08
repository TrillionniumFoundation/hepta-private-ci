# 独立审查修复：保留实际 ModelUse dispatch witness

`dynamics_restore` 只读发现 L2 的实际 dispatch 返回中，callback 写入失败后原 witness 被丢弃，虽然 Registry 的 put 返回仍在。尚未运行该产品路径，不能归为之前 normal shadow 的实测故障。

本修复将完整 `Result<(callback Result, VerifiedUseTokenWitnessV1), AuthorityLeaseError>` 捕获到 `DecisionModelUseAttemptV1.original_dispatch`，然后才判定 callback、当前来源与 admission。completion 原件也保存完整 witness 或原始拒绝信息。任何后续错误均不能覆盖已返回的 witness；这个历史 witness 本身不授予权限。

新增机制测试源码使用实际 Registry，在 dispatch callback 内触发真实 create-only 文件冲突，验证原 witness、AlreadyExists 和原文件字节均保留。PRETEST：0 测试执行、0 模型、0 程序、0 抽样。
