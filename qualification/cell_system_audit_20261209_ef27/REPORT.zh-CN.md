# Hepta cell system 全仓结构审计、RSI 判断与后续开发

最新增量见 [原生接线、训练资格与尚待确认的任务收益](followup-native-20261209/PROGRESS_TRAINING_QUALIFIED.zh-CN.md)：PRED1 原 12 模型通过 36,452 项冻结训练核验，原取件失败保留，任务确认尚未执行；历史输入、规范续跑、ledger 和动态作用域已有具体原生结果。另见[局部信用精确分析](followup-local-credit-20261209/ANALYSIS.zh-CN.md)、[最新神经科学机制](followup-local-credit-20261209/LATEST_MECHANISM_DECISIONS.zh-CN.md)及[十二月 RSI 研究](followup-rsi-december-20261209/RESEARCH_UPDATE.zh-CN.md)。

前一增量见 [局部容量、动态观测与真实学习数据流](followup-capacity-20261209/RESULT.zh-CN.md)：D4 联合分化臂在固定构造上通过八维历史与复合读出数值判据；原 CD 的单时刻四维读出与连续时刻八维内部观测已严格区分。任务收益与原生闭环仍在验证。

上一次增量见 [持续审计更新](followup-20261209/RESULT.zh-CN.md)：CD=0 原核状态分化、ec884 owner 提交能力的版本修正、三项新发布修复与全 Agentd 包的三项真实失败。下文保留 13:37 UTC 的原快照，不能将其未完成状态当作后续最终状态。

日期：2026-12-09（America/New_York）；本次发布快照整理于 08:37 EST（13:37 UTC）。本报告属于 `ef27` 连续工作记录。事实截止到列明的不可变 Git 版本及本目录保存的实际执行；后续分支变化不自动包含在结论中。

## 1. 主要判断

**Hepta 有条件发展为以有状态 cell 为基本执行单位的可学习系统。当前代码已超过仅有概念图的阶段，但尚无证据证明其达成跨任务、持续有净收益的递归自我改进，也没有证明全面超过现有 agent 方法。** 实际的参数学习、跨代消费、冷恢复和工具操作都已存在；严格对照中的相等和失败同样必须保留。

建议作为本轮最小可执行起点的设计是：一个共同的 Cell 合同，两类可训练计算模板，保留七个功能职责，再按数据决定共享参数组与运行实例数。这是待实验修正的工程假说，不是生物学或统计意义的最优数量。七个职责不要求七个大模型、七个优化器或七个操作系统进程。框架需要重整实际数据流、状态继承、信用分配和运行装配；现有 AppServer、单一事实写入者、效应控制、持久日志、撤回与独立评价仍有价值。

本轮没有用每小时续研任务代替工作。计算、证明和核验按实际产物记账；短实验没有被延长以满足时长，等待计算也不等于研究进展。只有真实发生的持续工作时间才能记入用户要求的 20 小时，不能把它写成已经完成的承诺。

## 2. 审计范围和版本边界

| 版本 | Commit | 已清点 tracked files | 用途 |
|---|---|---:|---|
| 开始时 main | `494689d10dde0883f9140b9ed6c42f1c97833fac` | 11,575 | 原框架和完整模块地图基线 |
| 本轮推进后的 main | `7b19b2269f57776d464d0f5364dd601a2765ba2b` | 11,653 | 最新主线；增加校准 router 的原始失败研究归档 |
| Python/owner 集成树 | `3ade4c445f1994baae54ef4988320e32a5e3a98a` | 14,293 | 已包含依赖及数值修复的正确组合基底 |
| 043f 研究报告树 | `8c728bf784c878dd2e7fea5cd66fe2508d843331` | 14,264 | 最新研究解释和部分实现；不能当作全部成果已合入 |
| ca1a checkpoint 9 | `9994424c0ce73c07d70d6733930e86e60acbf222` | 20,937 | 另一条独立研究线；以 CHECKPOINT-9 覆盖早期状态 |

主线新增提交于 05:05:56 EST 合入。相对 `494…`，78 个新增文件及一个 allowlist 文件修改，共 79 个路径变化，只涉及研究归档与 blob allowlist，产品源码、模块目录、AGENTS 和本轮 CellSplit 四个源文件没有改变。本轮代码修复已核对到 `7b19…`。

全量路径和 Git 对象清点见 [audit_scope_ef27.json](audit_scope_ef27.json)。全部 40 个正式模块、owner、实际源调用和剩余问题见 [模块地图](module_audit_ef27.md)，其 [读取清单](module_audit_ef27_reads.json) 区分完整章节、根声明、调用上下文和研究增量。七类 cell 的具体源码及原始结果见 [七类审计](seven_cells_audit_ef27.md) 和 [对应读取清单](seven_cells_read_manifest_ef27.json)。

这里的“全量”是全树清点、40 模块逐项跟踪及七职责具体执行链审计。**它不是对 7,579 个历史分支的每一行代码都完成人工语义证明，也不是所有外部服务、所有平台和所有被忽略测试都重新执行。** 49 个顶层 `hepta-*` Cargo 包、40 个正式职责模块和七个研究角色是三种不同计数；文件数、文档通过、production flag 和测试数不能换算成一个系统完成百分比。

重要版本纠正：`3ade…` 的整个 `scripts` tree 与数值修复 `60f4d38498221be8083edd5e7ab19b8c7fcc8de8` 精确一致（tree `a1bb962c15cae305b5e992d44c9e55e6be657d1f`），已经有 PRED-1 依赖和 21 例 gate。早先把 `8c/999` 的依赖缺失推断到 `3ade` 是错误归纳，已经纠正。此次集成恢复的是仍有效的历史 population 契约测试，不重复申报已有 #8195/#8202。

### 全量 Rust 记录的身份校正

| 实际输入 | 执行结果 | 可以得出的结论 |
|---|---|---|
| 历史干净 main `494…` | 3,577 执行；3,572 pass、5 fail、28 skip | 历史主线的真实失败记录，不能用另一分支的数量替换。 |
| 历史源码组合 `31932cc…` | 4,070 执行；4,056 pass、13 fail、1 timeout、31 skip | 原始 JUnit 已复核；该树是 `3ade…` 加 59 源码/策略覆盖和九份资格子树。 |
| 043f 更新摘要 | 声称 4,064 pass、6 fail | 尚未定位该轮原始日志、JUnit 和完整输入，不能当成已独立核验。 |
| 本轮 `7b19…` + 身份/overflow V2 | **3,582 执行；3,574 pass、8 fail、28 skip** | 本轮实际覆盖 49 个 Hepta Cargo 包。八个失败保留，正在按根因修复；不是整个上游 Codex workspace，也没有重跑所有 ignored 外部服务测试。 |

