> 固定快照：这里只描述8774→7ef截面，不是当前待办。后续成果见[当前台账](../BLOCKER_REGISTRY_20270101_ZH.md)。源码/证明的实际审阅深度按本文件第1节与source_receipts.json记录。

# HCSN 主干增量审计：8774 → 7ef5

本次确认，主干新增了有限观察额度、成功槽／尝试槽分离、32 位 stored-Bellman 任意先验、bulk 原生完整帧、PRED 联合状态诊断及连续先验参考。继续使用早期“native=0”“只有一个任意先验构造器”“PRED 诊断均未执行”的总括，会重复已经完成的工作。尚未闭合的核心是完整状态的确定物理时间传播、多通道可执行求解与缓存编辑、真实观察接受关系、原 owner／费用／截止的组合，以及同目标任务收益。

## 1. 固定范围和读取深度

仓库：`TrillionniumFoundation/hepta-private-ci`。基线 `8774b736d7b4a78eee98dd594f6e3f24c14e17d9`；本报告截面 `7ef551bb88742cd8bf49d4dc5d80469ddc4505ed`。全部链接都固定于该截面；父任务随后新增代码不包含在本报告中。

| 项目 | 本次覆盖 |
|---|---:|
| 基线／当前完整 blob 路径 | 42,016 / 45,391 |
| 增量提交 | 294 |
| 全树文件变化 | 3,393 = 3,375 新增 + 18 修改；无删除 |
| `tools/hcsn` 一级目录 | 190 → 199；46 个模块内文件新增、1 个导航修改 |
| 直接路径关键词命中变化 | 115；只是初筛，不是完整语义相关集 |
| 完整 Rust 增量 | 12 文件，553 行 diff，已全文读取 |
| 精确原文保留 | 57 文件，1,035,377 字节；Git blob 57/57 一致 |
| 本审新增科学／模型／native／Rust 测试 | 全部 0 |

初次 GitHub compare 的文件表被截在 300 条，已用两端完整 `git ls-tree` 替代，不能拿 300 当全量。3,393 变化中，`research/ndu_portfolio_continuation_20261229` 为 3,094，`research/cell_system_review_20261231` 为 215，`tools/hcsn` 为 47，其余为 Rust 12、HCSN hub 2、任意先验研究 7、有限观察研究 16。完整目录和 blob 清单见 `delta_all.json.gz`、`main_module_catalog.json`。

本次只读主干增量与选定依赖。没有重做上一轮跨仓／所有分支审计，没有把 45,391 路径清点写成 45,391 文件逐行审读，也没有全文审读全部 1,057 个 HCSN Python 文件或全部 NDU 新增材料。原始私密执行 ZIP、设备权限和未保存终态没有在此重新取回。精确读取等级在 `source_receipts.json`。

## 2. 已完成成果与各自资格

