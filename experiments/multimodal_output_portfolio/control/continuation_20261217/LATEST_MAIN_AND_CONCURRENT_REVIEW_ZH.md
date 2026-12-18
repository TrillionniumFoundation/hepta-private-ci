# 最新主线增量与并行 Natural36 复核的整合

## 1. 固定快照与覆盖

2026-12-18 07:18 UTC正常GitHub API返回main=1c9bba2f4add855f5f47bde99d340bad3b7ab731、tree=2723bd3a1aeb6e654440d7e96e1e5e544c3a166d。
相对原基线8e49e8b6d8ce994d898e19e336b2aa9c6884374c，完整compare为ahead5、behind0，共4路径变化：2新增、2仅修改，无删除、重命名或Cargo变化。

原12,592文件清点据此更新为12,594；Hepta Rust路径由1,534更新为1,536。
原239 Cargo、190 workspace成员、52 Hepta crate和3,483声明依赖边没有因本次增量改变。
这是完整清点与明确差分的组合，不是12,594文件逐行语义审计。

ROOT全文静审2个新Rust文件（181+338行，6,821+11,778 B），另读完2个现有文件的全部增量片段（4+3行）。
原55份全文阅读仍按原来源账本计；没有把不同快照混为同一阅读时间点。
本页没有执行Rust测试、修改Rust，或把测试源码覆盖写成新的测试通过。

| 路径（codex-rs/hepta-intelligence-eval/src/） | 最新Git blob | 阅读范围 |
|---|---|---|
| risk_budget.rs | f8be31ea10b24157906813165bc0ca5f0ee86336 | 全文181行 |
| risk_budget_tests.rs | 97f9d8920e3f13e44e7ed9434ab95319187c4008 | 全文338行 |
| lib.rs | 3856b0fbe10c4a49a4a47ee704a910d59c2f821e | 完整4行新增导出 |
| product_runner_tests.rs | 4aeba6a010d6b2612d9ca68990597fa3086d9145 | 完整3行模块接入 |

## 2. 这项主线更新实际解决什么

FinalHoldoutRiskPolicyV1把campaign、累计alpha上限和评价协议digest绑定为不可变策略身份。
可选BudgetedFinalHoldoutCasStoreV1沿用原CAS journal，核对记录并用checked_add累计冻结计划的family_alpha_ppm。
超预算、历史截短/批量追加、重复无进展CAS及不匹配binding被拒绝。
同历史的更高fence接管允许通过；底层比较交换继续用expected digest约束并发变化。
risk_anchor仅返回当次spent/remaining与holdout身份，authority明确为DENY_ALL。

4组测试源码覆盖真实文件冷恢复和重复/超额/换policy拒绝、provider失败仍计预算且不重复release、
竞争fence和非append变更、以及已提交但回执不确定时保留消耗并经恢复对账。
这些断言接到了原file store、owner和product runner；本页只确认源码，不声称运行了它们。

该部件可用于NDU候选反复评估。统计前提仍须另立：
若alpha_j在揭示第j次数据前已确定，给定此前信息的错误接受概率至多alpha_j，
且逐路径sum(alpha_j)<=alpha_global，则tower property与union bound给
P(至少一次错误接受)<=E sum(alpha_j)<=alpha_global。
此结论不要求事件彼此独立，但要求逐次条件有效性真实成立。

Rust账本保证声明的累计/持久化语义；它不能认证数据独立性、真实条件误差界或阻止操作方另开无关campaign。
风险wrapper也不替代CellUpdatePortV1生产learner或IndependentModulatorV1构造入口。
NDU真实critic、joint law、自然任务改善和四模态生成仍按各自证据验收。

## 3. 并行 Natural36 复核已关闭原开放项

本研究分支在ROOT发布policy90前，已有并行提交推进到e9c25fed81c562b20283d3cc1295d4d5da8088f3。
相对1623d7d为ahead3、behind0、5文件变化；ROOT保留该全部增量，以它为父提交ddb85c8。
没有覆盖并行原件或通过强推改写历史。

ROOT已全文静读新增371行recompute_original_arrays.py（24,589 B），读取REVIEW.json与README。
脚本Git blob为b023edb103599aa385e6f9759d483ab3ca229ef3，
SHA256为307889d5026972628a2a641e656737e0de200f94a925a9e69656d839f14b4ee3；
REVIEW.json为ec49487a491bd8d2e4277daaab5337c35d5d5813。

脚本绑定原manifest SHA、全部11件大小/hash、实际science admission与5科学源码身份。
四个NPZ逐件CRC与allow_pickle=False全数组读取，完成后再核原件未变。
outputs的615数组中41个生成/基线数组是复核输入，574个派生指标数组被重算；
另重算138个paired数组和原JSON汇总。