本轮原始 JUnit SHA256 为 `53aacb273a7c6574f9ae57b31dc009596be163b80e4cd5e871c8460cf88cda66`。其 8 项失败中，Agentd 三项、Supervisor daemon 一项及 paired 两项明确报 OS 122 配额错误；infer-worker-host 一项缺少同版本 CLI executable；matrixd 一项为存储初始化的 `Unavailable`，该枚举不足以唯一识别失败 syscall。历史来源及 4,070 项原始 XML 的只读核验见 [HISTORY_RECONCILIATION.md](HISTORY_RECONCILIATION.md)。

十文件 fixture 候选沿用已有八文件修复，只新补 matrixd 与 Supervisor daemon 的可配置短 socket 根。保留原断言、真实进程及 Nextest 60 秒门，实际定向运行 9 项得到 **5 pass、4 fail**：两处新增短根检查及三个 paired-process 检查通过，余下四项全为缺失 `codex` executable。三个 Agentd 项越过原配额失败后才暴露该缺失，不能把它们写成已通过。同源 CLI 虽已构建成功，后续检查确认构建目录中的文件消失；已审 wrapper/fixture 源码没有定位实际删除者。

随后重新构建同源 CLI，得到相同 SHA256 `350f09fdb6bc74995e558751ea09debc198d98f32d79352055a7a82c8431bc02`，固定为 Cargo target 之外的只读文件，使用已有显式可执行路径入口。首轮固定路径尝试在 1,350 秒编译预算后结束，Runtime 为 `effect_unknown`；完整 Cargo stderr 没有 Nextest 开始或断言结果，不能计为四项测试失败或通过。独立进程核对确认该尝试已无活跃后代后，复用原编译缓存、原 CLI 和原命令继续实际验证；没有再构建 CLI、替换业务进程或降低 Nextest 检查。该续行已实际完成，四项全部通过、无 skip；新 JUnit 的时间、UUID、四个精确测试名及 hash 均绑定本次运行。实际 Nextest 窗口 8.616 秒，含编译 wall 1338.16524 秒、回收子进程 CPU 1679.809297 秒。加上前轮五项，九项定向检查均已有真实通过记录；它们不是一次新的完整 49 包全量通过。限定 lint 与最终格式化第一次启动响应丢失，已按官方协议封住旧身份；其历史仍 unknown。随后确认没有该工作树活跃编译进程、没有旧格式化产物且源码不变，再以新身份启动，尚无终态结果。

原生续验的可点读原件为 [v3 result](native/fixture-native-pinned-resume.result.json)、[本次 JUnit](native/fixture-native-pinned-resume.junit.xml)、[十文件身份](native/fixture-SOURCE_PROVENANCE.json) 和 [完整格式化前归档](native/native-fixture-pre-format-evidence.tar.gz)。该 tar 为 104,435 B、SHA256 `32c47500c454612bd7d760db49bb257b616a6ebfacf069dc589b555647c76330`，保留 25 个原文件，包含前轮 5/9 结果、固定 CLI 构建、首轮编译以及 v3 续行。前次 Runtime unknown 的诊断见 [原诊断](native/NATIVE-PINNED-1350-DIAGNOSIS.zh-CN.md)及[全部诊断原件](native/native-pinned-timeout-diagnosis.tar.gz)。

## 3. 现在的系统到底具有什么

主线及研究分支已有真实的共享编码特征、数值时序核、BPTT/Adam、小型读出学习、Memory/CurrentCut、工具效应与结果回读、跨代参数身份、持久化恢复和显式接入的 daemon caller。把这些全部说成只有文档，会漏掉实际实现。

同时，若干关键进展位于不同研究分支。某个模块有实现、有一个成功 fixture、有受控宿主调用、有普通产品入口、在独立任务上净收益为正，是五件不同的事。报告分支引用了一个 PR，不表示报告分支的 Git tree 已包含该 PR；精确类型检查、摘要一致和日志完整也不直接证明认知能力。

当前七角色为 PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN。Python population 实际采用下列分工：

| 模板 | 准入角色 | 当前准入内核 | 重要边界 |
|---|---|---|---|
| `shared_semantic` | PERC / MEM / VERIFY | `shared_head` | 共享特征与私有头；不等于独立生成模型 |
| `stateful_temporal` | PRED / CTRL / ACT | GRU / diag_ssm | 明确的 episode/cursor/weights 状态与真实候选更新 |
| `deterministic` | 全部七角色 | retrieval / rule_verifier / numerical / tool_wrapper | 明确的检索、数值和工具执行能力 |

CfC 有真实实现，尚未进入这个 population registry；HCSN 同样未准入。当前 pilot 的 7–128 实例、默认最多两个可塑 logical cells、可配置为 0–3 的可塑实例上限是运行准入规则，不限制并行研究任务数量。EVAL 保持独立评价职责，不需要被命名为第八个可训练细胞。

### 七类逐项判断

| 职责 | 已有实物及经核对的结果 | 下一项应研究或开发的内容 |
|---|---|---|
| **PERC** | 冻结 encoder、共享批次/特征、私有头、真实 Qwen 前向和完整 1024D 来源链。ca1a 126 项确认中 learned 99/126、等信息 ordinary 103/126。 | 作者、对象和未来模块隔离；固定 encoder/信息比较共享、私有、部分共享和正则读出。先确定表示是否丢失必要区分信息，再增加模型容量。 |
| **MEM** | 精确检索、参数记忆、Q12 原生推理与冷恢复。64→6 单元剪枝有有限整数域等价结果，但完整 48 任务 CPU 只省约 0.61%，资格成本未回本。 | 真实查询频率、构建/失效/撤回成本；literal、检索、摘要和参数记忆同预算比较；A→B→A 保留及来源撤回。重建过去不能记作预测未来。 |
| **PRED** | GRU/diag-SSM/CfC 的实际数值学习、状态和优化器保存。最新 anchored HMM 的 256 Adam 步只更新固定 diag 特征的三个读出系数；相对 EWMA 平均差约 0.00031836 nats，四组 3 胜 1 负，分类错误率全为 0.3125。 | 引入新的行动干预和迟延结果，比较概率预测和控制价值；同信息滤波/EWMA/GRU 强基线。不能从一个合成族的微小读出差异推断长期世界模型。 |
| **CTRL** | 真实 sparse tick、候选选择、abstain 与固定 14D 两候选适配。country 普通区间控制器只追加 12 次必要查询，确认由 18/24 达到 24/24。 | 可观察反馈驱动的预算分配；把已购信息、价格、不确定度送入 typed controller；对照 planner/bandit/VOI。旧 policy 的 imitation teacher 不替代外部终态。 |
| **ACT** | 工具 capability、意图预留、pending、防重复、结果提交；研究中有冷加载和两个 worker 交接。 | 真实工具结果必须进入下一次状态和学习；检查部分效应、取消后迟到结果、重启、撤回及重复派送。只读 worker 的 stage 提案不能算已执行写入。 |
| **VERIFY** | 规则 verifier、小型风险头、独立 compiler/test/readback；真实可选检查会随风险/价格变化。 | 固定 mandatory checker，识别额外检查本身的净价值，评估错接受、错拒绝和选择后的校准。mandatory checker 的收益不能全部归给 learned selector。 |
| **LEARN** | 隔离候选、资格 callback、version/epoch、证据消费、真实 self-use 和冷采用。ca1a 479 后继提交的 60 时间块为 29 胜 31 负，单侧 p=0.650558；043f 强迫三代损失更差，独立早停选择零步。 | 共同初始 solver、同历史和预算，祖先/后代改进器互换，在新的独立任务族比较后续适应效率；计入所有失败、搜索、确认和恢复费用。 |

