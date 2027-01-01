# 全仓审计基准之后的主线增量复核

## 结论与截止点

本次完整比较两个 Git 树，并核对主线新增的 151 个提交元数据。**并发提交没有改变本轮已冻结的 27 份构建源码与支持文件，也没有改变基准中的 `codex-rs/`、`apps/` 或 `sdk/` 文件。** 新的 WSP 发布中确有应计入研究进度的成果：原作者 Twig 程序的真实参数构造重放、CoreTab 单 fixture 的真实评估，以及 BP、表示迁移和 HIA 合同的新增记录。它们没有提供 Hepta 全模态模型在同质量、同预算下优于 BP、SNN 或 Transformer 的新证据。

本报告固定审计截止点为远端 main `dc6deeb06c42da6d304a80c97817fe3ef43f577a`；不把之后继续变化的 main 自动计入。初次完整快照截止于 `9ece91ce44076809ef4cf9a1f9758fa23f29f1ae`，随后补查到 `dc6deeb…`：只有一项新增 `DIRECT_REALIZATION_BOUND.md`，没有科学执行源码变更。该文档的数学复核另行完成；此处只将其计为文档增量。

本次没有启动模型、训练、有限差分、编译、云任务或结果回收，也没有重新验证其他并发工作的原始数值。下文的其他工作结果均明确来自固定提交中的报告。当前 Colab 比较的执行与回收由主代理负责，本报告不预判它的成功、质量或耗时。

## 1. 完整结构范围

| 项目 | 基准 | 截止快照 |
|---|---|---|
| Commit | `95db28a351a65fe6b274d38c3eac8ad2213c71f8` | `dc6deeb06c42da6d304a80c97817fe3ef43f577a` |
| Root tree | `a40e2a5c6200c82e91ccd985dbeeac0b879f7eb4` | `d827dd0ee06f65239c3833bb137bd99fdfd16344` |
| 完整 tracked blob 数 | 13,870 | 15,096 |
| 主线提交增量 | — | 151，完整元数据已保留 |
| 路径增量 | — | 新增 1,226，修改 1，删除 0 |
| `tools/hcsn/` 增量 | — | 199 个路径 |
| `research/hcsn_audit_20261221/` 增量 | — | 40 个路径 |
| 其余增量 | — | 988 个研究路径，其中 987 新增、1 修改 |

初次 GitHub compare 分两页返回 100 和 50 个提交；闭合时的补查返回 1 个提交。GitHub compare 的文件数组只给出最多 300 项，**不用于证明完整文件覆盖**。完整差异来自针对明确 SHA 的浅层、无 blob 拉取，再对两个对象运行 `git ls-tree -rz --full-tree`，按路径、mode、type、blob 身份比较。没有下载所有分支历史，也没有切换工作树。共享工作树的本地 HEAD 仍是初始基准，不用于判断远端最新内容。

唯一已有文件修改是 `research/wsp_research_and_implementation_20261221_0b80/README.zh.md`：blob 从 `af71d29b349b95591dcbbf554da253e4f6a70105` 变为 `167b5b814ee9ae4804f58e615fcf353887056c0d`。其他变化均为新增研究文件。完整路径与对象身份见 [TREE_DELTA.json.gz](baseline_delta_evidence/TREE_DELTA.json.gz)，完整截止树见 [LATEST_TREE.json.gz](baseline_delta_evidence/LATEST_TREE.json.gz)。

## 2. 研究关键依赖没有漂移

本轮反射网络对照以 `9ea7e0641c721818e683bd2eaa4535f0f1f848e5` 为构建源提交。将 [FROZEN_SOURCE_IDENTITY.json](../../tools/hcsn/reflected_comparison_20261221/FROZEN_SOURCE_IDENTITY.json) 中的全部 27 个路径与截止树逐一比较，27/27 blob 相同。该集合包含原始概率律 kernel、反射算子、整网和反向计算、对照 driver、Direct 求解、owner、bootstrap、构建脚本及冻结协议；完整逐路径记录见 [TREE_REVIEW.json](baseline_delta_evidence/TREE_REVIEW.json)。

原 `codex-rs/hepta-neuron/src/hcsn_qvi.rs` 在基准、构建源提交和截止点的 blob 均为 `2494aed61430e9b3b712dd669d8b1e8de253cc67`，已冻结文件 SHA-256 为 `dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28`。新增反射 profile 位于独立研究目录，不能将它说成对旧生产 law 的静默替换。

当前已封装科学输入的身份为：

