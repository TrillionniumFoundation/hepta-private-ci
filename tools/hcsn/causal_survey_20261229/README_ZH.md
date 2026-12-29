# HCSN 增量审计与可重算的权重修补

**建议保留双状态 Erlang 更新作为共享时间接口，把边界反演、非负指数记忆和带延迟队列的概率流分开测试。** 本次找到的六架构对照中，有限状态 HCSN 在八个任务与时钟组合里没有一次平均误差最小。共享接口的依据是能显式记录状态、延迟、保留约束与编辑影响。现有数据不足以宣布通用最优架构。

## 清点了什么

[公开主线快照](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/cd7b07de328be75f9cf33b5c9ad877f31026e529)的根树为 `4c2493ac9bf576058978e99d457dd33de7a353f4`。GitHub 整根递归读取中断后，改取 33 个根级文件和 23 棵一级目录树。23 次递归结果均未截断。共 26,158 项，22,979 个文件路径，其中路径不区分大小写含 HCSN 的有 2,361 个，关联 2,073 个不同 blob，按路径累计 126,277,835 字节。

先前以 `caa24109` 比较的 253 个 HCSN 命名分支中，有 239 个返回 300 行。按直接赋权、跨模态、时钟、反馈和规模等问题，从中选取 12 个分支各自的一棵专题子树。12 棵递归结果均未截断。共 2,464 个文件路径，2,389 个不同 blob，2,388 个 blob 未见于本次主线。2,164 个路径在相应的旧比较清单中未出现。树包含未变更文件，这一数字不能当作漏报的变更数。

[清单](survey.json)保存各树、快照和 29 份公开原件的对象标识。以上是文件树覆盖。正文只核查选中的证据，没有逐行阅读所有文件或追溯所有分支和删除历史。

## 最影响选择的三组对照

1. **十亿参数的编辑范围。** [原始设计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8df68fd1b14e75b837d37576419e4697482298c/qualification/hcsn_sustained_20261128/billion_edit_raw/design.json)记录总参数 1,016,475,200，候选位置 4,980,736，占 0.4900%。按[封存选择和逐种子结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8df68fd1b14e75b837d37576419e4697482298c/qualification/hcsn_sustained_20261128/billion_edit_raw/terminal.json)复算，1,311 个留出片段上的三种子均值如下。每格通过数均要求开发和留出 NLL 同时不超过 4.1。两套评分分列，不能用次要评分取代原始结果。

| 方案 | 原始 NLL | 通过数 | 次要 NLL | 通过数 |
|---|---:|---:|---:|---:|
| 前向写入 | 5.27483 | 0/3 | 4.16781 | 0/3 |
| 同位置 BP | 4.23844 | 0/3 | 4.15216 | 0/3 |
| 仅输出头 | 4.82667 | 0/3 | 4.06492 | 3/3 |
| 打乱 | 5.28700 | 0/3 | 4.17023 | 0/3 |
| 保留原值 | 4.27718 | 0/3 | 4.20553 | 0/3 |

2. **时钟变化后的架构排名。** 从[已冻结报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b1a19b3b6b4ce24548a293a075ad9ed7088c6987/qualification/hcsn_sixwork/evidence/20261121_e29f/FROZEN_REPORT.md)中逐项读取 144 个已舍入的种子 MSE，按[评测协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b1a19b3b6b4ce24548a293a075ad9ed7088c6987/qualification/hcsn_sixwork/CONFIRMATORY_PLAN.md)在任务和时钟内取三种子均值。六模型包括有限状态 HCSN、GRU、对角线性连续时间状态空间、LIF、因果 Transformer 和 CfC。[架构说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1fe5f18593d32958840108c242de53061011b8f1/qualification/hcsn_confirmatory_v1/ARCHITECTURE_PROTOCOL.md)给出预设规模和匹配口径。没有跨任务汇总原始 MSE，也没有由三个种子推断统计显著性。

| 任务 | 同分布排名 | 换时钟排名 | 换时钟 HCSN MSE | 换时钟最低 MSE |
|---|---:|---:|---:|---|
| 联想 | 2/6 | 4/6 | 103.64 | CfC 0.882 |
| 异步 | 6/6 | 6/6 | 315.23 | LIF 1.169 |
| 突发 | 5/6 | 6/6 | 4143.06 | LIF 10.445 |
| 首达 | 3/6 | 5/6 | 83.69 | GRU 0.662 |

3. **写入与泛化。** [两层真实自由边界反演](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bce0fb6cada55321a9a695338577d4eb60e93d8f/qualification/hcsn_recurrent_boundary_20261128/direct_hidden/README.zh.md)使用 7,442 个片段及训练标签。两层各 32 单元，纯写入、五次头部更新和全参 BP 的留出 NLL 依次为 3.84845、3.65952 和 3.15073。[WikiText-2 谱写入](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bce0fb6cada55321a9a695338577d4eb60e93d8f/qualification/hcsn_recurrent_boundary_20261128/spectral_write/README.zh.md)从 2,088,627 个训练目标估计约 111.5 万个系数，开发选择后留出 PPL 468.39–474.97，绝对折扣 bigram 为 266.38。两项都使用了观测数据。[三模态配对比较](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bce0fb6cada55321a9a695338577d4eb60e93d8f/qualification/hcsn_recurrent_boundary_20261128/trimodal_decoder/paired/README.zh.md)在 60 进程 CPU 秒下给出 HCSN 视觉、声音、词 NLL 依次为 1.61895、1.87470、0.40525，近等参注意力为 0.95241、1.82408、0.38966。自由整句命中点估计分别为 15.56% 和 14.09%，评价目标不同。

