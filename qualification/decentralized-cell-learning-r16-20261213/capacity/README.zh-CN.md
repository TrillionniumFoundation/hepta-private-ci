# 61 位输入的可辨识性：固定函数的经验上界

**同一个固定模型如果只读取这 61 位输入，在这份已暴露数据中最多匹配 14,693 / 15,607 条记录标签，即 94.14365%；至少 914 条不能同时匹配。** 这是对记录标签的经验表示上界，不是模型已经达到的准确率，也不是业务任务正确率上界。

本轮先写入 [PROTOCOL.md](PROTOCOL.md)，随后执行 [capacity_bound.py](capacity_bound.py)。未训练模型、选择超参数、扩充特征或新增数据；未改动 R16 的回放、权重或证书。

## 冻结的数据与比较对象

输入为 R13 `wsp/cases.npz`，本轮由 R16 `inputs/cases.npz` 提供，SHA256 为
`118f91e31b0894d399bb940bc143cd0b8e9732f077c7219d9fbc525bfebf5bb9`。
共有 15,607 行、61 个二值特征、27 种记录标签和 87 个 owner。

考虑任意容量的**单个固定确定性函数** `f(X)`，同一 X 必须输出同一标签。
这里不提供 owner、时刻、历史标签、循环状态、完整原文或其他上下文。
有额外状态的在线策略不属于这个上界的约束范围。

## 推导

设 `n(x,y)` 是某一精确特征向量和标签的行数。固定 `f(x)` 后，向量 x
对应的正确数只能是 `n(x,f(x))`，所以逐组取最大得到紧的经验上界：

\[
A_X^*=\frac{1}{N}\sum_x\max_y n(x,y).
\]

读取全部答案后建立逐向量多数标签表即可达到这个**数学 oracle**，因此这是
不限模型容量时的精确上界。这个构造并不提供部署性能或未知样本泛化证据。

如果每个 owner 等权，令 `N_o` 为该 owner 的行数、`O=87`，仍要求所有
owner 共用同一 `f(X)`，则目标上界为：

\[
A_{X,\mathrm{owner}}^*
=\frac1O\sum_x\max_y\sum_o\frac{n(x,o,y)}{N_o}.
\]

不能先替每个 owner 独立选最优模型再求平均，因为那允许了额外的 owner 输入。
两种指标各自有自己的最优标签表，不保证同一个函数能同时达到两个上界。

另外仅作辨识诊断，假定 `f(X,owner)` 可以读取 owner，分别计算：

\[
A_{X,o}^*=\frac1N\sum_{x,o}\max_y n(x,o,y),\qquad
A_{X,o,\mathrm{owner}}^*
=\frac1O\sum_o\frac{\sum_x\max_y n(x,o,y)}{N_o}.
\]

## 穷举分组结果

| 指标 | 仅 X，共同固定函数 | 条件于 (X,owner)，仅作诊断 |
| --- | ---: | ---: |
| 不同输入组 | 7,519 | 9,192 |
| 有多种记录标签的冲突组 | 591 | 423 |
| 冲突组覆盖的记录行 | 2,790 | 1,677 |
| 最多同时匹配的记录行 | 14,693 | 15,051 |
| 不可避免的不匹配行 | 914 | 556 |
| 行等权经验上界 | 94.14365% | 96.43750% |
| owner 等权经验上界 | 94.98224% | 96.84859% |

完整整数、精确有理数及验证结果见 [results.json](results.json)。owner 等权
计算全程使用 `Fraction`，最后才转换小数展示，没有用浮点相近判断合并输入。

owner 条件可以解释 358 条行等权 oracle 差距，但即使知道 owner 仍有
556 条不可同时匹配。这不表示部署时应输入 owner，也不证明对新 owner 有效。
数据划分、任务内容、教师风格或未编码历史都可能造成这种差异。

冲突也不自动等同于错误示范：不同动作可能在同一任务上都合法，或原始状态
不同却被压缩成同一个 X。因此本诊断证明的是**单标签记录匹配的表示限制**，
不是每条不匹配都对应错误工具效果。不能把 94.14% 当作终局成功率上界，
也不能将它与 R15 不同评估切分的实际模型得分直接相减当作可提升空间。

## 独立小例验证

程序另外直接穷举 13 个小数据例中的全部固定函数，共 896 个函数，逐项
比较四种上界，差异为零。它没有用聚合上界公式来计算穷举函数的得分。

其中一例只有一种 X：owner A 有 9 条标签 0，owner B、C 各有 1 条标签 1。
行等权最优输出为 0，得 9/11；owner 等权最优输出为 1，得 2/3；若允许
读取 owner 才能全部匹配。这避免了把 owner 等权目标误写成行多数或独立
owner oracle。置换输入顺序、统一复制全部样本的准确率不变，也已核对。

## 与 R15 已有诊断的关系

R15 已经在 [online/ceiling.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/791783001fdc277486e13fbbafed48560306b1fc/qualification/decentralized-cell-learning-r15-20261213/online/ceiling.py)
及 [online/README.zh-CN.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/791783001fdc277486e13fbbafed48560306b1fc/qualification/decentralized-cell-learning-r15-20261213/online/README.zh-CN.md)
分析了静态输入冲突。其 113/114 上界针对订单终态面板，输入编码、三动作目标
和卡级整体成功目标与本次 27 标签消息数据不同。它构造卡间冲突图，求最大
独立集，不能直接复用其数值作为这份消息数据的行匹配上界。

本轮是同类可辨识性方法在另一份冻结数据和 owner 等权目标上的扩展核对，
**不宣称上界公式或输入冲突思想是新发现**。已核对 R15 顶层 README、
完整性文件清单以及上述原脚本和结果；没有发现其中记载完全相同的本次统计。

## 复核命令

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python \
  qualification/decentralized-cell-learning-r16-20261213/capacity/capacity_bound.py \
  --input qualification/decentralized-cell-learning-r13-20261212/wsp/cases.npz \
  --output /tmp/hepta-r16-capacity-results.json
```

CLI 少于 250 行，先验证固定输入摘要与 schema，再计算结果；`-O` 模式被拒绝，
防止独立小例断言被关闭。结果同时绑定程序和冻结协议的 SHA256。
