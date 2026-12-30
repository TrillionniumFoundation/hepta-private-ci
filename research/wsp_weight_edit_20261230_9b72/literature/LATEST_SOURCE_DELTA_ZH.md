# Hepta Neuron：冻结审计之后的 main 增量核对

核查日期：2026-12-30；末次 main 观察为 **12:33:39 America/New_York（17:33:39 UTC）**。

**四个重点源码文件没有变化。Git 净增量只有四个独立研究目录，未建立新的模型权重或六模块语义能力证据。后续内容未纳入本轮科学冻结对象。**

本次只用 GitHub purpose 工具读取固定 Git 对象，并读取已授权本地身份记录。没有 clone、导入模型、下载权重、运行模型/训练/native，未修改候选设计，未重试旧 v1 资源或 PTY。

## 1. 固定 Git 身份与完整比较范围

| 对象 | 身份 |
|---|---|
| 仓库 | `TrillionniumFoundation/hepta-private-ci` |
| 原冻结审计 commit | `d055b89b582a6d303f315ab3dfe557a8c530f313` |
| 原 tree | `de69fa8391e7be3bc68cf9950b9722cbfb6cc313` |
| 当前 main commit | `db55ef2e792dd03a86b890ce6ad3e177fbaa083f` |
| 当前 main tree | `cc779099932e1876904c7bec33ed4d3580233805` |
| commit 时间 | 2026-12-30 12:21:59 America/New_York（17:21:59 UTC） |
| 比较 | ahead 108、behind 0；merge base 为 d055 |
| 首次/末次 main 观察 | 均为 db55ef2e |

来源：[main ref][ref]、[当前 Git commit][head]、[原 Git commit][base]、[固定比较][compare]。机器记录在 `latest_source_delta/OBSERVATION.json`。

compare 接口只返回300个文件，`too_large=null`，未将它视为完整清单。随后读取固定 base/head 的 Contents 对象，逐层比较 root → research → ndu_portfolio_continuation_20261229 → natural_inputs；各层列表至多173项。净差异仅四个新目录，所有既存兄弟文件/子树 Git 对象一致；祖先目录因新增内容而改变 tree SHA。`codex-rs`、`tools`、`docs`、`evidence`、`experiments` 的整棵根子树一致。此结论是两个端点的净差异，不断言108个中间提交从未暂改过文件。

## 2. 重点源码逐字节一致

| 文件 | bytes | 当前 SHA-256 |
|---|---:|---|
| `codex-rs/hepta-neuron/src/weight_edit.rs` | 12,185 | `fe20f12d3c77cbca9cc50e135cbeb3811aad9a0bb355f2e581a7fb9b4b049461` |
| `codex-rs/hepta-neuron/src/hcsn_qvi.rs` | 18,313 | `dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28` |
| `codex-rs/hepta-neuron/src/runtime_output.rs` | 3,492 | `48dbb58c88153f7f1407a971f76e4015b593466816d8b9c33aa7e9710d9b413c` |
| `tools/hcsn/direct_stem_20261227/upstream/model.py` | 13,012 | `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3` |

前三项与 d055 保留审计相同；stem 与本轮 source commit `82655405824dbd8bd56d55fd86ae0d11ae35d849` 的记录相同，且 tools/hcsn 整棵子树与 d055 相同。证据为 `TARGET_IDENTITY_COMPARISON.json`、`SOURCE_IDENTITIES.json`。本次读入15份相关源码/索引/摘要，共170,661 B；全部返回 Git blob 经本地重算匹配。

