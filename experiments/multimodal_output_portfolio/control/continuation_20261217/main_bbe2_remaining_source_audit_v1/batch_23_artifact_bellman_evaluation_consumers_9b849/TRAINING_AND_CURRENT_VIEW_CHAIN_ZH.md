# Batch23：真实计算、fixture 与当前视图的消费关系

## 能确认的数值调用

Bellman/operator 的 `loaded_tests.rs` 19–77 行从样本调用实际 tabular fitting，编码模型载荷，再经 pinned loader 预测；194–258 行父进程只拟合一次 baseline/candidate，并把保存载荷交给三个不同测试子进程依次进行 baseline→candidate→baseline 的冷加载。157–192 行的子进程做 decode/load/predict，不重新训练。这里的“checkpoint”是数值模型载荷。它是值得保留的真实接口接线，但本次仅阅读测试源，没有运行它；也没有在该文件中接入生产 owner 选择或全模态 encoder。

`world_model_tests.rs` 从三条样本拟合 action 条件分支与均值，测试 2:1 计数对应 Q32 质量 2863311531/1431655765。这是和为一的固定点近似，不能写成精确实数 2/3 与 1/3 的 law。`dataset_bound_tests.rs` 把冻结数据集证据与两类拟合入口绑定；身份/账本 cut 仍为 fixture，不替代独立采集的数据。

`hepta-intelligence/tests/cell_circuit_route.rs` 111–204 行构造真实数值 Q24 head、计算 router logits、再只执行选中 child。39–54 行的 SharedEncoderDriver 直接复制已给定的 feature vector。方法名为 encode，实际语义是 identity fixture；没有从文字、音频、图片、视频编码。head 权重手工构造，没有经过训练或 checkpoint decoder。这与 `neuron_runtime_tests.rs` 64–97 行的 constant-drive Control 也不同：后者直接构造成功 receipt，连数值 head forward 都由 fixture 替代。

## 评价结果确实进入了哪个消费者

| 环节 | 本批看到的实际 API 调用 | 仍由 fixture 提供的内容 / 未证明的部分 |
|---|---|---|
| 时间切分 outcome model | `temporal_fold_tests.rs` 53–63 行调用 fit 并产生 held-out 均值预测 | action 样本、lineage、时间为固定数据；没有 encoder |
| OPE / interval | `ope_tests.rs` 62–100 行、`ope_confidence_tests.rs` 65–165 行调用估计器与区间逻辑 | 行为/评价概率、outcome 与 cluster 标签手工给出 |
| 评价产品 runner | `evaluated_shadow_test_support.rs` 209–275 行调用 temporal comparison、bundle、qualify，并正常调用 file holdout 恢复 API | 500–576 行概率是手填 3/4、1/4；policy bytes 在 277 行明确“never an actual model” |
| qualification evidence sink | 同一 support 文件 40–50 行的 persist 方法 | 只返回组合 digest，没有保存文件；不能把方法名当作落盘证据 |
| evaluated shadow 的 learning stage | `evaluated_shadow_tests.rs` 178–270 行调用真正 authenticated Decision writer 并 cold reopen/replay | 多数 host stage 仍回 fixture digest；写的是 Decision，不是 Outcome 或优化更新 |
| plasticity product | `plasticity_product_tests.rs` 调用参数 candidate generator、coverage、proposal append 与 anchor committer | utility 区间和信号手填；更新仅成为 proposal，未应用到权重后重新 forward |

因此可以说“数值拟合/估计器、资格协议、持久 Decision 各有真实接口调用，而且部分已由测试组合起来”。不能把它们统一升级为“全模态模型已经训练、独立评价并由当前 owner 冷恢复在线推理”。

## NDU、cost 与 state 的实际边界

本批 `neuron_runtime_tests.rs` 的 NDU 只有 snapshot digest；`lane_f_shadow_vertical.rs` 虽然实际调用 sparse_tick、prompt local shadow、intuition 和 propose_v2，NDU 仍是命名 digest，drive、prediction、参数 delta 都是显式输入。最后八个 stage 消费的是提前算好的 digest，LearningRecorded 使用 plasticity proposal digest。这个 shadow-only trace 与后来的 evaluated-shadow 真实持久 ledger writer 应分别列证据，不能相互替代。

`neuron_observation_tests.rs` 能确认 Q24→Q32 单位换算和 cost = execution + queue age 的预期；其数值来自构造的 CellEvidence。它既不估计多模态真实 latency，也不证明全局 NDU 的成本口径与研究目标一致。`sequential_tests.rs` 确实计算有限 horizon 的 DR/IS、逐深度 ESS，并单独处理 terminal reward 以避免重复计数；它不是 HJB 或递归 NDU solver。

## 当前视图与恢复边界

artifact pinned 测试把当前 registry/head、撤销 frontier 和原 payload 身份区别开；revalidating candidate 在撤销或取得当前视图失败后永久关闭旧加载对象。这里的资格撤销不等于物理删除模型文件。producer 历史绑定、角色轮换、原证据时窗的 current revalidation 同样不等于重新认证实际模型效果。

holdout 的普通 journal 支持完全相同请求幂等重放；risk-budget wrapper 则明确拒绝再次消费同一 plan。两者是不同合同，并非互相矛盾。provider 失败或外部 CAS 已提交但响应未知时，预算仍花费，handle poisoned；冷恢复保持这些事实，不重置 alpha，也不通过重新标识任务取第二次数据。

`evaluated_shadow_tests.rs` 的冷恢复保留 Decision 的实际写入，abstain/slow path 也只能记录 Decision。`shadow_tests.rs` 另行要求独立 terminal Outcome 才能附加 Credit。没有一处允许用“选择成功”“有训练标签”或“有 Credit 记录”直接当作数值权重已经更新。

## 针对原目标仍需的明确闭环

补齐一个小型、可复查的数值产品集成：原输入→实际 encoder adapter→实际数值 head/transition→既定 NDU/cost→符合原 owner/current-view 门槛的更新→真实 numerical payload→新进程 loader→同输入的 before/after prediction。必须保留模型执行计数、输入/权重/输出身份，cold restore 不得偷偷再 fit，也不能只比较事件 checkpoint。若使用现有 tabular codec，先完成它与产品评价的接口闭环；若使用 CellHead codec，使用该类真实的训练和加载合同，不把不同模型格式混拼。

该集成的存在仍只说明功能闭环。证明实际收益还需预先固定的数据、真实独立 source/cluster 条件、held-out 的候选概率来自被加载模型、明确终止与成本口径，以及适用该模型类的理论上下界。当前源码里的 signed fixture、ApplicabilityAssessment 和虚拟 future-window 元数据不能替代这些条件。本包不改变 ROOT 已有研究实验的结果或未决状态。
