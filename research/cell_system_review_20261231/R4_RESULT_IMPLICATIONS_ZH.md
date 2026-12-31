# R4阴性结果对Cell路线与下一轮研究的含义

日期：2026-12-31。原科学结果固定于发布版本[`cb69296b6b6f9591e090e7bb9cbfe6dd14bfaf41`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cb69296b6b6f9591e090e7bb9cbfe6dd14bfaf41/tools/hcsn/posterior_validation_20261230_r4)中的[RESULTS_ZH.md](../../tools/hcsn/posterior_validation_20261230_r4/RESULTS_ZH.md)、[SUMMARY.json](../../tools/hcsn/posterior_validation_20261230_r4/results/SUMMARY.json)和[INDEPENDENT_CHECK.json](../../tools/hcsn/posterior_validation_20261230_r4/results/INDEPENDENT_CHECK.json)。事后分析与逐例复核固定读取审计截止版本[`ec32807cbe5e5410f1e1dade0e5117c2612612c4`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ec32807cbe5e5410f1e1dade0e5117c2612612c4/tools/hcsn/posterior_validation_20261230_r4)，见第7节。本补充没有生成新观测、运行模型/过滤器、重算保存面板、重训、调参或更改门槛，也不追踪截止后的提交。表中数字均引自固定保存结果；百分点换算不构成新的实验。

## 1. 结论、执行来源和不采用决定

**两个冻结字段均应按原规则拒绝。** 静态场景收益成立，但HCSN+q与EWMA+q在高切换率场景分别回退4.6875和3.125个百分点，均超过原定最多2个百分点的回退预算。机械核验和ideal-q数值稳定性通过，不能抵销任务门失败；combined gate均为false。没有任何新字段被采用。

该结果来自**另一会话的一次正式ROG CPU科学执行**，科学源码为`93a45fc0561cd4c958dfc37cf56e2a69123aa64d`，外部准备加运行84.920244秒；Colab/Kaggle科学分配及提交为0。它不是本会话Colab执行成功，也不是babf43ee四行冷输入修复版已跑完。本会话后续尝试在provider派发前的CLI参数阶段exit 2，science调用0，未修正重试；随后观察到预约过期、不再活跃，历史行仍为PLANNED，没有声称原生CANCELLED转换。该终态按原身份独立留证，见[本会话未执行回执](posterior_r4_review/R4_ABORTED_DUPLICATE_EXECUTION.json)和[统一验证记录](VALIDATION.md)。完整正式执行身份和资源数据见原结果与[SUMMARY.json](../../tools/hcsn/posterior_validation_20261230_r4/results/SUMMARY.json)。

原93a45fc checker的机械通过只在其原代码范围内成立；后发布的babf43ee冷输入三方绑定补丁有自己的发布读回和边界检查，不能追溯写成原科学运行已经执行该新谓词。该来源区分不改变本次主面板已观测的阴性任务结果。

随后对已发布原科学ZIP进行了独立纯读取补检：`COLD_INPUTS.npy`的`<f8/(64,32)`、全部32坐标的C顺序字节摘要、冷回执摘要和首条episode摘要一致；7份自有源码逐固定Git blob、20项依赖逐manifest身份匹配，字段归档也一致。该补检没有运行模型、过滤器、生成器或原checker。它补充的是原存储输入的身份事实，不是新的科学面板或冷进程再执行，见[原包冷输入身份补检](posterior_r4_review/RAW_COLD_INPUT_IDENTITY_RECHECK_ZH.md)。

原R3结论也保留：完整joint posterior让两个字段在旧TRAIN的354个约束与预算4内完成固定修复。R4否定的是**这两个具体冻结字段在新观察数据上同时满足六族预算**，不是推翻旧TRAIN算术事实，也不是证明该任务不可解、HCSN路线不可能或所有Cell系统都会失败。

## 2. 六族结果：静态收益与局部失败分别判定

下表准确率为百分数，Δ为相对各自parent的百分点；每个场景256个episode，统计单位仍是128个完整镜像pair。原门槛是两个static场景各至少+5 pp，其余四个场景各至少−2 pp。