| 环节 | 当前证据边界 |
|---|---|
| 状态表示 | direct stem 仍是输入条件化、冻结速率的 Erlang/phase-type renewal 专门化；源码明确不是 Brownian QVI 或 live RK4。源码同一不证明状态对所有目标充分。[源码][stem] |
| First-Passage/Reset | QVI 仍是独立研究 CPU 入口 HCSNQ001，166参数、8cells、40active bins、8age bins、10logits；不能移记为本轮 speech CURRENT 的 forward。[源码][qvi] |
| Call/Put 双通道 | 核心与工具树没有新极性、通道或 checkpoint 绑定差异；不同模型的历史资格不转移给末层编辑。 |
| Belief | runtime output 仍输出 confidence/OOD/abstain；这些接口没有因此成为已验证的充分后验。[源码][runtime] |
| Continuation Q | `ContinuationQ` 仍是目标契约；源文件明确绑定由 caller 提供，不认证真实 checkpoint、特征执行、目标或评价。feature width上限256、outputs上限16。[源码][edit] |
| NDU 价值 | `NduValue`、有限行保护与局部求解边界不变；新增理论/求值资格不认证全模型权重最优。runtime authority仍为 `DENY_ALL`。[编辑][edit]、[输出][runtime] |

## 3. 四个新目录

以下位于 `research/ndu_portfolio_continuation_20261229/`，均未进入本轮 C/D/表示消融、公开delta重放或HIA稀疏替换资格的冻结来源。

| 新目录 | 已读取证据 | 对当前任务的意义与边界 |
|---|---|---|
| `continuous_ndu_control_v1` | README明确 SOURCE_ONLY；连续有限状态控制数学稿、来源冻结、独审与接受记录；该任务没有数值求解、模型前向或训练。[入口][continuous] | 可供后续充分状态、合法跳率/费用、真实时钟、瞬时reset与策略损失条件审阅。本次没有重新证明全文或把源码数学稿当成当前checkpoint效果。 |
| `finite_census_interval_qualification_v2` | README与已读取实际摘要一致：48记录，38正例、10拒绝、7个Decimal110对照；摘要 model/native/training/dataset reads均0。[入口][interval]、[摘要][interval-summary] | 支持声明binary64位字与固定整数格上的NDU区间求值；不构成自然总体校准、真实信息树控制、全模型权重优化或语义收益。本次没有重跑48例。 |
| `natural_inputs/compute_choice_prefix_fraction_v1` | 上游README报告20例标准库Fraction资格，8正例/12拒绝；没有模型、Torch、native或实际owner route，`actual_owner_route_qualified=false`。[入口][prefix] | 固定输入的精确代数与接口证据；本次没有重新读取全部资格数据或真实bank，按上游报告引用，不改写当前模型质量/净收益。 |
| `natural_inputs/b07_testdev2017_acquisition_v2` | 上游README记录30固定序列、240JPEG压缩成员获取/校验；没有像素解码、模型调用、评分或训练。[入口][b07] | 后续数据准备。本次未打开图片或私有过去/未来媒体，未加入已冻结划分；获取成功不代表模型能力。 |

新增连续稿区分未额外按步长缩放的风险项与既存按步长缩放风险族，不能静默交换。充分状态、联合律、物理费用与数值误差仍需实际建立。区间资格保留原binary64位字、八个generation层与独立setup层；它不追改旧实验时间或费用。[连续入口][continuous]、[区间入口][interval]

## 4. CURRENT 与 Cell RSI 索引

本次读取的以下仓库索引在比较区间均未改变：

- [HCSN CURRENT_CAPABILITY][hcsn-current] 自身绑定历史审查起点a09f6a，区分直接赋权、有限键编辑、本地续算与生产owner；CURRENT标题不是新训练模型的证据。
- [Cell CURRENT_MAIN_RESEARCH_DELTA][cell-current] 自身固定到380dc7，是历史main增量审阅，不是移动main指针；其历史测试数不转记本轮。
- [Cell RSI总览][cell-readme] 保存typed/mixed、持久恢复、历史读取等不同阶段的来源与边界，明确不证明一般RSI或七族自然任务能力。
- [learning.plasticity CURRENT_STATE][plasticity-current] 的sourceBase为4c2fe474101d4756202edd6d44e24588de144654；productionImplementation/productExecutionProved/independentAcceptance/activation/release均false。该索引是来源状态记录，不是新的目标主机采用收据。
- [docs/CURRENT.json][docs-current] 是静态开发来源策略注册表，明确不缓存动态候选事实；其中旧exactBaseHead不替代本次Git身份，也不证明checkpoint新鲜性。

本地 Stage A保留清单仍绑定以下四个原CURRENT；Stage D与表示分析的arms一致，源commit为82655405824dbd8bd56d55fd86ae0d11ae35d849。

