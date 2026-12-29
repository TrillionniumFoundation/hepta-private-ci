# 相关研究分支的补充核查

本轮从完整远端引用清单筛查 decentralized、imitation、trajectory、useful、weight-edit、WSP、Cell/Circuit 等主题。Hepta 有 884 个名称匹配，Chain 有 29 个。名称匹配不等于已合并成果，也不表示全部匹配分支均被逐行审查。下面七个分支完成 GitHub commit comparison，并进一步读取相关源码、结果与边界。三个大型 Hepta comparison 最多返回 300 个文件，不能把该上限当成完整差异。

## 固定身份

| 分支 | 固定 head | 相对审计基线 ahead / behind | 最新提交 UTC |
|---|---|---:|---|
| Hepta `research/decentralized-cell-learning-native-20261227` | `5bea41b8d28afd51d25f4b23acca6108fb9d12d5` | 43 / 66 | 2026-12-27 15:34:45 |
| Hepta `research/cell-rsi-20261228-6b832395` | `7d0424b577efd7af7eda8ba06b625cc2ca92fcd9` | 1 / 0 | 2026-12-29 01:49:20 |
| Hepta `research/cell-training-integrated-20261227-528c` | `033c8c738edb9481730ed1a560a6b1d51d0e0565` | 553 / 0 | 2026-12-29 01:46:05 |
| Hepta `research/cell-federation-20261227-f83` | `9d03b7c178fcf250395dbb5757f7f0ed87511952` | 490 / 17 | 2026-12-29 01:39:56 |
| Hepta `feature/hepta-reassembled-cell-owner-cbdf5b0-20261228` | `c7d4eed7cf92e0d6c9c139a1a1432be2fee4ecf5` | 1 / 0 | 2026-12-28 23:45:31 |
| Chain `feature/chain-cell-qualification-20261227-528c` | `0750f1db755c52c047071fa2d7f10fd63c759df0` | 76 / 3709 | 2026-12-29 00:41:35 |
| Chain `feature/chain-cell-history-cbdf5b0-20261228` | `5b1ca6755eff804fba6edfcac0617ebeb62bd898` | 41 / 3709 | 2026-12-28 13:19:30 |

Hepta 比较基线为 main `6f9c1d5adba582098378573a56cee66a112c15ec`，Chain 为集成候选 `1537e4bf38af4a87c8039b297b7e465dbbd2f37c`。12 月 29 日凌晨 UTC 仍是 America/New_York 的 12 月 28 日晚间。ahead/behind 描述提交图，不表示功能先进程度或合并安全性。

## 1. 原生分支已有 ridge、来源账本和 owner 研究

在 `5bea41b8`，以下能力已存在，不能说整个仓库缺失：

- `head_ridge.rs` 的 `HeadRidgePriorV1`、`compile_head_ridge_v1` 把 Q48 moments 编译到真实 `CellHeadV1` action rows，保留 value、uncertainty、threshold。接口支持 f64 prior/lambda、scaled Cholesky 和 ties-away Q24 rounding。
- `head_learning_ledger.rs` 的来源索引、同一学习 epoch 内保留撤回 tombstone 的 sample ID 去重、withdrawal 后重建精确矩和 current digest 检查。每个 epoch 最多 256 个来源、65,536 个样本身份，withdrawal 不重置额度。新 epoch 或重新命名的重复内容不由该组件全局识别；跨 epoch 与来源别名仍需实际来源/owner 机制。它也不保证从 prior/encoder 中消除撤回来源的影响。
- `head_ridge_fit`、`head_ridge_batch`、`head_snapshot_eval` 原生示例及共享 router 测试。
- `owner_integration/RESULTS.md` 的真实 ridge 候选经 artifact owner、冷加载和 FinalUse fence 的受控运行：27 次进程调用、4 个完整 native 输出、16 个零 encoder-entry 拒绝对照。原 EDQUOT 失败保留，使用 synthetic owner/grant，生产权限为 `DENY_ALL`。

本轮读取以上源码和已保存结果，没有重跑这些旧试次，也没有把其数量计入本轮测试。本轮新增定位为**固定 main 上的 Q24 prior、ties-even、精确 Q72 残差、精确编辑预算与源 head 绑定扩展**，不是首次实现 ridge-to-CellHead。补充审查识别同名模块、错误类型与不同 statistics digest 编码的兼容风险；最终扩展使用独立 anchored 模块并对齐已有摘要规范，保留旧测试和旧 probe 的执行身份。

同分支的公开 MASSIVE 实验包括 3,504 个语言实例、60 个 intent、114 个 admitted demonstrations。集中 ridge、精确合并、GD、Adam 在冻结读出任务上均为 **530/2,318**，局部已拟合权重平均为 **425/2,318**。四个 16/16/16/12-output head 的指定组合不是学习得到的拓扑；文本去重、翻译相关性和公开面板历史曝光均已说明。

`round2_trajectory/README.md` 保留受控协作 Agent 的 8 个 smoke、64 个实际训练工具请求、七个候选比较与 208 次后续工具调用。V4 精确补丁后续为 **32/32**，同表示 ridge 为 **30/32**，简单词法对照也满分。V1/V2 保留任务退化、V3 后续仅 19/32 均保留。它支持可见轨迹到受控真实工具执行，不代表独立真实用户或通用任务资格。

