# Hepta WSP：实际权重、解析修复与原生组件

当前结论见[完整报告](WSP_CONTINUATION_REPORT_ZH.md)和[接受状态](CURRENT_EVIDENCE_STATUS.json)。原件、失败与UNKNOWN保留。生产采用0，真实下单0，全部blocker尚未闭合。

## 已完成的实际工作

| 对象 | 实际工作 | 结果与限制 |
| --- | --- | --- |
| HCSN重建checkpoint | 10臂direct/bias/random/Adam对照 | direct10%比parent降低MSE66.888%，仍为静音1.5313倍；没有候选通过静音门 |
| Pocket父子 | 85行170完整前向与原固定consumer后处理 | raw均5/85；匹配后均16/85，child Brier略差 |
| posterior联合字段 | 原354保护、1536面板、HIA shadow | 10/12门，两个high-hazard失败；已恢复未采用 |
| 有限HMM策略库 | V8与正常Colab各一次完整固定实验 | 1446完整树×4初始law；有限已知law内精确比较 |
| HIA Q29 | 4次原生调用与全输出独审 | 5784双矩读出、11568保存字匹配，固定域内最优选择 |
| HIA C=1矩守卫 | 101调用、53候选/106坐标检查、20恢复 | exit0、无宿主应急恢复，完整377文件已推Runtime |
| 单参数权重方向 | 最大端点实际验证及整条区间精确有理证明 | 两表示共享1536历史、3072逐行证明全部通过；358781/58302合法halfword范围内分类不变，质量仍10/12 |
| Pocket scorer3 | 同一固定B、768个A参数，原32训练/40保护上的DIRECT与64步BP | Brier分别降低8.216e-6和1.207e-6，命中均9/32、ACT均0；未取得新样本质量资格 |

[两端实际完整包](high_hazard_endpoints_v1/README_ZH.md)及[实际独审](high_hazard_endpoints_v1/independent_actual_review/README_ZH.md)已齐。[整条区间完整证明](high_hazard_whole_ray_v1/README_ZH.md)包含全部6035327 B逐行证明、原输入、源和明确投影；[归档独审](high_hazard_whole_ray_v1/archive_completion_review/ARCHIVE_COMPLETION_INDEPENDENT_REVIEW.json)已通过。新分析没有模型/head/native/RNG调用。它关闭这条固定方向的既有分类搜索，未排除Brier、校准、其他方向或新状态表示的增益。

[C=1实际报告](moment_guard_c1_native_v1/ACTUAL_REPORT_ZH.md)将内存、浮点、预算、源构建、外层计账及独审分别记录。其最多8字改变预算不是posterior L1或Pocket父权重范数预算。

## 最新定位与方法

[六模块连接和下一比较](pocket4/SIX_MODULE_MAP_AND_NEXT_COMPARISON_ZH.md)保留Trader原固定接口身份；已推六文件CI修复提交b4ab76b，12项原选中测试全部通过。研究joint Belief已存在；Pocket ACT表示正确性/升级，且依赖raw PRICE摘要。冻结ACT权重后仍须检查PRICE编辑对ACT的影响。原五臂协议r3与新scorer3-only协议范围分开。后者使用原父预算球内ridge代理、固定其余层、完整ACT重算；759原始输入恢复和Python3.12原生sum兼容修复后，r5已一次实际完成。DIRECT为0.125197秒，BP为2.247647秒，共享设置另计；这一次缓存训练比较不构成总体加速或泛化结论。[实际聚合及完整计数](pocket4/scorer3_actual_r5/ROOT_ACTUAL_SUMMARY.json)。

[耦合Bellman矩v2](new_math_supplements/coupled_moment_residual_v2/COUPLED_BELLMAN_MOMENT_REPAIR_ZH.md)保留奖励与下一状态交叉矩；[固定策略不变性](new_math_supplements/fixed_policy_value_invariance_v1/FIXED_POLICY_VALUE_HEAD_INVARIANCE_ZH.md)区分估计修复与真实收益。[NDU策略抽签](new_math_supplements/global_ndu_policy_mixing_v1/GLOBAL_NDU_POLICY_MIXING_ZH.md)和[同路径组合](new_math_supplements/global_ndu_portfolio_v1/GLOBAL_NDU_FIXED_LAW_PORTFOLIO_ZH.md)分别给出完整有限策略库选择与凹组合优化；均已独审。后者要求真实联合law与交叉协方差，不能直接套任意神经参数。

[误差迁移v2](new_math_supplements/global_ndu_portfolio_v2/GLOBAL_NDU_PORTFOLIO_ERROR_TRANSFER_ZH.md)与独审给出矩误差、数值差、真实组合实现误差的总界；v1费用取得性缺口原字保留。[high-hazard参考与原件](high_hazard_ray_interval_v1/reference_and_unit_v1/DELIVERY_MANIFEST.json)及[起点余量证明](high_hazard_ray_interval_v1/START_SLACK_EQUIVALENCE_ZH.md)已形成[两组真实F32可行区间](high_hazard_ray_rog_v2/ACTUAL_ANALYSIS_ZH.md)，两个唯一最大端点现已实际完成；high-hazard仍为180/256，旧parent为186/188、末次观察为202。整条ray的保存分数/误差包络充分条件已经实际证明，两端最小余量均严格为正；只覆盖声明方向、原冻结历史和原算术。