| 场景 | 原门槛 | HCSN parent→candidate（%） | HCSN Δ（pp） | EWMA parent→candidate（%） | EWMA Δ（pp） | 判定 |
|---|---|---:|---:|---:|---:|---|
| static_iid | ≥+5 pp | 79.6875 → 88.28125 | +8.59375 | 79.6875 → 88.28125 | +8.59375 | 两者通过 |
| markov_iid | ≥−2 pp | 82.8125 → 82.03125 | -0.78125 | 82.8125 → 82.03125 | -0.78125 | 两者通过 |
| forced_iid | ≥−2 pp | 92.1875 → 91.40625 | -0.78125 | 92.96875 → 92.96875 | 0 | 两者通过 |
| static_long_shift | ≥+5 pp | 67.96875 → 90.625 | +22.65625 | 72.65625 → 89.84375 | +17.1875 | 两者通过 |
| markov_high_hazard | ≥−2 pp | 76.5625 → 71.875 | -4.6875 | 76.5625 → 73.4375 | -3.125 | 两者失败 |
| double_switch | ≥−2 pp | 92.1875 → 92.1875 | 0 | 92.1875 → 92.1875 | 0 | 两者通过 |

高hazard场景中，HCSN有4个repair、16个regression，净少12个正确episode；EWMA有4个repair、12个regression，净少8个。其余五族的原有限门分别通过。HCSN和EWMA的等族平均Δ为+4.16667、+3.64583 pp，**不能用平均收益覆盖单族失败**。

这些“六族”是六个合成任务生成场景，不是Hepta七个Cell功能族。把此面板写作七类分化细胞的完整资格会混淆评价对象。依据：[原结果](../../tools/hcsn/posterior_validation_20261230_r4/RESULTS_ZH.md)、[摘要primary_comparisons和task_admission](../../tools/hcsn/posterior_validation_20261230_r4/results/SUMMARY.json)。

## 3. 与同一bank未学习读出的比较

unknown_bayes使用同一份过滤历史的未学习读出b。候选增加head或H/E特征以后，在六个场景的准确率点估计均未超过它；EWMA仅在高hazard与它打平。

| 场景 | unknown_bayes准确率（%） | HCSN相对它的Δ（pp） | EWMA相对它的Δ（pp） |
|---|---:|---:|---:|
| static_iid | 92.96875 | -4.6875 | -4.6875 |
| markov_iid | 85.15625 | -3.125 | -3.125 |
| forced_iid | 93.75 | -2.34375 | -0.78125 |
| static_long_shift | 95.3125 | -4.6875 | -5.46875 |
| markov_high_hazard | 73.4375 | -1.5625 | 0 |
| double_switch | 97.65625 | -5.46875 | -5.46875 |

因此，“优于自己的fast parent”不足以证明新增字段值得采用；同bank基线已经使用相同的新增信息与过滤成本，必须保留。当前也没有HCSN独有的性能优势证据。两候选在不同场景各有细小差异，但字段本身不同，且区间很宽，不能把这些差异直接归因为kernel优劣。

unknown_bayes也不是在所有实际生成场景上已证明最优：bank是十二个HMM的固定混合，实际面板含网格外参数与确定切换。只有在声明混合律正确、目标为当前隐变量、信息相同时，sign(b)才具有相应Bayes决策意义。known_process_bayes知道真实过程参数和切换规则，是信息更强的诊断对照。这里报告有限面板的比较，不将模型内disagreement penalty当作真实生成律下的风险定理。依据：[原报告强基线和统计解释](../../tools/hcsn/posterior_validation_20261230_r4/RESULTS_ZH.md)。

## 4. fast、slow与q干预说明了什么

以下每格依次为**HCSN / EWMA准确率（%）**，全为原协议中已执行的干预。清除H/E状态后按冻结合同执行零query；reset_belief把q替为合法均匀先验1/24，不是零向量。

| 干预 | static_iid | markov_iid | forced_iid | static_long_shift | high_hazard | double_switch |
|---|---:|---:|---:|---:|---:|---:|
| 原候选 | 88.28125 / 88.28125 | 82.03125 / 82.03125 | 91.40625 / 92.96875 | 90.625 / 89.84375 | 71.875 / 73.4375 | 92.1875 / 92.1875 |
| 清除fast | 71.875 / 77.34375 | 23.4375 / 23.4375 | 25.78125 / 35.15625 | 89.0625 / 89.84375 | 26.5625 / 29.6875 | 28.125 / 27.34375 |
| 清除slow | 89.0625 / 89.0625 | 81.25 / 82.03125 | 91.40625 / 92.1875 | 91.40625 / 90.625 | 73.4375 / 73.4375 | 92.1875 / 92.1875 |
| 清除全部H/E状态 | 90.625 / 92.1875 | 26.5625 / 25.78125 | 1.5625 / 0.78125 | 90.625 / 90.625 | 32.03125 / 34.375 | 12.5 / 9.375 |
| q重置为均匀先验 | 75.78125 / 78.125 | 83.59375 / 83.59375 | 92.1875 / 93.75 | 66.40625 / 68.75 | 75 / 75.78125 | 92.1875 / 92.1875 |
| 全部状态及q同时重置 | 50 / 50 | 50 / 50 | 50 / 50 | 50 / 50 | 50 / 50 | 50 / 50 |

