# 非 HCSN 命名分支中的 Cell、Neuron 与 HCSN 证据

**建议保留双状态 Q24 renewal 作为事件编码器候选，同时保留简单指数平均、独立读出和精确记忆表作为对照。** 这次找到了真正读入 HCSN 参数并返回预测的 Shared Terminal 代码，以及多 Cell 的原生核记录。前者限定于一个很小的专用模型，后者在特定调度下会拒绝所有更新。两者均不足以证明 0.1B、0.5B、1B 已被正常产品调用，或任何一种宽度在七种 Cell 职责上最优。

## 覆盖到哪里

本次使用 `TrillionniumFoundation/hepta-private-ci` 的固定公开引用快照，主线为 `6f9c1d5adba582098378573a56cee66a112c15ec`。以提交和对象 ID 取数，分支后续移动不改变这里的样本。各阶段范围不同。

| 步骤 | 分支名 | 不同提交 | 不同根树 |
| --- | ---: | ---: | ---: |
| 全量名称清点 | 6,065 | 6,061 | 未全查 |
| 上一轮目录清点 | 271 | 271 | 271 |
| 扣除上轮后 | 5,794 | 5,790 | 未全查 |
| 本次按相邻职责增补 | 1,179 | 1,178 | 1,177 |
| 两轮目录清点合并 | 1,450 | 1,449 | 1,448 |

余下分支名都不含 HCSN。1,647 个名称命中至少一类相关词，按名称排除无关构建、平台维护及敏感范围等 468 项。最终样本中，Cell 689、HIA 192、Neuron 82、PFT 64、stem 等 63、RSI 等 9、相邻子系统 128，允许重叠。纳入的两个分支共用提交 `84bd4e79`，不同提交 `06995255` 和 `d2d3bdfd` 共用一棵根树。增补根树均与上轮 271 棵不同。两轮之外还有 **4,615 个分支名**，包括已单独清点的主线。名称不能排除隐藏实现，未把这些分支计入两轮目录覆盖。

按 Git 的对象编码重建本次根树，已有独立提交元数据的 24 项均吻合。选定一级目录对应 1,628 个不同目录对象，其中 40 个复用旧清单。重点追踪研究目录的命名条目和八个产品 crate，包括 hepta-neuron、hepta-agentd、hepta-infer-core、hepta-inferd、hepta-cell-roles、hepta-plasticity、hepta-runtime 及 hepta-learning-artifacts。命中的 1,936 个路径与对象组合含 139 个直接文件对象、1,797 个不同子树。后者复用 208 个旧递归索引，增量读取并逐级重建 1,589 个。体积较大的 `research/cell_utility` 按 19 棵子树分取后合并，完整目录标识一致。

下表只看选域内**第二级条目名含 HCSN** 的子树和文件。更深处的 HCSN 文件仍可出现在 Cell 或产品代码中。

| 分类 | 提交数 |
| --- | ---: |
| 没有对应的二级条目 | 486 |
| 所有 HCSN 路径和对象组合与某一旧头相同 | 416 |
| 组合不同，但全部文件内容在主线或旧选域出现过 | 121 |
| 有此前未见的文件内容 | 155 |
| 合计 | 1,178 |

全选域有 95,908 个不同路径和 95,770 个不同 Git blob，其中 78,545 个未出现在主线和前次选域的并集中。这个宽口径含大量产品源码、测试和运算记录。只计二级 HCSN 命名项为 18,907 个 blob，新增 5,314 个。按首个路径归类，5,071 个属于 `clock_sensitivity`，其中 4,312 个属于 `observability`。这些多为实验记录。改用路径任意位置含 HCSN 的口径，新增 5,546 个。不可把这些数字相加或用作独立架构数。

选取 103 个代表提交中的 825 个不同文本，逐个核对 Git blob、长度和 SHA-256，共 6,690,139 字节。其中 455 个属于二级 HCSN 口径的新增内容。进行了词项扫描、重点调用链及报告审阅、五个数值记录的再聚合。没有逐行审阅全选域，没有运行取得的源代码或远程实验。

## 运行时消费的边界

1. [9b4247e5 的 Shared Terminal 调度](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b4247e5f3bfa96ffbb15f55c4e1ae170db0de29/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs) 将 `native24` 初始化为 `None`。调用 `with_native24_family` 配置之后，`LoadNative24` 和 `PredictNative24` 经 `shared_terminal_native24_runtime.rs` 进入 `hcsn_native24_model.rs`。后者在现有选择与当前版本约束内调用 `predict_fixed_contexts()`。[b8cc0561 的另一个读取版本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b8cc0561807c4c3e4e98cadd1871edd2a89d6843/codex-rs/hepta-agentd/src/hcsn_native24_model.rs) 同样只读。
2. [对应的数值模型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b4247e5f3bfa96ffbb15f55c4e1ae170db0de29/codex-rs/hepta-neuron/src/hcsn_native24_cyclic.rs) 在 248 字节对象末尾读取两个单元各三个大端 F64 参数，顺序为偏置、第一系数、第二系数，绝对值上限 3。只算五个预定义二维点，依次经 tanh、24 格吸收方程与循环终值组合。数值段兼容性、完整模型装载、生产端采用是三个不同结论。其他分支还有紧支撑和九参数多项式数值模型，未发现该入口自动切换到这些实现的证据。
3. [0971d735 的冻结编码器岭回归接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0971d735fae7036c5d931e88f9c5b6da26cf894c/codex-rs/hepta-neuron/src/hcsn_streaming_update.rs) 实现 `CellUpdatePortV1`，可接收 FP64 研究后端的候选。[77db76ad 的跨任务读取](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/77db76adc3fde321d5b21cd4d3daac2f619e5225/codex-rs/hepta-agentd/src/cell_parameter_next_use.rs) 要求独立选择，原任务仍持有参数。未发现由这两个入口自动完成新任务发布和最终采用的证据。
4. [26fb5e56 的 PFT 同隐藏行适配器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26fb5e56808b5b09b979ea07ccf151048644f47a/codex-rs/hepta-agentd/src/pft_vocabulary_same_hidden_adapter.rs) 从同一不可变隐藏行算基础词表分数与修正特征，避免两次提供不一致的隐藏状态。固定头规格为 Pythia-14M 的 50,304×128。这个约束值得迁移到多头读出，但它不能证明上游隐藏行出自指定主干。

