# 固定 main d60：belief28 保存实际与 HCSN 连续状态贡献审计

## 1. 结论与执行边界

本报告固定 `d60ed0bd0a0cae7556f98dfc98e2663a807f1939`，不追随后续 main。结论分为三层。

1. **belief28 的有限合成资格结果可以接纳为已保存实际。** 全部 205 件发布文件、128 件实际输出、43 件科学源码和 10 件运行运输源码已按原清单完整读取。独立脚本用保存的输入、输出核对精确联合概率方程、支持、归一化和 20 个拒绝条件，没有再次调用 `update`。原记录中的单次科学执行 exit 0、28 个调用、8 个正例和 20 个拒绝例与完整保存文件相符。自然输入的核校准、encoder 质量、状态充分性或 NDU 控制收益不在其证明范围。[B1–B5]
2. **leased-stem 的 typed-receipt 满分不证明连续状态改善了 ACT 决策。** 从完整 NPZ 原字独立解析出的 ACT 四行，在全部 68 个连续特征列上的 272 个系数均为精确零；最后三个列只读取精确 receipt、missingness 和常数。源码与原权重共同证明：通过有限性检查的执行中，当前 ACT scores 不依赖连续 hidden/theta 状态。独立两比特状态机在同一 480 例中也全对。连续计算仍发生，且能影响错误/资源行为；不外推为“连续状态对所有任务无用”。[H1–H3]
3. **另一条 parameter-flow 实验已有有限梯度与优化接线进展。** 两层、8 时步、18 个共享参数的保存梯度全部非零，两尺度有限差分记录达标，12 次接受更新使 synthetic teacher loss 下降。该模型、方程和目标不同，不能移作 leased-stem 的任务收益、全模态训练或完整 NDU 策略训练。[H4–H6]

本轮只执行了两个新写的标准库保存值验收脚本，以及文件/JSON/AST/ZIP/hash 元数据操作。无项目导入、模型前向、反向、ODE 积分、更新、优化、编译、H 请求或 Git 写入。没有重放任何旧 unknown，也没有修改来源。原工具返回、不利结果和本审计开发时的两次表示假设错误均保留。

## 2. 固定树与覆盖

| 项目 | 范围 |
|---|---|
| 旧 cutoff | `31c959d1f5e25e6bd8399aba1e321dad7fbd489d` |
| 新 cutoff | `d60ed0bd0a0cae7556f98dfc98e2663a807f1939` |
| 旧 root tree | `d491c409356cb2415a101dbc332213dec03540ce` |
| 新 root tree | `0973d045ab36f09b226b89fd05b1506711fb065c` |
| 完整直接树原件 | 105 个；97 个变化目录；展开队列为空 |
| 叶差异 | 415 件全部为新增，无修改、删除或类型替换 |
| 根级变化 | 仅 `research`、`tools`；其他 sibling（含 `codex-rs`、`.github`）identity 不变 |
| 完整取回正文 | 352 / 415 个新增叶、6,804,785 B，全部完整长度及 Git blob identity 相同 |
| 全文语义范围 | `SEMANTIC_READSET.json`；与完整取回、程序化保存关系核验分开 |
| 尚未取回正文 | 63 件，主要为其他 NDU 理论、joint-mass 源和自然数据元数据，逐路径登记 |

`provenance/TREE_READS.original.json` 保留根代理原始 ref/commit/direct-tree 封套；独立脚本重建 sibling 差分并逐项对照 `STRUCTURAL_DELTA.json`。这是全仓差分覆盖，不代表全仓旧 blob 全文重审。根代理原 `SEMANTIC_READSET.json` 保持原字；本审计阅读范围另列。[T1]

352 个正文保存于 `files/<仓库完整路径>`，Git 原响应保存于 `github_originals/`。两个 PDF 和两个 PNG 只做原字核验，未观看；不据图表扩大语义范围。HCSN 云报告涉及的七个旧依赖只有明确原 pin，本轮未取回全文，逐项列在保存核验结果中。因此不声称完成全部历史依赖的新审阅。

## 3. belief28：来源和实际生命周期

发布目录为 `research/ndu_portfolio_continuation_20261229/exact_finite_belief28_local_actual_v1`；科学目录为 `source_drafts_v1/exact_finite_belief_qualification_v2`。205 件 publication 与固定树一致；43 件 science 与相应 source 目录逐字相同，并绑定原来源 commit `f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc`。核心恢复范围和没有恢复的旧元数据由 `SCIENCE_SOURCE_REFERENCE_V1.json` 明示，不改成“完整旧包恢复”。[B1–B2]

