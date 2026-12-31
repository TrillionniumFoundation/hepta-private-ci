# 12 月 WSP 补充研究

核对日期：2026-12-31（America/New_York）。三项均为当前 arXiv 预印本。作者报告的分数与实验量不计入 Hepta 的完成数量。

| 工作 | 与本轮设计相关的事实 | 本轮范围 |
| --- | --- | --- |
| [Can Weight-Space Programming Replace GRPO for LLM Post-Training?](https://arxiv.org/abs/2612.25872)，12/16 | 已能解析的基础答案子集上，WSP 在 20 设置中改善 1 个，GRPO 改善 12 个；WSP 多数增益关联结束或答案标记，约束解码可匹配这些增益 | 文献核对；未重跑四个推理 benchmark |
| [Neural Engineering with Weight-Space Programming: Efficient Tabular Predictors Built by LLMs](https://arxiv.org/abs/2612.01168)，12/1 | CoreTab 在 30 个二分类任务直接编排稀疏网络；非零权重中位数 238；同架构梯度训练在 22/30 个任务更差 | 核对允许数据/统计、禁止拟合的合同；未重跑 TabArena |
| [Looped Weight-Space Programming: LLM-Written Transformers for Long Algorithmic Reasoning](https://arxiv.org/abs/2612.41432)，12/24 | 将已知算法一步写入共享 block 并循环；作者报告 Maze-Hard 20K 权重网络 100%，同架构梯度训练 0% | 固定官方源码与迷宫权重；本轮是小型确定性机制复现，实际结果见对应 RESULT |

CoreTab 仍允许 Agent 使用训练数据和开发反馈；无优化器不等于没有数据、搜索和选择成本。跨 CPU/GPU 的推理倍率不能外推为 Hepta 的端到端倍率。LoopedWSP 对已知算法的构造，也不等于任意训练 checkpoint 的开放知识修复。

## 三类验收

- 行为与接口修复：阈值、结束、符号、舍入有明确反例时，修改最小坐标并检查保留行为。本轮 EOS、编译器边界与上游 Q30 反例提供这类定位证据。
- 解析构造：给定可观察状态、规律、效用和费用，Bellman 回拉或循环算法可以写成参数；仍须绑定编译源、数值实现与预算。
- 数据估计：本轮 ridge 与约束残差没有 decoder 反传，却仍使用数据、线性代数或优化，须和等预算 Adam、bias-only、随机、无状态基线比较。

## 官方迷宫复现合同

[mbzuai-oryx/LoopedWSP](https://github.com/mbzuai-oryx/LoopedWSP) 固定提交 `4e76d9b763dd5f177dfe7c282c0543f34f2a0861`，六份原始文件身份见 OFFICIAL_SOURCE_MANIFEST.json，MIT 许可证随包保留。

独立 BFS 先从 32 个固定障碍 mask 选出全部 16 个可达 5×5 迷宫，全部最短距离为 4，再运行网络，无随机数和反馈选样。三臂为官方 F64 完整循环、单循环、清零副本输出矩阵的路径字符列，各 16 次；恢复后再重放第 0 例，共 49 次 forward、零拟合/梯度。被清零的是唯一 F64 标量 out.W[14,4]，值 2→0。比较最短路径采用官方同一平局顺序。

这是循环与特定输出坐标的功能消融，不是质量提升或完整 Maze-Hard 复现。实际 block 可在不再变化时提前停止；49 指网络 forward 次数，不是 block 循环数。恢复输出、恢复 logits 字节、权重字节恢复、官方文件不变与有限 logits 是技术完成门。执行状态和耗时依 RESULT 与外部终态确定。

## Hepta 的研究方向

新 HCSN 面板的 high-hazard 质量门仍失败，不能用微小的整数 belief 误差或训练约束可行覆盖。优先分解状态和 posterior 读出的竞争、模型族与环境的失配、Continuation Q 的完整费用；已经通过的解析算子无需反复投算力确认同一事实。