## 四组可复算结果

**一、单神经元直接写入。** [e4712ffc 的逐题结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e4712ffcd52c2452f6e502592cf0e6f03acaa945/research/cell_utility/neuron_write/results.json) 对 Pythia-14M 最后一层一个神经元的 257 个可改位置做独立实验。按六题重算，保留集的分母为同十二条输入重复六次。验收失败时恢复原权重，表中验收后指标均为模拟结果，真实采用数为零。耗时按每轮六题求和，计入缓存构建并取三轮 CPU 中位数。

| 方法 | 目标命中 | 留出前缀 | 原始保留 | 验收后保留 | 验收后平均 KL ↓ | CPU 秒 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 直接替换 | 1/6 | 4/24 | 66/72 | 71/72 | 0.013225 | 2.318 |
| 缓存反向传播 | 1/6 | 4/24 | 71/72 | 72/72 | 0.005111 | 9.788 |
| 完整反向传播 | 1/6 | 4/24 | 71/72 | 72/72 | 0.005111 | 无三轮配对值 |

直接替换和反向传播命中了不同的题。作者在开发集上的验收条件包含任务首选和至少 11/12 的首选保持，不能在已揭晓测试集上逐题择优。该实验支持较低构造时间，仍缺跨题质量优势。

**二、状态与简化对照。** [同分支的 neuro_joint 汇总](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e4712ffcd52c2452f6e502592cf0e6f03acaa945/research/cell_utility/neuro_joint/results.json) 中，四个分片共 7,725 个训练侧步骤，两组评测共 15,855 步。阈值和抑制关闭、只保留激活坐标时，23,580 步上 Rust Sparse 与指数平均选中位置的差异总数为零。两组面板的命中率差和均衡指标差均为零。结果限于该简化配置及模拟会话。

**三、HCSN 动态任务。** [c4d8612b 的确认记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c4d8612bb3afb155a05860692ea218af147ee943/qualification/hcsn_continuation_20261207/clock_sensitivity/feedback_confirmation/QUALIFICATION.json) 覆盖两种写入分布和两类动态目标。以 `100 × (1 − mean_ratio)` 复算，四组 HCSN 损失改善 0.027486% 至 0.082967%，均低于事先规定的 10%。这项实验的目标族已知，另一个旧六种子试验仍有一个未知结果。该阴性证据限制了一般化主张，不能直接替代本轮三档模型的任务测量。

**四、Q24 多 Cell 调度。** [4ba1d4eb 的保留记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4ba1d4eb1e8a522d82eb35e70ba5e81f73b8db5f/research/cell_federation/hcsn_scaling/evidence/native-v1/SUMMARY.json) 按 4、8、16、32 个 Cell 各两种调度，合计 4,864 次全局跃迁、7,680 次 Cell 更新和 15,360 次原生标量调用。提案接受 2,816 个、拒绝 2,048 个。全部拒绝都在 32 Cell 串行配置，最终代数为零，而同规模原子批次的 256 个提案全部接受。记录中所有工作进程的时间重叠计数均为零，不能推断并行加速。提案拒绝与旧版本继续完成状态更新可以同时发生。

## 如何复核

- [scope.json](scope.json) 记录快照、分母及摘要。[rules.json](rules.json) 保存名称筛选规则。[heads.tsv](heads.tsv) 里的 ID 按不同提交编号，别名共用 ID。[directories.tsv](directories.tsv) 的 commits 栏是含端点的 ID 区间，其余列给出目录对象、是否复用、文件数及内容去重数。[evidence.tsv](evidence.tsv) 给出代表提交、完整路径与文件标识。末列是简单词项命中，不能用作调用证据。
- 运行 `python3 -B verify.py` 可核对本目录表格摘要、别名、区间、目录归属和证据索引。若持有上轮的 `heads.json` 与 `branch_inventory.tsv`，加 `--snapshot 目录` 可复核名称筛选和旧根树交集。该脚本不联网，也不重新清点全部 Git 对象。
- 要复算 [cases.json](cases.json)，从证据索引指定的提交与路径取得原始文件，按完整 Git blob ID 命名放入同一目录，添加 `--blobs 目录`。所需五个文件的路径末尾为 `neuron_write/results.json`、`neuron_write/timing.json`、`neuro_joint/results.json`、`feedback_confirmation/QUALIFICATION.json`、`hcsn_scaling/evidence/native-v1/SUMMARY.json`。复算先校验原始字节，再用记录聚合指标，无须运行任何历史实验代码。