一手来源：[原生 ridge 合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bea41b8d28afd51d25f4b23acca6108fb9d12d5/codex-rs/hepta-neuron/HEAD_RIDGE.md)、[来源账本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bea41b8d28afd51d25f4b23acca6108fb9d12d5/codex-rs/hepta-neuron/HEAD_LEARNING_LEDGER.md)、[数值研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bea41b8d28afd51d25f4b23acca6108fb9d12d5/research/decentralized_cell_learning/README.md)、[可见轨迹](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bea41b8d28afd51d25f4b23acca6108fb9d12d5/research/decentralized_cell_learning/round2_trajectory/README.md)、[owner 结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bea41b8d28afd51d25f4b23acca6108fb9d12d5/research/decentralized_cell_learning/owner_integration/RESULTS.md)。

## 2. 完整工具请求暴露的实际瓶颈

`033c8c73` 的 `ARGUMENT.md` 比较完整服务、方法与参数：

| 指标 | 成对直接解 | 残差 BP |
|---|---:|---:|
| 13,239 个标注请求位置的完整匹配 | 1,812 | 2,845 |
| 4,201 段对话的整段全对 | 122 | 164 |

这是已复用公开模拟日志上的复现，**没有向外部工具发出这些请求**。原文的“真实调用”指数据中的标注请求，不是本轮实际执行。共同上游回路使用 BP，两种参数方法损失不同，因此不能归因成“同目标的直接求解器输给 BP”，但足以说明局部拟合加速不等于完整 Agent 已升级。

错误包括应调未调、目标错误、正确字段不在候选、候选可达但选错。BP 有 10,990 次请求通过必选键检查却仍错误，schema 合法不是任务正确。直接法连共同输入重建计时约省 20%，同时完整命中减少。应优先改进表示、候选可达性和状态。

`MASSIVE_GUARD.md` 的第四批新六语中，先验双侧保护使直接读出达到 **568/1,194**，比未保护多 14；同保护 residual BP 为 **595/1,194**。保护有效但不保证每种语言和每次来源增长都受益。最后一个来源撤回时，支持集与缓存也须同步撤回。

来源：[完整请求实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/033c8c738edb9481730ed1a560a6b1d51d0e0565/research/cell_routing_20261226/ARGUMENT.md)、[先验保护](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/033c8c738edb9481730ed1a560a6b1d51d0e0565/research/cell_routing_20261226/MASSIVE_GUARD.md)。

## 3. Federation 分支已有理论与受控执行

`9d03b7c1` 的研究索引与续研记录已有 canonical owner 的 parent/generation CAS、旧对象拒绝、generation 2 的消费和 UnsupportedCell 后 resident 丢失修复；完整、部分反馈专家选择理论；固定/变化映射的延迟稳定性；共同空间 Cell birth 条件。它记录 native Circuit 的 1,024 个主路径 scalar 调用和 2 个故障控制调用。atomic batch 是顺序计算后一次发布，不等于物理并行训练。HIA machine plan 的代码/stack 改善没有获得明确时间优势，adopted/benefit 保持 false。

以上是本轮读取的已有材料，不是重执行计数。已有可计算字典与 ridge 的未知分布一致性研究；其有限维、可取得量化表示、增长精度/容量、IID 等前提不能省略。不能把稳定性、Cell birth、一致性研究本身列为仓库空白。下一步应围绕生产入口、真实调度和独立任务效用验收。

来源：[Federation 索引](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9d03b7c178fcf250395dbb5757f7f0ed87511952/research/cell_federation/README.md)、[12 月 28 日续研](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9d03b7c178fcf250395dbb5757f7f0ed87511952/research/cell_federation/continuation_20261228/README.zh-CN.md)、[字典/ridge 数学复审](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9d03b7c178fcf250395dbb5757f7f0ed87511952/research/cell_federation/audit/20261228_f83/COMPUTABLE_DICTIONARY_RIDGE_RUNTIME_REVIEW_V1.md)。

另两个 main 后增量中，`7d0424b5` 恢复 T4 冻结 HIA 源码与原 workload；`c7d4eed7` 增加原生 shared encoder 的 row delivery/reassembly/rollback 示例。这些是持续原生验证进展，不是整个系统 HIA 完成。

## 4. Chain 主题研究和边界

`0750f1db` 的 qualification 研究已独立复算公开任务收益、贡献、退出、预算、核验成本和顺序评价，讨论只奖励正边际如何高估最终增益、重复来源归因失真和参与者收益逆转。它明确区分同操作者四设备、独立真实用户与可结算工作。

`5b1ca675` 的 TCV2 参考实现有 immutable chunk 局部切换、并行 reader、回滚和离线历史；Python 部分限单进程，不提供 durable Hepta CURRENT、独立 provider 可用性或生产 FinalUse。分支另有 Rust cache/discovery 示例。目录/缓存/回滚已有实现，后续需要集成而不是重新宣称从零开始。

来源：[Chain 收益复算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/0750f1db755c52c047071fa2d7f10fd63c759df0/qualification/cell-routing-20261226/README.md)、[TCV2 局部版本切换](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/5b1ca6755eff804fba6edfcac0617ebeb62bd898/scripts/cell_transition/README.md)。

本轮 Chain 补丁明确基于 `1537e4bf`。其 preflight 拒绝只说明该发布继承链被阻塞，不表示其他 Chain 研究分支均不能发布。不同分支的源码、测试、审查身份没有合并计算。

## 5. 对工程方向的影响

总体判断是：**已有多条实质受控实现和研究路径，尚未完成独立用户端到端效用与基础模型资格。** 应复用真实账本、ridge、owner、native Circuit 和分发组件，统一接口与执行身份，减少平行重复实现。本轮小型研究补充精确残差、预算和成本证据，不替代上述既有实测，也不把已有成果计作新增。
