# LoopedWSP 官方权重的小型独立重放

日期：2026-12-29。

## 范围和来源

本实验重放 [Looped Weight-Space Programming](https://arxiv.org/abs/2612.41432) 作者已经发布的 maze 和 Hanoi 参数及 NumPy 通用运行器。固定仓库为 [mbzuai-oryx/LoopedWSP](https://github.com/mbzuai-oryx/LoopedWSP)，提交 faa5fa4f7fc5c0d82a7a47895ad7521d9cbc40dd（2026-12-25）。7 个源文件、配置、NPZ 和 MIT LICENSE 均核对提交树中的 Git blob、字节数及本地 SHA256。见 provenance.json。

这里没有重新让 GPT 或其他 LLM 生成权重程序，没有训练，也没有调用 GPU 或付费模型。结果支持已发布权重程序可以执行所测算法；不能证明生成这些程序的新会话成功率，不能替代训练基线，不能外推为 HeptaTrader 收益提升。

## 运行方式

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 reproduce.py
```

Python 3.12.16，NumPy 2.3.5。原版 vendor/weights/run.py 未修改。所有权重以 float64 运算，保持原 attention mask、embedding、readout 和循环规则。源矩阵的稀疏存储由作者运行器解释。

maze 使用 7、11、15 三个边长与 1001、1002、1003 三个固定种子，共 9 个新生成输入。生成器采用 DFS 迷宫并添加保持连通的通道；它不是论文原 Maze-Hard 测试集。原循环数为 2 × 输入 token 数。最短路径由独立 BFS 计算，且保持作者规定的 D、L、R、U tie-break。逐例输入与输出均保存在 results.json。

Hanoi 使用 1–10 个盘的完整合法最优序列，累计验证 2,036 个动作。原版没有 max_new 限额，为避免负控无限生成，对两分支统一设置外部停止预算 2^n+1 个生成 token。没有修改网络参数、循环数或上下文范围；所有正常网络均在预算前输出结束。每步验证合法性、终局及动作数 2^n−1。

## 负控

在内存副本上把所有共享 block 张量清零，保留 embedding 和输出层。配置、输入和评估预算与原网络一致。该消融隔离共享计算块的作用。它没有经过训练，不应作为“充分训练也失败”的证据。

## 结果

| 任务 | 作者权重 | 共享 block 清零 | 验证标准 |
|---|---:|---:|---|
| maze | 9/9 | 1/9 | 合法最短路径且满足指定 tie-break |
| Hanoi | 10/10 | 0/10 | 全部动作合法、到达目标、动作数最优 |

迷宫负控通过的一例为 7×7、seed=1003，S 和 G 相邻，最短路径长度为 1，不需要中间路径标记。该例保留在总结果中，没有剔除简单样本。

原网络累计执行约 17.62 秒，负控约 11.40 秒；包含写记录的完整运行约 29.19 秒。这是当前 CPU 环境的小规模墙钟数，不是原论文的成本复现或训练成本比较。

从 NPZ 配置重建的 dense 参数元素计数为 maze 19,936、Hanoi 427,654；实际存储的非零元素分别为 922、3,686。参数数与非零数不可混用。

## 评估器纠错记录

初版独立 Hanoi checker 仅接受 tuple，但官方词表用 list 表示三个数的移动。这使原始预测被错误地判为格式失败。修正 checker 接受 list/tuple 后，全部既有输出原样重新评估，并与作者 checker 对齐；没有重选样本或修改预测。evaluation_corrections.json 保存初始/修正汇总及未变预测摘要。正式复现脚本已修正并在每个案例同时检查两套验证器。

## 文件

- reproduce.py：实验与独立 oracle；
- results.json：全部 38 个任务/方法记录；
- provenance.json：固定提交、文件 SHA 与精确源字节核对；
- network_inventory.json：逐 tensor 形状、dense 和非零元素数；
- evaluation_corrections.json：评估器格式修正记录；
- vendor/：未修改的作者运行器、两份权重、配置及 MIT LICENSE；
- artifact_manifest.json：交付文件 SHA256。

本实验说明解析算法可以存在于可重复执行的固定网络参数中。Hepta 的 First-Passage/Reset 和价值递推若已有明确算法，可参照这种“语义规格 → 权重实现 → 独立算法 oracle”的验证结构；仍需对实际模型另外做定位、编辑、市场时序外推及 NDU 评估。
