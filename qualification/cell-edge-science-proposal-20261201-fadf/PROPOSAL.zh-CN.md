# Fresh Cell 协议：20 个缺失绑定的可执行准备提案

状态：**待审设计，不是新的注册、数据准入或执行许可**。本次只读固定源码、既有元数据和已保存结果；没有读取旧 final、解码新任务正文、训练、调用模型、执行 evaluator 或操作 Chain。原 PROTOCOL 的 20 个 `null`、`0 admitted` 和 `DENY_ALL` 全部不变。

## 1. 先把能够自主推进的工作与缺少的事实分开

现有 [PROTOCOL][P] 固定数值实现 `e6325ee1040e3ada1a5424e502e4b840edb8b941`；[preflight][C] 实际检查十个 required bindings、四个 objective 字段和六个 allocation 字段。[原实际记录][R] 是 20 missing / 0 invalid / exit 3。即使二十项全部非空，原代码仍返回 `requires_native_owner_admission` / exit 4，执行权限始终为 false。这里没有把“填完 JSON”当成闭合科学或产品门。

我们现在可以自主选择并冻结实验的分析单位、去重规则、λ 随 N 的关系、有限搜索规则、暴露数据的角色、成本记账规则，以及明确的目标映射草案。这些是设计决定，不需要向用户询问一个可以由工程判断解决的问题。具体来源许可、任务归属、真实 feature 输出、模型产物、全部尝试成本和独立 final owner 则必须取得实际证据；缺少它们不等于一律需要用户来做，可以继续实施、读取官方来源或接通真实 owner。

只有涉及尚未提供的私人轨迹、其他用户的授权、指定供应商账户/用途限制、或必须由外部持有者签发的权限时，才属于不能自行编造的外部事实。公开软件 benchmark 可以先做自己的许可与环境准入；它不会因此成为自然用户流量，也不需要假装已有自然用户 consent。

## 2. 已经暴露的材料应当现在固定角色

[FrozenTask 原读回][T] 已读过同一 SWE-Gym 文件全部 2,438 行的测试清单 schema：2,228 行满足本项目的非空且不交叠规则，210 行 PASS_TO_PASS 为空。它没有解码 gold patch，也没有执行任务。这说明“任务测试元数据已用于适配器开发”，不说明模型知道正确 patch，也不是任何 task success 标签。原 PASS_TO_PASS 是一个软件任务自身的回归测试，不能当作 Cell 的旧任务保留集合。

独立的 identity-only 投影 `fe211c62cbdc4f8213ba71005f2e11c55f102023` 绑定原 11 行 panel SHA256 `8f6aab528e5af888b02b80c6571ce5a7bf0dc9c50803409f8463abc7da89b933`。它只投影已经冻结的 JSON 身份；本提案没有重读 Parquet、test body 或 patch。原 generation run 是 `46668302645`。这些行已生成官方 TestSpec 和脚本，统一列入 **development_exposed**：

| 原物理行 | 原 instance_id                 | 源仓库                 |
| -------: | ------------------------------ | ---------------------- |
|     1957 | Project-MONAI\_\_MONAI-3837    | Project-MONAI/MONAI    |
|     1931 | bokeh\_\_bokeh-13641           | bokeh/bokeh            |
|      600 | conan-io\_\_conan-13788        | conan-io/conan         |
|      900 | dask\_\_dask-8462              | dask/dask              |
|     1865 | facebookresearch\_\_hydra-1616 | facebookresearch/hydra |
|        0 | getmoto\_\_moto-7365           | getmoto/moto           |
|      675 | iterative\_\_dvc-6893          | iterative/dvc          |
|     2331 | modin-project\_\_modin-6844    | modin-project/modin    |
|     1128 | pandas-dev\_\_pandas-53375     | pandas-dev/pandas      |
|     1045 | pydantic\_\_pydantic-9053      | pydantic/pydantic      |
|      343 | python\_\_mypy-9903            | python/mypy            |

