# WeightCode SCAN：原版复现与诊断开销消除

## 冻结范围

官方代码 commit `297c24db4b63c09a78d3552ac5f90865eaf95c9a`；原 SCAN 程序 SHA256 `b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320`；原 forward SHA256 `ea46799a4674ee314adccd652eb8417604347d4ec8fd4f4ca55ba70113a897f0`。

原实例 `ncc5c260f`、原 session `s9be29c2c302e4daa`、原 child 参数身份 `6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0`。原测试内容 SHA256 `32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a`：2,568 个新组合命令、1,000 个旧命令。它是公开论文结果的复现，不是本项目新的盲测，和仍未执行的 Hepta 80 题完全分开。

先执行原官方程序一次，保持其输入、expected child、300 秒 program wall budget、四个 BLAS 线程及官方读出不变。物理 Linux CPU、cgroup quota、内存、真实 outer wall 和 child CPU 单独记录；程序驱动的虚拟时钟不作为训练速度证据。失败和超时均保留，不无声重试。

## 具体源码发现

原程序的参数写入有三部分：用 walk/look/run embedding 的均值替换 jump embedding；用三个对应输出 head 行的均值替换 I_JUMP head 行；将 I_JUMP bias 放到由原模型在所有 jump-free 命令上的 identity-margin 最小值决定的位置。

源码还对经验旧标签求统计，并对每八个 jump 组合抽一个进行原始/改 embedding 的前向。它们计算的 `m_id`、`a_hi`、`m_lo`、`asym` 只进入诊断输出，不进入最终 `b` 或 delta 张量。最后的 `b` 只由 `0.9 * m_floor` 决定。

所以应准确区分三件事：程序确实执行过这些前向；其中部分命令可能与公开测试输入重叠；这些被删除的统计在本次冻结代码中不影响最终参数。不能只见输入重叠就宣称测试标签泄漏，也不能把整个程序称作只做了 257 次标量运算。

真正保留的 old-margin-floor 前向枚举完整旧语法域，覆盖测试中的旧命令输入但不读取其测试标签。这属于任务已给定语法和无标签域覆盖的设定；不能直接推广为未知任务规则、纯被动用户日志下的开放泛化。

## 提前冻结的优化候选

候选 `candidate_v1/centroid_floor_no_diagnostics.py` SHA256 为 `c9ac84fd786e8ffeb9c8ff973a2f4c0f00642ffe6947dc6929a46e066496f1a8`。

构建器只删除原 `update` AST 中输出不再需要的诊断语句；保留 grammar generator、旧命令顺序、batch=2048 的旧域枚举、margin floor 和全部参数算术。该源码在看到本轮实际原版测试结果前冻结，没有因测试正确率调整系数、规则或数据。

它的预期是对固定公开实例产生同一 child 参数，而不是声称任意外部模型都有同样效果。错误输入上的异常行为和诊断 stdout 有意不同；只有在固定输入合同和已检查 forward 无副作用的条件下，才主张最终 delta 的等价性候选。

## 资格与比较标准

1. 原版按官方 test hash、child hash 和读出标准复现，独立记录实际结果。
2. 优化候选使用同一输入模型、经验、forward、runner、300 秒预算、四线程和 cgroup；对实际返回的全部参数计算相同 canonical child hash，并比较 257 个实际改变值。仅 AST 相似不算真实资格。
3. 一旦 child 全字节相同，已固定的 deterministic forward 对同一测试数据的输出也相同；不把重复读出计作新样本。是否另测整个流程，取决于需要回答的具体计时问题。
4. 必须分别报告程序实际 update 时间、进程 wall、准备/下载、评估和已有程序构造成本。单次或少量前后时差只能报告为该主机该次观察，不能声称普遍性能比。
5. 如果优化失败、超过预算或 child 不同，保留原件并标记失败；不得放宽 expected hash、错误容差或论文匹配条件。

这个实验不含新的 LLM 调用，不含 BP 基线。因此即使优化程序更快，也只能证明消除这些诊断计算的具体效果，不能证明其比等信息、等质量的 BP 训练更快。公开程序当初的 LLM 合成、候选搜索和基础模型预训练费用仍在端到端成本账上。

## 来源和许可

- [WeightCode 论文](https://arxiv.org/html/2611.25476v2)
- [固定代码](https://github.com/Gen-Verse/WeightCode/tree/297c24db4b63c09a78d3552ac5f90865eaf95c9a)
- [作者公开权重与记录](https://huggingface.co/datasets/Boom5426/WeightCode)

作者的代码及数据记录声明 MIT 许可。派生候选保留原作者版权提示及 `LICENSE.upstream`；原源码身份另行记录。