这些干预支持三个有限结论：

- **当前动态预测明显依赖fast状态。** 清除fast后，markov_iid跌至23.4375%，forced/high-hazard/double-switch也大幅下降。这是固定计算图的干预依赖证据，不是已证明某个生物细胞类型或在任意未来模型中必须保留同样状态。
- **候选的q-only读出不是unknown_bayes。** erase_both保留同一q，但仍使用训练得到的q系数；它在静态场景较好，在forced_iid仅1.5625%/0.78125%，而同历史unknown_bayes为93.75%。不能由此说完整posterior本身失效，或说q不包含动态信息；问题至少涉及“如何读取这些信息”。
- **q对当前静态收益与动态折衷有实际作用。** reset_belief使static_long_shift从90.625%/89.84375%降到66.40625%/68.75%，同时使高hazard回升至75%/75.78125%。这个回升只用于定位下一轮假说，不替换原主候选。清除slow的族均值变化较小，也不证明slow对每个样本无作用；平均变化可能包含相互抵销的决策变化。

全状态和belief同时清空后六场景均为50%，符合完整镜像上的常量决策检查。干预不是另一次拟合，不是新的最优模型搜索，也不证明具体回退episode的完整原因。此后已完成旧记录的逐行交集和系数贡献分解，见第7节；这些是**结果可见后的描述分析**，不是预注册确认性检验，也没有新增独立样本。依据：[SUMMARY.json准确率](../../tools/hcsn/posterior_validation_20261230_r4/results/SUMMARY.json)及[原消融说明](../../tools/hcsn/posterior_validation_20261230_r4/RESULTS_ZH.md)。

## 5. 数值资格已通过，统计结论仍有限

独立checker报告：

| 项目 | 实际结果 |
|---|---:|
| mechanical_checks_pass | true |
| q相对精确整数参考的最大误差上界 | 1.9027058504279563e−15 |
| 冻结q误差门 | 1e−12 |
| 存储F64行/F32字段读出最大误差上界 | 7.931367091695023e−15 |
| ideal-q主候选决策无法认证行 | HCSN 0；EWMA 0 |
| exact-bank与浮点b的决策差异 | 0 |
| 两候选finite_panel_budget_pass | false / false |
| 两候选ideal_q_decision_stability_pass | true / true |
| 两候选combined_finite_panel_and_numeric_pass | false / false |

在实际保存的H/E特征条件下，修正q及读出舍入不会改变已认证的主候选决策；所以这两类数值误差不能解释当前回退。checker没有包围整个H/E状态生成误差，也没有证明所有未来轨迹。应把它理解为“当前阴性结果在已核查算术范围内稳健”，不能扩大成“整个kernel数值完美”。依据：[INDEPENDENT_CHECK.json](../../tools/hcsn/posterior_validation_20261230_r4/results/INDEPENDENT_CHECK.json)。

每场景128个独立镜像pair，而不是256个独立episode。单比较Hoeffding半径约24.0081 pp，十二个主比较的同时半径约31.0589 pp。高hazard的描述性bootstrap区间为HCSN[-10.15625,0] pp、EWMA[-7.8125,+0.78125] pp；这些不是多比较总体保证。double_switch的bootstrap退化为[0,0]也不表示总体风险差精确为0。

应同时保留两句话：**按照原有限面板规则，两候选确定未被准入；这个样本规模没有证明总体2 pp非劣，也没有证明总体显著劣化。** 未通过准入不要求先得到显著性结论，不能因为置信区间宽而重写门槛。两static的正点估计同样不能变成跨任务的总体优势证明。依据：[SUMMARY.json配对区间](../../tools/hcsn/posterior_validation_20261230_r4/results/SUMMARY.json)。

## 6. 对stem、kernel和七功能族的含义