MONAI 第 1957 行进一步用于实际 harness 开发和空 patch 尝试，必须持续留在 development。创建容器前失败不使这道开发题重新获得 untouched 身份；未来若它的 46 个软件测试真的执行，还应追加 outcome-exposed 记录。其余十行没有因此获得模型结果，但也不能被描述为从未接触过环境、测试或脚本的新 final。

建议 exposure ledger 分别记录 `schema_seen`、`test_or_environment_material_seen`、`candidate_outcome_seen`，以及 train / selection / retention / final 的实际使用。不要用一个 `seen=true/false` 抹平这些区别。每条记录绑定 source revision、task/issue lineage、base commit、原行和生成器输入摘要、读取/运行用途与先前证据。

**建议采用的强声明边界：**如果新 final 要支持“未见仓库上的外推”，按 repository/issue lineage 与所有 development 仓库隔离；这 11 个仓库均已在开发 panel 中，现有 SWE-Gym 余行不能自动满足这个更强条件。应另外找到并准入新的来源/仓库，或把研究目标明确限制为“同仓库、未用于选模的新任务”，并完整披露已暴露的任务材料。后者不能被写成前者。新的 final owner 必须为新的计划和新数据签发一次使用权限，旧 digits final 的名称、行号或归档副本不允许复用。

## 3. 对原二十项逐项给出下一步

下表的“可自主推进”是具体可做的设计或工程工作，不表示该 binding 已经非空或合格。原 preflight 只查元数据存在与少量格式，不能替代第三列的证据。配套 `FIELD_CLASSIFICATION.json` 对每项显式分为 R（已有仓库原件可填的事实）、D（可以自主冻结的设计）、F（必须取得的真实来源/owner/执行事实）。同一 binding 可包含多类；不把一个 R 子项的存在冒充整个 binding 已闭合。

