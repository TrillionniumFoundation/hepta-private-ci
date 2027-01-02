# Gaussian typed source fence：合同与资格边界

基线为 `0b10cf70589530865d672874602627adaac27800`。普通 decision lookup、普通 witnessed checkpoint 和普通 tag 6 parent fence 对 Gaussian receipt 继续明确拒绝；新接口不把计算收据改写成 action decision。

## 已复用的实际生产边界

`CellGaussianKernelV1` 已固定完整模型字节、代际、normalization、runtime、原 worker/archive；`CellGaussianCheckpointV1` 已保存全部模型和 posterior。原 `Seed` 只接收 `None`，`Observe` 只接收当前完整 checkpoint。`decode_retained` 不重新推理，仍核对 kernel/model/generation/sequence 绑定。新路径不修改这些条件。

源 journal 仍使用原锁、append/fsync、独立 witness、容量保留、故障后的 unhealthy/recover，以及单一 `CellPartitionOwnerV1`。新源 fence 采用独立 tag 10 / `HPTAGF01`；普通 tag 6 / `HPTACF01` 编解码原件不变。一个 partition 只有一个 fence enum，普通与 Gaussian 均使 `require_writable` 拒绝。旧 Gaussian normal/failure settle 的直接 `p.fence.is_some()` 检查自然覆盖两种情况。

## 新接口的精确含义

`witnessed_gaussian_checkpoint` 读取真实 owner 当前的完整 Gaussian checkpoint，以及原 typed `Committed` receipt。必须没有本 partition 的 pending；receipt 的 checkpoint_after 必须等于当前 checkpoint，定义和完整模型必须匹配，最后独立 witness 必须等于当前 shared head。Expired、Cancelled、tag 9 failed receipt 不成为数值源；旧 committed receipt 只有在它仍指向当前数值 checkpoint 时才可读。已完成但未改变数值状态的 failure/late settlement 会提高 revision，因此旧 shadow plan 不会静默获得新 revision。

`prepare_gaussian_fresh_seed` 从这个实际观察构造私有 plan，校验并保留完整目标 `CellJournalPartitionV1<CellGaussianKernelV1>` 与目标 objective。它复用原 definition admission 的所有 kernel/runtime/model/candidate 约束。目标必须为不同 scope，保持 agent 与 principal 一致；目标 frontier 和 writer epoch 必须通过原 admission 检查。

plan 身份绑定源 operation/semantic request、journal header、shared anchor、scope、definition、frontier、epoch、revision、完整 checkpoint/model，以及 migration operation 和目标 scope/definition/model/frontier/epoch/objective。目标的完整模型与 runtime 通过原定义校验和 definition identity 绑定。状态策略明确固定为 FreshSeed，既没有 posterior 拷贝入口，也没有任意状态变换。

`fence_gaussian_fresh_seed` 重新读取当前源、重建完整目标合同并比较 expected plan identity，再持久化一条源 fence。来源推进、frontier reset、目标字段变化、pending、容量不足或 witness 不一致都会拒绝。精确冷重试只使用原 replay 保留的 pre-fence anchor，仍要求原完整目标，且不能追加另一条 fence。丢失 witness ACK 后，原 owner 必须恢复再读回；方法不授权补发 worker 调用。

## 尚未实现的动作

此 API 只产生一个已绑定的 fresh-target 计划并冻结源。它不创建目标 journal，不运行目标 Seed，不证明目标已准备好，不切换 selector/route，也不采用权重。目标仍必须沿原 Gaussian worker 单次 admission/dispatch/return 路径初始化，并由真正的 artifacts/selection/Host owner 完成当前授权和最终采用。

这不是 posterior/state migration，不能据此宣布 T64→T128、模型宽度变化、跨模型 posterior 变换或完整 Neural Circuit 动态迁移成立。FreshSeed 丢弃动态状态，不等于遗忘模型权重中已经吸收的轨迹贡献。

源/目标 frontier 字段是身份绑定，不是数据撤销许可。源 fence 之后不能在原 partition 再写 reset；后续撤销必须继续由原数据/Host 权限系统阻止目标采用和 use。公开 export/fence receipt 可复制，始终不授予持续新鲜性、路由或外部效果权限；后继权重遗忘仍需另行可审计重建/贡献移除方案。

## 本轮证据范围

原 ordinary-domain 控制第一次因稀疏检出缺原 HIA include fixture 而编译 exit 101，0 测试；恢复 19 个明确的基线原文件并逐 Git blob 核验后，同一控制实际 1 pass / 567 skipped。测试在真实 Rust journal/owner 上使用仓库已捕获的 Gaussian 数值 frame，没有执行新的数值 worker，也没有产生新的训练结果。

新候选的功能/回归资格以实际独立 native receipt 为准。原失败不删除；源文件 before/after 身份和全部测试输出单独封存。后续 fix/fmt 与实测源码身份分开记录，遵循仓库规定不在 fix/fmt 后重复测试。