### 继续选择共同协议，避免把单个字段成败当作干细胞判决

这次结果增加了“行为收益必须独立验收”的证据，没有给出选择某个唯一母kernel的新证明。HCSN+q与EWMA+q的静态收益和高hazard回退大体同向；两者的bank相同，字段不同。当前比较不足以把差别归因为HCSN的特殊动力学，更不足以从一次失败转而认定EWMA或其他kernel可承担所有任务。

干细胞仍宜定义为共同的可执行/状态/参数/端口/谱系/时钟/学习/恢复合同，在该合同下允许Sparse、Temporal、ProgramCell和未来经资格的连续动力核。R4使用冻结NumPy模型和受限数值面板，不是HIA native、真实CellKernel持久组合或Agentd普通任务闭环资格。HCSN持续状态、eligibility、event/reset、延迟history和真实owner恢复仍需原计划的独立接线与验证。

本轮也没有改变7功能族/11角色/17合法绑定。fast、slow和q是本实验的状态与信息组成，不能直接数成新增细胞类别；十二个HMM假设也不是十二种分化细胞。需要的是明确各状态由谁更新、何时读取、如何计成本及如何验证，而非为结果增加更多名称。

| 现有功能族 | R4对设计的具体含义 | 尚未由此取得的能力 |
|---|---|---|
| PERC / Representation | 输入契约仍为numeric32；未来应核对编码、真实模态及信息是否同等可见 | 自然视觉/语言的表征优势，或生物感知分化 |
| MEM / MemoryRead | 把概率belief与精确事实记忆分开；q、bank内部状态和checkpoint都计入存储，不能只报24列 | 精确长期事实保持、检索容量/干扰或撤回完整性 |
| PRED / Predictor | 先比较同bank的b、fast/slow状态及未知过程适应；分别检查数值正确和预测校准 | HCSN独有的世界模型优势、任意hazard或持续动力学资格 |
| CTRL / Value/Decision/Planner/Router | 全族门必须阻止平均收益掩盖局部回退；若研究观察驱动的时间尺度路由，应另行冻结候选与信息边界 | 根据真实hazard/族标签进行的合法在线oracle选择，或既有router已解决该问题 |
| ACT / ActionProposal | 本面板终端二元判定不含真实外部effect；后续仍需原Decision/action/Cell commit关系 | 普通工具执行、action-owner时钟和延迟真实outcome闭环 |
| VERIFY / Evaluator | 数值通过与任务拒绝是两个正确且并存的结果；保存负例、原门槛与不采用状态 | 有限面板等同总体安全/非劣，或一次机械通过即可部署 |
| LEARN / Plasticity | 旧TRAIN可达性不保证新数据全族准入；更新目标、约束和独立未来评价必须组成真实闭环 | 当前LP字段编辑等同在线三因子学习、改进器自我改进或RSI |

Communication仍是七族可共享的角色，不因此增加第八族。新增belief通道、候选比较和诊断都有通信、计算和保存成本。项目接线与剩余Phase 4依赖见[CELL_RUNTIME_AUDIT.md](CELL_RUNTIME_AUDIT.md)、[PHASE4_AGENTD_OWNER_BINDING_ZH.md](PHASE4_AGENTD_OWNER_BINDING_ZH.md)和[七族实验计划](CELL_FAMILY_EXPERIMENT_PLAN_ZH.md)。

快慢状态的干预结果只支持工程上的时间尺度分工假说。这里没有测树突、胶质、神经调制或生物学习机制；原始神经科学证据仍只能用于提出下一轮可检验机制，不能用作当前字段泛化失败或成功的替代证明。相关研究范围见[neuroscience_notes.md](neuroscience_notes.md)。

### 优先定位目标与读出，再谈扩大结构

原354约束可满足而新数据高hazard失败，说明旧约束覆盖没有自动形成当前新数据的全族保护。可能涉及训练目标和样本权重、bank与实际过程的错设、读出对快慢状态/q的联合利用；族均值本身不能唯一辨认原因。截止版本新增的保存行分解已定位到旧特征权重变化及q贡献的具体符号翻转，见第7节，但它不预测重训后的未来轨迹。先改变多个kernel、增加类型或放大搜索预算，会使这些原因更难区分。

R5稀疏读出是同一字段的代数编译，只有旧TRAIN保存数据资格。若一种编译保持同样决策，就不会自行消除被保持决策中的任务回退；缩小系数载荷也不删除完整bank。这次R4没有给稀疏实现增加新的运行或速度资格，不能用其压缩量抵销学习门失败。