实际树 128 件、1,756,440 B。外层完整 stdout 436 B、stderr 0 B，合计 1,756,876 B。科学子树 111 件、1,601,186 B。科学、delivery、publication 三层 manifest 的自排除规则分别核对，不重复计数。输入 seal、candidate-output seal、partial 流、terminal gate、全部每例文件与总 `QUALIFICATION.json` 已完整对接。[B3]

`host/EXEC_TOOL_STATUS_V1.json` 记录 session 33543、exit 0。保存链给出单次科学请求、无自动重试；metadata freezer 与科学角色分开。source-before/after、四个生成 metadata、模块文件及 origin 准入、运输源 identity 都有保存关系。本报告的进程退出事实来自原观察，**不是本轮重新探测历史进程**。[B4]

原环境为 CPython 3.12.16、单 CPU affinity `[0]`；每个受限进程 AS 256 MiB、FSIZE 2 MiB、CPU 60/65 s，内部 60 s、tree 90 s、外层 120 s。原源明确 `aggregate_cgroup_memory_verified=false`，本报告不以单进程 AS 帽替代整树内存资格。科学约 5.0116 s，不是训练吞吐基准。原 H 只读 dispatch 拒绝与新本地实际分别保留，不能据一次拒绝概括全部云平台不可用。

旧 source-only false/null 原字不回填；成功实际由新的实际文件给出。源码准入与已保存实际运行始终分开。

## 4. belief28：独立核算内容

输入是完整联合核 `K[a][x][x'][y]`，不是强制独立的 transition × observation。新验收不导入核心或作者 reference，以原精确分数检查：

`saved_mass[y] × saved_posterior[x'] = Σ_x saved_prior[x] × saved_K[a][x][x'][y]`。

同时核非负、原归一、prediction、观测支持、不可变 wire、来源 pin、条件标识与拒绝理由；共 147 条保存联合方程关系。没有重新构造模型核、候选最优值或调用 `update`。[B5]

| 正例 | 实际语义及独立核对 |
|---|---|
| P01、P02 | 常规精确条件更新和归一 |
| P03 | 相关联合核：posterior `3/4`；错误独立乘积为 `81/82`，不能替换 |
| P04 | 未观测，`PREDICTED_ONLY`，不假造 posterior |
| P05 | 零支持观测，`SUPPORT_MISMATCH`，不加 epsilon、不强行归一 |
| P06 | 稀有质量精确 `1/2^63`，无 float 下溢替代 |
| P07 | 外部可变容器修改后，已产生结果仍不可变；不是第二次 update |
| P08 | 8 hidden、8 actions、16 outcomes 注册上界及完整核 |

R01–R20 覆盖字段/action/outcome、非 Fraction、概率范围、归一、维度/容器、重复 outcome、位长、来源 SHA、未观测来源和 step。原完整输入、类型及错误码保持，布尔不冒充整数。预期拒绝不是候选失败，也没有删掉负例只报正例。

作者 qualification 为 5,463 项关系；本审计的 49,216 项还含读集、类型、hash、树、NPY 和分数结构，不能当成新科学样本数。原记录计数：8,270 coefficient checks、8,266 gcd、8,266 copies、9,629 additions、1,057 multiplications、145 divisions、120 normalization checks、28 support checks、58 serializations、58 hashes。它们是源码定义的 instrumentation，不是硬件指令、模型费用或时长预测。

该实际解决有限精确 Bayesian update 的实现资格，没有学习自然 joint kernel、读取媒体 encoder、证明 belief 对任务充分或完成 NDU 策略训练。“用精确算法处理未校准 kernel”仍可能给出不适当后验；算术正确与模型适用性分开。

## 5. leased-stem 的因果链

`leased_stem_20261230/model.py` 定义 32 维数值输入、28 维数值输出、两层 width 64。保存 NPZ 含 37,380 个 F32 参数和 30 个 F64 memory 参数。renewal boundary/ready 共 256 个数，加 theta-memory 60 个数，合计 316 个连续状态；精确 receipt/cursor 等另列。[H1]

