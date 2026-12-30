# 控制源码说明

状态：SOURCE_ONLY / NOT_AST_OR_EXECUTED。本文件与 controls.py 在任何控制执行前发布。冻结协议和13类输入来自5ea6e41b531e5b274935ffdd0ee9dbd85eb6dde3；INPUTS.json 未修改。

## 算术和独立对照

controls.py 只使用 Python 标准库。DAG 的实际拓扑执行与矩阵路径和分别计算；异步例子的实际分量更新与理论包络分别计算，保留完整初始历史范围、每次读取索引、被更新块、状态、参考和误差。预期 R、E0、M0、DAG 输出以及效用/成本分数由执行前 INPUTS 提供。无浮点比较、随机搜索或事后阈值调整。

F01–F04 的参考定义覆盖 t=-D 到最终状态。三角波使用完整整数时标，漂移逐相邻参考点核对。公平性核对已冻结周期调度的每个循环起点和完整 B 槽窗口；F04 故意不满足该条件，结果只展示错误套用公式的反例，不能作为通过稳定性合同的运行。

F05 明确执行合成 clipped-affine 映射。原生 CellHead 的越界行为是拒绝，脚本没有把此反例的 clipping 冒充其实现。

R01/R02 从 F02 保留的第96状态取输入。先对特征执行 Q24 向零量化，再按整行整数累加和一次向零除法计算分数。源中标明它们是合成 Q24 行算术；没有启动 Rust 或加载真实 Cell/Encoder。action margin 与 uncertainty 单独核对。

## U01 的局部训练和部署输入

两个局部 ridge 目标分别使用各自冻结的标量训练特征1。候选参数3/2准确最小化这些局部目标。

第二个 Cell 在实际组合中的输入随第一个 Cell 的参数改变：旧运行时输入为1，新运行时输入为3/2。脚本保留 frozen_local_training_features 和 deployed_second_input_old/new。它没有声称第二个 Cell 在变化后的运行输入分布上又重新最优化。这个差异正是局部目标下降不能代替完整组合验收的原因。

## 输出与运行方式

最终 SOURCE_MANIFEST.json 冻结五个文件的 Git blob。运行入口：

python3 controls.py --output /absolute/new/result-directory --source-commit FULL_FROZEN_COMMIT

脚本创建新输出目录，核对完整文件 roster 与 blob，写入 ENTERED.json，再执行固定13类控制。CHECKS.json 和 RESULT.json 采用 exclusive create，并保留全部失败。执行结束重新检查源文件字节，拒绝同一过程内源漂移。source-commit 是调度者提供的标识；真正 checkout 身份需要 CI/Runtime 另行记录，脚本不以该字符串自证 Git 来源。

合成 affine、clipped、Q24 行及两 Cell pipeline 的算术求值分别计数。它们不是已加载真实模型的 forward 次数。所有自然采样、真实模型、训练、原生执行、owner采用和外部支付保持0或未发生。

数值控制不能提供生产 source permission、CURRENT CAS、自然 law 覆盖或部署时延保证。未知前提不会因某个有理数检查通过而变成已验证。