## 主线进展和直接修补

[两个主线快照间](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/caa241095262e045e09579f432bddcd15f311e22...cd7b07de328be75f9cf33b5c9ad877f31026e529)有 12 个单亲提交，95 条文件变更，未新增双亲合并。起点已经合入[类型化混合 Cell](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/research/hcsn_rollover_theta_20261229/LATEST_CELL_DELTA_ZH.md)，保留默认 Sparse、TemporalTrace 和 CJ03 恢复语义。新增的[49 项 CPU 验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/research/hcsn_rollover_theta_20261229/torch_qualification/README.md)采用适配版 Torch。[有限动作 NDU 控制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/README_ZH.md)在 6,560 个节点的独立树比较中最大价值差为 2.55×10⁻¹⁵。两者都没有验证完整 stem 在真实宿主上的端到端收益。

[主线 Theta 试验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/tools/hcsn/theta_edit_selection_20261229/README.md)从 14 个候选中选择 ridge 10⁻⁸。在 151 个固定模式、40 个训练点和 257 个验证点上锁定，再生成 1,024 个合成留出点。本次从[锁定系数](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/tools/hcsn/theta_edit_selection_20261229/SELECTION.lock.json)出发，校验源和锁文件 SHA-256，按固定种子重建日期和目标，用标量指数和 `math.fsum` 独立重算三个读出。与[上游预测](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/tools/hcsn/theta_edit_selection_20261229/RESULTS.local.json)逐点最大偏差为 1.12×10⁻¹⁵ 以内。基线、无正则和所选读出的 SSE 分别为 0.00705530、13.10393、2.08184×10⁻¹¹。

**本次额外写入了一个非负候选。** 旧候选末两项为负，负质量合计 1.5178261×10⁻⁸。将其归零，从仍为正的最快模式依次扣回同样质量。按零起始索引，147 项变为 3.85370738×10⁻¹⁰，148 至 150 项归零，其他不动。可复用的四项精确浮点差异见 [replay.json](replay.json)。这项事后修补未改变上游权重或重新搜索候选。

对记忆读出 $f(t)=\sum_i w_i e^{-r_i t}$，全部速率为正，修补后系数非负，因此对任意阶数 $k$ 与 $t\ge 0$，有 $(-1)^k f^{(k)}(t)\ge 0$。理想实数转移保留总质量，增加与扣除的贡献分别介于零和转移质量之间，故读出改变量的绝对值至多为转移质量。实测 FP64 下，最小改动速率 6.72732×10¹²，所有留出日期都大于 0.001，改动项指数已下溢为零。1,024 个留出预测逐个不变，两个锚点相对先验的最大漂移为零。此处复用已知留出，只验证代数和数值影响。极短时间的高阶导数可能明显变化，也未证明任意其他目标的拟合能力。

## 对下一版接口的约束

- [变参数再生](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b113f0b36fdbda4c40160148c7cba2dc5f9275e0/qualification/hcsn_currentstate/evidence/timevarying-20261119-2f215/README.md)将延迟、重置和触界信息绑定到发出时间。冷恢复误差约 1.5×10⁻¹³。应让 HIA 事件保存逻辑时钟与待释放记录，检查参数编辑后旧事件的释放顺序。[视网膜事件归属](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/38ee155960780da6aa647f156b6bee4b43d85e81/qualification/hcsn_retinal_strict_lag_20261127/README.md)把 0–2 毫秒改为 1–2 毫秒后，1,774 个候选中 422 个标签变化，需在比较前固定时间定义。
- [联合概率流](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3e8e0c934945244de9478d15e0fc1a9b7cca49ef/research/hcsn_audit_20261219/causal_population_completion_v1/CAUSAL_RESULTS_ZH.md)续算后通过 150 项有限检查，移除状态反馈时方向误差由约 4.84×10⁻¹² 增至 5.93×10⁻⁵。[立即复位](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3e8e0c934945244de9478d15e0fc1a9b7cca49ef/research/hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/TWO_REGIME_RESULTS_ZH.md)提示制度切换处的联合事件导数可能无定义。建议以完整概率流作小规模参考，以双状态实现作成本对照。
- [多微通道首达](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/18efe6a7f4c09f3bcb63ad47ab30ba416a83ce4f/qualification/hcsn_grouped_marks_20261127/microdomain_extension/INDEX.md)在部分写入比例 $g$ 时需要 $E[1-(1-g)^N]$。冻结视觉损失未显示稳定优势。[固定锚点协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8df68fd1b14e75b837d37576419e4697482298c/qualification/hcsn_sustained_20261128/rls_edit_raw/preservation_diagnostic/PRESERVATION_DIAGNOSTIC.md)的[事后保护实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8df68fd1b14e75b837d37576419e4697482298c/qualification/hcsn_sustained_20261128/rls_edit_raw/preservation_diagnostic/terminal.json)六阶段开发和保留同时过门的种子数为 0、3、3、0、1、2。编辑器要逐阶段记录旧任务保留、未保护输入和实际更新自由度。

## 复核

本次运行 `python replay.py --blob-dir DIR`，其中 DIR 存放以 Git blob ID 为文件名的 29 份原件。程序核验长度与 Git 对象哈希，再重算上述三组统计，未重新训练上游模型。所用依赖为 Python、NumPy 与 SciPy。持有全部历史对象时，可运行 `python replay.py --repo REPO` 同时核验树、父链和路径计数。当前环境通过 GitHub 接口读取树和原件，未在本地完整克隆执行后一模式。此前 compare 截断的路径差额只作历史观测记录。

