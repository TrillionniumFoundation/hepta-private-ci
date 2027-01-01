# 主干并发增量：固定到 488f4f49

本节补充初始 f7 语义审查与 cd0 原生补丁回归之后的变更。cd0a961152013bdd93da42261c04750ce4fcb0ea 到 488f4f49a2ad08048acdfdf19df843ce93eea4c5 的远端 compare 共27个提交、171个变化文件，ahead、behind_by=0。完整盘点记录在 evidence/publication/latest-delta-488f4f49.json；这不是171份文件逐行审查的声明。

## 新观察数据：posterior字段的任务门拒绝

[原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/488f4f49a2ad08048acdfdf19df843ce93eea4c5/tools/hcsn/posterior_validation_20261230_r4/RESULTS_ZH.md) 报告唯一一次冻结字段验证：六个已知生成族，每族128个独立seed镜像对，共768对、1536 episode。主候选没有在这些新观察上重新选择或优化。

高切换率族中，HCSN+q 从76.5625%降至71.875%，EWMA+q降至73.4375%，分别回退4.6875和3.125个百分点，超过冻结的2个百分点容限。两个静态族有改善；等族均值分别增加4.16667和3.64583个百分点，但不能覆盖预定逐族失败。两候选的 finite_panel_budget_pass 和 combined_finite_panel_and_numeric_pass 均 false。

数值核验、冷消费和ideal-q决策稳定检查通过，最大q参考误差上界约1.90e−15，主候选ideal-q无法认证行数为0。该面板不支持“只是当前posterior舍入造成退化”的解释；它没有控制任意核心状态误差，也没有证明总体统计显著劣化：128对的同时统计界很宽。

这是并发其他研究已执行并发布的结果；本线程仅读取核查，没有重跑或归为本线程新实验。它把下一步任务具体化为“固定修复在动态情形的保护条件仍未保持”，不否定TRAIN算术证明，也不证明任务族不可解决。

## 稀疏读出：可编译结构不覆盖新数据失败

[原稀疏读出结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/488f4f49a2ad08048acdfdf19df843ce93eea4c5/tools/hcsn/posterior_sparse_head_20261230_r5/README_ZH.md) 将两个字段编译为6和7个非零分数项，384条已保存TRAIN决策保持。纯F32系数为24与28字节，原两类字段为384字节。

这支持利用解析/对称结构压缩读出算术与系数；完整过滤器仍存在，既有h/q、状态、元数据与校验另计。该检查无新增数据、无重新拟合，也没有速度基准或HIA原生执行，不能覆盖上述新数据任务拒绝。

## 分布状态推进：固定实例数值资格通过

[原分布状态结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/488f4f49a2ad08048acdfdf19df843ce93eea4c5/tools/hcsn/state_projection_20261230_r3/RESULTS_ZH.md) 报告唯一Colab CPU执行：12个固定初态/网格例、36检查点，粗格0.02、细格0.01累计事件误差门全部通过；最大严格界约0.00833932与0.00523989。

36点均使用事先允许的总节点缺陷路线，依赖该固定过程可计算的真实参考表。保守先验分项界约0.0800–0.8263，未单独达到门。因此固定状态推进有真实进展，廉价通用在线误差控制仍需工作；瞬时通量、参数敏感度、移动边界、持续反馈和一般初始分布量化不能外推为已通过。

## 与本线程补丁的关系

上述171条变化不包括 head_learning_contract.rs 或其 tests.rs。本线程400项回归仍固定为cd0加目标能量补丁，不冒充在488f重跑。[PR #8904](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8904)只含两文件；创建时base已推进到5a39f8609ba5156515c840f826b86f1e5830f970，首次回读mergeable=true、mergeable_state=behind。远端CI当时排队，未记为通过。

三个本节原文件逐字节保存在 evidence/latest_delta，SOURCES.json保存URL与Git blob身份。其他morphology/HIA/typed-journal增量由独立后续审阅补充；新理论、实际执行与生产采用分别记账。