| 研究线 | 当前已有结果 | 不能跨越的范围 | 来源 |
|---|---|---|---|
| 32位 stored-Bellman 任意先验 | 已发布13头70行/448新稠密参考系统；59拒绝；仅同进程保存恢复 | 不同schema、输入预算、source/runtime和State；不能替换64位规范实现或继承其资格 | [固定证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/hcsn_arbitrary_prior_stopping_20261231/qualification01/RESULT.json) |
| 硬剩余观察额度 | 6328检查；53原头536行；保持剩余额度的rebase；本资格不含native | H<=64是资源合同，实际主H为0/1/3/6；原owner当前性和费用未由裸row证明 | [固定证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/hcsn_binary_stopping_field_20261231/FINITE_OBSERVATION_RESULTS_ZH.md) |
| 成功槽h与尝试槽a | 1800 posterior+1800 joint-history，54枚举查询/18972策略，一次实际资格 | H<=3,A<=4；已知label-independent eta；reference不是持久compiler或真实观察owner | [固定证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/cell_system_review_20261231/finite_attempt_reference_r1_results/RESULTS_ZH.md) |
| bulk有限头完整原生帧 | 2 emit/6 CoreVM/6 admission native/1 owned native；15节点10坐标；272旧字节复核 | 固定root query b=1/2,p=3/4,c=1/64,h=3；不是H64全域或Cell/Agentd采用 | [固定证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/cell_system_review_20261231/finite_native_bridge/FULL_FRAME_R1_PUBLIC_RESULT.json) |
| 多通道与缓存吸收算子 | 理论与独审已完成；稿件明确无新执行、下一步为新schema/实现 | 完整路径扫描只找到同名目录两篇理论；本审未全文搜索全部1057 Python，故不作全仓源码阴性证明 | [固定证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/hcsn_multi_observation_parameter_field_20261231/INDEPENDENT_REVIEW_ZH.md) |
| 全活动/不应期resolvent | 基线之前已发布binary64正核参考、独立BVP和大距离修复；本增量未修改 | 固定q与固定参数；不是确定时刻任意分布、全链路区间或生产native | [固定证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/tools/hcsn/stateful_resolvent_20261231_r18/NUMERICAL_REFERENCE_ZH.md) |
| 确定物理时间全状态层 | 固定7ef树内只有七个文档/JSON；本增量未修改 | 父任务正在单独实现transient层；本固定截面不包含那些未发布工作 | [固定证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/tools/hcsn/stateful_linear_operator_20261231_r19/SOURCE_MODEL_QUALIFICATION_DESIGN_ZH.md) |
| PRED新联合状态诊断 | 两族各64seed镜像，共256流/16384观察；两actor forecast/step/outputs各32768 | 描述性rho消融，非原十族采用门；不会修复旧512行UNKNOWN的证据 | [固定证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/cell_system_review_20261231/pred_fresh_diagnostic_r1/RESULTS_ZH.md) |
| 连续参数先验短流参考 | 765案例73686比较/196602精确路径权重；三个shape、前缀0..7 | 不等于全部64步、4096shape、任务收益或native资格 | [固定证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/cell_system_review_20261231/pred_continuous_prior/math_qualification_r0/RESULTS_ZH.md) |
| T64整数观察计数Core v9候选 | BigInt独立组合oracle已运行；96枚举frame/65520 latent paths，9二进制frame | official HIA parse/compile/VM/native/owner仍0；需真实v9与完整帧门 | [固定证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/cell_system_review_20261231/pred_count_kernel/COMBINATORIAL_ORACLE_RESULT_R0.json) |
| 原owner借用终态视图 | 保留阶段组合122库用例+2集成通过；五个受测源与7ef逐字相同 | 并非clean-current-main整合资格；只读物理终态不等于有效观察或当前动作许可 | [固定证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/cell_system_review_20261231/terminal_read_qualification/RESULTS_ZH.md) |
| 完整Rust候选整合 | 旧39源构建缺MODULES.json，tests0；声明输入已补、57源format-only通过 | 后续五库/两capture门尚未运行；不能据此称当前main编译失败或已经通过 | [固定证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/cell_system_review_20261231/canonical_rust_materialization/CLEAN39_R3_PUBLIC_TERMINAL.json) |

### 有限 native 的状态必须按实现身份串起来

旧 `finite_observation_native_bridge` 的 host-only R1，旧普通内核 R2 的 10,000,001 步失败，随后 bulk 编译与三例数值资格，最终完整帧 R1，是不同固定身份。最终记录为一次原 owner 调用、根 Q=(1/2,1/2,413/512)、15 路径节点／10 个 `(k,h)` 坐标；CoreVM 正常例 6,663,754 步，原 10M 门未扩大。E[T]=19/8 和成功率27/32仍是理论 oracle，不能称原生输出。旧失败保留，新通过只覆盖固定新查询。参见 [完整帧结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/cell_system_review_20261231/finite_native_bridge/FULL_FRAME_R1_RESULT_ZH.md)。

本审读取完整公开结果和桥源码，未重新打开其私密162成员包或执行native。原报告的272项复核属于原发布事实；本审不重复增加该计数。

### 任意先验存在真实不同合同

64 位 binary profile 加载时重构并重新求解；新 32 位 profile 重建轨道并检查已存 Bellman 行，不调用策略 solver；finite-utility 是另外的效用／动作 schema。它们的预算、wire、source/runtime、State 与观察符号不同。新32位的13头／70行与旧归档参考以及finite-utility15头不能相加成同一能力面板。新32位源码本身已完整审读；其记录仍为actual cold processes=0、native=0。[接口核对](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/cell_system_review_20261231/HCSN_STOPPING_PROFILE_RECONCILIATION_ZH.md)。

### 新 PRED 已执行，旧 UNKNOWN 仍未知