| 身份 | 固定值 |
|---|---|
| 源提交 | `9ea7e0641c721818e683bd2eaa4535f0f1f848e5` |
| 包发布提交 | `1376b010fb46bf22e7dc85a572993dee1224d4c8` |
| `CLOUD_INPUTS.zip` | 1,375,977 字节；SHA-256 `2fd626f0d2b26bed9d0b76137af892b3e4fc9dca91d57f621421591908a857e8` |
| 包内 manifest SHA-256 | `9d59e005689cd8babba3ec5006d22edc6cd8dadb081f9fd38122cfaad52bc25f` |
| 科学协议 SHA-256 | `b51758c59a0676362db6d4043dd1ca2e923437194ee040e8b47d5579d9410d5a` |
| 封存执行计划提交 | `9ece91ce44076809ef4cf9a1f9758fa23f29f1ae` |

这些身份可防止运行时取到并发变化的 main。树级相等只证明源码身份相等，不重新证明编译器、宿主或科学结果；后者依各自构建及执行 receipt。旧分支中已有的手工 NumPy reverse、原生稳定近边界公式、完整有限网格敏感度及 HX 比较，仍按 [分支审计](HCSN_Branch_Audit_20261221_ZH.md) 和 [HX 历史对照](HCSN_HX_Prior_Comparisons_20261221_ZH.md) 归属，不能重新宣称为本轮首次发明。

## 3. 并发研究中应纳入的有效增量

本次按提交主题与完整路径增量定位后，仅对以下四份报告做语义阅读。两个综合报告为明确行范围的选择性阅读；Twig 和 CoreTab 报告完整阅读。精确 commit、blob、路径和阅读范围见 [SELECTIVE_SOURCE_MANIFEST.json](baseline_delta_evidence/SELECTIVE_SOURCE_MANIFEST.json)。下表不表示独立重放了这些实验。

| 新增可用证据 | 固定来源报告中的实际结果 | 对原目标的意义与边界 |
|---|---|---|
| 原作者 Twig Transformer 构造重放 | 46 次实际编辑、5 次 no-op；51 个 artifact 身份全部吻合；26 个 F32 数组、1,479,938 参数、38,011 非零参数。实际有 92 次物理 plan，CPU 17.967105915 秒；新模型 forward、游戏、梯度、优化器、LLM 调用均为 0。 | 证明已有程序可以真实构造该参数 artifact。不是在约 18 秒内搜索或训练出通用模型；原作者搜索成本和新任务质量不在这次时间中，原 Go 胜率没有重跑。不能直接外推 Hepta 编码器优势。 |
| CoreTab churn 单 fixture 兼容重放 | 一次原 `evaluate(full=True)`；6 build、5 forward、6 AUC；34 个 F64 字逐位一致；CV AUC `0.9267693756411562`、pooled AUC `0.9097471665472306` 与原记录一致。 | 是实际程序与数据复现，不是新 agent 自主发现，也不是全部 30 任务或独立测试。使用 Python 3.13.18、NumPy 2.4.6 的预先冻结兼容环境，不能当作原作者性能复测。 |
| 全参数 BP 与表示迁移的第二组 64 世界确认 | 报告含 4,324 参数 MLP 的实际 BP、8 个闭式表示迁移与第二组 64 世界。4 个 BP 和 8 个迁移候选在两种 law 下的平均任务效用均低于 E6；此前 A2 平均改善 `+0.03301` 在确认组变为 `−0.02133948`。 | 增强了“已有真实 BP 对照”的证据，也保留反转负结果。不能用单项 CVaR 或首次小样本均值宣称直接编辑普遍更强；teacher forward、表示构造及失败成本仍要计入。 |
| SCAN 稀疏编辑与后续短 BP 对照 | 原稀疏编辑报告将官方任务从 `0/2568` 提至 `2563/2568` 并保留 `996/1000`；新增短 BP 为 80 Adam 更新，在对应 257 支持位置下仍为 `0/2568`。较大 BP 尝试失败时间与未知部分更新另行保留。 | 这是指定初始化、支持、任务信息与更新规则下的对照。语义信息、幅度及查询预算未全面匹配，不能据此证明一般 BP 无效，亦不能替代反射 Hepta 的匹配对照。 |
| HIA 与 runtime 的功能增量 | 报告已有实际 F64 patch/restore、196 word 资格、表示 preflight、policy gate、Q32 递归合同和 mixture-CVaR 数值包络等原生/runtime 项。实际 196 word 参数写入与精确恢复已记录；候选质量仍被拒。 | 应计为功能、传输、验收和回滚能力。报告同时明确 live v8 scalar 与 research v9 buffer ABI 的接线差异、跨 tensor 原子性及全 NDU 服务强制仍未完整闭合。不能说 HIA 完全没有实现，也不能说全 HIA 已形成训练质量证明。 |

