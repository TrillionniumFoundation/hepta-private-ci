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
| 单参数射线helper | 唯一一次34个合成边界用例 | exit0及独审通过；真实两组354约束尚未派发 |

[C=1实际报告](moment_guard_c1_native_v1/ACTUAL_REPORT_ZH.md)将内存、浮点、预算、源构建、外层计账及独审分别记录。其最多8字改变预算不是posterior L1或Pocket父权重范数预算。

## 最新定位与方法

[六模块连接和下一比较](pocket4/SIX_MODULE_MAP_AND_NEXT_COMPARISON_ZH.md)指向Trader固定381beab的254文件。研究joint Belief已存在；Pocket ACT表示正确性/升级，且依赖raw PRICE摘要。冻结ACT权重后仍须检查PRICE编辑对ACT的影响。五臂direct/BP协议r3已独立静审；scorer3-only有原父预算球内ridge代理及真实F32/缓存边界，未执行新拟合或BP。

[耦合Bellman矩v2](new_math_supplements/coupled_moment_residual_v2/COUPLED_BELLMAN_MOMENT_REPAIR_ZH.md)保留奖励与下一状态交叉矩；[固定策略不变性](new_math_supplements/fixed_policy_value_invariance_v1/FIXED_POLICY_VALUE_HEAD_INVARIANCE_ZH.md)区分估计修复与真实收益。[NDU策略抽签](new_math_supplements/global_ndu_policy_mixing_v1/GLOBAL_NDU_POLICY_MIXING_ZH.md)和[同路径组合](new_math_supplements/global_ndu_portfolio_v1/GLOBAL_NDU_FIXED_LAW_PORTFOLIO_ZH.md)分别给出完整有限策略库选择与凹组合优化；均已独审。后者要求真实联合law与交叉协方差，不能直接套任意神经参数。

[误差迁移v2](new_math_supplements/global_ndu_portfolio_v2/GLOBAL_NDU_PORTFOLIO_ERROR_TRANSFER_ZH.md)与独审给出矩误差、数值差、真实组合实现误差的总界；v1费用取得性缺口原字保留。[high-hazard参考与原件](high_hazard_ray_interval_v1/reference_and_unit_v1/DELIVERY_MANIFEST.json)及[起点余量证明](high_hazard_ray_interval_v1/START_SLACK_EQUIVALENCE_ZH.md)先求原保护和预算下的F32可行区间，尚未重新选权重。

此前连续First-Passage、Reset、状态(p,s,t)、W2和有符号联合矩证明保留。[主分支定域审查](read_only_main_increment_v2/LATEST_MAIN_SCOPED_REVIEW_ZH.md)核对main997da698的56份原文，compare300截断，未声称全仓审计。最新原论文与REA见[文献更新](literature_refresh_v2/LATEST_PRIMARY_AND_REA_ZH.md)。

## 提交与证据

- [Runtime PR764](https://github.com/TrillionniumFoundation/hepta-runtime/pull/764)：9869ecf，原生C=1/Q29/字段shadow。
- [Trader PR548](https://github.com/TrillionniumFoundation/heptatrader/pull/548)：381beab，真实checkpoint与新语义/比较接口。
- [本仓PR8903](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8903)：研究、推导、复现和公开聚合证据。

[完整清单](ARTIFACT_MANIFEST.json)记录其他成员身份。Library当前已确认第8版私有证据25474060字节、596成员；下一增量尚未保存。执行宿主当前offline，HeptaRuntime配置及pocket4/rog认证健康读已恢复；具体路径和资源仍分别绑定。既有正常Colab HMM完成并释放，不把现存runtime未绑定或UNKNOWN任务当作可重放资源。

真实市场状态/动作/收益/费用语义、两个high-hazard门、未暴露成熟数据、受预算F32权重编译、正式HIA owner、并发及崩溃恢复继续推进。没有周期续研任务，没有以长实验时长替代研究，尚不声明完成连续20小时与全部blocker。