新诊断是两个家族各64原seed及完整镜像，共256流，rho=1/128 对 rho=0 的同schema消融。它有保存联合状态与条件风险分析，两个终点提升都来自3个正差pair，不能代替原十族门或证明总体收益。高hazard全程准确率只增加0.0732421875个百分点，真实参数oracle的剩余条件分类风险差距仍在。连续先验765短流数学资格以及两点矩29,581精确检查也已完成。[新结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/cell_system_review_20261231/pred_fresh_diagnostic_r1/RESULTS_ZH.md)、[连续先验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/cell_system_review_20261231/pred_continuous_prior/math_qualification_r0/RESULTS_ZH.md)。

旧512行R1只有“曾启动而终态与原件不可得”，不能改为成功、失败或0工作；旧专用条件风险消费者仍没有合法输入。新256流事后分析是新对象，不能填补旧原件身份。[旧恢复状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/cell_system_review_20261231/pred_old_panel_diagnostic/RECOVERY_STATUS_R1.json)。

## 3. 适合继续实施的缺口

下表是当前截面的可实施断点，不是承诺这些已经闭合，也不代表全部长期目标都能在有限实验内穷尽。

| 编号 | 实际缺口 | 退出条件 | 原入口 |
|---|---|---|---|
| B1 | 精确多通道策略求值、完整Q/child与H/M缓存编辑尚需可执行合同 | 有界有理dense solver；小域全策略独立枚举；H/M实际转移重建与残差；非仿射编辑通过和扩包络/错通道/损坏拒绝 | [入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/hcsn_multi_observation_parameter_field_20261231/THEORY_ZH.md) |
| B2 | 固定q resolvent之后的确定时间传播/分布表示与投影误差 | 保留active/refractory age和剩余物理等待；质量/正性/边界/半群或独立参照；明确离散/浮点误差 | [入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/tools/hcsn/stateful_linear_operator_20261231_r19/EXACT_TRANSIENT_KERNEL_ZH.md) |
| B3 | 真实terminal→有效符号→原head/row的持久恰好一次接受关系未完成 | 原operation/attempt/decoder/head/state/费用/pending/绝对D同链；并发槽位、收费失败、UNKNOWN、丢ACK、重开与rebase均保守 | [入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/cell_system_review_20261231/FINITE_OBSERVATION_OWNER_BUDGET_CLOCK_REVIEW_ZH.md) |
| B4 | v9计数候选有源码和BigInt oracle，尚无官方HIA准入与native完整帧资格 | 实际固定v9编译器解析/emit；有限真实数值协议含T64与拒绝；完整源/image/frame/owner关闭回读 | [入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/cell_system_review_20261231/pred_count_kernel/DELIVERY_INDEX_R0.json) |
| B5 | 连续先验与参数支持更新尚未满足同一任务全部采用门 | 观察驱动参数表示、保留联合相关性与数值不确定性；独立确认集，原任务门、完整成本和失败保留 | [入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/cell_system_review_20261231/pred_fresh_diagnostic_r1/RESULTS_ZH.md) |
| B6 | 57源完整Rust组合目前只有格式化资格 | 固定完整编译输入，源构建Codex/worker，五库与两个原capture目标和54必需新用例；保留真实测试终态 | [入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/cell_system_review_20261231/canonical_rust_materialization/NATIVE_N2B57_FORMAT_R1_RESULT.md) |
| B7 | HCSN计算事件/真实等待/资源份额与NDU目标仍缺共同受控生成元及owner前沿 | 明确WAIT不调用免费step(elapsed=0)；完整状态、同一目标费用单位、joint risk律和pending/receipt共同前沿；原P256向外数值合同 | [入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/ndu_portfolio_continuation_20261229/hcsn_clock_ndu_interface_v2/ROOT_INTERFACE_V2_ZH.md) |
| B8 | 多profile编译/准入/运行成本及真正冷恢复仍不可互换 | 共同可接纳任务，原wire不改，分别计compile/load/forward/observe与真实冷进程恢复；保留源/runtime与拒绝 | [入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/cell_system_review_20261231/HCSN_STOPPING_PROFILE_RECONCILIATION_ZH.md) |

多通道理论已经说明不同跳距破坏三对角结构，多continue动作也不能继承单通道N+1策略求值界。新实现应直接复用已审数学对象，并加有限资源拒绝、小域全策略对照和缓存完整性。缓存H/M的源见证策略与新规范策略分开记录；改费用／效用改变目标，不能作为同目标收益。

R18已解决固定q的活动距离／不应期年龄正核数值参考，R19固定截面尚为理论与设计。父任务已选择在既有R19目录增加可执行传播层，审计不另起重复目录。任意分布、投影误差、确定时间、参数切换、物理clock与真实owner仍是不同接口，不能用一个均值替代完整状态。