第 0 输入维已被外部解释成成功 `+1`、失败 `−1` 或未收到 `0`。其余是合成 nuisance events；入口不是文本、图像、音频、视频 encoder。当前路径为：数值输入 → renewal/hidden 与 theta-memory → 附加最后非零 receipt、missingness、常数 → readout → ACT argmax。源码 feature 顺序为 `hidden[64]`、memory aggregate `[4]`、receipt、missingness、1；receipt 在 `x[0] != 0` 时直接更新，不从连续状态解码。[H1–H2]

独立 NPZ 解析只用 ZIP、NPY header 和 `struct`，未导入 NumPy/模型。结果：

| ACT 行 | 前 68 列连续权重 | receipt | missing | 常数 |
|---|---:|---:|---:|---:|
| retry / 20 | 全部精确 0 | −1 | 0 | 0 |
| done / 21 | 全部精确 0 | 1 | 0 | 0 |
| abstain / 22 | 全部精确 0 | 0 | 1/2 | 0 |
| unused / 23 | 全部精确 0 | 0 | 0 | −1 |

因此通过有限性检查的执行中，四 score 只依赖精确 register。连续路径仍执行并检查 `isfinite`；不能据零权重认为可删掉连续计算而不改变错误/资源行为。其他 24 个输出仍可能依赖连续特征，本报告没有证明其任务质量。

`task.py` 的 parent、threshold、exact 是明确作者构造与修改的模型，不是已证明泛化的神经训练。原实际表如下：[H3]

| 面板 | 例数 | parent | threshold | exact | 独立 FSM |
|---|---:|---:|---:|---:|---:|
| development | 60 | 51 | 60 | 60 | 60 |
| initial heldout | 120 | 63 | 110 | 120 | 120 |
| long delay | 60 | 20 | 24 | 60 | 60 |
| conflicting receipts | 60 | 26 | 54 | 60 | 60 |
| fresh confirmatory | 180 | 76 | 106 | 180 | 180 |

前四面板参与修订判断；fresh 使用同任务族新种子。最终 480/480 是保存的真实结果，但 register/FSM 已充分解释这一任务，不需假定连续状态优势。下一步应验证连续状态有可识别贡献的新限定任务，原正确结果继续作为回归保留。

## 6. owner、时间和 native 范围

`owner.py` 在本地 SQLite WAL/FULL 事务中保存 input/result/state，以相同 episode/index/input 去重并固定 lease。head-only 编辑与 core 编辑分开，后者用完整旧数值输入历史重建状态。这是数值 replay，不是重发外部工具副作用。split、rollback/revoke 有明确生效对象；整个数据库被外部回滚不在检测保证内，也没有外部授权或全局 owner 证明。[H1]

原 crash 记录支持 64 events、4 sessions 的 resume 等价观察。本次有完整 `continuous.json` 和比较摘要，另一份 resumed 大正文未重复发布。因此只能核已有 hash 相等记录，不声称重新核两个完整 crash-run 正文或再次制造崩溃。

HIA 实际范围是有限 affine exports 的 b/a/theta；exp、投影、readout、SQLite 仍在 Python/NumPy。没有全金融算子、整个模型或 ordinary Agentd 的统一 native qualification。本次未读取新的 slot/lease，原 formatting 失败保留。

clock 分开：内部 renewal 时间由自身通道生成；外部 elapsed 驱动 theta-memory/physical time。elapsed=0 仍可有内部 renewal。parameter-flow 的方程和时间又不同，不能直接写成统一 NDU utility clock 或 Merton 物理时间。

## 7. 已有的连续参数梯度路线

`parameter_flow_20261230/model.py` 使用已有 HX kernel 的 `[b*, E, F, G, debt]` 与参数/asset Jacobian。范围为正 continuation、固定 reference assets、stopping-margin 守卫；F 的 finite-horizon hitting probability 被用为注册 neural intensity，并非金融瞬时 hazard。其流使用 `3(1−c)+9p`，leased-stem 使用 `3c+9p`，不能偷换。[H4]

两层每层 9 个共享参数，8 时步 tape 连接参数、前状态、当前下层输出和输入，reverse 累计实际多次使用。目标为 synthetic teacher 的 upper-state weighted MSE。保存数据如下：[H5]

