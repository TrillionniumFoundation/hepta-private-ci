# Cell 系统全仓审计与持续实现：2026-12-23

综合架构、七谱系进展、条件性推导、负结果和逐阶段证据见 [AUDIT_ZH.md](AUDIT_ZH.md)。第十三版前研究证据已推至5ce7eb6b，产品候选至ae3eabde；main最近核对为8ff72549。代码位于[PR #8792](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8792)，研究与原件位于[PR #8781](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8781)。候选不等于main默认启用。

全仓结构盘点覆盖初始主线18,174路径，深入审阅七谱系/HIA/owner/学习采用等关键链；没有据此宣称逐行读完5,878个历史heads。原版本关系见 [SOURCE_PUBLICATION.json](SOURCE_PUBLICATION.json)。

## 架构与研究判断

采用共同执行stem、四种内核家族、七个功能谱系与动态实例数量。stem统一身份、参数/状态ABI、消息、预算、因果读集和恢复；语义小头、时序状态、持久记忆、确定性服务保留各自计算语义。PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN是职责，不要求七个大模型或七个进程。

保留owner、journal、readback和App Server，针对异构状态、实际消费及下一代采用改造。[CELL_STEM_AND_LOCALITY_ZH.md](CELL_STEM_AND_LOCALITY_ZH.md)给出局部传播和动态图因果依赖的条件。

## 已完成与正在完成的实际范围

| 入口 | 实际证据 | 接续范围 |
|---|---|---|
| [composite_readset_v1](composite_readset_v1/)、[composite_currentness_v1](composite_currentness_v1/) | 原Sparse/MEM提交、完整读集与评分当前性、native与冷恢复 | 连续CJ04的12定向已分段通过；五次取消保留，V11最终取消；完整ordinary/native未通过，完整原件已封存 |
| [moment_horizon_hia_consumer_v1](moment_horizon_hia_consumer_v1/) | 53 f0、40 VM与公开lease边界 | 默认生产部署另验 |
| [cj05_split_install_v3](cj05_split_install_v3/) | 10→5+5安装，13定向、386全套 | 定向为子集；默认采用和结构收益未完成 |
| [r1_parameter_reader_v5](r1_parameter_reader_v5/) | CURRENT三manifest、完整head、原owner核对；386/310两片全套 | 两代真实学习与未来E |
| [learn_a1_reader555b_v1](learn_a1_reader555b_v1/) | 106 native、52 Reader；1,285成员原件 | 人工bias改善label1、恶化label0，不是正式学习收益 |
| [learn_a2_history_v6_v8](learn_a2_history_v6_v8/)、[learn_a2_v9](learn_a2_v9/) | 旧失败保留；V9实际30案例/133 Reader通过，恢复与fmt完成，18最终源码/1504原件已发布 | 已资格二进制绑定tested源码；格式化后无重建重测 |
| [learn_baselines_v2](learn_baselines_v2/)、[learn_cost_ledger_v1](learn_cost_ledger_v1/)、[learn_chain_ledger_v1](learn_chain_ledger_v1/) | 基线34、成本31、采用链38各自通过 | A4原20项及新增2项人工边界通过；B1两组新准入通过；正式第9单元留存超限，原研究INCOMPLETE |
| [learn_har_official_preparation_v2](learn_har_official_preparation_v2/) | 官方ZIP61,005,872B，原curator一次成功，1,243去重窗口 | 原ZIP及21文件保留ROG，0模型评价 |
| [learn_r1_design_v1/theory_addendum_v1](learn_r1_design_v1/theory_addendum_v1/) | 强凸目标、BVLS、浮点/定点误差、精确梯度差距界 | 数学界尚未伪报为正式HAR测量 |
| [windows_writer_handle_v7](windows_writer_handle_v7/) | 47定向、另792全套/3跳过，10 test-only文件 | 原OS33与观察器失败保留 |
| [v8_default_sandbox_v1](v8_default_sandbox_v1/)、[v8_smoke_feature_v1](v8_smoke_feature_v1/) | 默认sandbox与显式feature选择；release/sandbox各6项原测试+fix/fmt | 不等于原生V8/Bazel源构建通过 |
| [ci_v8_d4_originals_v1](ci_v8_d4_originals_v1/)、[ci_v8_ae_originals_v1](ci_v8_ae_originals_v1/) | d4和ae各八项本次完整日志，均远程能力查询UNAVAILABLE/exit37 | ae工作流已failure：8 Linux失败、6其他OS取消；Cargo smoke未达到 |
| [credit_version_v1](credit_version_v1/) | 独立版本/共同祖先信用与退役界，256轨迹和1024界检查；独立静态理论审阅 | 未来持续可塑合同；未改A4或声称任务收益 |
| [learn_a4_boundary20_v4](learn_a4_boundary20_v4/)、[learn_a4_gross2_v1](learn_a4_gross2_v1/) | 原20项及2项人工边界均完整退出0，原件齐全 | 不等于真实HAR或整个监督器资格 |
| [learn_a4_cost_scope_v1](learn_a4_cost_scope_v1/) | 原46份计时来源与A2范围、显式B1决定、最新云约束 | 历史总成本null；B1八生产模块及实际输入独立静审完成，两组准入实际通过 |
| [learn_a4_accounting_b1](learn_a4_accounting_b1/) | 73成员完整源可从V3+差分重建，原V3 69远端文件逐一核对；root/独立源码审通过 | 两组13次origin/history/asset真实准入通过；实际ROG输入冻结；原job因128MiB留存上限失败，完整成本已发布 |
| [credit_memory_v1](credit_memory_v1/) | 版本尾界、有限容量与数值误差、NDU信息/因子化条件及独立审阅，0新增数值运行 | 信用库实现及统一收缩条件尚待实际支持 |

A2 V9只修研究driver的Tokio MultiThread配置，1 worker/1 blocking thread；原30案例完成133 Reader、207 Cell帧/207 witness帧，19项拒绝均0模型开始。原编译392.507515240秒，资格45.850388337秒，官方数据/训练/native均0。旧失败不被新通过覆盖。scoped fix范围外两文件恢复后最终fmt完成；18份最终源码位于learn_a2_v9/final-source/，资格二进制仍对应原tested字节。

A4已绑定实际Reader/native输出、不可变head和固定完整轨迹。20项原人工边界与2项gross资格分别实际通过，0正式数据模型调用。h身份按实际supervisor/controller绑定并计整个cgroup；原reservation、共享费用、失败前缀与非静止尾部均有原件。

## 正式学习与RSI出口

七方法×八seed×两代，固定49参数head中的24个Q/K，更新25个VL/bias。T1/T2/G2/V1/V2/E为256/256/256/135/151/445；G2重用训练窗口，1,243去重窗口仍有受试者相关性。normalizer仅用T1。E已由curator准备；正式B1原研究未完成，E未解封；学习器评价须等待全部112代际闭合。

每代一个候选，严格Brier改善及BA约束决定采用；下一代读取实际采用的完整参数。56单元共112个代际闭合后唯一释放E，实际评价初始和两代采用物。未知调用保持区间；1200秒活动预算覆盖两代及终评，含输入、checker、失败和留存，共享科学成本固定按1/56分摊。原部分历史科学准备缺完整单调计时；已显式选择B1资产条件前瞻成本，新controller实际setup至科学留存全计，历史UNKNOWN保留，不能继承原raw-to-result总成本结论。

同信息实验中早期优势反转、复杂belief未普遍改善控制、高折扣仍未决、离散trace存在盲点等原结果均保留。RSI要额外比较系统实际产生的改进器I_g，在相同target/数据/完整预算下能否超过冻结I0、标准再训练与强archive/search。本次外部审计补丁不登记为Hepta自主RSI。

最新原件：[B1两组准入执行](learn_a4_b1_admission_v1/execution/)、[准入实际结果](learn_a4_b1_admission_v1/results/)、[正式B1输入与GO](learn_a4_b1_formal_v1/)、[CJ04第五次取消完整增量包](cj04_cancelled_full_final_v11/)。原正式job `1a2a5ead068-d253-17847` 权威exit1、非timeout/cancel；[原失败与完整成本](learn_a4_b1_failure_v1/)保留1,921次native、4,517次Reader。g2.step.048后留存134,903,561 B超过128MiB，原门未改、原job未重试、E未解封；历史全成本未知仍保留。
