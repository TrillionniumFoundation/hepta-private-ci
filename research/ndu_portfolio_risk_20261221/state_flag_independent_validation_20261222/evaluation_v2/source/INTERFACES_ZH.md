# 八项评测接口：原源绑定与新入口

以下是 SOURCE ONLY 实现闭包，不是实际评测通过。完整 SHA/字节在 INPUT_BINDINGS.json；旧源都来自已发布 `420ad63edbf9f38dcf3e43ed33e345ef42c2b278`。不会因新输入从10000行改回原512 loader。

| 接口 | 具体旧源/函数 | 新文件和可执行连接 | 当前范围 |
|---|---|---|---|
| 1. checkpoint与标准化 | state_flag_io.load_model/model_identity；model.JointLowCost | eval_gate.legacy先全原件/真训练0门，再export_core.fit | 三seed各STEP600、generator、actor；mean/scale逐buffer核对 |
| 2. 独立新域输入 | 原data.py的逐id损坏顺序；已冻结mnist_adapter.prepare | eval_gate.data全manifest/真准备0；run_once只load inputs | x[10000,128]/id固定，32×312+16，无新数据获取代码 |
| 3. 两元素导出 | state_flag_kernel.edit_from_original；state_flag_io.save_standard_actor | export_core.export_actors原快照重置、两坐标、标准actor重新载入全身份 | 固定−10/−8/−8与0；不改generator/其它参数 |
| 4. 真实完整树调用 | model.tree/action_probabilities/terminal_mass；kernel.tree_once/actual_actions | export_core.batch一次body+两actor，保存full-tree P与实际漂移 | 不以selected active packing声称相同F64图 |
| 5. 旧q52与失败域 | proposal_masses.midpoint_masses；kernel.quantize/exact_q_total | export_core.save_node保留全部P与成功/失败CDF；score_math.node/exact_leaf_total独立整数检查 | 不floor；失败arm整批q缺失，共享physical失败影响两臂；有效对照保留，配对不择交集 |
| 6. 质量与成本 | model.flat_rewards/reward/costs；torch_objective.conditional_utility | score_math独立G/C/R/CE，TI按j/IT按i，每叶乘积先于期望 | 不导入model/scorer；声明独立F64求和而非Torch位同 |
| 7. 完整配对/分类 | 原saved三seed逐input聚合约定 | score_tables全16/8/160/80；PER_INPUT保留六指标与valid | 严格F64正负零，缺失不择交集、不改c |
| 8. 真成本/退出/来源 | kernel.Ledger；state_flag_gate.snapshot/runtime_check；H原终态格式 | run_once显式单阶段、eval_evidence真request/start/terminal/read闭合、全部输入首末hash | 实际Linear、wall/IO/失败分开；内部complete须外部H0 |

## 与旧 selected-only 的八接口不同

本表补齐“新域完整树评测”的入口。candidate_v1/SAMPLER_INTERFACE_ZH.md所列 selected-only 八接口仍按原范围开放：概率形成、活跃batch矩阵、CDF格点、multinomial、lane联合依赖、菜单与终端、visited失败域、导出实际工作。不能把这里的参考律评分当作其执行资格或实际收益。

## 构建与运行前还缺的具体身份

1. 根任务正在完成的 adapter 几何/格式/重复性资格与真实准备产物；本任务不重复这些工作。
2. data 的真实完整 manifest 和 H 原 request/start/terminal/read，固定填入 request，再由 source gate消费。
3. 当前保留 CPU runtime 的 fresh byte核对及闭合源 staging；历史 RUNTIME 文件身份不等于此刻文件仍存在。
4. 新科学/入口源码完整审阅、发布回读、SOURCE_FREEZE及publication receipt；先发布后运行。
5. export 真0/完整所有批次与manifest后才填写 score 的实际export闭合输入。H unknown只恢复原job，不换key自动再执行。

这五项是执行就绪/证据条件，不是额外用户许可。没有新模型、评分、数据下载或sampler资格已经发生的表述。