- 18 个 analytic gradient 全部非零；两个缩放步长 `2e−4`、`5e−5` 的最大相对差约 `2.0646e−8`、`3.1235e−9`。
- 12 次接受更新、13 个 loss，`2.6595056193568352e−5 → 3.243873985933599e−7`，逐次下降。
- frozen-boundary 负对照保留，相对 L2 梯度差约 `0.8556888351`；固定特征偏导不能替代完整金融参数导数。
- 本地与第一批 Colab 中 `model.py`/`verify.py` pin 相同；本轮核保存关系，未重新计算梯度或有限差分。

feature/time gauge 消除明确等价方向，有限面板给出剩余坐标局部可辨识进展，不自动成为全域识别、自然任务收益或所有状态稳定性。七个旧 HX/基础依赖本轮未全文取回，不声称重审全部历史闭包。

`phase_network_20261230/model.py`、`qualify.py` 有双 cell 连续耦合、四状态、DOP853 与 variational columns 源实现；固定差分没有对应 actual 结果，仍 source-only。另一 `phase_feedback` 的六个数值 cycle 保存结果不能移作 phase-network 训练实际。

## 8. 云原件范围与不利结果

第一批完整 `hcsn_cloud_results.json` 与 receipt artifact SHA 相同。第二批 `NEW_MODULES_CLOUD_RESULTS.json` 保留五个完整 UTF-8 原结果、每份 SHA、解析对象、stdout/stderr、return code。新脚本逐项核 hash、严格解析对象、source manifest、现成源、完整 stdout 288 B、布尔检查和 receipt 关系。[H6]

五项为 parameter gauge、feature gauge、phase feedback、drift guard、paired guard。第二批明确 in-process `runpy`，不是五个独立 child。公开 receipt 记录 Colab CPU、COLLECTED、release confirmed，但私有账户/连接原封套省略。**本轮接纳已公开 artifact 与 receipt 的一致性，不是重新向 provider 独立资格化 allocation/release/归属。** runtime 不合并：leased local 为 Python 3.12.16/NumPy 2.3.5，第二云为 Python 3.13.18/NumPy 2.4.6/SciPy 1.16.3。

| 不利原件 | 含义 |
|---|---|
| `hx_independent_reference_v1_failed.json` | `acceptance=false` 原字保留，修正版不抹掉原失败 |
| replayed edit 的 102 个 out-of-fit rows | 最大漂移 `0.05762412121937036`，保护样本拟合不等于全域保持 |
| 大 readout 放大小 rate edit | 漂移 `0.1977643183145119` 超 `0.001` 预算；参数小改不保证输出小改 |
| paired guard | 原 candidate 102 行全 fallback，release drift 0 来自旧模型，`model_activated=false`；不是修好了 candidate |
| adjacent F64 states | 相差一个 F64 word 的状态保持不动，排除实现严格收缩；不反驳实数理想定理 |
| core edit | 连续状态差 0，而 readout 差 `0.014513150063803939`；状态邻近不足以界定新读出 |

这些原件均完整保留并有保存关系核验。[H6–H8] 新报告亦重述早期自然 byte NLL 不及所列基线等限制。本轮未取回其完整旧训练原件，只保留上游报告范围，不增加“本次独立重跑”声称。

## 9. 与原 NDU / encoder / portfolio 目标的距离

415 新叶不修改已有 Rust/Agentd、`.github` 或旧 core。新增研究模块和有限实际，不能据此称 ordinary Agentd 已默认加载 HCSN，亦不能把 standalone owner 事务代替业务 owner 的 source/lease/ACK 全链。canonical 源恢复和私有 profile 的旧审核保持独立，没有新原件不得自动推进 actual。[T1]

当前所读增量尚无实际贯通证据：自然 encoder → 合法联合 kernel/观测 → 精确 belief → 任务充分的当前控制状态 → 时钟/费用一致的 G+ Bellman/actor → portfolio/真实输出 → owner/native。belief28 是其中可靠的算术部件，不替代其他语义。这里不据“本增量未见”断言全 main 历史绝无其他媒体路径；后续最短真实接入点的定向核查另立精确读集。

risk-distorted law 用于 valuation 时不能替换 nominal observation sampler。HCSN 金融通道、neural time、NDU h/β/discount 必须显式绑定；不同算子/时钟的成功结果不能拼成统一全模态训练。

## 10. 可实现的下一步

`NEXT_FINITE_PROTOCOL_ZH.md` 给出一个新有限因果资格：保留 typed-receipt 为原回归；另注册最终 receipt、当前输入和常数相同，而目标取决于连续历史的任务，固定 seed，分离训练/留出，限制 target-free 输入。比较完整连续状态、预先定义的 state ablation、fact-only 与简单连续滤波基线。保存所有输入/状态/score/目标来源和未接受候选，费用覆盖各路线实际工作。该方案没有在本次执行。

