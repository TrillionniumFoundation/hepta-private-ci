# HCSN 八个 Rust 模块的补查

**此前缺失的 913 个子树清单已补齐。** 在同一组 6,061 个不同分支末端提交与 3,437 个 codex-rs 一级目录对象中，下列 2,282 个不同 Rust 模块子树均有递归路径清单。按文件路径含 HCSN 的规则得到 176 个路径、272 个文件对象、273 种路径与对象组合，比上次增加 60 种组合。

| 模块 | 本次补齐 | 完整清单 | 含 HCSN 路径的子树 |
|---|---:|---:|---:|
| hepta-agentd | 673 | 1,333 | 333 |
| hepta-infer-core | 98 | 207 | 0 |
| hepta-learning-artifacts | 110 | 220 | 95 |
| hepta-runtime | 32 | 84 | 0 |
| hepta-neuron | 0 | 352 | 174 |
| hepta-cell-roles | 0 | 33 | 0 |
| hepta-plasticity | 0 | 51 | 0 |
| hepta-inferd | 0 | 2 | 0 |

路径筛选会遗漏通过其他命名实现的功能，例如下述 shared_terminal_native24_runtime.rs。八个模块的路径清单覆盖不等于读过全仓所有源代码。本轮另外对 [160 个原始文件](sources.tsv) 核对 Git 对象号、长度与 SHA-256，针对指定入口检查声明和调用。不同版本的公共 lib.rs 与 main.rs 只检查对应标识。没有编译、运行或发布这些历史版本。

## 调用能到哪里

[按末端提交列出的 1,479 条文件引用](routes.tsv)覆盖 81 个带 Native24 的末端提交。经比对 Neuron 的 33 个不同 lib.rs，Cyclic、Polynomial、Compact 分别在 81、74、73 个末端提交上有实现、库导出和示例调用。这些集合互相重叠。

- [Compact 示例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/75219c41c463eeff0b647e2ee21a5f0d15bb0b7d/codex-rs/hepta-neuron/examples/native24_compact_cold.rs)调用的是接受有限二元坐标的库函数。命令行示例本身只给候选五个编辑点和六个观测点，基线只有六个观测点。有限坐标仍需通过驱动有限性检查。[Polynomial 示例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/75219c41c463eeff0b647e2ee21a5f0d15bb0b7d/codex-rs/hepta-neuron/examples/native24_polynomial_cold.rs)调用固定十一点函数。
- 69 个末端提交有 Agentd Native24 分派，其中 63 个也含 Compact。七种 [SharedTerminal 运行时](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/03f79722b4363e123359f5d4a16e967bbcb1c576/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs) 都有显式的家族配置和加载、预测分派。三种 [Native24 分派实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/03f79722b4363e123359f5d4a16e967bbcb1c576/codex-rs/hepta-agentd/src/shared_terminal_native24_runtime.rs)都转给 Cyclic。四种 [模型实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/03f79722b4363e123359f5d4a16e967bbcb1c576/codex-rs/hepta-agentd/src/hcsn_native24_model.rs)只加载 Cyclic、调用固定五点预测并返回 DENY_ALL。源文件共存不能证明同一分派器支持其余两种模型。
- [Cell 恢复适配器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/55cbc64fe18be113759c03a875c8c4f9d48c2348/codex-rs/hepta-agentd/src/hcsn_cell_input.rs)属于另一个末端提交。它要求独立固定的 Cell 原件与清单、10,664 字节普通文件和 Pen 原生标量接口，构造 LoadPenPhase。[说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/55cbc64fe18be113759c03a875c8c4f9d48c2348/codex-rs/hepta-agentd/HCSN_CELL_INPUT.md)明确限定测试来源。没有发现可把 Compact、Polynomial 或新的二元读出直接送入该入口的依据。

## 其他能直接编辑的接口

[HCSNPB02](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a35a68359871462c6526982ac76f621de8af5f38/codex-rs/hepta-learning-artifacts/src/hcsn_parameters_v2.rs) 提供两种参数块。固定首达漂移只允许单输出，受保护线性读出允许 1 至 4,096 个输入和 2 至 256 个输出。偏置必须是显式常数特征。大端 F64 按输入优先排列，逐项融合乘加。该结构适于数值投影，不自带概率语义。

[候选定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a35a68359871462c6526982ac76f621de8af5f38/codex-rs/hepta-learning-artifacts/src/hcsn_learning_v2.rs)把受保护读出绑定到 ProtectedMinimaxEdit，需要相应求解轨迹、评估与成本回执。已有系数能写入相同形状，无法单凭数值证明这些前提。[消费接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a35a68359871462c6526982ac76f621de8af5f38/codex-rs/hepta-learning-artifacts/src/hcsn_parameter_consumer_v2.rs)还要求在线核验当前工件与输入契约，输出仍为 DENY_ALL。耦合 V3 单独处理 Call/Put 漂移。

[Neuron 的 ShadowReadout](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/354d4c2e701fd4a416b82808561e6a79c8451820/codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs)固定使用七个有来源的流特征，分别是预期事件数、两种标记计数、初始首达风险、间隔、占用率、延续价值。可选的 hia-native 分支计算仿射。把三项 MEM、LEARN、常数补零至七项不能建立同一来源和统计语义。[StreamingUpdate](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/01fe13991bd95175a9f548574721c50fb2eda733/codex-rs/hepta-neuron/src/hcsn_streaming_update.rs)有冻结编码器的岭读出候选准备入口，仍需齐全的更新证据和独立效果评价。

## 离线核验

用 [摘要表](runtime.json)约束已有目录审计的 modules.json。resolved 分片只包含补查结果，hcsn 分片是新旧清单合并后的路径、文件及提交索引。tip_ids 中连字符区间含两端。routes.tsv 用 blob 对应 sources.tsv 的文件路径，commit 指当前引用的末端提交。sources.tsv 的 commit 仅给出该对象的一个实例。

运行 `python -B verify_runtime.py 已有模块索引目录 --tips 已有根树索引目录`。可追加 `--sources 目录一 目录二`，原文以对象号命名，允许 src-、rt-、extra- 前缀。脚本复算表格计数和引用关系。有原文时另查对象与固定入口的关键代码。静态检查不执行外来代码，不能判定生产是否配置了该家族、符号是否经所有构建选项启用或用户是否实际调用。
