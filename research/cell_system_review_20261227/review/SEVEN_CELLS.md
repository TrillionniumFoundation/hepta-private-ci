> Integration note: production fixes were published to main at `5856de889c00228937033eb31539485e67934990`. Historical branch snapshots below remain explicitly frozen. New T4/T5 results are reported in the parent README.

# 七类细胞：当前源码、执行证据与下一阶段

审计日期：2026-12-27（用户时区 America/New_York）。本分工固定主线为 `0de78184cdf6892155b0ca6e9b15789409c3c99c`，七类联合研究分支为 `7488adebb05bac1311e23cb5fd7c03a99655972e`，持续研究分支为 `42a5717d4c79f04160998724c8efb3b3eb366475`。读取期间存在并发提交，以下结论只对应这些固定版本。范围是七类与关键执行/学习接线的语义审阅；全仓路径覆盖由根任务另行报告。

## 1. 最重要的结论

Hepta 已有可以继续建设 cell system 的实际基础：有状态决策、共享表征、候选和预算、可追溯版本、worker 执行、持久意图、恢复与分阶段学习协议。当前更需要把这些机制接成可验证的垂直路径，而不是重写一套权限、执行和日志系统。

**七类不是七个已经训练完成的模型。** 原七族是 PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN；主线 `CellRoleV1` 实际包含 11 个语义标签。主线 V1 可执行定义仍直接持有 `SparseConfig`，没有七族字段。角色描述、数值内核、运行实例、学习阶段、owner 数量是不同对象。既有研究通过了不少数值和生命周期检查，尚无“七种认知能力都已上线、因而实现 RSI”的证据。

**最新分支比旧审计有重大推进，但负结果也更明确。** robust-credit 在旧 `bd497bb7` 后新增 108 个提交至 `0317ced5`，又新增一次真实进程跟踪至 `7488adeb`。不能只引用早期 84 次确认来代表最新研究；也不能把新增研究分支能力写成已合入 main。