不能以 ACT 满分作为继续扩大模型的因果依据；也不能因一个 ACT 读出的零权重而否认 parameter-flow 已接通的梯度。所缺新证据是相同当前可见事实下，连续历史状态能改善已注册任务值，并与初始 NDU 和真实费用按同一目标比较。

## 11. 独立核验与开发历史

| 新核验 | 输出 SHA256 | 范围 |
|---|---|---|
| `SAVED_CHECK_RESULT.json` | `339a81b3ec8d044fa344071b5fb2a119d63e649de39e6663a3aeddc16c126d07` | 49,216 项、315 个输入；belief 全实际、精确保存方程、NPZ、结构树 |
| `HCSN_PUBLISHED_CHECK_RESULT.json` | `07b2a0ddbdea0f3e4aa6d793cf1f1b5e8cd5b562871a2a28cbca2c4986a51524` | 2,083 项、353 个输入；352 新叶 pin、云原结果 join、梯度/不利结果记录 |

第二脚本首次 exit 0。第一脚本开发中两次拒绝来自本审计对原格式的错误假设：先把 tree 完整路径集合当成 basename 有序列表；再把两个合法 before/after wrapper 当成同一 schema。旧脚本及完整返回均保留；按原准确 schema 修订后成功，没有改变候选文件、科学关系或原门。详见 `CHECKER_DEVELOPMENT_ZH.md`。

manifest 绑定全部读集、Git 返回、脚本、输出、报告和历史。交付中的 Git blob identity 若出现，均为本地计算，本审计没有上传 blob 或更新 ref。

## 12. 证据索引

下面为 `files/` 内路径；bytes/SHA256/Git SHA 见 `SEMANTIC_READSET.json` 和 `READSET_MANIFEST.json`。T1 相对本包根。简写 `P` 指 `research/ndu_portfolio_continuation_20261229/exact_finite_belief28_local_actual_v1`，`S` 指同 continuation 下 `source_drafts_v1/exact_finite_belief_qualification_v2`，`H` 指 `tools/hcsn/leased_stem_20261230`。

| 标识 | 原件 |
|---|---|
| T1 | `provenance/STRUCTURAL_DELTA.json`、`provenance/TREE_READS.original.json` |
| B1 | P/README、PUBLICATION_MANIFEST |
| B2 | P/SCIENCE_SOURCE_REFERENCE；S 完整 43 件 |
| B3 | P/actual 完整 128 件，包括 manifests、seals、28 cases、source snapshots |
| B4 | P/host/EXEC_TOOL_STATUS、完整 stdout/stderr；LOCAL_OUTER_RECEIPT、RUN_RECEIPT、SUPERVISOR_RECEIPT |
| B5 | S 中 contract、exact_update、qb_cases/reference/checks/run/wire/limits/admission/io 的 Python 全文 |
| H1 | H/README、model.py、owner.py、MATHEMATICS、SOURCE_DEPENDENCIES |
| H2 | H/task.py、完整 NPZ 参数 |
| H3 | H/qualify.py、JOINT_RESULTS、CRASH_COMPARISON、artifact_consumer、PROFILE_REVIEW |
| H4 | `tools/hcsn/parameter_flow_20261230` 的 model、verify、README、INDEPENDENT_REVIEW |
| H5 | 同目录 results；parameter_gauge/feature_gauge 的相应源与结果 |
| H6 | `research/hcsn_free_boundary_audit_20261230` 的 README、MODEL_AUDIT、AUDIT_SCOPE、两批 cloud receipt/results、source manifest、完整 stdout |
| H7 | `tools/hcsn/replayed_feature_edit_20261230` 的 QUALIFICATION、GUARD_QUALIFICATION、PAIRED_GUARD_QUALIFICATION |
| H8 | H/CORE_EDIT_EXECUTION、CORE_EDIT_BOUNDS、NATIVE_F64_WITNESS、NETWORK_STABILITY_CHECK |

最终资格：belief28 保存实际与注册精确关系通过；HCSN 已发布 artifact 和当前 ACT 因果路径已核；完整自然输入到 NDU/owner/native 的模型训练资格未由这些原件闭合。
