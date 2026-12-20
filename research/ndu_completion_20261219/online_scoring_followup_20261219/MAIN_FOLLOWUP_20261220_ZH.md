# 主线继续推进后的增量复核

本次在 2026-12-20 00:56 America/New_York 复核 GitHub，观察到 `main` 已从此前的 `e0385bd113d27568abcb475562941a243409f9c0` 推进至 `e793edc221216de8916d17c0db8ed7bd7458cb2d`。两者的完整 compare 为 ahead 5、behind 0，涉及 16 个文件，增加 2,588 行、删除 35 行，其中 10 个文件新增。提交与文件身份、阅读范围保存在 [MAIN_FOLLOWUP_20261220.json](MAIN_FOLLOWUP_20261220.json)。

研究与实验仍固定在 `aa7b639acd3b3708f004fc6ee0c9791af3797a39` 的分支上，PR #8679 堆叠于已有 completion-control 研究分支。本次只读核对没有把新 main 合入该研究分支，也没有把研究端口描述成普通产品入口已经启用。

## 新增能力

| 提交 | 源码中的实质变化 |
|---|---|
| `bbe2f802` | 将完整有界 feature request、选定 runtime、数值输出与实际观察字段保留进既有 inference.control journal；pending 状态预留 terminal receipt 空间 |
| `fe1649df` | 新增完整 feature plan V2，绑定输入、实际 runtime 与已有主体验证信息；保留 V1 身份，V2 使用独立目的地与域 |
| `5294d3be` | 从既有 worker metrics WAL 查询确切完成事实及其 intent 前驱，支持只读恢复 |
| `b9bfd323` | 完整 feature plan 经既有 FinalUse worker 与 durable owner 执行；数值结果与 worker 完成记录分别持久化 |
| `e793edc2` | 增加双 journal 恢复检查，并在集成测试源码中接入已有 CPU Q24 Sequence Reader 的真实数值函数 |

根代理完整阅读了 feature journal、codec、plan、control 以及 Sequence Reader 集成测试五个文件，并阅读四个已有模块的完整 diff。其余失败/恢复测试只取得源码并盘点测试入口；本次没有重新执行这些 main 测试。提交说明中的测试数量不计作根代理的新通过记录。

## 对 NDU 项目的具体作用

`NeuronFeaturePlanV2` 把完整请求与选定 runtime 冻结为同一个执行对象，避免只用一个 head 摘要来表示整个特征调用。`run_authorized_feature_v2` 通过已有 worker 授权链进入计算，在实际调用前持久化 intent，并再次检查时间约束。真实数值 observation 先进入 control journal，worker 完成事实再进入 metrics WAL；`recover_neuron_feature_v2` 同时核对两者，仅返回已有观察，不调用模型或释放旧 reservation。

这为后续内容状态、critic 和生成控制的版本兼容提供了更完整的基础。它仍要求 host 提供实际 encoder、runtime 选择和有效 lease；声明 backend trait 不是这些组成已经接通的证明。

新增 Sequence Reader 集成测试源码调用 `evaluate_sequence_heads_v3`，使用两行、每行两个 Q24 分量以及三个 causal attention pairs；两种输入顺序的预期数值分别为 10,485,760 与 5,592,405。测试随后重新打开两个 journal，要求读取同一 receipt 且 backend 调用次数保持 1。这是已有数值算子的顺序敏感执行与恢复接口；输入是人工构造的特征，代码注释也明确没有运行自然媒体 encoder、建立 Cell/Circuit lease 或接通普通 Agentd 启动。本次阅读不把该测试源码改称为新运行观测。

原研究树中的 `native_generation.rs` 和 `generation_completion.rs` 在此前 `e0385bd1` 同名路径不存在；本次完整 16 文件增量没有新增这两个路径，因此该路径级结论在 `e793edc2` 保持。它不排除主线其他位置存在相关功能，但不能把研究生成 CLI 与新 feature worker 当成同一个入口。

## 候选完成端口合并时的明确检查

本轮候选封存实现针对研究基线中的普通 `RequestRecord` / `TerminalObservation` 和同步 `GenerationWorkerSessionV1`。它的 pending completion 空间与原 capture pending 空间共同预留。新 main 又增加了 feature pending receipt 预留；未来整合时必须统一三类剩余空间，保留冷启动的总容量检查，不能用任一分支的 append 方法直接覆盖另一分支。

异步 native AppServer 使用单独的 `native_record` 与实际捕获结果，尚不能直接用普通 source record 替代。接入它需要正式的 native source variant 与真实捕获证明，同时保持原请求恢复语义。主线的 feature V2 也不自动提供自然音视频生成、NDU 参数训练、内容 continuation critic 或全模态普通启动；这些仍是独立交付。

来源：[完整五提交比较](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/e0385bd113d27568abcb475562941a243409f9c0...e793edc221216de8916d17c0db8ed7bd7458cb2d)、[固定 main 快照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e793edc221216de8916d17c0db8ed7bd7458cb2d)。