原AuthBus、Control、Cell、FinalUse已有各自的持久预算、pending、围栏与时钟职责。新TerminalRead新增的是同一活owner的借用读视图；本审核出五受测文件与当前head逐字一致，并全文核对12文件Rust增量，没有新增有限头消费状态机。实际terminal到±符号的decoder及去重接受关系才是下一连接。Signed／Completed／Settled、native返回0、h>0都不能独立证明一次有效观察。具体组合应复用原owner，保留未知尝试的占额以及原绝对D，避免创建第二个writer。

## 4. FBSDE重构与现有目标的连接

本次材料继续支持保留first passage、reset、不应期年龄、完整状态和物理时间的基座；在明确观察律、动作、费用及停止规则后，可为特定控制问题增加可解层。这里没有发现把全部HCSN换成“有解析解的耦合FBSDE”即可闭合上述缺口的证据。

leased Stem源码的renewal内部dt与`elapsed`的theta记忆／physical_time不是同一推进量。`step(elapsed=0)`仍执行投影、renewal、readout并增加cursor；不能把它作为零资源WAIT。现有shared_budget是同一宿主SQLite的声明资源保留器，46份同blob副本不会产生46个已组合owner。要研究资源FBSDE，首先应给出控制变量实际影响的生成元、完整状态、观察与实际费用单位，并绑定原共同事件前沿。[时钟/NDU接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/ndu_portfolio_continuation_20261229/hcsn_clock_ndu_interface_v2/ROOT_INTERFACE_V2_ZH.md)。

有限整数Bellman求精确期望效用；P256 NDU含自身非线性逆、风险、向外误差和完整图合同。旧integer native资格不自动资格化NDU、H36或two-pass。已有报告给出的最小接缝是在原P256 primitive／inverse边界建立新窄native版本，保留原host图、owner和成本，具有明确工程依据。[HIA/NDU审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/ndu_portfolio_continuation_20261229/hia_native_integration_delta_audit_v1/AUDIT_V1_ZH.md)。

## 5. 去重和合并

全树中触及本增量的相同blob组为439组，其中438组非空，含2,127个变化路径成员。这是内容身份统计，不是可删除清单；Git已按blob存储相同内容。新增HCSN工具文件没有落入这些跨路径相同blob组，不能据“文件名相近”判成字节重复。

`shared_budget.py`的blob `251e997b3cbddff90f031ba7635f99bef5e0a2f0`在当前树有46份路径副本，其中14份属于本增量。它们多位于固定研究源闭包；应在导航标明同源与权威开发入口，保留冻结qualification中的原路径/字节。不能把删去14份重新打包写成新的科学增益或物理磁盘节省。

两个有限桥的`bridge.py`仅有adapter导入和binding schema差异，本审保存了完整diff。但这两项差异正是源/image/runtime/资格边界；不能直接合并成一个可静默fallback的loader，也不能更改冻结源码后继承旧原生结果。当前安全的整理是新增按固定身份关联的状态索引，把旧source-only、失败、numeric和full-frame记录串联，既保留原文，又让当前读者直接到达最新适用结果。

`STATUS_REGISTRY_PROPOSAL.json`给出十二条这样的审阅索引。它是可合并的导航数据草案，不是已接入运行时的dispatcher，不变更任何head、schema或状态。早期`CURRENT_RESEARCH_STATE_MATRIX_ZH.md`明确固定b648截面，保留其日期/范围；不要覆盖其历史0或UNKNOWN字段。中央入口应指向后续同身份结果，并把新任务与旧未知任务分开。

## 6. 本次独立只读核对

- 57份原文按UTF-8字节重算Git blob及SHA256，与固定树全部一致。
- TerminalRead公开胶囊的五份完整源重新计算身份，与当前main五路径完全一致；这不代表其依赖组合已经clean-main通过。
- 原finite-attempt RESULT的1,800行，逐行核保存posterior／joint-history的value/action/Q相同，reward−c·attempts=value、observations=eta·attempts及预算范围；54枚举行与对应保存参考一致，策略数之和18,972，无不一致。未import候选或重新solve。
- 对两个有限bridge做完整文本diff，保留了真正的profile差异；未修改任何原模块。

相应回执为`source_receipts.json`、`terminal_read_capsule_identity_check.json`、`saved_result_consistency.json`和`native_bridge_lineage.diff`。本次没有修改repo checkout/index、源码或远端ref，也没有新增定时续研任务。