来源：[main角色定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0de78184cdf6892155b0ca6e9b15789409c3c99c/codex-rs/hepta-types/src/cell_role.rs#L24-L38)、[main执行定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0de78184cdf6892155b0ca6e9b15789409c3c99c/codex-rs/hepta-neuron/src/cell_types.rs#L47-L60)、[当前七类总结](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7488adebb05bac1311e23cb5fd7c03a99655972e/research/seven_cell_robust_credit/DEC27.md)。

## 2. 主线和两个研究分支的真实差异

对 main `26eb2d63 → 0de78184` 的 hepta-types、hepta-neuron、hepta-agentd、hepta-intelligence、hepta-infer-core、hepta-infer-worker-host、hepta-plasticity、hepta-runtime 八个目录进行 Git 差异核对，结果为空。同期 HCSN/WSP 研究增加，不能因此认定这些产品核心已经接入新增学习器。

| 对象 | 冻结 main 中的实际内容 | 研究分支中的新增内容 | 仍需完成 |
|---|---|---|---|
| 职责与执行 | 11-role 描述，V1执行固定 SparseConfig | robust-credit 的 sealed `CellKernelV1`、`TemporalTraceConfigV1` | 角色、kernel、状态、模型和effect版本绑定进入实际调用；保留旧字节和恢复兼容 |
| 时间状态 | 稀疏状态、eligibility、稳态阈值等 | 时间核采用隐式Euler单极点滤波，有独立checkpoint语义 | 训练过的时序世界模型；不能以低通滤波替代预测能力 |
| MEM信用 | 参数化记忆读取、artifact和原owner基础 | `CellMemCreditOwnerV1`、实际写入者与消费版本；CJ06组合研究 | 独立长期任务效果、撤回与保留；各owner在普通请求中的统一接线 |
| 学习循环 | `LearningIterationCoordinatorV1`和proposal admission | `AgentdLearningOwnerV1`逐阶段持久预留/确认；NextUse后才暴露选择结果 | 已认证的真实阶段owner、独立评价、真实采用、跨代净收益 |
| 预测持久化 | 通用prediction输出契约 | `AgentdForecastOwnerV1`双槽+外部witness、read intent/feedback | 实际反馈来源和长期校准；witness独立性由宿主负责 |
| canonical入口 | product runner 与 invocation provider 必须同时存在；provider默认None | cell-system分支交接真实已接纳Objective材料，269测试记录 | 观察provider明确返回未就绪；其他owner与独立评价尚未完成 |
| 多head执行 | 原sequence/worker/FinalUse/WAL基础 | cell-system分支报告有序head、tuple预算检查、双WAL恢复，184测试 | 数值head到真实neuron tick与canonical continuation的完整绑定 |
| HIA学习 | main研究目录含特定数值核 | Q32完整profile、native service、精确固定ELF数值证明；T3真实调用 | 全forward/credit/learn体系原生化、live generator、生产资格路径与当前owner接入 |

实际接口和边界见 [CellKernelV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7488adebb05bac1311e23cb5fd7c03a99655972e/codex-rs/hepta-neuron/src/cell_kernel.rs#L54-L72)、[TemporalTrace公式](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7488adebb05bac1311e23cb5fd7c03a99655972e/codex-rs/hepta-neuron/src/temporal_trace.rs#L17-L26)、[MEM信用owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7488adebb05bac1311e23cb5fd7c03a99655972e/codex-rs/hepta-neuron/src/cell_mem_credit_owner.rs#L29-L47)、[学习owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7488adebb05bac1311e23cb5fd7c03a99655972e/codex-rs/hepta-agentd/src/learning_owner.rs#L1-L4)、[forecast owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7488adebb05bac1311e23cb5fd7c03a99655972e/codex-rs/hepta-agentd/src/intelligence_forecast_owner.rs#L49-L71)、[main canonical gate](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0de78184cdf6892155b0ca6e9b15789409c3c99c/codex-rs/hepta-agentd/src/state.rs#L637-L674)、[持续研究当前状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/42a5717d4c79f04160998724c8efb3b3eb366475/research/cell_system_continuation_20261227/README.md)。这些研究测试数字是读取对应冻结报告，本分工未重新运行Rust测试。

## 3. 七类具体进度和最小有效HIA工作

| 职责 | 主线角色映射 | 已有机制与最新约束 | 下一项有实际意义的开发 |
|---|---|---|---|
| PERC | Representation | 一次共享encoder输出、多模态数值投影和缺失mask；HIA `perceive`仍是便宜统计量分组 | 绑定真实encoder版本、事件时间/可用时间、量化与缺失语义；测共享和独立表征的同预算任务收益 |
| MEM | MemoryRead | 精确检索与参数读者并存；研究分支持久记录写入/使用信用；新五期cache总收益对单一站日高度敏感 | 保留exact-key强基线，比较短期局部状态、结构摘要、语义头；对每次真正消费关联原版本、撤回和延迟效果 |
| PRED | Predictor | 预测端口、低通时间核、研究中的固定候选；HCSN已有有限合成学习；实际生产预测接线未完成 | 用可训练残差、GRU/SSM/HCSN互换实验，输出分布及校准；检查forecast改善是否真正降低行动总损失 |
| CTRL | Value/Decision/Planner/Router | 有限NDU/成本控制、双状态HIA切换；新五期严格胜M8 18/38，未过原门 | 在事前可见的站/日情境下扩展动作集合，固定所有读取和计算预算，对照固定/条件/动态规划策略 |
| VERIFY | Evaluator | 数值校验、未来块判定、独立进程B和固定机器码核对 | 区分模型评分、数值一致性与独立生产评估；均值门和单次联合交付门分别计算，未知/失败保留在分母 |
| ACT | ActionProposal | 实际受控任务、收费读取、持久账本和冷恢复 | 接真实普通请求和外部效果，保持FinalUse、幂等与读回；对A阶段本地开销和退出阶段分开计量 |
| LEARN | Plasticity | Q32 native delta、阶段owner、有限选择器继承；T3支持逐细胞信用优于共享广播 | 优先修正真实credit与propensity；再做固定父代/改进器的2×2交换和新任务族保留，不能把固定四选择器切换称为新改进器生成 |

Communication是横切契约，可由所有职责使用。干细胞优先统一 **DecisionCell 生命周期**，而非强制一种权重或一个递推方程。工程上可用共享表征读出、时间状态、持久记忆三种计算实现，加固定宿主服务承载七职责。原规范的“两个可训练模板”与此不矛盾：模板、持久服务和职责并非同一分类轴。七类作为可消融起点保留；是否增生按后续任务上的净收益、负迁移、延迟、字节和恢复成本决定。

## 4. 最新真实结果：执行通过不等于能力门通过

### 4.1 96槽计费研究与真实进程身份

`METER_RESULTS.md`记录12年、96槽全部完成，94槽在4秒内，**时限门仍失败**。共2592输出、5184记录、591收据和192次恢复。严格正确采用9次、严格正确保持5次，57次候选与父代动作相同。两机共用操作者、旧数据和受控响应，实际训练的是表格头。旧16路并发门没有同条件通过证据。

最新`DISPATCH.md`进一步核对一个8槽完整计费回放：8个主学习进程与16次冷恢复均启动学习测试二进制，**配置的Codex CLI没有启动**。因此CLI存在、编译成功或配置填入路径，都不能替代产品进程曾经执行的证据。研究记录到公开插件目录后台Git查询和fetch；最后一次业务转发后等待跟踪器/子进程/流退出384.288秒。它不是每槽时间，不能从旧96槽结果扣除。

下一项最小实验是明确不需要插件的受控场景中，使用同一个已冻结学习二进制，比较默认插件配置和“无需插件”配置。无跟踪测启动至交付时间、CPU、峰值内存、完整动作和账本；退出等待另列。保留授权、同步、评价和冷恢复。不应先优化没有被启动的CLI。

来源：[96槽结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7488adebb05bac1311e23cb5fd7c03a99655972e/research/seven_cell_robust_credit/METER_RESULTS.md)、[实际进程跟踪](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7488adebb05bac1311e23cb5fd7c03a99655972e/research/seven_cell_robust_credit/DISPATCH.md)。本分工读取了对应报告和meter_result，不宣称重跑远端服务。

### 4.2 新五期：改进器没有实际演化

五期共38站期、50859小时，每方案12694次读取。HIA条件切换比M8节约106点，命中多14，严格降损18/38，原要求至少19；虽然比GEPA严格胜24/38，但仍落后缓存、两城规则、提升树等强对照。动态选择器五次都沿用guard；底层动作规则变化，改进器版本没有变化。

源代码`season_market.py:98–116`显示，meta只在固定四个选择器guard、gepa、minimum、recent中选择，按最近两期的精确分数、命中和胜率审查。它不是一个已会产生新学习算法的网络。`phase():119–129`将过去已经结算的C作为未来一轮的过去数据，这属于按时间推进的开发流程；本次没有发现把本期未来标签提前送入该函数的证据。

来源：[五期结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7488adebb05bac1311e23cb5fd7c03a99655972e/research/seven_cell_robust_credit/SEASON_RESULTS.md)、[实际选择器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7488adebb05bac1311e23cb5fd7c03a99655972e/research/seven_cell_robust_credit/season_market.py#L98-L129)。

### 4.3 本轮新完成的独立复核

新增独立程序`verify_saved_season.py`，只使用标准库，不导入原Hepta代码。它从公开冻结整数表重新计算24个对比，穷举四个动作域，并用有理数重新核对四组概率权重和逐期上界。8个输入的Git blob身份也与GitHub实际读取结果逐一相符。

| 可选域 | 路径数 | 全部条件同时满足的路径 |
|---|---:|---:|
| 当期四选择器实际提案 | 8 | 0 |
| GEPA接受项 | 240 | 0 |
| 原六项菜单 | 7776 | 0 |
| 全九项菜单 | 59049 | 0 |

允许有理数随机化时，七项菜单的最小期望节约可达`105640/229`，九项可达`1011800/1569`，但所有确定性落地路径联合通过数仍是0。因此任何落在该固定路径集合上的随机化，联合成功概率仍为0。原结论在本轮独立实现中通过。此为**旧公开结果的独立复算**，新增任务样本数为0，不证明部署可用性。

交付目录：`../season_review/`，含独立程序、8个输入、`SOURCE_MANIFEST.json`和`RESULT.json`。输入/输出路径保持不动，供根任务整合。

## 5. T1/T2/T3/T4：必须保留的进度和边界

以下固定读取cell-system分支`42a5717`的当前说明和BLOCKERS。本分工未再申请Colab作业，未替代原执行证明。

| 阶段 | 当前已取得 | 对7类开发的含义 |
|---|---|---|
| T1 | 实际Colab运行、收集、释放。四臂为候选生成器G0/G1×选择器S0/S1；C两源各42行。G0S0/G1S0净分1116，S1两臂1120，等于never。训练仍花167次A/B付费读取 | 学到参数不代表超过免费基线。S1收益来自取消读取；需研究表征和有价值预测，不只是调选择器 |
| T2 | 实际Colab运行、收集、释放。22非hold池缩为至多8；四新臂在E/F两个初态均未通过原门。528候选实例、336梯度步；F中局部退化超过0.01 | E的覆盖缺口缩小而选择缺口变大；F主要失败在选择。扩大候选和提高选择必须分别验收 |
| T3 | 实际Colab128拟合、8192更新、16384次HIA Q32 delta。32流平均loss：exact0.024432084、diagonal0.025460042、one_step0.028620850、broadcast0.046592429，frozen0.070593980。exact对diagonal30胜2负。另一次本地原生重放一致 | 对本两状态12步合成族，逐细胞信用有价值。Forward/gradient/evaluation仍Python；各方法CPU含参照检查，未证明等总预算优势，更不是真实多模态RSI |
| T4 | 冻结24已知任务族、每族12训练世界和32后生成评估世界，48更新、4规则，计划9216native调用。首次外层20秒小于子进程240秒而超时，原资源已释放，未收回完整工件，实际调用数unknown。v2外层改300秒并加入fsync日志，两次scalar检查通过 | 该截面学习结果仍待收集。不能将计划调用数当已完成，不能把后生成同作者数据称为独立评估托管 |

T1/T2的HIA原生调用数均为0、新Agentd回执均为0；它们是整数参考模型云实验。T3则有真实HIA标量调用，但完整学习仍是混合实现。三者都是真实进展，边界不同。来源：[T1/T2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/42a5717d4c79f04160998724c8efb3b3eb366475/research/cell_system_continuation_20261227/CLOUD_RESULTS.zh-CN.md)、[T3](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/42a5717d4c79f04160998724c8efb3b3eb366475/research/cell_system_continuation_20261227/t3/CLOUD_RESULTS.zh-CN.md)、[T4v2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/42a5717d4c79f04160998724c8efb3b3eb366475/research/cell_system_continuation_20261227/t4/v2/README.md)。

## 6. 下一阶段应解决什么

1. **先闭合真实调用链。** 将Objective材料、actual source、runtime tuple、模型版本与neuron tick一次绑定，经原worker、FinalUse、双WAL读回，再由原neuron owner提交。保持canonical原deadline和拒绝路径。只有同一次普通请求实际消费才计接入。
2. **做MEM/PRED最小垂直实验。** 一条真实任务流，固定可见信息、收费读取和总CPU；比较exact-memory、冻结表征+小头、简单趋势与HCSN/GRU候选，保留never/parent。使后续结果真正改变一次候选，再取得独立采用或正确拒绝以及cold-next-use。
3. **把T3的信用优势接到任务价值。** 保留exact与diagonal强对照，分别比较同更新数和同总预算；真实反馈、propensity和延迟信用各自绑定。全局NDU单标量不能自动替代逐cell的正确更新方向。
4. **停止在已证明不可行的固定域内重复搜索。** 西雅图当前13对照与9^5菜单没有联合通过路径。新增可见情境、可用信息或动作粒度才可能改变可行集合；新候选必须在未来窗口之前冻结，事后例外仅作诊断上界。
5. **最后再检验递归改进。** 固定父代P和改进器I做2×2交换，加入不更新、reset、固定更新和同预算展开搜索；连续两代在新任务族取得收益且保持旧任务，才能将效果归因给改进器。扩大cell实例数、函数数量、native调用数或运行时长均不能替代该证据。

本分工发现main规模验收器仍接受`size=True`和全部NaN指标，并已向根任务报告；该修复由另一分工处理。本分工未修改或绕开任何生产权限、独立评价、状态恢复或发布条件。