| 相对路径 | bytes | 已冻结SHA-256 |
|---|---:|---|
| `results/private/CURRENT.original_mean.pt` | 2,842,143 | `5b73642d9c08b9c9289aca8d2eb560bb36008e84e6b3551e193fc852e5ccbd84` |
| `results/private/CURRENT.original_ndu.pt` | 2,842,143 | `712e4f2632e4a0efa78ad1b3cf5f2d199baaaff5ddf7a43e20872db5f48701ed` |
| `results/private/CURRENT.context_mean.pt` | 3,597,523 | `c676dee7b50ad1025ada8d3ed3a054dca6f07f15acbf5dae35fe08c6dad4dc4a` |
| `results/private/CURRENT.context_ndu.pt` | 3,597,523 | `3666b2c57055a86299e3e81bcf945e1f458b2f5588e81109cde4af8176851494` |

完整generation与原清单SHA在 `latest_source_delta/RETAINED_CHECKPOINT_BINDINGS.json`。本次没有刷新远端CURRENT，**最新远端权重是否被替换仍为unknown**；不能从Git源码不变推断训练或磁盘权重不变。未取得新的Cell RSI selected-checkpoint实物身份，该项保持 **unknown**。

## 5. 冻结对象与交付边界

本轮实验仍只由原源码、模型、数据、候选族与结果身份解释，不追溯吸收这四个后续目录。已有端到端收益不足、零输出对照与表示可恢复性结论，不会被新理论/数值资格标题覆盖。未来若采用新NDU来源，应作为单独版本，绑定实际checkpoint/generation、信息集、目标、风险族、时钟和费用，再单独冻结验证；本文件不修改现有候选设计。

本次新增执行计数：0模型导入、0forward、0训练、0checkpoint下载、0native、0旧资源/PTY重试。`OBSERVATION.json`、`SOURCE_IDENTITIES.json`、`TARGET_IDENTITY_COMPARISON.json`、`RETAINED_CHECKPOINT_BINDINGS.json`可随报告发布；`SOURCE_READS.private.json`与`TARGET_READS.private.json`仅为私有读入缓存。

[ref]: https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/ref/heads/main
[head]: https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/commits/db55ef2e792dd03a86b890ce6ad3e177fbaa083f
[base]: https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/commits/d055b89b582a6d303f315ab3dfe557a8c530f313
[compare]: https://github.com/TrillionniumFoundation/hepta-private-ci/compare/d055b89b582a6d303f315ab3dfe557a8c530f313...db55ef2e792dd03a86b890ce6ad3e177fbaa083f
[edit]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/codex-rs/hepta-neuron/src/weight_edit.rs
[qvi]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/codex-rs/hepta-neuron/src/hcsn_qvi.rs
[runtime]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/codex-rs/hepta-neuron/src/runtime_output.rs
[stem]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/tools/hcsn/direct_stem_20261227/upstream/model.py
[continuous]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/research/ndu_portfolio_continuation_20261229/continuous_ndu_control_v1/README_ZH.md
[interval]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/research/ndu_portfolio_continuation_20261229/finite_census_interval_qualification_v2/README_ZH.md
[interval-summary]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/research/ndu_portfolio_continuation_20261229/finite_census_interval_qualification_v2/readback_review/finite_census_interval_public_colab_actual_v2_r2/RESULT_SUMMARY_V1.json
[prefix]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/research/ndu_portfolio_continuation_20261229/natural_inputs/compute_choice_prefix_fraction_v1/README_ZH.md
[b07]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/research/ndu_portfolio_continuation_20261229/natural_inputs/b07_testdev2017_acquisition_v2/README.md
[hcsn-current]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/research/hcsn_continuation_20261228/editing/CURRENT_CAPABILITY_ZH.md
[cell-current]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/research/cell_system_review_20261229/validation/CURRENT_MAIN_RESEARCH_DELTA.md
[cell-readme]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/research/cell_system_review_20261229/README.md
[plasticity-current]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/docs/modules/learning.plasticity/CURRENT_STATE.json
[docs-current]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/docs/CURRENT.json
