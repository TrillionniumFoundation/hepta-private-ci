# ALTER 官方代数检验

核验日 2026-12-21；源码固定在 [lzrbit/ALTER](https://github.com/lzrbit/ALTER/tree/770e482888011db216801645a3971f4627831254) 的提交 `770e482888011db216801645a3971f4627831254`。

真实执行作者的 `python examples/minimal_ridge.py`，保留未修改源码、source manifest、stdout、stderr、环境与返回码。Python 3.12.16，NumPy 2.3.5，SciPy 1.17.0，单线程，耗时 0.665944 秒，exit 0；零 LLM 调用，零梯度优化步骤。

| 检查 | 实测结果 |
|---|---:|
| BA′ 与独立求出的稠密最优解之差 | 6.27e-13 |
| 最优点的解析一阶条件残差 | 2.53e-14 |
| 广义特征路径与逐强度直接解最大差 | 2.94e-10 |
| guard 主子空间上的更新残差 | 5.96e-15 |
| RegMean 等价映射误差 | 2.25e-12 |

作者程序还验证保护损失随强度单调下降、**包括 ridge 项**的新任务拟合代价单调上升，以及其局部斜率为负强度。移除 ridge 项后，后一斜率关系不成立，完整输出有数值对照。

此处仅验证随机小矩阵上的闭式代数实现；没有加载机器人策略、执行 LIBERO episode 或复现论文性能数字。论文的完整方法先用梯度 LoRA 学新任务，再无梯度编辑 LoRA，不能称全流程免训练。

论文：[Learn, Then Edit, arXiv:2612.16706v1](https://arxiv.org/abs/2612.16706v1)，2026-12-10。作者[项目页](https://lzrbit.github.io/ALTER/)明确承认：给定相同 practice rollouts，简单规则选取强度可与 Agent 相当；Agent 的价值在受约束工具调用、正确实现和验证流程，不在保证优于固定解析求解器。

本目录 `source/` 保留执行所需的原始 Python 文件及上游许可；完整源码身份在 `source_manifest.json`，运行结果在 `result.json`。在同一版本环境中，进入 `source/` 后运行 `python examples/minimal_ridge.py` 可重跑该小矩阵检查。