报告记录1264项派生指标比较，最大绝对误差9.992007221626409e-16。
另14项输入一致性检查的最大差9.5367431640625e-7，出现在sampled context的NumPy/Torch exp跨库舍入；
该项使用2e-6门限，不能与派生指标2e-11门限混称同一精度。
该独立执行使用Python3.12.16、NumPy2.3.5，不能冒称原desktop Torch环境。

792条原flow事件、36计划输入/噪声身份及原MAC汇总得到对账。
12组7/25步的首次更新hash不同，支持各跑完整网格、并非共同轨迹前缀的解释。
本页没有再运行该脚本或模型；整合的是已发布的独立数组复核。
原未知NPZ job的历史状态仍未知，但“派生指标没有独立复算”已不再是当前开放项。

原质量范围不变：8图特征自重构、3个共享目标的noise重复，非像素/四模态输出，非新heldout泛化结果。
7→25步平均cosine增益极小，第三noise下降；复核没有模型forward、RNG、训练或新样本。
动态控制仍需同一cursor/当前状态的真实条件动作值与终止费用，不能把三条完整网格拼成在线最优策略。

## 4. 固定来源

- [main完整差分](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/8e49e8b6d8ce994d898e19e336b2aa9c6884374c...1c9bba2f4add855f5f47bde99d340bad3b7ab731)
- [风险预算实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-intelligence-eval/src/risk_budget.rs)
- [风险预算测试源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-intelligence-eval/src/risk_budget_tests.rs)
- [Natural36独立数组复核](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e9c25fed81c562b20283d3cc1295d4d5da8088f3/experiments/multimodal_output_portfolio/control/real_backbone/muni_natural_features/posthoc_review_20261218)

## 5. 并行固定网格cursor增量

ddb85c8之后有0144a872、b557a819、764dce2d三个提交。ROOT从完整新增补丁恢复并核对Git blob，全文读完prefix_cursor.py（192行/11,117 B，4f4c6ba2e34c8294d6d8f18b606bfb0d8a674007）、run_prefix.py（361行/21,519 B，1f629e483623656678b1bf3f3189a0a7e8b41bc3）及PROTOCOL.json（217行/9,762 B，1277daf856aab3c32f82c45c34f5e22c8df039b9）。[固定来源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/764dce2d039e41249d0b403cb08f64d840a6a2de/experiments/multimodal_output_portfolio/control/real_backbone/muni_natural_features/shared_prefix_20261218)。

实现固定25步master grid，按1/6/18段推进，第1和7步保存后创建新cursor恢复；绑定state、clock、预算、context及模型/配置身份。advance预核NFE容量、失败锁存，账本分别保留entered/completed调用与线性MAC，终点no-op不得新增调用。冻结目标为12个原context/noise计划、36个checkpoint、600条decoder轨迹及12个原25步endpoint逐字一致。第1/7前缀时刻为1/25和7/25，不是旧1/7步完整求解终点。

本页未执行该增量，也未以源码代替实际回执。恢复仅限同进程、同一冻结model实例；调用方验证模型/权重及独立持有摘要仍是前提。它不是跨进程预算权威或CAS存储，也未接actor、评估前缀质量或证明墙钟加速。全局预算唯一消费、崩溃恢复、真实actor和中间decoder质量仍须生产合同及实际验证。

## 6. 后续唯一科学请求与原身份对账

并发93e1c9e2f34b40cc4a6044fd46f8976c2cf5f2ed新增12件launcher、request和原始观察；66de0b54863cef7ac195d0a4a2ac8ddbf403fa9a追加一次有界对账。ROOT阅读两次完整compare，保留它们为后续父链，未覆盖其文件。

请求job1a2881ad637-774e-49db、digest101510306751efb84cbb43bdb0c1433cdac6eac1432e8cce2fc9a792fb952477只有一次科学提交。原launcher核完整源码归档、原admission、25份依赖源码、11件旧科学产物、版本和checkpoint后才执行runner；ROOT全文静读launcher和request，没有据此假定执行成功。

目前返回launch_unknown；status/read从SSH超时转为原private job directory缺失。后续对launcher明示的独立业务目录内SOURCE_BINDING.json和results/artifact-manifest.json读取，也在该次观察返回目录不存在。两类缺失都不是历史exit code，不能由其证明历史未运行。源码、原模型、预算、seed及阈值均未改，未创建替代科学job；600轨迹/12端点的真实验收仍开放。[后续观察原件](resource_recheck_20261218_0747/prefix_business_observation/)。


