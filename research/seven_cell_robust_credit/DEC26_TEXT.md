# 全分支正文核查、三个候选入口和主干再复算

[固定快照与范围](DEC26_AUDIT.md) · [全文回执](dec26_text.json) · [逐树共同出现](dec26_link.json) · [主干复算](dec26_proofs.json) · [后续两版](dec26_after.json)

## 全仓读取的边界

快照覆盖 5,907 个分支，含 5,903 个提交、5,867 棵根树。遍历目录得到 339,150 个不同叶标识。第二台主机从提交清单重新取得全部提交和树，再建目录与文本对象索引，回执与第一台逐字节一致。对象号和路径检查覆盖这些提交的当前树，不包含每个历史版本的每一次写入。

按[已公开的后缀与排除规则](tip_sources.py)读取 139,207 个不同文本对象，共 2,013,610,703 字节。从其中两棵树的普通 Rust 路径再核实因同内容别名而被排除的 114 个对象，2,040,940 字节。合计 139,321 个对象，2,015,651,643 字节。传输出现断连和超时，两批均按实际可读对象补缺，最终无缺项。每个对象按字节重算 Git 编号和独立内容摘要。此处的“全”限于上述范围。程序阅读、字面搜索、人工理解和实际执行各有单独证据。

第一批正文中按优先分类计 56,309 个 Rust 对象、579 个 HIA 文件对象。后者 574 个含汇编标志，295 个含 V8、188 个含 V9 标志。存在标志不证明整个程序来自相应的编译器或能与另一个文件一起执行。

## 代码接合点

以下是同一个指定 Rust 声明在全部分支头的出现数。七个符号是为工程接入选的检测点，与 PERC、MEM、PRED、CTRL、ACT、VERIFY、LEARN 七类职责并不一一对应。

| 声明 | 分支数 | 要检查的责任 |
|---|---:|---|
| CellRoleV1 | 1,101 | 定义功能角色 |
| CellKernelV1 | 2 | 执行计算的公共接口 |
| CellMemCreditOwnerV1 | 5 | 保存已结算的记忆信用 |
| CellSplitPlanV1 | 1,185 | 登记分化提案 |
| AgentdLearningOwnerV1 | 4 | 在宿主持有学习状态 |
| LearningIterationCoordinatorV1 | 2,357 | 编排一次迭代 |
| run_intelligence_with_learning | 728 | 普通任务与学习连接 |

所有七项在一个分支头共同出现，位于本研究分支的 [b8b25b99](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b8b25b9979a0e2fd5e433f3699c4e0a129bc1e17)。主干 d41e7663 和冻结的集成候选均只检出角色、分裂、迭代、执行这四项。没有同时含七项及指定预测读取标志的头。异名、宏生成、测试隔离、配置开关和未链接源都可能改变实际覆盖。因此需要以可编译程序和真实的调用关系交叉验证。

[第一份](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3706286ebd1124fded2dfcca9e8a0bf988dc5d69/codex-rs/hepta-agentd/src)、[第二份](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3f962212900842f0f554f0ccd031cfc748da94d3/codex-rs/hepta-agentd/src)和[第三份](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/68d5180bbc9602e38489528eb76b3cc565b6a800/codex-rs/hepta-agentd/src)均命中预测读取。对应 9 个预测模块及测试内容完全相同。命中位置是持有者对读取文件的模块引用。预测基于已提交的 Sparse/MEM 特征，使用 9 个打分和显式结果来更新累计损失。持久层要求外部见证，读取意向绑定当前准备结果、请求、代次与已登记预测。仅有接口不能证明预言机或外部行动可靠。研究分支在 d433abbb 的宿主尚缺 AgentdPreparedCellRunV1 和 AgentdCommittedSparseMemFeaturesV1 两个导出，直接复制读取文件不足以连通。

## 更新后的主干

| 提交 | 路径 | 不同对象 | 总字节按路径计 | 直接含义 |
|---|---:|---:|---:|---|
| [f36123c1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f36123c1ea558187fd893dab88b332d9dec0e718) | 20,368 | 19,398 | 337,314,895 | 加入确定性递归与动作约束资格程序 |
| [3e58ae23](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3e58ae23c938c2e1cee4e65f210edb512cc5cb00) | 20,392 | 19,419 | 337,470,996 | 固定表示上界、执行依赖 |
| [94019531](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9401953172233b11358783d826fc36e927664786) | 20,402 | 19,429 | 337,508,871 | 配对 NDU 有限样本界与全局阈值上界 |

三个版本均有 6,970 个 Rust、29 个 HIA 路径。逐个读取全部内容。最初将两个浅克隆串联时，Git 把所需父提交当成浅层边界。另建只引用已下载对象的裸仓库，重新核对祖先关系、三个主干回执及所有新增路径。

- [递归检查](dec26_proofs.py)隔离运行三份已审阅的参考程序，除明确排除的环境和时间字段外与主干一致。最新参考覆盖 192 对策略、729 次 Euler 比较。81 对满足逐状态非负条件，42 对根值严格提高。另见[真实 Rust 与 HIA 重放](RECURSIVE.md)。
- [表示上界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3e58ae23c938c2e1cee4e65f210edb512cc5cb00/research/wsp_continuation_20261226_e044/literature/fixed_representation_bound/RESULT_REPORT.zh.md)在人工例中，用精确到达质量约束得到 49/100，放宽后变为 31/25。报告的原模型费用列为零，不能由此单独断定可达域内费用信息不可辨。尚缺实际模型完整状态和收益支持的数值上界。
- [配对界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9401953172233b11358783d826fc36e927664786/research/wsp_continuation_20261226_e044/root_theory/PAIRED_NDU_FINITE_SAMPLE.zh.md)要求固定方法，按独立世界计数，条件分布先在世界内积分。八窗重复轨迹不能直接满足这个总体推断条件。此次没有另行接管主干的预注册训练或检验。

## 重算

按[清单说明](DEC26_AUDIT.md)准备目录。MAIN 含各版提交和文件且保留相应祖先关系，TEXT 持有选中文件和两棵补充目录，TREES 持有分支提交和树。NEW 是上次 census 刚生成的输出目录。

~~~sh
python3 -B -S dec26_audit.py originals "$TEXT" "$NEW" | cmp - dec26_text.json
python3 -B -S dec26_audit.py combined "$TREES" "$NEW" | cmp - dec26_link.json
python3 -B -S dec26_proofs.py "$MAIN" | cmp - dec26_proofs.json
python3 -B -S dec26_after.py "$MAIN" | cmp - dec26_after.json
~~~