此前连续First-Passage、Reset、状态(p,s,t)、W2和有符号联合矩证明保留。[主分支定域审查](read_only_main_increment_v2/LATEST_MAIN_SCOPED_REVIEW_ZH.md)核对main997da698的56份原文，compare300截断，未声称全仓审计。新增[主分支e033定域对接](read_only_main_increment_v3/SCOPED_UPDATE_ZH.md)核查12份后续原文，强调参数支持错配、真实slot和采用数据角色。最新原论文与REA见[文献更新](literature_refresh_v2/LATEST_PRIMARY_AND_REA_ZH.md)及[两项新增WSP原文](WSP_ADDITIONAL_PRIMARY_RESEARCH_ZH.md)。

[NDU二阶辅助网格误差](global_ndu_planning_v1/NDU_AUXILIARY_SECOND_ORDER_GRID_BOUND_ZH.md)与[PRICE到ACT传播界](pocket4/PRICE_BRIER_ACT_PROPAGATION_BOUND_ZH.md)均经独立数学审查；这些纯解析结论不计作新模型收益。

## 提交与证据

- [Runtime PR764](https://github.com/TrillionniumFoundation/hepta-runtime/pull/764)：9869ecf，原生C=1/Q29/字段shadow。
- [Trader PR548](https://github.com/TrillionniumFoundation/heptatrader/pull/548)：d43d214，349文件；r5实际源/冻结/独审及新WATCH失败全量入档。12项原回归测试通过绑定到早先b4ab76b，不将后续文档提交称作全workflow绿色。
- [本仓PR8903](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8903)：研究、推导、复现和公开聚合证据。

[完整清单](ARTIFACT_MANIFEST.json)记录其他成员身份。Library当前已确认第8版私有证据25474060字节、596成员；下一增量尚未保存。执行宿主当前offline，HeptaRuntime配置及pocket4/rog认证健康读已恢复；具体路径和资源仍分别绑定。既有正常Colab HMM完成并释放，不把现存runtime未绑定或UNKNOWN任务当作可重放资源。

真实市场状态/动作/收益/费用语义、两个high-hazard门、未暴露成熟数据、受预算F32权重编译、正式HIA owner、并发及崩溃恢复继续推进。没有周期续研任务，没有以长实验时长替代研究，尚不声明完成连续20小时与全部blocker。

[最新Pocket来源状态](pocket4/current_metadata_v5/README_ZH.md)区分23:52的零成熟行状态与此前未刷新的UNKNOWN；权威成熟数据仍旧；后续只读源诊断发现feed当前111次socket连接失败、0报价，execution恢复catchup失败并触发gateway就绪超时。没有修改订单ledger；全新独立WATCH已实际在API连接阶段失败，后置本机4002无监听。

[WATCH来源对账](pocket4/WATCH_85_LINEAGE_RECONCILIATION.json)确认此前1098报价/54失败就是既有85行数据；已暴露行不能成为新候选fresh holdout。新的三候选采集在独审后实际唯一派发，job `1a2d00da6d1-17916-7b3` exit2、complete/durable，execution子进程exit6；16次内部连接失败和一次502发生在WATCH准入/collector之前。新报价、标签、模型和下单均为0，全部本任务子进程回收。见[实际失败独审](pocket4/scorer3_fresh_watch_v1/failed_capture/ACTUAL_FAILURE_INDEPENDENT_REVIEW.json)与[后置PAPER服务快照](pocket4/scorer3_fresh_watch_v1/post_failure_service/POST_FAILURE_LISTENER_SERVICE_INDEPENDENT_REVIEW.json)。后置快照无4002监听、用户ibgateway inactive/dead/manual-only；没有改服务或账户会话，不把它当作停服原因的完整证明。

## 连续 Belief 与下一实际消融

[连续先验复用审查](continuous_belief_reuse_v1/CONTINUOUS_PRIOR_REUSE_AUDIT_ZH.md)绑定main b187的18份源。仓内count/截断Beta推断与765短流资格已有；本任务uniform推导为特例，不重复小T实验。原HIA count源尚无parse/VM/native/owner实际资格，也未覆盖旧96/128步面板或原24维q接口。[TV/NDU范围审查](continuous_belief_reuse_v1/UNIFORM_PRIOR_TV_NDU_SCOPE_REVIEW_ZH.md)固定同策略、同收益核及pushforward prior条件。

六组质量源码正在冻结：continuous uniform、原rho0、原rho1/128、只改原`prior(12,2)`质量的rho0、hard last、特权oracle。主要比较仍为逐家族全程latent NLL；32独立镜像对、64流、每流64步，保留完整joint及全部失败。新增prior-only组预先固定，不用标签/真实p,h选参。正常云profile未支持此次93.7MB单joint的完整输出路线，按资源合同准备ROG回退。源码、实际环境、唯一科学执行和保存结果独审分别计账；当前不声称该六组已执行。

768字A原生owner也在对接；既有1024字页核无需重写。原parent有效权重预算、固定B/base和当前child恢复快照必须分别绑定，不能重新锚定预算绕过累计偏移。本提交的原生接线仍为实现/审查状态，生产采用为0。
