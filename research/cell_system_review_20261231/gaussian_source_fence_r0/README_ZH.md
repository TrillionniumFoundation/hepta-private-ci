# Gaussian typed source fence

本候选为 `CellOwnerJournalV1<W, CellGaussianKernelV1>` 增加可调用的 typed checkpoint 导出、完整 FreshSeed 目标绑定和持久源 fence。冻结基线：`0b10cf70589530865d672874602627adaac27800`。

普通 `lookup`、普通 `witnessed_checkpoint` 和普通 parent fence 继续拒绝 Gaussian 计算收据。新路径只接受当前完整 checkpoint 对应的原 Gaussian `Committed` receipt；Expired、Cancelled、tag 9 failure、pending、已被新 checkpoint 替代或 reset 的来源均不成为新源状态。新的 fence 使用独立 journal tag，普通 tag 6 编解码原件不变。

## 实际验证

| 跑次 | 实际结果 | 解释 |
| --- | --- | --- |
| native-001-original-boundary | 编译 exit 101，0 测试执行 | 稀疏检出缺原 HIA include fixture；保留原失败 |
| native-002-original-boundary | 1 passed / 567 skipped | 19 个明确的原 fixture 从固定 Git HEAD 恢复并逐 blob 验证后，真实 owner 热/冷 ordinary-domain 控制通过 |
| native-003-typed-fence | runner 前置检查 exit 1，未复制源码、未执行测试 | porcelain status 前导空格被 strip 移除，误判路径；修正 runner 解析并保留失败 |
| native-004-typed-fence | 编译 exit 101，0 测试执行 | 新测试的 glob 导入造成 assert_eq 宏歧义；仅增加显式 pretty_assertions 导入 |
| native-005-typed-fence | 573 passed / 1 skipped | 实际 `just test -p codex-hepta-neuron --lib`，summary 23.805 秒，source_before 与 source_after 一致 |

native-005 的 nextest run ID 为 `fbed177b-3be8-4da8-8e94-c9df37748a9e`。其七个本轮边界测试包括原 ordinary-domain 控制及六个新增测试，全部出现在原始 PASS 日志中。全部 573 项包含原库回归，不能称为 573 个新增测试。

新增测试在真实 Rust owner/journal 上使用仓库已保留的数值 frame，覆盖热/冷精确重试、源写入阻断、目标模型/定义/frontier/epoch/objective 变化、已失效源、pending、late/cancelled/failed terminal、容量、witness ACK 丢失、类型域及 codec 拒绝。它们没有执行新的 Gaussian worker、模型训练或生产 adoption。

## 精确范围

目标始终是另一个 scope 的 FreshSeed 合同：入口校验并绑定完整模型与 runtime，源 fence 持久化后不再接受该 partition 的新写入。目标 journal 尚未创建，目标 Seed 尚未运行，selector/route 未切换。公开计划和收据不替代原 artifacts、selection 和 Host 的当前授权及数据撤销检查。

这不是 posterior 状态迁移，不证明 T64→T128 或任意跨模型变换，不删除权重中的历史轨迹贡献。完整合同见 `GAUSSIAN_SOURCE_FENCE_CONTRACT_ZH.md`；执行、独立审查、格式化源码身份和原始失败均随证据归档发布。新 main 的整树合并资格不从冻结基线的这一面板自动取得。