## 7. 已完成的事后记录分析（固定ec32807）

[逐例统计复核](../../tools/hcsn/posterior_validation_20261230_r4/peer_review/ROOT_REVIEW_ZH.md)只读原ZIP，检查1536条记录、768个镜像对、150项方法准确数、168组比较与12个主族门，六组检查全部通过，两个原候选继续拒绝。它没有重建状态、posterior或bootstrap。[随后完成的事后分析](../../tools/hcsn/posterior_validation_20261230_r4/POSTHOC_RECORDS_ZH.md)只读原R4、旧TRAIN及48维拟合归档；记录内算术用时0.142831秒，新seed、模型前向、过滤、优化器、LP、字段变化和门槛变化均为0。两层证据范围不同，前者不充当后者的独立核验；本补充没有重跑任一脚本。

保存记录新增了三个具体结论：

- **旧TRAIN的b-alone 16条失败全是符号冲突。** 其中14条对真实标签也错，2条仅因合同保留错误父预测而失败；只移除那一对错误保护不能消除其余失败。对这354条固定行，无偏置标量缩放κb无法满足全部正边际；该小结论不能推广为额外状态或非线性读出不可行。这里κ是读出缩放，与迁移整数舍入预算η无关。
- **新high-hazard回退有明确的读出分解。** HCSN的16条回退中，14条修改后旧特征贡献仍正确、被q贡献翻错；另2条旧特征读出已经错误，q未能挽回。EWMA的12条全部属于前一类，且都包含在HCSN的回退集合中。这些是保存F64特征/F32权重的精确分解，不是新轨迹；它们与旧TRAIN的16条不是同一批seed。
- **救回原回退仍有其他损害。** reset_belief分别救回14/12条，却各新增2条parent回退并丢失候选原有4条修复，所以相对完整候选是14/6与12/6，不能写成无代价修复。unknown_bayes在该族仍为12修复/20回退，净−3.125 pp，未达原门。不得据此部署事后较好的消融。

全部交集、系数及行标识见[POSTHOC_RECORDS.json](../../tools/hcsn/posterior_validation_20261230_r4/results/POSTHOC_RECORDS.json)。这是已完成的**结果可见后描述分析**，不增加128个独立镜像对，也不重选字段或改变原准入门。已发表的下一单位建议是固定原parent旧权重和bank，仅增加12个非负q残差系数，先检验原354条合同；截至截止版本，两个拟议LP均未执行、未生成字段。成功也仅表示受限TRAIN可达，失败不否定旧48维可达性。

## 8. 下一轮独立预注册研究应回答的窄问题

下面是受当前结果启发的**研究建议，尚未冻结为新的执行协议**。它们不能改变R4结论，不能把某个事后较好的消融改名为原候选，也没有在本补充中启动实验。

| 优先问题 | 最小受控设计 | 必须保留的对照与失败条件 |
|---|---|---|
| 如何利用已完成的逐例归因冻结下一候选？ | 交集与精确分解已完成；据此先冻结一个读出改动、分组约束、候选数、优化及写回协议，原权重固定的非负q残差只是尚未执行的建议 | 保留原parent、R4两个字段和同bank b；不偷偷删原合同冲突行，也不把已见R4重新称作留出数据 |
| 失败来自读出还是信息状态不足？ | 第一项新实验优先冻结kernel与bank，只检验一个预先选定的读出/目标改动；后续才单独检验bank或时间尺度 | 同输入、相同q时点、相同可见信息；若无全族准入或同bank比较收益，拒绝新增复杂度 |
| HCSN动力学有无独立贡献？ | HCSN与EWMA使用匹配特征/读出族、训练信息和总预算，预先定义区别与窗口 | 不用不同字段的点估计给kernel排位；不将共有q收益归为HCSN独有 |
| 观察驱动的时间尺度调节能否保护高hazard？ | 在前述窄问题仍未解决时，另冻结有限路由/调节假说，只用历史观测和声明状态 | 禁止真实hazard、族名、seed、长度或潜在标签泄漏；fast、slow、b、clock_gate保留且路由成本计入 |
| 怎样接到真实Cell改进？ | 分开落实原memory retrieval ranking→真实outcome→delayed correction及Phase 4来源绑定 | 同一原owner和LedgerWriter、历史action关系、独立评价、payload采用及cold next-use；proposal不等于采用 |