上述结果属于各自固定版本；不同研究线的样本数、测试数和成功机制不能相加成一个已经完成的系统。

## 4. “真正 RSI”必须对应什么可检验命题

设 `I_j` 是第 j 代改进器，`M0` 是共同初始 solver，`T=(D_support,D_query)` 是未见任务，B 是完整资源预算。改进器只能按冻结协议使用 support 及已付费的过去反馈，J 在未参与候选选择的 query 上评价。所需比较是：

\[
\Delta_{meta}=\mathbb E_T\left[J_{D_{query}}(I_{j+1}(M_0,D_{support};B))-J_{D_{query}}(I_j(M_0,D_{support};B))\right].
\]

还必须与同信息、同工具、同预算的普通改进器比较。若后代只继承了更好的 solver、见过更多标签或多花搜索预算，测到的不是改进器本身变强。多代采用证明了递归链确实发生，不能独自证明链带来正收益。

完整费用至少包含候选生成、被淘汰尝试、teacher/encoder、查询、评价、通信、cold start、恢复及上线后的运行费用。CPU、GPU、时间、错误风险和货币不能无权重直接相加；应预先固定效用权重，同时保留原始多维账单。外层开发费的摊销部署数也需预先声明，不能看到不回本后任意延长假想使用寿命。

### 不能从 cell 命名推出表达能力的严格超越

对任何有穷的可计算 cell 图，在不额外限制模拟资源的条件下，普通可编程 agent 都能保存相同状态、调用同一函数、复用同一随机数并按同一事件顺序调度。按事件数归纳，可构造相同的逻辑输入输出轨迹；这不保证相同物理延迟、并行度或费用。因此 cell 分解本身不构成“所有普通 agent 都无法实现”的计算能力定理。