| 原字段                                                       | 可自主推进的具体内容                                                                                                               | 完整 binding 仍须的事实或执行证据                                                                                                   |
| ------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| required_bindings.dataset_and_license                        | 固定公开 SWE-Gym 原 revision/file digest、数据卡声明与逐仓库 source notices；分别列自然轨迹和软件 benchmark                        | 实际任务/轨迹/patch/环境适用的许可和 lineage；私人数据需要真实主体/用途授权。SFT 成功集合不能补成全尝试集合                         |
| required_bindings.task_group_manifest                        | 生成有版本的 source→repo→issue/task→episode/input cluster 规则，绑定 exposure ledger；变更 row_id 不生成新组                       | 实际各组成员、重复/歧义/排除记录和角色 manifest；不能凭“哈希不同”宣布独立                                                           |
| required_bindings.semantic_or_structured_encoder             | 冻结实际 agent 可见输入视图、最多 64 维、列序/量化/拒绝规则；先实现可审的结构特征适配器或接通真实语义 encoder                      | 真实输出及 executable/source identity、训练限定的预处理、每臂一致的 feature bytes。摘要只能作身份，不作语义特征                     |
| required_bindings.actual_parent_and_upstream_artifacts       | 固定 parent/upstream 的训练任务并集和共享策略；保留 value、uncertainty、prior、冷加载身份                                          | 尚不存在的新 cohort 实际产物、训练/获取历史与成本；不能用新 JSON 声称已训练                                                         |
| required_bindings.feature_matched_flat_native_controls       | 引用 [#7830][F] 的 259 实际原生控制与精确证据 source，登记为已有数值组件资格                                                       | 该结果只覆盖 authored 1D；新特征维度/实际 artifact/拒绝路径仍须在新的完整 source 上验证。不改原 subject 伪称已经组合合格            |
| required_bindings.capacity_fair_ensemble_recipe              | 在运行前列出每个真实 expert、输入、组合规则、可训练/冻结参数、搜索次数及失败成本                                                   | 实际可比容量和预算须由冻结产物确认；不把多个免费 teacher、已计算特征或训练历史藏在 baseline 外                                      |
| required_bindings.native_task_and_paired_cost_evaluator      | 继续既有 FrozenTask→producer patch→TestSpec→固定 OCI→官方 evaluator 的真实接通；区别任务失败与设施 UNKNOWN                         | 至少实际原任务报告、完整断言/测试范围、真实 producer 与 evaluator 绑定、物理计量/失败保留。脚本生成和 wheel 校验不是 task execution |
| required_bindings.primary_metric_thresholds_and_multiplicity | 冻结一个 primary comparator、paired task success、零旧任务回退、拒绝处理、单次选择及多重性规则                                     | 实际独立组数和可支持的精度/效应量；不能见 final 后换比较臂、阈值、N 或置信方法                                                      |
| required_bindings.independent_new_final_owner                | 复用真实一次性 owner 的架构，另冻结新 plan/input/task/candidate namespace 与 claim/consume 关系                                    | 真实独立持有者、当前授权/撤销状态与一次使用回执；一个自填 owner 字符串不构成独立性                                                  |
| required_bindings.full_cost_and_failure_retention_runner     | 明确整次运行与子事件的身份、预算、失败/UNKNOWN 原件、共享工作分配、cold/warm 区分                                                  | 实际 producer、容器/worker 与远端 teacher 的可信计量范围；未知项不得记 0，源 hash 不能变成 meter                                    |
| objective.lambda_and_price_schedule                          | 可提前选一个有限、完整收费的 λ/price 候选集合；每臂同设置，选模只在 selection                                                      | 目标量纲和编码固定后才签入正式计划；价格是算术代理，不代表真实 CPU/货币价格                                                         |
| objective.lambda_with_n_rule                                 | 采用实际等权行数 N_r 与精确 Q24 的 λ_N=N_r·α；溢出/不可表示拒绝                                                                    | 原输入、行序、N_r 与实际 fit 记录；不得用用户数、Cell 数或 N_eff 代替 N_r                                                           |
| objective.duplicate_and_cluster_weighting                    | 按预声明输入/issue lineage 去重，保留所有被排除尝试；训练仍用原等权 fitter                                                         | 实际簇清单及冲突原因；未实现的 cluster-weighted solver 不能由评价权重代替                                                           |
| objective.task_target_mapping_and_units                      | 选择与 ≤16 action 和 action_width+1 targets 相容的有界任务；下面给出两路 patch routing 草案                                        | 两个真实固定 producer 的逐任务完整结果；未知/未运行不能作为 0，成功轨迹不能填另一行动的标签                                         |
| allocation.unit_of_analysis                                  | 原 paired task 是效用单位；报告 raw rows、exact inputs、lineage clusters、authenticated users、实际训练/路由/采用 Cells 的不同分母 | 实际组与主体证据；分组数量本身不证明统计独立，也不能凭 count 宣称新用户                                                             |
| allocation.parent_and_upstream_training                      | 新 cohort 的初始训练角色与 source/任务边界；训练并集总上限仍 256                                                                   | 实际 eligible task IDs、原始可用性和产物，不能隐藏上游预训练                                                                        |
| allocation.adaptation_training                               | 与初始训练组成冻结并集，N 的嵌套子集用同一预先排序；全部 arm 共用相同样本/顺序                                                     | 实际入选/拒绝行、labels 与各次适配记录；新 N 不允许反复复制旧输入                                                                   |
| allocation.candidate_selection                               | 固定独立 selection 群组，仅在这里选超参/结构/单一最终候选；成本全记                                                                | 实际身份与全部尝试 ledger；不能用 retention/final 的反馈继续选模                                                                    |
| allocation.old_task_retention                                | 新 cohort 中未参与 fit/selection 的旧能力群组；保持 n10_ret=0 的保留门                                                             | parent 与 candidate 的同题真实结果；软件 PASS_TO_PASS 不能充当本字段，旧 61 回退失败不重开                                          |
| allocation.one_time_final                                    | 新 owner 持有的最终 task/cluster manifest；候选冻结后一次读取，结果只接受或拒绝                                                    | 新数据/权限/任务身份、独立 owner 真实一次回执。当前没有可以诚实填入的 untouched final cohort                                        |

## 4. 可直接审阅的数学与目标草案

### N、去重与分母

令 N_r 为原 fitter 实际包含的行数；N_input 为 exact input 簇数；G 为预声明 lineage 簇数；U_auth 为真实认证主体数。另分别记录注册 Cell、发生实际 fit 的 Cell、实际路由使用的 Cell 和被 owner 采用的 Cell。它们均不相等。再记录 initial/upstream/adaptation 的 distinct training-row union，始终 ≤256。去重不能删除失败尝试的成本，也不能把同一计算分发到更多进程视为更多独立信息。

建议训练输入去重按原可见输入与 task/issue lineage 的组合处理，在看结果前确定规范代表及行序。遇到同一输入的不同目标，保留冲突与来源；不能事后挑成功标签，也不能擅自增加加权/平均变换。需要这种变换时，另写明规则并资格化。评价按 task 和 lineage 分层报告；不能用更大的 raw row 数缩小不确定性。

### λ 与工作价格

原 [objective][O] 的真实目标为 `SUM loss + λ_N·SUM drift + p·N_r·edge_work`，除以 N_r 后有效 ridge 系数是 λ_N/N_r。建议固定 α 并用 `ridge_q24 = checked_mul(N_r, alpha_q24)`。原界限为 `0 < ridge_q24 ≤ 1_000_000·2^24`、`0 ≤ edge_price_q24 ≤ 1_000_000·2^24`。不允许饱和、静默四舍五入、按用户数缩放或用拒绝后的样本数重新优化 λ。[Ridge][H] 的条件/残差/parameter-delta 拒绝与 Q24 freeze 规则保持原样。[Selector][S] 实际调用 `fit_cell_head_ridge` 的 `FitObjective::Parent` 等权路径；代码另有 Retained anchor 权重，不代表本比较已经实现任意 cluster weighting。

一个可供审阅、尚未采用的有限候选集合是 `alpha_q24 ∈ {65536,1048576,16777216}`（α=1/256、1/16、1），`edge_price_q24 ∈ {0,256}`（p=0、1/65536）。对 1≤N_r≤256，该 λ_N 最大为 256，精确处于原界限内；六个设置预先冻结，不根据 final 选价格。这个具体草案只适用于下述 0–1 目标量纲，不能声称这些值已经是合适的硬件价格或最优超参。

每个成功 selector 设置原来就有两次 fit 和两次 fresh score，即 4N_r 次 base-encoder forward。六个设置为 24N_r，再另加 parent/upstream、selection、retention、final 和失败工作；flat_mask_matched 保持同计算，flat_full 和 Direct 按真实调用记录。共享的非线性特征只物理计一次，但必须同时披露每臂分配，不能免费送给某个 baseline。[P][F]

### 最小可以接现有数值 Cell 的任务

建议把下一研究限定为 **两个已冻结 producer 的 patch route 选择**，而不是让最多 16 维 affine head 假装直接生成任意代码。每个 task 的 action 0/1 指向预先固定的 producer 版本和具体 patch；y_j=1 仅在完整官方任务评价成功时成立，任务语义失败为 0，设施错误、未运行、丢报告或不确定退出为 UNKNOWN，并保留全尝试。

若该范围被采纳，可设置 action_width=2，targets 按原顺序为 `[2^24*y_0, 2^24*y_1, 2^23*(y_0+y_1)]`：最后一项是两动作均匀策略的价值，恰好满足原 `action_width+1` 与等权 value-loss 约定，不存在遗漏的辅助输出。每个 target 都需要两路实际完整结果；不能从 success-only SFT 或一个 empty-patch 结果补出另一路。最小方案对预分配训练行的 UNKNOWN 直接停止本轮 label admission，不缩小 N_r 重选样本，也不把 UNKNOWN 记 0。该草案尚没有两个已准入 producer，不能立即执行。

实际输入视图只允许相应 agent 当时可见的任务/仓库信息；不把 gold patch、隐藏测试结果或最终目标作为 feature。可以自主实现明确的结构特征适配器，或取得已固定的真实语义 encoder；两者的研究声明不同。无论哪种，所有列序、缩放、量化、训练限定预处理、upstream 输出与拒绝规则都要真实固定，且所有公平比较臂使用相同字节。

该首轮草案进一步固定实际路由为 action logits 的 argmax，平局选 action 0；原完整输出拒绝仍是拒绝，不能隐式调用另一个 teacher 补救。两个 producer 的原 patch bytes、完整尝试身份与成本须在拟合前固定。这是对已记录候选的离线路由研究，不是已完成的在线用户训练或实时生成新代码。

对于固定 z，selector 与正确 feature-matched flat 的函数和优化问题等价。[P][F] 因此 parity 是必要控制，不能将“优于数学等价 flat”作为成功目标。与 frozen parent 的增益可以说明有界适配是否有益；与较小 Direct 的差异必须披露容量差别。两者都不能直接证明自发多 Cell 组织或 foundation model。

### 效用、保留与真实成本

在同一新任务集合，记录 n01（基线失败、候选成功）、n10（基线成功、候选失败）、n00、n11、以及各类 UNKNOWN/refusal。完整分母、纳入规则和缺失界限必须预先固定；不得只保留两边成功执行的题。若所有 N_task 预分配任务都有完整两边结果，paired 增益为 `(n01-n10)/N_task`。有 m 个未完整配对任务时不得报告该完整集合的点估计；至少保留未决分母与保守界 `[(D_obs-m)/N_task,(D_obs+m)/N_task]`，其中 D_obs 仅累加已完整配对的差值。更窄界必须来自实际已知的一侧结果。不能把重复任务的多个 Cell 输出当成独立增益。

可供直接审阅的首轮主门是：唯一 primary comparator 为 frozen parent 的同一路由规则；selection 选出的唯一 candidate 冻结后，fresh final 上所有预分配任务必须有完整 paired outcome，且 task-weighted 增益与 group-weighted 增益均为正。按预先独立的 source/repo/issue 群组定义每组的平均 paired 差 d_g；在 5≤G≤20 的冻结组数下，使用单侧 exact whole-cluster sign-flip，枚举全部 2^G 种符号，按有理数精确计算 `p = count(mean(s_g*d_g) >= mean(d_g)) / 2^G`，包括相等情形；门为 p≤0.05。不得换组、丢 ties、用 Monte Carlo 替换或根据结果改权重。超过该 G 范围需预先另注册算法，不在运行后扩范围。

这项检验的解释依赖实际组的独立性和零假设下的 paired label-exchangeability；metadata hash 不能证明这些统计前提。任务加权和组加权结果都保留，不能把组内许多相似任务充作更多独立证据。由于只有一个事先选定的候选和一个 primary comparator，final 不再筛选六个设置；其余 arm/N/成本切片只作预声明的描述性结果。若需要多个推断性主张，必须先冻结其多重性处理，不能沿用本单主张门。

旧任务保留另为不可交易的 `n10_ret=0`，且无未决结果；原 digits 的 61 回退仍是原失败。这里给出的是可自主选择的待审门，不是已经完成的样本量/效能或统计资格。实际组数、群组来源、source/feature/evaluator 与完整成本都必须在任何候选结果读取前绑定；缺一个就不启动、不作有效性结论。

成本 ledger 覆盖数据/特征获取、parent/upstream、全部成功/失败/未选择 fit、路由、teacher、producer、evaluation、验证、网络和存储。整次 wall 与嵌套 wall 不相加；直接子进程 wait4 CPU 不等于 Docker daemon 所属容器 CPU，更不等于远端模型/GPU 成本。每项注明观测 owner、范围、单位、绑定的 task/patch/image/source/operation、以及 UNKNOWN。单位净新增成功任务成本只在 `n01-n10>0` 且相关成本范围完整时定义；否则不能声称得到更便宜的有用工作。

现有这些离线记录最多支持明确范围的工程、计算和有界任务结论。source hash、声明认证、schema 检查、Memory 存储成功或一个数学 parity 控制，都不能单独授权 useful-work 发币、产品采用或 final-use。不存在实际 worker/producer/owner 的全链证据时继续不付款、不采用；这也不恢复已暂停的 Chain 工作。

## 5. 具体候选、参数对照与停止预算

### 两条对照轨道，不混用“相同步数”

共同数学输入固定为 `z=[h;ReLU(upstream(h).action_logits)]`，D=d+u≤64，两个 action 加一个 value，即 m=3。完整 readout 的可训练自由参数是 P=3(D+1)，包括 bias；另有原冻结 uncertainty 整行的 D+1 个参数及 abstain threshold。原 evaluator 实际检查 action_width+2=4 个输出，不能仅执行三个被训练的输出。真实共享 encoder、upstream、全部冻结参数和获取/预训练成本另列，不算免费。所有比较保留同一 prior、列/行序、F64 拒绝边界和 Q24 规则。[B]

**轨道 A：原完整方法的数值等价。** selector 与 flat_mask_matched 各在六个设置执行相同 Direct/active 两个 fit 与两个 fresh score；每臂 12 次 fit、24N_r 次基础 encoder forward。对应候选各自的自由参数数相同，最终选择和拒绝必须相同。flat_full 单 active fit 和 Direct 单 fit 按原定义保留，诚实报告它们每设置只有一次 fit；不能靠漏算 selector 的第二次 fit 或给 baseline 填无意义工作来宣称 total-step 相同。[P][F]

**轨道 B：固定 active 模型的执行/组织对照。** 先对同一 z、prior、目标做一次相同原 fitter，得到同一组 P 个参数。比较以下四种组织；它们没有额外可训练 router 或隐含 expert 参数：

| 组织              | 冻结 recipe                                                                | 参数/步骤要求                                                                         | 当前实现门                                                                        |
| ----------------- | -------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------- |
| flat              | 原单完整 readout                                                           | P 个参数，一次 fit，一次原完整 score/evaluation                                       | 原 kernel 已有；新 task adapter 仍未资格                                          |
| additive ensemble | 按固定连续列区间将同一 W 切为 K=2 块，bias 仅归一块；输出为各块贡献之和    | 同 P，不独立预训专家，不另调组合权重；全局共同 ridge fit 后分区                       | 需要实现真实分区执行与等价拒绝控制，不能冒称已有                                  |
| fixed router      | 读取固定完整 partition plan，将每个输入路由到所有必要块且每块恰好一次      | 同 P、相同实际块求值总数；router 只组织执行，无可训练参数；自身 CPU/分发/队列成本入账 | 需要真实调度 owner 和完整性控制；不能用手填“已路由”事件                           |
| partitioned Cells | K∈{1,2,4}，仅在 K≤D 时使用同一列划分；所有 Cells 合起来恰好持有原 P 个参数 | 每次输入全部必要块必须完成；分布式只改变放置/并发，不增加参数、数据暴露或 fit 次数    | 当前单 ReLU 边不是通用多 Cell 执行器；必须另行实现/资格化，现状态 NOT_IMPLEMENTED |

这个 additive ensemble 是共同训练、分区执行的精确控制，不是声称吸收了多个独立大模型的能力。每一个原序 prefix 都必须保持原溢出/拒绝语义，不能只由最终和相同推出等价；一般而言，中途溢出后被相反符号项抵消的最终和仍必须拒绝。

**当前固定类型提供了可以避免逐项网络回传的具体证明。** 原 [head][B] 与 [batch][Q] 限定 `|feature|,|weight|,|bias|≤8·2^24=2^27`，原 head 的 D≤4096。因此每个乘积≤2^54，bias 的 Q24 放大≤2^51，任意原序 prefix 的绝对值≤`2^51+4096·2^54=2^51+2^66<2^67`，远小于有符号 i128 上限。这一证明在本协议更小的 D≤64 下同样成立，没有扩大协议预算。只要新 partition backend 完整保留原 type/shape/range/encoder/generation gates，原 arithmetic-overflow 路径在该有效输入域内不可达。

推荐首个实现只接受这些已经验证的 typed head/batch，由自己的实际计算产生不舍入的 i128 partial，bias 只归一块；协调者核完整、不重复覆盖后求和，最后一次原 Q24 division，并执行原 i64 转换、**最终 ±8 Q24 output-range 检查**与全部 action/value/uncertainty/abstain 逻辑。最终 output-range 仍可能拒绝，绝不能因 prefix 上界证明而省掉。这里不接受调用方任意 raw partial，也不把静态类型或摘要当作远端执行证明。

若将来放宽范围/维度、接收 raw partial 或换用其它后端，必须重新证明每个原序 prefix 的安全性，或恢复按原序返回/检查乘积项或经验证的 prefix-extrema 路径；不能延用上述固定上界。现有 Cell 接口若只返回已取整输出，仍不能直接求和充当本控制。新的内部执行边界与 owner/传输约束均须另行实现和资格化，当前继续 NOT_IMPLEMENTED。

分区后的 partial 传输（若需要原序路径则包含逐项传输）、完整性/边界检查、额外归约、消息和任务创建都有真实成本。基线只含一次原核时，不能把这些额外步骤从 total work 删掉，也不向基线塞无意义工作制造“总步数完全相同”。本设计匹配原数学参数、数据暴露和必需数值工作，同时分别计入新增组织成本；性能只能由完整实际测量判断。

以上为预声明的强等价控制：相同 feature bytes、同 P、同 fit/score 次数及原数值工作清单，另完整记录新增执行步骤，预期输出与拒绝逐项相同。并发导致 wall 变化不等于总训练计算减少，router/序列化开销也不能排除。若要训练路由器，必须从同一 P 预算扣除其全部参数，重新定义 feature/regularizer/cost 和非等价 baseline；不能在此 recipe 中偷偷加入它。

BP 与 ridge 的一个优化 iteration 不是同一种工作单位。本提案不以“各跑十步”宣称公平；后续优化器速度比较须固定同一个完整目标/参数/数据和达到的残差/保留门，记录所有 primitive work、实际物理总成本与失败。当前有界 ridge 和现存 1D 控制不能证明 BP 已被替代。

### 首轮草案预算与确定停止规则

以下是可供 root 审阅的**新离线 numerical campaign 上限**，不是更改当前官方 task harness、已有 native qualification 或旧科学门，也不是现在授权执行：

- distinct initial/upstream/adaptation training-row union≤256；每个 fit≤256 行、feature≤64、action=2。新 cohort 的实际训练/selection/retention/final 数与 IDs 还必须在 admission 后、候选结果前冻结；不足时拒绝，不能借用开发题或旧 final 补数。
- 至多六个 λ/price 设置；每种冻结 N 使用一遍原五臂 recipe，禁止自动重跑/追加搜索。selector/flat_mask 各 12 fits，flat_full/Direct 各 6 fits，拟定 additive ensemble 6 fits，合计 **42 个 fit attempts/该 N**；parent/upstream 另最多 2 个 fit attempts，首轮只选一个已冻结 N，故最多 **44 个 fit attempts**。所有失败同样占预算，副本/Cell 分区不增加免费 fit。任何额外 N 比较必须重新冻结完整总预算，不能附加在本轮后面。
- 固定原 Parent solver 的解析预算，而不把它叫物理 CPU：令 p=D+1、k=action_width+1，原 source 的 payload 是 `8(2p²+2kp+4p)`，terms 是 `N_r p(p+k)+kp+(p³-p)/6+(p+k)p(2p-1)`。对原最大 N_r=256、D=64、k=17，分别为 87,360 bytes 和 2,098,915 terms；建议每 fit plan 上限 90,000 bytes / 2,100,000 terms。对本两动作 readout 的 k=3，实际解析上界为 72,800 bytes / 1,747,655 terms。它们不包括 encoder、拷贝、哈希、构建或网络，不能取代下项真实总预算。[H]
- 轨道 B 为固定模型的同输入/同总数值工作对照，K=1/2/4 各一次，不为每个 partition 重新训练；共享 fit 的物理工作仅计一次，同时给每臂明确 allocation。它不额外调用 teacher、producer 或 final。
- 建议首轮 numerical campaign 为 CPU-only、至多两个 worker、一次 source/plan epoch、wall≤1,800 s、所归属进程总 CPU≤3,600 s、peak RSS≤2 GiB。真实测量/硬限制 owner 未接通时不能启动；这些上限不是已经测得的耗时或性能预测。
- label acquisition、外部 teacher、source/image 下载和实际 task evaluation 不在上述“小数值 fit 预算”内，但必须另有明确、非零成本的完整 campaign 预算与 owner 证据后才可准入。没有这些预算时整个科学 run 仍 BLOCKED，不能先执行再把它们当免费预处理。当前官方单题 harness 原 2,100 s / 120 s cleanup reserve 继续独立保留。
- 任一 source/artifact/input/owner 绑定不符、old-pool/development/final 冲突、训练 label UNKNOWN、预算到期、数值拒绝、artifact 不完整、owner 过期或写入不确定，都停止该 epoch并保存原件。数值拒绝是实际拒绝结果，不能换 α、增加容限或偷偷改为另一臂；一次 final 消耗后只接受/拒绝，不能用该结果再调参。

## 6. 下一份最小可交付物

建议先准备一个单独、不可执行的 metadata 修订草案：完整 20 行 decision/evidence/dependency 映射、上述 exposure identity 清单与角色规则、N/λ/目标映射规范、所有原门和 false authority。保留原 PROTOCOL 与历史 readback，不靠减少 missing 计数报进展。这个阶段不需要新模型或旧 final。

**可以现在并行实现接口与纯结构拒绝控制。** 具体先准备固定 visible-input 的输入类型、恰好两个 producer 的 task/patch/source/operation 绑定、目标向量的严格顺序/单位/UNKNOWN 拒绝，以及 encoder 只可读取的视图。使用显式 authored schema/control，不构造两个真实 producer、不把 fixture 的成功标志当外部结果，也不运行模型或访问 final。可以覆盖缺字段、重复 producer/operation、patch/input/image 错绑、role 冲突和 label 未决等拒绝；这些纯结构控制不需要等待官方单题成功。

当前官方 evaluator 的真实最小资格与上述源实现并行推进，失败原样保全。只有实际 task outcome、可核成本、来源许可与 owner 都成立后，才允许准入真实 target/feature 样本并开始训练、retention 或 final。接口源的完成与真实数据资格分别记录。随后取得/建立真实 parent/upstream/producer artifacts、新 final owner 和独立任务群组；私人数据用途与独立授权没有证据时仍 UNKNOWN，不包装成设计常量。

[P]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a548886d6f5adf3fc2e1d1b9bdb001dfd6227813/qualification/cell-edge-science-protocol-20261201-fadf/PROTOCOL.json
[C]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a548886d6f5adf3fc2e1d1b9bdb001dfd6227813/qualification/cell-edge-science-protocol-20261201-fadf/preflight.cjs
[R]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a548886d6f5adf3fc2e1d1b9bdb001dfd6227813/qualification/cell-edge-science-protocol-20261201-fadf/PREFLIGHT_READBACK.json
[F]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25243712e3c04a811eb1b3b0002a7bf1c8b5214b/qualification/cell-edge-flat-evidence-20261201-fadf/README.md
[O]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e6325ee1040e3ada1a5424e502e4b840edb8b941/codex-rs/hepta-neuron/src/cell_edge_objective.rs
[H]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e6325ee1040e3ada1a5424e502e4b840edb8b941/codex-rs/hepta-neuron/src/cell_head_ridge.rs
[S]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e6325ee1040e3ada1a5424e502e4b840edb8b941/codex-rs/hepta-neuron/src/cell_edge_selection.rs
[B]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e6325ee1040e3ada1a5424e502e4b840edb8b941/codex-rs/hepta-neuron/src/cell_head.rs
[Q]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e6325ee1040e3ada1a5424e502e4b840edb8b941/codex-rs/hepta-neuron/src/shared_encoder.rs
[T]: https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7845