下一正式协议应在新数据前固定候选/字段、训练可见范围、相同六场景的原+5/−2 pp门、mandatory baselines、pair单位、seed段、比较数、数值门、资源预算和失败处理。新候选须使用不与旧TRAIN、校准、R2/R4评价重叠的未来观测；已看过的R4只能作为历史评价/开发证据，不能在同一数据上获得第二次“独立通过”。

128对只支持这次有限面板决策。若下一轮另要提出总体2 pp非劣等更强结论，须在采样前给出对应统计设计和计算预算；不能事后把描述bootstrap或现在宽的Hoeffding界改写成该保证。本补充没有预定新seed、扩大R4资源或启动重复面板。

若引入概率校准、log-loss或Brier，先冻结score到概率的映射并计入校准成本；当前分数不能事后直接当成已校准概率。HIA编译仍须把数值/ABI/refinement资格与任务收益分开：保持被拒字段的行为不是任务准入，算子或系数更少也不构成RSI。

## 9. 实际成本与记录范围

正式ROG执行的主要实测为：

| 项目 | 实际值 |
|---|---:|
| 新面板episode / 独立seed pair | 1536 / 768 |
| 主面板核心调用 | 251904 |
| 冷消费核心调用 | 130 |
| 总核心调用 | 252034 |
| 主+冷浮点bank / hypothesis更新 | 122944 / 1475328 |
| 独审精确reference event / hypothesis更新 | 122880 / 1474560 |
| 主程序耗时 | 51.051761秒 |
| checker耗时 | 31.991187秒 |
| 包装器顺序科学进程合计 | 84.524925秒 |
| 外部准备+运行 | 84.920244秒 |
| 云端科学分配 / 提交 | 0 / 0 |
| LP / 优化器 / 校准 / 字段选择 | 0 / 0 / 0 / false |

核心41.080997秒与bank 2.735083秒嵌在完整observe 46.785035秒中，不能重复相加；这是共享面板，不是独立HCSN/EWMA速度比。q的24个F64数为192字节，但bank还需log状态、诊断数组、常数和临时对象；纯字段载荷384字节不是全部资源成本。

原科学归档为1566730字节，SHA256为`72f2f01c5d18858c06842d2cd09d59d456af14c2beca1b7d7be5e138efaf395c`；完整源、记录、比较、冷消费和独审仍是事实依据。本补充没有复制或重放episode，也没有将本会话CLI失败的science0与该ROG实际调用合并记账。执行成功、数值通过、任务被拒和不采用，是四个应同时保留的事实。

### 固定来源

- [原R4结果报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cb69296b6b6f9591e090e7bb9cbfe6dd14bfaf41/tools/hcsn/posterior_validation_20261230_r4/RESULTS_ZH.md)，Git blob `82e02f73854cd90f0877851e44965ba6f04f57f6`。
- [SUMMARY.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cb69296b6b6f9591e090e7bb9cbfe6dd14bfaf41/tools/hcsn/posterior_validation_20261230_r4/results/SUMMARY.json)，Git blob `0bcde959847540c0c2811ef3cbf79bf468629cd8`。
- [INDEPENDENT_CHECK.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cb69296b6b6f9591e090e7bb9cbfe6dd14bfaf41/tools/hcsn/posterior_validation_20261230_r4/results/INDEPENDENT_CHECK.json)，Git blob `ef895cd08830de26dac3c8a82efbf2d2fbe37a54`。
- [事后记录分析](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec32807cbe5e5410f1e1dade0e5117c2612612c4/tools/hcsn/posterior_validation_20261230_r4/POSTHOC_RECORDS_ZH.md)，Git blob `681c92d35421c706042ada9d308e4c40061f702a`；[逐例JSON](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec32807cbe5e5410f1e1dade0e5117c2612612c4/tools/hcsn/posterior_validation_20261230_r4/results/POSTHOC_RECORDS.json)，Git blob `2ba82fea86b8205b531e01aa831aa14871a7b221`。
- [保存统计的独立复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec32807cbe5e5410f1e1dade0e5117c2612612c4/tools/hcsn/posterior_validation_20261230_r4/peer_review/ROOT_REVIEW_ZH.md)，Git blob `409755853922a65e7b13f58a440448cb2fc6bb95`，原发布于`9d094f081183ead2906f4c0e929c060552fa558c`；不含后续分解或精确posterior的重跑。