有意义的优势可以来自更好的学习归纳偏置、稀疏执行、共享计算、持续状态、较小通信成本或更强恢复能力。必须明确任务分布、可见信息、资源限制和对照实现，才能检验这些优势。DGM 的代码自修改与候选档案、Nested Learning 的多层优化说明值得研究的机制，并不证明任意系统都有持续递归收益。[DGM, ICLR 2026](https://openreview.net/pdf?id=pUpzQZTvGY)；[Nested Learning, NeurIPS 2025](https://proceedings.neurips.cc/paper_files/paper/2025/hash/4309616aaed8e848009bc4a7ef73b493-Abstract-Conference.html)。

### 可以证明的采用错误控制，及其限制

若每代候选在冻结后才抽取独立新任务，配对净效用差归一到 [-1,1]，固定该代样本数 n_k，令

\[
\alpha_k=\frac{6\alpha}{\pi^2(k+1)^2},\qquad
L_k=\bar D_k-\sqrt{\frac{2\log(1/\alpha_k)}{n_k}}.
\]

这里每个 k 对应一个已经冻结的候选检验；同轮并发筛多个候选也须逐候选分配 alpha，不能让整代所有候选共用一次额度。条件 Hoeffding 界与 union bound 给出：仅当 `L_k > epsilon` 时采用，在这些假设下，全部采用中出现真实平均改善不超过 epsilon 的概率不超过 alpha。候选可以依赖过去，当前测试却不能被选择过程看见；样本量若按当前结果自适应停止，需要另用有效的序贯界。复用已消耗 final pool 不满足独立性。

这控制错误采用，不保证一定找到更好候选。只有在同一固定任务分布、效用、预算标尺下比较连续采用者，才可把逐次改善望远镜累加；在这些条件下，若效用有界且每次要求固定正改善 epsilon，能够累积的此类改善次数有上限。不能拿这个有限实验定理证明无限、无条件的 RSI。

## 5. 干细胞和分化数量

应把“干细胞”落实为共同的状态、学习、输入输出和生命周期合同，再选计算实现。最低合同包括：lineage/family/role、typed input/output、state/weights/optimizer/learning-rule 版本、事件 cursor 与时间、来源/撤回、预算、checkpoint、变更与恢复策略。learned 组件可以提出候选；效应权限和独立 final-use 权力继续由现有 owner 持有。

一种有用的抽象为

\[
(s_{t+1},y_t,e_t)=F_{\theta,\ell}(s_t,x_t,u_t,\Delta t),
\]

其中 e_t 表示明确定义的局部学习信息，不能默认它就是完整、无偏的长期信用。repo 已有逐参数 eligibility/modulator 一类表达；真正需要核验的是它们由哪些独立观测产生、如何绑定参数代际、是否实际改变后继行为。

初期保留两个可训练模板是合理的：共享语义表示加小型私有读出，以及有状态历史编码器加 action-conditioned 预测 head。当前时序核的历史动作需要调用者显式放入 observation x，候选动作进入 head；不能假设 recurrent transition 已自动接入真实行动反馈。GRU/diag-SSM 是可复核基线；CfC 等只有在不规则时间、保留、预测或控制任务中提供可重复净收益后再成为准入选项。确定性检索、数值、规则和工具组件继续参与计算图。

细胞数至少应拆成四个量：功能职责 K、计算模板 F、共享参数组 G、运行实例 N。当前可取 K=7、F=2，加确定性组件；G 和 N 由任务、干扰、成本和恢复边界决定。现有六视图、203 种分组实验的最优组数随样本量和成本改变，不能据此宣布所有任务的“最优细胞数”是三或七。

新增分化的候选理由包括重复出现的负迁移、不同时间尺度、必要的独立状态或权限边界，以及容量受限。梯度冲突只能提出 split 假说，仍需同容量/同信息对照、旧能力保留和完整成本确认。merge/prune 同理：局部 kernel 更快而整体不回本时，不能凭局部加速采用。

## 6. 最新神经科学应如何改变工程决策

下表的“工程推论”是从论文中抽取可检验机制，不是论文已经证明 Hepta 的效果。

| 主要研究 | 与本项目相关的事实 | 工程推论与可反驳试验 |
|---|---|---|
| [Schlegel 等，Nature 2024](https://www.nature.com/articles/s41586-024-07686-5) | 果蝇全脑分类报告 8,453 个终末 cell types，其分类依据包含形态与连接。 | 生物类型数不是软件职责数。保留七个功能角色，把可识别的动态/共享机制作为新增类型依据。 |
| [Pospisil 等，Nature 2024](https://www.nature.com/articles/s41586-024-07982-0) | connectome 给路径，因果作用强度还需扰动与统计识别；其方法在模拟中验证。 | 对 cell/边做随机消融、置换、切断回馈等干预，区分真实贡献与同时被上游驱动的相关性。不能只看连线图。 |
| [MICrONS，Nature 2025](https://www.nature.com/articles/s41586-025-08790-w) | 将功能测量与多脑区微观连接数据对齐。 | 结构、运行活动、终局效用要共用可追踪身份；只对齐摘要不足以说明边有功能作用。 |
| [Distributed control circuits，Nature 2026](https://www.nature.com/articles/s41586-026-10735-w) | 统一 brain-and-cord 的 EM 连接及影响模型，为局部感知效应反馈、跨区域协调和学习/导航监督提供结构与模型证据；并非对所有回路的因果干预验证。 | 让 ACT/CTRL 有低延迟局部反馈，昂贵规划作为较慢监督。比较反应延迟、失败恢复和跨任务协调，而非每 tick 都调用中心 LLM。 |
| [Vectorized instructive signals，Nature 2026](https://www.nature.com/articles/s41586-026-10190-7) | 树突中观察到具有细胞差异的有符号教学信息，干预会影响学习。 | 分开前向信号、局部 eligibility、反馈教学与全局调制；检验可识别信用。不能据此宣布已经实现全局精确 BP。 |
| [Multi-timescale RL，Nature 2025](https://www.nature.com/articles/s41586-025-08929-9) | 多巴胺奖励预测误差呈现不同的时间折扣尺度，个体神经元的尺度在两项任务间相关；这不同于优化器或结构更新频率。 | 先比较多折扣/多预测 horizon 的价值头与同预算单尺度基线；分别参数化和消融价值折扣、state 衰减、eligibility 长度、学习率与结构更新频率。 |
| [Loss of plasticity，Nature 2024](https://www.nature.com/articles/s41586-024-07711-7) | 持续学习可失去可塑性；其 continual backprop 使用低使用单元更新来改善特定实验。 | 同时测保留与重新学习速度；受控单元更新应与 replay/正则和同容量基线比较，不能无条件重置生产状态。 |
| [Presynaptic homeostasis，Nature 2026-10-28](https://www.nature.com/articles/s41586-026-11201-3) | 发现与活动相关的突触前稳态机制，能够抑制过强释放。 | 研究活动、权重/状态幅度、可塑性与资源占用的反馈约束。工程采用应由稳定性和任务实验决定，不需要模拟该生化分子。 |

## 7. 框架如何重整

保留现有执行主干：Codex AppServer 的 session/tool spine、Agentd 组合、authority/authbus、唯一事实 owner、effect outbox/dedupe/reconcile、持久 store、撤回和独立评价。地图逐模块记录已接通 caller 与仍未接通处；`compact.engine`、Bao 的选定业务 consumer 等尚有集成缺口。不能根据过时 TECH 段落或 false flag 把这些执行基础全部推倒重写。

重点重整四条实际路径：

1. **计算数据流。** 将真实 observation/representation、Cell state、预测和 chosen action 接在同一普通执行入口；避免 digest 代替内容、先写好的评估字段代替实际预测、丢掉 sparse tick 的 checkpoint。
2. **学习数据流。** 原始终态、付费信息与选择前状态进入 ledger，按版本连接参数/eligibility。已有 policy 的选择可以用于 imitation，但外部成功、失败、超时和取消必须独立标记。
3. **状态继承。** weights、hidden、optimizer、eligibility、cache 与路由版本分别声明兼容规则；新 run、旧 run、replay、reset、readout-only rebind 和结构变更不能混成一个“更新成功”。
4. **部署装配。** 逻辑 cell 共享 encoder/权重池，按同类内核批量执行；效应与持久化跨 owner 边界，高频数值 tick 不必逐 cell RPC。测完整路径的通信、复制、冷启动和尾延迟。

```mermaid
flowchart TD
  Input["Observation 与来源"] --> Features["共享表示和缓存"]
  Features --> Graph["Typed Cell 图与局部反馈"]
  Graph --> Effects["既有工具与效应 owner"]
  Effects --> Outcome["独立终态及完整费用"]
  Outcome --> Ledger["版本化 ledger 和信用"]
  Ledger --> Learn["隔离学习与结构候选"]
  Learn --> Eval["独立评价与采用 owner"]
  Eval --> Graph
  Graph --> Ledger
```

模块责任可以落到已有工程边界：`runtime.agentd` 负责普通执行装配，`neuron.runtime/control.runtime` 负责 typed Cell 状态与数据流，`inference.worker` 负责共享 encoder 和批量数值执行，并复用既有 memory、ledger、effect 和 final-use owner。这里要求改变的是运行关系和状态语义。任何进入普通使用的组合仍须具备实际组装入口、故障/撤回实验和任务净价值；图中有节点本身不算实现。

## 8. 本轮新证据与实际修复

### 8.1 CellSplit 两项真实缺陷

在最新主线的原始源码上，两项新 red tests 实际失败：保留 journal 可以被另一个 plan/handoff 解释；generation 的 saturating_add 允许 `u64::MAX → u64::MAX` 自迁移。修复引入 Journal V2 的完整、有顺序 plan digest 和独立 handoff digest，在重开及每次 CAS 核对；使用 checked_add 保留最后合法 successor。

身份/overflow V2 候选（补丁 SHA256 `bb94ff5fd85794c40848e0c8b2fccf7879597fa1f99cc3ec9049ec8729921e69`）实际执行 `just test --locked -p codex-hepta-runtime --retries 0 --test-threads 2`，31/31 通过。前两次准备失败分别为 nextest 不在 PATH、runner 对 unified diff 头部的错误比较，均发生在真正断言前，已保留，不能算 red 复现。实际 red 为两项断言均失败，green 为该候选整个包 31 项通过。

兼容性：V1 journal 缺少可信的历史 plan 身份，不能凭重启调用者参数透明升级；拒绝时保留原字节，恢复需独立建立原状态及新 generation。临时 snapshot 仍为 V1。摘要一致不等于抵抗拥有任意存储写权限的攻击者。

### 8.1.1 目录持久性与最终组合的独立验证

另一个实际缺口是 rename 后未完成目录同步就确认持久化。修复在 Unix 上明确区分：首次创建及重新打开同步完整祖先链；已建立祖先持久化不变量的 live owner 后继替换同步直接父目录。若 rename 已可见但同步失败，返回 `JournalDurabilityUnknown`、隔离 owner，拒绝成功确认，也不在错误处理、rollback 或 quarantine 路径上继续重写未知结果。重新打开在同一锁内先核对记录身份及状态，再完成同步。

这项独立候选的三项故障注入在原实现 **0/3 pass**，修复后 **3/3 pass**，另有常规 **27/27 pass、3 skip**。前一次 C 构建因 `/tmp` 配额失败，发生于 Rust 行为测试之前，单独保留为准备失败。故障注入仅让指定目录的实际 `fsync` 返回 EIO；它是系统调用顺序及错误恢复测试，不是物理断电实验。

最终组合输入补丁 SHA256 `f4625fc88727e64cdcb6316380033f044e07aea73e84b52ff6935ce69db1af2b` 同时包含 V2 身份、generation 耗尽、持久性以及 live owner 的父目录同步范围。该**同一组合版本**实际通过 **4/4 故障项**和 **32/32 常规项**，两次选择互补；第四项核验 create/reopen 仍检查祖先，但 live update 不无故依赖未变祖先。对应 wall 3.367156463 秒及 1.064750934 秒，包含当次 Cargo/Nextest；实际测试窗口分别 0.056 秒和 0.502 秒。

适用前提包括合作 writer、稳定路径/namespace、文件系统与设备履行同步合同。非 Unix 仍不声称该目录持久性保证；摘要也不提供任意写盘攻击者防护。格式化后的精确源码身份和限定 lint 结果另行记录，不能用修复前/后不同输入的通过数相加。

该修复现已发布为 [草稿 PR #8290](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8290)，提交 `58ec7b367fbbe5fc558da32865f6f5f41cba0c48`，基于最新 main `7b19…`。正式源码、故障注入、原失败与格式化前后差异见该提交的 [完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/58ec7b367fbbe5fc558da32865f6f5f41cba0c48/qualification/cell-split-combined-20261209/RESULTS.zh-CN.md)。实际执行 scoped `just fix -p codex-hepta-runtime` 与最终 `just fmt` 均退出 0；独立审查确认格式化后只有 import、测试局部类型别名和排版差异。GitHub 正式 CI 已触发，最近检查仍排队；没有用本地/研究结果代替 required checks，也未合并。

### 8.2 当前单阈值族的有限样本不可能性

对新主线保存的 19,115 条预测进行只读核验，原科学门仍失败：new 1564/1902，old 61 回退、6 修正，净少正确 55。随后保持原 parent/child/margin 固定，独立枚举全部 3,824 个严格单阈值分区：没有一个同时通过原双门。

具体地，零旧回退要求 `t >= 12,073,831` Q24，此时 new 最多 239/1902 正确；new 至少 1522 正确要求 `t < 345,428`，至少引入 49 次旧回退。这也排除了仅做保序单调校准再加阈值。完整 [证明和范围](calibrated-router/THRESHOLD_FAMILY_PROOF.zh-CN.md)、[结果](calibrated-router/THRESHOLD_FAMILY_REVIEW.json) 和 [只读程序](calibrated-router/analyze_threshold_family.py) 均保留。

这关闭了“是否只差调一个阈值”的机制问题。下一 epoch 必须改变区分信息、child 保留能力或路由结构，并使用新的独立数据；已消耗 final pool 不能再次充当确认集。

### 8.3 真实时序核的状态与 Adam 坐标迁移

本轮在 HeptaRuntime Colab CPU 执行新的冻结研究：实际 `60f4d384` GRU、diag-SSM、CfC，3 kernels × 5 seeds，15 案例、105 个真实 Adam steps，另有一般参数漂移案例。云端 NumPy 2.4.6、Python 3.13.18；job 内部测量窗口的进程 CPU 1.082506537 秒、wall 0.982135007 秒。launcher 另记录等待子进程 wall 1.119536875 秒、自身 CPU 0.002633272 秒；前述数字不包含远端分配、提交、采集和归档的完整费用。收集后资源已释放，原始 tar 的 SHA256 为 `1552785a724b2d080a3096ee9ba648c742d249e75071fee5e8adf22f4eb770bd`。

以行向量约定 h'=hP，GRU 的对应变换为 `Wq'=WqP, Uq'=P^T UqP, bq'=bqP`；diag 和 CfC 采用各自结构相容的置换，head 只调整对应状态输入行。普通置换在参数空间产生 Q，Adam 的 p/m/v 同时按 Q 迁移，step、lr、clip 和常数不变，才保留实数更新轨迹。一般线性重参数化没有这个保证，因为对角二阶矩缺少交叉矩，逐坐标预条件也不具备一般坐标不变性。

[独立只读核验](state-migration/INDEPENDENT_COLAB_VERIFICATION.json)没有导入模型或重训，2,128 检查、0 失败；[推导](state-migration/DERIVATION.zh-CN.md)、[冻结协议](state-migration/protocol.json)、[原始归档](state-migration/colab-evidence.tar.gz)和[复核程序](state-migration/verify_evidence.py)一并保存。最大轨迹误差约 1.67e-16、置换前后梯度的等变误差 8.33e-17；以保存的梯度、参数和 moments 为输入，60 位 Decimal 独立计算 Adam 后继的最大差约 4.44e-16，这不是另一种独立求导。全部 60 个错误 hidden/reset/错误 moments/reset moments 负控均可区分。在置换模型与原模型的 `output_equivariance` 比较中，15/15 均非逐位相等；同一置换模型的 carry/replay 输出则有 10/15 逐位相等。不能把预定容差内等变说成全部浮点轨迹逐位保持。

对于一般参数改变，直接 carry 旧 h 与新参数完整 replay 实际相差最高 0.057323565（state）及 0.036456508（logit）。diag 案例的 rho=.98，误差衰减恒等式与预定界均通过；不能把这个收缩性推广到任意 GRU/CfC。整个研究未修改 TemporalKernel 的原 state 身份，没有 owner adoption，也没有新增独立任务收益样本。

### 8.4 一般状态迁移存在信息论限制

若只保留旧 hidden 和参数，通常不存在对所有历史都精确的通用迁移函数 M。必要条件是：凡旧核把两段历史映射到同一保留状态，新核也必须把它们映射到同一目标状态；否则 M 的同一个输入必须输出两个不同值。

实际 diag-SSM 的实数方程就有反例。令旧 `Wx=0,bx=0,h0=0`，两段单事件历史 x=+1 和 x=-1 的旧 hidden 都为 0；新核令 Wx=1、alpha=1/2，两者目标 hidden 分别为正、负的 `tanh(1)/2`。相同旧 hidden 无法决定正确的新 hidden。保留更多充分信息、读取历史 replay、限制为已证明兼容的变换，或明确开始新状态，至少要选其一。

因此“能迁移任意参数变化下的全部状态”不是仅增加不含所需历史信息的身份或摘要字段就能闭合的接口任务。真正保留充分历史信息的新状态可以解决限定范围内的问题。当前置换结果给出一种可证明兼容的变换；它没有解决任意分裂、扩维或新学习规则的状态恢复。

### 8.5 恢复 population 契约测试的实际执行

在 `3ade…` 已含数值修复的基底上，恢复仍有效的两个历史测试文件，并将 workflow 从 21 例明确增加到 **42 例**。未重复修改数值模型，也没有改变实际 owner 行为。自包含研究执行包包含 30 个源文件和 11 个真实 Git 对象证明；它是部分源码投影，不伪装为完整 clean checkout，也不替代原正式 CI。

HeptaRuntime Linux 环境的 Python 3.14.4、NumPy 2.3.5 满足原 `>=3.10` 和 NumPy pin；它不是 Python 3.12 reference CI。实际 unittest **42/42 pass**，没有 skip 或 expected-failure 冒充通过，suite 3.298 秒。Launcher wall 3.715247193 秒、launcher 与回收子进程合计 CPU 1.309729908 秒；不包含分配与传输。收集后对原件做只读复核 **168 checks、0 failures**，逐项核对方法集合、30 文件字节、Git 对象、投影树和 before/after 输入。

原始归档 SHA256 为 `11dd3ad15abdad2d7feaa7c4c54eb35c185ff649ebfd1d863eb4287b81b02573`。随后在固定 3ade 的独立 Linux checkout 实际执行 `just fmt`，退出 0；完整保留准备期 fetch、缺少冻结 Rust 源文件和缺少 uv 的原始失败。修复准备环境后，formatter 只改变一个测试文件的一字节排版，完整 Python AST 相同，其余 18 个固定输入不变；依仓库要求没有在最终格式化后重跑行为测试。

现已发布 [草稿 PR #8292](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8292)，提交 `813f003360a43273308903438e70c10a6926978b`，明确堆叠在 3ade 集成分支而非宣称已进入 main。[该提交的完整原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/813f003360a43273308903438e70c10a6926978b/qualification/cell_population_integration_20261209_ef27) 包含 42 项真实执行、168 项只读核验及 formatter 的输入输出。GitHub blocking-ci、architecture 与 v8-canary 已触发，最近检查仍为 queued。该结果关闭恢复测试在固定依赖范围内可真实运行的问题，正式 CI 和合并仍未完成。

### 8.6 宽化继承正确，但普通 Adam 没有自动释放分化能力

在 HeptaRuntime Colab 上对原 `60f4d384` 的 GRU、diag-SSM、CfC 各执行两个固定 seed，recurrent hidden 与 head 内宽同时从 4 扩为 8。6 个 case 共 **60 次真实 Adam 更新、108 次实际 source BPTT**；后者包含 60 次显式归档和 48 次原 `fit_step` 内部重复求导。云端 Python 3.13.18 / NumPy 2.4.6；该协议允许记录现有环境进行机制研究，不替代 NumPy 2.3.5 的仓库 CI。

对复制映射 C 与平均映射 A，满足 CA=I。GRU 的参数变换为 W'=WC、U'=AUC、b'=bC；head 输入行相应平均、输出列复制，最后 Wy 需平均补偿。完整三核 [推导](structural-widening/DERIVATION.zh-CN.md) 和 [冻结协议](structural-widening/protocol.json) 明确每个矩阵的轴。以宽网络实际 BPTT 产生的梯度经 Tᵀ 拉回共同窄参数，再执行原窄参数裁剪/Adam 并映回 T，能够保持原续学轨迹到本次舍入误差范围；它仍只在原参数空间中学习。

[独立核验](structural-widening/READONLY_VERIFICATION_v2.json) **4,015 checks、0 failures**，包含用 70 位 Decimal 重算全部 60 个 Adam 后继。初始 logits 最大差 2.22e-16，共同参数/m/v 最大差 1.11e-16，fresh replay logits 最大差 3.33e-16。普通宽 Adam 配合两种 moments 迁移则出现约 0.00455–0.01317 的最终 logits 差；然而 **24 个普通宽 Adam 续学状态全部仍在 image(T) 内，参数残差精确为 0**。增加参数改变了有效优化过程，没有观察到克隆单元学出不同功能。

参数数 GRU 139→403、diag-SSM 63→155、CfC 171→499，不能直接称为有效能力同比增加。[完整结果与负控](structural-widening/RESULTS_v2.zh-CN.md) 保留遗漏 Wy 平均与错误 hidden 置零的明显偏差。原始 [737,378 B 归档](structural-widening/colab-evidence-v2.tar.gz) SHA256 为 `5b97b8ebdd269aa4b9f93c90154c8696891b586ea4c2caa46468eec48868ce7d`。launcher 与回收子进程 CPU 合计 0.802379222 秒、wall 0.826881711 秒；不含最终外层压包和平台提交/采集。v1 曾在 argparse 收到运行器附加的自身路径后、模型启动前失败；v2 只修入口，未改数值源码、协议、seed、阈值或步数，原 v1 全部保留。

函数保持扩宽本身已有 [Net2Net](https://arxiv.org/abs/1511.05641) 等先例，按分裂方向寻找结构下降也有 [Splitting Steepest Descent](https://proceedings.neurips.cc/paper/2019/hash/3a01fc0853ebeba94fde4d1cc6fb842a-Abstract.html) 研究。本轮贡献是核对 Hepta 的实际三核、状态和 Adam 语义，不能把经典机制换个生物学名称当作新范式突破。

后续五臂 JE=0 机制实验已经实际完成，见 8.8。公共 softmax 方向与 batch 相消是事前负控；初始手工加上的 E 不计为学出来的分化。

### 8.7 反馈预算自应用真实执行，候选按事前规则关闭

在 HeptaRuntime Kaggle CPU、私有且禁网环境中，精确原 `9994424…` Git/ZIP/Decimal owner 与 source search 运行了 **450 次真实 owner 操作**，另有 **90 次 Git fixture 初始化操作**；53 次真实 source search、371 callbacks、14 个外层 objective、420 个 policy objective。1,934 次对已付原件的 replay lookup 另计，不能把反事实较少查询直接换算为这次实际少调用 owner。

在读取云端结果前封存的两份独立只读程序共核验 **45,220 项、0 失败**；其中补充 binding 核验器在执行/收集阶段封存，不把它追述为科学执行前的预注册。三个 fresh-family profile 分别全枚举 120 个置换世界；它们共用同一五别名决策抽象，不能称为三个独立语义领域。结果为 **M0=M1=M2=(0,0,0)**，M2 与 M0、M1、ordinary-grid 的逐轨迹差异都为零。M2 并不在所有 profile 上等于单一固定 VOI/zero/full/Bayes；但这不改变已冻结的关闭条件。实际结论是 `CLOSE_CURRENT_META_CANDIDATE_NO_CONFIRMATION_CAMPAIGN`，没有启动确认任务，也没有生产采用。

原任务只执行一次。收集阶段因 adapter 需要下载全部 895 payload 而不是仅意图中的 tar，撞上 provider 子调用 180 秒预算；已保留能定位的原部分下载、manifest、provider receipt 和恢复记录，不声称未取回的旧外层 runner stderr 也已完整归档。现通过官方 fresh-manifest + 已核本地缓存恢复接口取回 895 payload 和 manifest，复核原 source、account、kernel/version 及每个原文件，最终 Router 为 COLLECTED。没有重跑科学计算、修改发布代码或放松 guard。具体原件边界见 [科学复核](feedback-meta/KAGGLE-INDEPENDENT-REVIEW.zh-CN.md)、[反馈候选下一步的必要条件](feedback-meta/posthoc/NEXT-RSI-NECESSARY-CONDITIONS.zh-CN.md) 和 [收集恢复目录](kaggle-collection/README.md)。

原 tar 639,050 B，SHA256 `c25006f4dcd68ec0aa3140f63a7ab958ae706cc4813eb67f8f079b0ac83d834d`。provider 原日志最后一行记录，含压包 launcher+回收后代 CPU 为 20.357339195 秒，wall 为 22.418076893 秒；后续 notebook HTML 处理、平台分配和传输不在该窗口。独立科学确认样本量仍为 0。

本次三代 search 配置字节相同。在同源代码、共同 initial 和相同 objective 状态下，部署选择过程也相同。因此若新增自应用成本 C_meta>0，后代相对祖先的累计净值为 N×0−C_meta；不能靠假定更长部署期摊成正收益。这只关闭本次没有变化的候选，不是一般元学习或 RSI 的不可能性结论。

### 8.8 JE=0 释放了输出头的学习方向，尚未释放循环状态

同一冻结的 GRU 冷启动 fixture、一个 seed、五个事前指定 arm，在 HeptaRuntime Kaggle CPU 实际执行 **5 次 Adam、12 次完整 source BPTT**。12 次包含 7 次显式求导和 5 次 fit_step 内部调用，另有 83 次 head、17 次 loss、171 次 recurrence step；这些是执行计数，不是独立科学样本数。实际环境 Python 3.13.18 / NumPy 2.1.3，仅满足该机制研究的已声明环境范围，不满足仓库 NumPy 2.3.5 CI pin。

复制后在 readout 的零空间加入固定 E，使初始嵌入状态的 logits 在实数下保持不变；浮点核验的最大初始差为 2.78e−17。五臂分别为 active-zero、active-effective、active-public、balanced-zero、balanced-effective，公共 softmax 方向和相消反馈都是事前负控。有效臂一次真实学习后，head bias 的 clone 差为 **0.005999999501781236**，减去初始固定 E 后到原复制参数空间的残差为 **0.002999999750890618**；零态/action 的 head activation clone 差为 **0.00599998150185052**。四个对照的对应残差至多约 5.55e−17。全部 arm 的 **recurrent clone 残差仍精确为零**。

事前冻结的只读核验器对取回原件完成 **1,247 checks、0 failures**，第二位审查者重复核验同一原件得到相同结果；两次读取不算两次实验。70 位 Decimal 只从已存梯度和 moments 独立重算 Adam，最大参数误差约 5.55e−17，不冒称独立重推全部 BPTT。有效臂与无 E 学习的后继 logits 最大差约 0.00854724；与冻结 parent 的差约 0.0184295。原先保留的保守界没有变成旧任务保留证明。

[完整结果](head-symmetry-release/RESULTS_SEVEN_CELLS_REVIEW.zh-CN.md)、[事前推导](head-symmetry-release/DERIVATION.zh-CN.md)、[冻结协议](head-symmetry-release/protocol.json)、[原始归档](head-symmetry-release/kaggle-evidence.tar.gz) 和两次只读核验一并保存。原 tar 182,846 B，SHA256 `6a7d337e1e77c90fa9cb7f1b60f112dbc0e3ba354b87c463786b0ed7beef4799`。launcher 与回收子进程 CPU 合计 **0.910038541 秒**、wall **1.29409772 秒**；worker CPU 是其中一部分，不能再相加，最终外层压包、平台和传输另在窗口外。原绑定收集已成功，Router 为 COLLECTED；早先 Colab plan 拒绝、Kaggle 首请求的不确定历史及首次收集超时均分别说明。

进一步的[事后功能分析](head-symmetry-release/posthoc_functional_analysis/ANALYSIS.zh-CN.md)把存储 Float64 逐个解释为精确二进制有理数，考察合法零态接口在 action=(t,0) 上的理想实数延拓 `logit₀−logit₁`。利用单隐层 tanh 的不可约性，五臂更新后的精确最小宽度依次为 **4、8、8、3、1**。这里负控 public 也形式上需要八个单元，却存在全实轴四单元近似，误差不超过 **1.30105e−20**；平衡负控只留下舍入量级函数。这直接说明“精确宽度增加”不能单独用作有效容量指标。

更有区分力的是实际参数位移的一阶函数方向：有效臂产生四个严格大于 1/1000 的非恒偶函数系数，四个对照的对应系数全为零。对指定初始窄 parent，其函数 Jacobian 的像只有常数与四个奇函数；有效臂的方向在此像之外，并在事后展示区间 [-1,1] 上有约 **0.0003806824** 的保守距离下界。第二套 stdlib/Fraction 实现独立核对了精确分子、分母。这个结论只针对**该参数点的一阶方向**，不等于全部窄网络的有限更新近似下界，也不证明独立任务收益、长期保留、整体细胞分化或 RSI。事后分析没有重用原 final gate 宣布新验收成功。

### 8.9 两处可选观察队列妨碍必要输入交接

对固定 3ade 的普通执行链复查，发现两个具体问题：objective observer 和 cell-learning observer 都允许容量拒绝、也允许合法消费者取走记录，但后续 predecision 或 registered execution 又必须从该队列取回本次调用的原件。队列作为可选学习观察存在，却成了本次必要输入的唯一保存位置。

组合修复保持原私有构造、AuthBus/publication、完整 input/policy/semantic bytes、owner/generation、当前 Decision、FinalUse 和实际效应检查，将刚验证的 typed observation 沿本次调用直接传递。可选队列仍在原容量范围内保存副本；没有以摘要重建原件、扩容队列或将验证失败改为成功。新增的按调用对象生存期与 clone 是实际内存费用，不能把 queue 的 retained-byte 上限当作整个进程的总内存上限。

候选为六个产品文件与四个测试文件，完整补丁 SHA256 `ff97916f5ac2461044ff0c51a781164ec3a741e5825616c54dd507efdec33cdc`。独立补丁重建已确认：red 阶段六产品文件逐字节等于 3ade；red/green 四测试仅差五处必需的内部参数适配，输入、队列动作、断言不变。远端在精确基线应用 red-only 补丁后实际编译 756.383 秒，因两个新增测试导入了该 crate 没有声明的 pretty_assertions 而失败；没有运行到 Nextest 断言，**本快照不计任何通过或红色断言数**。当前仅修正三个 import，保持产品字节、任务输入和断言不变后继续验证，首轮原错误全部保留。

新增测试使用真实签名 publication、实际 teacher policy、持久 file/witness 和冷读，检验这两处交接合同；它们没有运行完整 registered actor 或默认 daemon 的全链路。另有 21 文件交叉审查，未找到第三处同型已证实缺陷；这不是全仓无缺陷证明。真实模型的完整内容输入和只含 ids/token/digest 的 ContextCompilationReceipt 仍是不同证据。

### 8.10 将 head 内宽与循环状态维度分别配置

前两项结构实验暴露了一个实际工程耦合：只想增加输出读头的表达空间，也必须同步加大 recurrent state，带来无用参数和额外状态兼容问题。基于已发布的 #8292，新的隔离候选在四个产品文件加入 keyword-only 的 `head_hidden_dim` 与显式 `TemporalHeadConfig`，保留旧 TemporalConfig、六位置参数、默认随机初始化、默认配置字节和既有状态身份规则。TemporalKernel 本身未改。

已固定的测试设计包含 54 例，即原 42 例及 12 个新方法：用精确 3ade 旧源码在独立解释器产生旧构造/非零 Adam 检查点，逐数组比较 dtype、shape、bytes；在 head≠state 时核验三核各参数的有限差分、真实 Adam、fresh-process stem restore，以及未知 schema 与不兼容状态拒绝。源包有 32 源文件及 8 个真实 Git 对象，明确是部分投影，不制造 clean-checkout 身份。

该包 SHA256 为 `41ab80979b7b5ae189d30328ff3e40a94ee9c5651b4105273dcbf61d04e9acd7`。官方 HeptaRuntime 提交配置为本私有 Kaggle 任务显式启用网络。冻结 launcher 规定只在独立目录安装固定 NumPy 2.3.5，并在成功后由新解释器核对真实导入路径和版本再执行测试；这是一项执行约束，原件尚未确认这些步骤实际完成。原提交遇到 transport response 丢失，当前为 **RECONCILIATION_REQUIRED**。随后只读官方 resume 对原 request/account 返回 **403 PERMISSION_DENIED / kernels.get**，原请求前后 SHA 完全相同，仍为 MAY_HAVE_BEEN_SENT；GET 没有写副作用不等于此前 submit 没有效果。见[原请求诊断与原件](head-width-submission/REVIEW.zh-CN.md)。没有重提该 Kaggle 请求；现在以已有固定依赖的 HeptaRuntime Linux 环境执行独立工程验证，明确保留云端原历史未知。formatter、正式 CI 和发布在取得有效行为结果后继续。

## 9. 后续开发按证据依赖推进

| 顺序 | 工作 | 关闭判据 |
|---|---|---|
| 1 | 固定可执行研究组合，恢复仍适用的 population 契约覆盖 | 明确源对象、非空测试计数、真实 owner/cold subprocess 运行；原正式 CI 不被研究脚本代替 |
| 2 | CellSplit 身份、generation 和必要持久性行为 | red→green、原字节保留、故障后的未知状态和恢复语义明确 |
| 3 | 权重、状态、优化器和历史的兼容变更合同 | 对声明的每种迁移有实数推导、实际核实验、负控、完整费用；通用不可能性不被忽略 |
| 4 | 普通入口的真实 observation→action→outcome→learning | 参数改变影响下一次实际行为；独立终态进入学习，撤回/取消/失败都保留 |
| 5 | 七职责/共享组的因果作用 | 同容量、同信息、同工具、同预算强基线与消融；收益、旧能力、完整成本同时确认 |
| 6 | 新表示或反馈预算策略 | 先排除与强普通策略完全等价的低信息候选，再冻结新任务 factory 和未使用确认集 |
| 7 | 改进器本身的递归增益 | 共同 M0、祖先/后代互换、fresh family、外层费用与多代错误控制；阴性结果保持阴性 |

七职责逐项的下一阶段假说、具体代码接入、强对照、反驳条件、资源与保留指标，见 [七类细胞具体开发计划](SEVEN_CELL_DEVELOPMENT.zh-CN.md)。该计划把研究闭合条件与当前实测分开，不预先授予任何下一实验通过结论。

工程修复、机制证明、有限数值核验和跨任务科学证据分别闭合。当前存在真实进展，也仍有未解决的科学目标；不能用一个总“blocker 全绿”把这些不同层次混起来。

## 10. 当前关闭了什么，仍缺什么

| 问题 | 当前可审阅状态 | 仍不能声称的部分 |
|---|---|---|
| CellSplit 的身份、generation 与目录同步缺口 | 组合故障/常规测试通过、fix/fmt 完成、PR #8290 已发布 | required CI、合并、物理断电与非 Unix 持久性 |
| 丢失的 population 契约覆盖 | 42 例真实通过、168 项原件核验、fmt 完成、PR #8292 已发布 | main 已包含、正式 CI 已绿 |
| 单阈值 router 是否只差调参 | 固定已存预测的全部 3,824 分区均不能联合过门 | 新表示、新模型或新任务的普遍不可能性 |
| 参数/状态/Adam 迁移 | 实际三核置换与有限宽化核验完成；一般旧 hidden 迁移有信息反例 | 任意结构变更可无损承接任意历史 |
| 普通复制是否自然分化 | 24 个宽 Adam 状态仍在原复制空间 | 仅增加参数即增加能力 |
| JE=0 能否产生新的 head 学习方向 | 五臂机制实验与两套事后函数分析支持限定肯定结论 | recurrent 分化、有限精度任务收益、旧能力保留 |
| 反馈预算候选能否改善改进器 | 三代配置/轨迹相同；按事前规则关闭当前候选 | 阳性 RSI 结果或一般 RSI 不可能性 |
| 两处观察对象的普通交接 | 候选静态审查完成；首轮仅构建失败，最小 import 修订中 | 行为测试已过、完整默认入口已经装配 |
| head/state 维度耦合 | opt-in 候选与 54 例固定，Kaggle 原件读取 403；独立 Linux 工程验证推进中 | 任意成功测试计数或重复执行可以掩盖未知历史 |
| 原生八项环境/fixture 失败 | 十文件修复首轮 5/9，通过同源固定 CLI 续验余下 4/4；旧 lint/fmt 启动历史 unknown 已 fence；新 v2 已启动，尚无终态 | 原始八项全部闭合、全仓所有平台已通过 |
| 七职责联合的持续净收益与 RSI | 已定义独立任务、强普通基线、保留、全成本和多代比较要求 | 所有科学 blocker 已关闭、全面超越所有 agent 范式 |

[CI 队列独立调查](ci-queue/DIAGNOSIS.zh-CN.md)确认两个 PR 的六条原 run 和十二个初始 job 仍 queued、未分配 runner；同一快照 main 和其它分支也在排队，覆盖三个 hosted runner 标签。仓库有 667 queued、32 pending、0 in_progress 的观察快照，但历史原 job 在本日仍实际执行，部分等待已超过 23 小时。两 PR 的 concurrency 分组不同，公开 Actions 状态无活动事故；现有读取不足以断定内部调度或配额原因。此时重复创建 run 不会产生通过证据，继续跟踪原 run 并推进其它已授权工作。

这是持续工作中的证据快照，不是结束工作或替代后续执行的调度任务。用户要求的 20 小时只能按实际持续工作记账，本快照没有宣称已达到。
