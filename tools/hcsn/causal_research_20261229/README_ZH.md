# 研究分支增量与 Hepta 控制接口核验

**建议保留原控制首层、明确记录数值批次，并在 40 维读出处保留精确回退。** 历史结果支持复用传输、复用大部分矩阵及定点读出。将所有角色换成同一套首层计算会改变临界决策。三档模型都出现了这个问题。

## 直接影响架构的证据

### 共享输入与控制路径

[联合读出实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_joint_20261228/README_ZH.md)在同一输入中传入多路任务及控制信息。由[三份临界样本统计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_joint_20261228/stress.jsonl)重算，三个尺寸各有 234 个既有竞争边界输入，合计 702 个。各方法相对旧控制选择的变化如下。

| 首层计算方式 | 0.1B | 0.5B | 1B | 改判总计 |
|---|---:|---:|---:|---:|
| 直接替换为新任务首层 | 77 | 82 | 87 | 246 |
| 混用新旧信号 | 118 | 97 | 116 | 331 |
| 预乘后折叠为 32 列 | 5 | 0 | 1 | 6 |
| 解码后重用原控制首层 | 0 | 0 | 0 | 0 |

[实际张量回放记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_joint_20261228/exact.jsonl)还暴露了复核条件。相同输入从每批 2 条改为每批 10 条，0.5B、1B 的七头最大差分别为 4.05×10⁻⁶ 和 3.34×10⁻⁶，选择均未改变。两条批次不能复现大两档的原头摘要，按原十条批次运行后摘要一致。权重清单还应绑定算术精度、批次和求和次序。

[控制结果压缩试验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_projection40_20261228/README.md)在全宽前向之后把七头所需信息送入 40 维接口。[间距检查结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_projection40_20261228/GUARD.json)中 1,644 次既有提案都由整数检查直接确认。额外构造的 492 个临界输入均需精算，回退纠正 78 处差异，复核后分歧为零。完整前向的资源开销仍在。原 Cell 数值端口因缺校准材料，对 1,644 次请求全部弃权，不能把提案匹配算作宿主执行。

### 参数场与代际交接

[PFT V1 交接试验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_owner_pft_20261228/README.md)仅开放 PRED 首行和首偏置。按[实物参数数与保护字节](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_owner_pft_20261228/PHYSICAL.json)复算，三档每次可写 1,025、2,049、2,561 个 F32 标量。核验还比对了三档父清单和首层 drive 清单与控制试验的身份。

[Rust 复核汇总](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_owner_pft_20261228/VERIFIED.json)包含 15 个候选、135 个合成探针与 465 次预期拒绝。仅检查分片布局时，15 个同布局兄弟版本均能解码，无法据此识别正确任务前缀。建议提交时同时核对任务、父代、目标代、前缀摘要、真实参数字节与边界交接。核验只覆盖离线候选准备。

### HIA 重试与写入效果

[BANKING77 离线重试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_retrycases_20261229/README_ZH.md)补上了此前单次角色读出缺少的失败后再尝试记录。[分阶段计数](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_retrycases_20261229/evidence.json)和[逐任务写入对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_individual_20261229/evidence.json)共同覆盖同一批 2,272 条后续任务。本轮重算各阶段成功数与调用数，得到下表。

| 方案 | 完成 | 总调用 | 模拟费用格 |
|---|---:|---:|---:|
| HIA 有序策略 | 1,589 | 3,695 | 5,118 |
| 固定两步 | 1,589 | 3,695 | 5,118 |
| 最多四步 | 1,852 | 4,903 | 10,317 |

每步在离线环境中获得标签判定，最终完成率不可解释为单次准确率。[逐任务写入](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_individual_20261229/README_ZH.md)记录 1,423 次真实回传的分类成败位及 683 个缺测标记，合计 2,106 次。上一任务引起 728 次下一任务权重变化，仅一次状态变化，放行决定无变化。若后备动作被拒绝，后续不会自动获得该动作的成败位。缺测应保持独立，另需付费观测或可验证迟到回执，才能检验拒绝规则是否值得改变。这些数据未涉及真实用户、线上交易或宿主授权。

[另一项 0.1B PRED 试验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_owner_hia_20261228/README.md)在 11 个仓库中只批准 3 次替换。由[等仓 Brier 原表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_owner_hia_20261228/SUMMARY.json)复算，相对从不替换平均降低 0.000867，3 个替换仓中 1 个改善、2 个退步。只用上一个结果的 Brier 为 0.038961，低于准入方案 0.047013。均属既往回放，不能加入新前瞻面板。

### 传感读出

从[六分类混淆矩阵](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_motion2_20261228/results.json)重算 17 种组合，[传感 V2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_motion2_20261228/RESULT_ZH.md)在新的 21 人、7,352 个窗口中，三个尺寸及整型、浮点两路均命中 4,302 个。V1 命中 3,939 个，V2 单用加速度命中 4,614 个。V2 的改进与额外传感通道的贡献应分开报告。该研究将原数据的官方 train 划分作为本轮新留出，先前的 test 划分已用于设计诊断。

## 清点范围与复核

- 从[历史映射](../causal_branches_20261229/branches.tsv)中固定的 253 个提交出发，21 个没有 research 树，9 个存在该目录但没有匹配名称。20 棵不同 research 一级树共给出 128 个名称含 HCSN 的子树引用，对应 100 个目录名、102 棵子树。复用主线 4 棵、分支抽查 1 棵、此前已展开且没有下级目录的 11 棵。新增 86 棵递归响应均完整，未截断。
- 新查树共 7,045 条文件记录。按 Git blob 号剔除主线、前轮分支专题、资格树、已核查文本及清单所见的 50,238 个既有对象，留下 6,434 条引用，合并为 5,905 个路径、5,907 个路径版本、5,601 个独立 blob。独立对象声明大小合计 196,900,687 字节。只取树元数据、专题说明和必要的数值汇总，没有下载原始模型、数据集或运行日志。
- [trees.tsv](trees.tsv) 给出逐树来源、代表提交与覆盖数。[evidence.json](evidence.json) 绑定选读原件及增量索引。通过 [check.py](check.py) 的 `--list joint` 可列出路径和对应树编号。空字符串列出全部增量。压缩文件仅保存新增路径与树编号。
- 运行 `python -B check.py` 可离线复核清单。已用连接器缓存核验九份评分原件的 Git 对象号，复算见 [scores.json](scores.json)。可选 `--scores` 使用 GitHub CLI 重新读取九份小型汇总，`--git REPO` 从有完整历史对象的本地仓库复原路径、对象号和长度。未另行执行这两种取数模式。
- **剩余盲区** 包括 research 中一级名称未匹配的 168 个子目录名、196 棵不同子树，以及其他源码目录、分支名不含 HCSN 的未选分支、已删历史、归档内部与外部实物。当前清点不能证明没有跨目录复用的等效实现。评分复算独立检查所列汇总数字，未重训模型或重跑原生 HIA、Rust 和设备端全流程。