来源分别为固定提交的 [Twig 重放报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9ece91ce44076809ef4cf9a1f9758fa23f29f1ae/research/wsp_twig_replication_20261221_0b80/README.zh.md)、[CoreTab 重放报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9ece91ce44076809ef4cf9a1f9758fa23f29f1ae/research/hepta-wsp-coretab-churn-fixture-compatible-20261221-0b80-r1/README.zh.md)、[综合审计报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9ece91ce44076809ef4cf9a1f9758fa23f29f1ae/research/wsp_integrated_audit_20261221_a467/REPORT.zh.md) 与 [研究开发总览](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9ece91ce44076809ef4cf9a1f9758fa23f29f1ae/research/wsp_research_and_implementation_20261221_0b80/README.zh.md)。这些报告对其他任务、宿主和预算的时间不可直接相加成当前 Hepta 训练耗时。

**一处需要采用更新证据的表述：** 综合总览中较早段落仍写 Twig 尚未完整重建，而随后发布的独立 Twig 目录已保存上述真实重建。应采用后者更新进度，保留两份历史记录，不能重复安排“首次重建”。新 Twig 结果的 artifact SHA-256 是 `196c9b6c4e598830d889d2c12190a4a888a1595d33facb027d00ba02210b69ea`，其上游程序 commit 为 `a6136debe19d6bb1dc52828bebac1597322370e2`；此处记录来源，不再次执行。

HIA 部分引用的实现有些位于外部 `hepta-runtime`，例如实际 F64 formal entry 的报告 pin 为 `323844955219b62b509b3e8b7bf3c1507b053544`。本次没有把外部仓库所有实现下载、语义审计或重放；因此不能将 CI 主树中没有生产源码变更误解释为 runtime 也没有进展。固定信息路径的 global-NDU 特例构造也不等于一般自适应全控制器证明。

## 4. 对当前 HCSN 工作的影响

在完整路径差异、提交元数据和上述选择性报告阅读的范围内，没有发现另一项新发布的 HCSN 原生实现要求替换当前冻结的 27 文件构建源，也没有发现新的同条件大模型、encoder、SNN 或 Transformer 胜出证据。此结论限于本次读取范围；不排除未读源码、未读分支或外部仓库存在其他成果。

当前最有价值的区别仍是：解析算子及数值/梯度资格证明“可实现、可微、记录自洽”；原始 fit、开发集、匹配训练预算和全成本对照决定“是否有质量与时间优势”。Twig 的可执行参数构造与 HIA 的可靠写入值得复用，但不能跳过后者。此前已公开开发集上的 warm-start、单 seed 小幅变化也不能自动转为独立泛化结论。

## 5. 覆盖声明与证据保存

原归档的覆盖声明保持原义：13,870 个基准 blob 的完整结构清单；5,844 个 heads 快照；263 个相关 ref、261 个 tip 的声明路径树比较；52 份来源、15 个 tip 的选择性语义审阅，其中 32 份完整文件、20 份局部读取，另 246 个 tip 只有树级覆盖。**本次没有把这些数字升级为所有分支的逐文件语义审计。** 本次新增的是一个主线截止树、151 个提交元数据与四份明确范围的报告阅读。

新增证据单独保存在 `baseline_delta_evidence/`，不改写旧 `ARCHIVE_MANIFEST.json`：

- `COMMITS.json.gz`：151 个提交的完整 subject/message、父提交和时间元数据，以及 compare 分页来源。
- `LATEST_TREE.json.gz`：截止点全部 15,096 个 tracked entry。
- `TREE_DELTA.json.gz`：全部 1,227 个变化路径，包含前后 mode/type/blob。
- `TREE_REVIEW.json`：结构汇总、唯一既有修改、27 项冻结来源逐路径核对。
- `CLOSURE_COMPARE.json`：最后一个提交的精确补查，只有数学文档新增。
- `SELECTIVE_SOURCE_MANIFEST.json`：四份报告来源与实际阅读范围。
- `MANIFEST.json`、`SHA256SUMS`：上述证据及本报告的字节数与 SHA-256。

gzip 的时间戳固定为 0；原 scratch 证据保持。可在本目录运行 `sha256sum -c baseline_delta_evidence/SHA256SUMS` 核对已保存产物。该核对只读文件，不执行科学程序。
