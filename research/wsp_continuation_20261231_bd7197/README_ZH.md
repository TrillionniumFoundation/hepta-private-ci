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
| 单参数权重方向 | 区间分析及两个最大合法端点实际验证 | 原保护与恢复通过，质量仍10/12；3072个逐行决策相对旧候选均未改变 |
| Pocket scorer3 | 同一固定B、768个A参数，原32训练/40保护上的DIRECT与64步BP | Brier分别降低8.216e-6和1.207e-6，命中均9/32、ACT均0；未取得新样本质量资格 |

[两端实际完整包](high_hazard_endpoints_v1/README_ZH.md)保留82成员公开投影及私有原件身份。

[C=1实际报告](moment_guard_c1_native_v1/ACTUAL_REPORT_ZH.md)将内存、浮点、预算、源构建、外层计账及独审分别记录。其最多8字改变预算不是posterior L1或Pocket父权重范数预算。

## 最新定位与方法

[六模块连接和下一比较](pocket4/SIX_MODULE_MAP_AND_NEXT_COMPARISON_ZH.md)保留Trader原固定接口身份；已推六文件CI修复提交b4ab76b，12项原选中测试全部通过。研究joint Belief已存在；Pocket ACT表示正确性/升级，且依赖raw PRICE摘要。冻结ACT权重后仍须检查PRICE编辑对ACT的影响。原五臂协议r3与新scorer3-only协议范围分开。后者使用原父预算球内ridge代理、固定其余层、完整ACT重算；759原始输入恢复和Python3.12原生sum兼容修复后，r5已一次实际完成。DIRECT为0.125197秒，BP为2.247647秒，共享设置另计；这一次缓存训练比较不构成总体加速或泛化结论。[实际聚合及完整计数](pocket4/scorer3_actual_r5/ROOT_ACTUAL_SUMMARY.json)。

[耦合Bellman矩v2](new_math_supplements/coupled_moment_residual_v2/COUPLED_BELLMAN_MOMENT_REPAIR_ZH.md)保留奖励与下一状态交叉矩；[固定策略不变性](new_math_supplements/fixed_policy_value_invariance_v1/FIXED_POLICY_VALUE_HEAD_INVARIANCE_ZH.md)区分估计修复与真实收益。[NDU策略抽签](new_math_supplements/global_ndu_policy_mixing_v1/GLOBAL_NDU_POLICY_MIXING_ZH.md)和[同路径组合](new_math_supplements/global_ndu_portfolio_v1/GLOBAL_NDU_FIXED_LAW_PORTFOLIO_ZH.md)分别给出完整有限策略库选择与凹组合优化；均已独审。后者要求真实联合law与交叉协方差，不能直接套任意神经参数。

[误差迁移v2](new_math_supplements/global_ndu_portfolio_v2/GLOBAL_NDU_PORTFOLIO_ERROR_TRANSFER_ZH.md)与独审给出矩误差、数值差、真实组合实现误差的总界；v1费用取得性缺口原字保留。[high-hazard参考与原件](high_hazard_ray_interval_v1/reference_and_unit_v1/DELIVERY_MANIFEST.json)及[起点余量证明](high_hazard_ray_interval_v1/START_SLACK_EQUIVALENCE_ZH.md)已形成[两组真实F32可行区间](high_hazard_ray_rog_v2/ACTUAL_ANALYSIS_ZH.md)，两个唯一最大端点现已实际完成；high-hazard仍为180/256，旧parent为186/188、末次观察为202。整条ray的保存分数充分条件分析仍在准备，未把端点结果自动推广到全部参数。

此前连续First-Passage、Reset、状态(p,s,t)、W2和有符号联合矩证明保留。[主分支定域审查](read_only_main_increment_v2/LATEST_MAIN_SCOPED_REVIEW_ZH.md)核对main997da698的56份原文，compare300截断，未声称全仓审计。新增[主分支e033定域对接](read_only_main_increment_v3/SCOPED_UPDATE_ZH.md)核查12份后续原文，强调参数支持错配、真实slot和采用数据角色。最新原论文与REA见[文献更新](literature_refresh_v2/LATEST_PRIMARY_AND_REA_ZH.md)及[两项新增WSP原文](WSP_ADDITIONAL_PRIMARY_RESEARCH_ZH.md)。

[NDU二阶辅助网格误差](global_ndu_planning_v1/NDU_AUXILIARY_SECOND_ORDER_GRID_BOUND_ZH.md)与[PRICE到ACT传播界](pocket4/PRICE_BRIER_ACT_PROPAGATION_BOUND_ZH.md)均经独立数学审查；这些纯解析结论不计作新模型收益。

## 提交与证据

- [Runtime PR764](https://github.com/TrillionniumFoundation/hepta-runtime/pull/764)：9869ecf，原生C=1/Q29/字段shadow。
- [Trader PR548](https://github.com/TrillionniumFoundation/heptatrader/pull/548)：b4ab76b，真实checkpoint、接口、22处链接及六文件CI修复；12项选中原回归测试实际通过。
- [本仓PR8903](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8903)：研究、推导、复现和公开聚合证据。

[完整清单](ARTIFACT_MANIFEST.json)记录其他成员身份。Library当前已确认第8版私有证据25474060字节、596成员；下一增量尚未保存。执行宿主当前offline，HeptaRuntime配置及pocket4/rog认证健康读已恢复；具体路径和资源仍分别绑定。既有正常Colab HMM完成并释放，不把现存runtime未绑定或UNKNOWN任务当作可重放资源。

真实市场状态/动作/收益/费用语义、两个high-hazard门、未暴露成熟数据、受预算F32权重编译、正式HIA owner、并发及崩溃恢复继续推进。没有周期续研任务，没有以长实验时长替代研究，尚不声明完成连续20小时与全部blocker。

[最新Pocket来源状态](pocket4/current_metadata_v5/README_ZH.md)区分23:52的零成熟行状态与此前未刷新的UNKNOWN；权威成熟数据仍旧；后续只读源诊断发现feed当前111次socket连接失败、0报价，execution恢复catchup失败并触发gateway就绪超时。没有修改订单ledger；独立只读WATCH路径正在核查。

独立WATCH历史回执本次已重新取得：本任务2026-12-31 09:15–09:36 UTC采集记录为1098报价/54失败，complete与diagnostics均true。它独立于当前主feed；预先封存角色与完整原件正在核查，尚未用于新候选训练或评价，不改变本次scorer3的fresh holdout=0。
