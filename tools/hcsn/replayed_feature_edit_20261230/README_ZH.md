# 改变 HCSN 核心后的完整重放与读出补偿

本模块在真实 `leased_stem_20261230.Stem` 上增加一个研究接口：
修改核心和记忆谱后，从原初始状态重放同一观测历史，用新特征求读出，
同时保持指定旧输出并写入指定新输出。计算使用 SVD 和直接矩阵运算，
没有反向传播、手工梯度或迭代优化器，也不激活生产模型。

基线固定为 `6d341283fb8c4eda5b147f77b4c8fb09c7e305ef`。
这是已有等式约束最小二乘方法在跨核心重放接口上的实现增量，
不是新的线性代数原理，也不是从零获得通用语义的实验。

## 1. 为什么必须重新生成保护特征

现有 [`preserved_readout_proposal`](../theta_memory_20261229/memory.py)
在固定特征上实现保护约束，现有 [`Stem.edit`](../leased_stem_20261230/model.py)
还检查实际 F32 参数。若旧特征矩阵为 $K$，其约束是
$K\Delta W^T=0$。核心、时钟或记忆谱改变后，真实保护特征成为 $K'$。
即使完全没有编辑读出，旧输出也可能改变：

$$K'W^T-KW^T=(K'-K)W^T.$$

因此，保持旧特征上的输出不能保证新核心上的保护输出。
把旧状态只改一个版本标识同样无效。`propose` 对每个完整 episode 分别运行
旧核心和新核心，从各自 `initial()` 开始，取得真正的 $K,K'$。
输入是已经有字段含义的 numeric32 观测；重放不再次执行外部设备动作。

已有 forward-tangent 模块采用六参数敏感度和 Gauss–Newton；
moving-contraction 模块研究受约束动力学的增量稳定性。
本模块与它们的接口和验收对象不同，不把既有结果重复计为新增。

## 2. 可行性、最小变化与舍入

读出 $W\in\mathbb R^{p\times d}$ 使用行样本约定。
给定新编辑特征 $X'$、明确目标 $Y$，以及候选核心当前读出 $W_c$，定义

$$
A=\begin{bmatrix}K'\\X'\end{bmatrix},\qquad
B=\begin{bmatrix}KW^T\\Y\end{bmatrix},\qquad R=B-AW_c^T.
$$

精确约束是 $A\Delta W^T=R$。在实数算术下，可行当且仅当

$$ (I-AA^\dagger)R=0. $$

可行时唯一最小 Frobenius 范数变化为

$$ \Delta W^T=A^\dagger R. $$

证明：任意解是 $A^\dagger R+Z$，且 $AZ=0$。
伪逆项的列位于 $\operatorname{range}(A^T)$，与 $\ker A$ 正交，
故平方范数相加，$Z=0$ 达到唯一最小值。
若两条历史被新特征合并，却要求保留不同输出，则约束不可行，必须拒绝。

实现使用截断 SVD；上述最小范数结论相应限制到保留的奇异子空间。
默认相对阈值为 $10^{-11}$，完整矩阵残差仍需不超过 $10^{-9}$。
先检查理想 F64 候选，再物化为 F32 或 F64，重新检查真实权重的约束与变化范数。
默认实存绝对残差预算为 $2\times10^{-6}$、更新 Frobenius 范数预算为 10。
数值不有限、秩截断丢失目标、更新超预算或舍入超预算均拒绝。

这种直接求解仍需要目标和观测数据。它没有求梯度，但并非没有监督信息，
也不能恢复仅由最终 token 无法识别的全部原始参数。

## 3. 保护可以外推到哪里

对任意尚未重放的历史，旧、新特征分别为 $k,k'$。
选取任意相同的系数行 $c^T$，记 $e=k-c^TK$、$e'=k'-c^TK'$。
若保护行的每个输出残差不超过 $\varepsilon$，则

$$
\|k'W'^T-kW^T\|_\infty
\le \|c\|_1\varepsilon
 +\|e'\|_2\|W'\|_2+\|e\|_2\|W\|_2.
$$

这只是由相同系数的线性分解和三角不等式得到的条件界。
若所有未来历史同时满足 $e=e'=0$，则可以转移保护；一般非线性核心没有这个条件。
例：旧特征为 $k(x)=x$，新特征为 $k'(x)=x^2$，读出为 1。
保护 $x=1$ 完全成立，但在 $x=2$ 输出从 2 变为 4。
该反例已经进入测试，阻止把有限重放残差表述成所有旧任务保持。

对已保护的四维数值头，如果旧最大值与次大值的间隔大于 $2\varepsilon$，
则 argmax 保持。这是数值排序结论；头名称本身不会赋予真实动作语义。

## 4. 真实基线执行结果

`qualify.py` 使用现有 smoke Stem，直接作三项核心修改：输入投影前四列乘
F32(1.1)，第一层 drive bias 加 F32(0.2)，记忆 rates 乘 1.3。
保护集为 6 条两事件历史，共 12 行；编辑集另有 4 行。
编辑目标为原数值输出，仅第一 ACT 坐标增加 0.05。
另封存 12 条长度为 3、5、9、17 的历史，共 102 行，未参与求解或候选选择。
三个数据种子和全部修改在程序中固定。

实际约束矩阵为 $16\times71$，数值秩 16，保留条件数约 6.4064。
下表来自本目录 `QUALIFICATION.json`，都是本轮实际执行结果。

| 检查 | 最大绝对误差或变化 |
| --- | ---: |
| 旧 frozen-key 编辑在旧保护特征上的残差 | $1.12\times10^{-15}$ |
| 将该读出直接用于新核心后，保护输出的变化 | $4.6872\times10^{-2}$ |
| 跨核心补偿的 F64 约束残差 | $1.81\times10^{-16}$ |
| 补偿后真实 F32 Stem 完整重放的保护残差 | $1.59\times10^{-8}$ |
| 补偿后真实 F32 Stem 完整重放的编辑目标残差 | $1.57\times10^{-8}$ |
| 未参与拟合的 102 行，补偿后相对旧核心的最大变化 | $5.7625\times10^{-2}$ |

F32 权重更新范数约 0.10071。保护数值头排序另行记录在 qualification 中。
旧核心状态被新核心拒绝、新特征混叠导致不相容目标被拒绝、
F32 无法满足 $10^{-12}$ 舍入预算的例子被拒绝。
8 项独立行为测试通过，未使用梯度或外部模型。

留出变化没有消失；不能把保护集的改善写成泛化保持或任务质量提升。
该实验没有真实语言、图像、声音或设备执行目标，也没有证明成本优于 BP。
完整重放费用、SVD 费用和保护数据存储都属于方法成本。
保护空间扩大后可能耗尽可编辑自由度，不能靠增加参数文件大小保证可行。

## 5. 重现与接入

在具有现有基线文件的仓库根目录执行：

```bash
python3 -m unittest tools.hcsn.replayed_feature_edit_20261230.test_editor -v
python3 -m tools.hcsn.replayed_feature_edit_20261230.qualify --output tools/hcsn/replayed_feature_edit_20261230/QUALIFICATION.json
```

`solve_replayed_readout` 可独立检查 F32/F64 有限约束；
`propose` 返回新的不可变 Stem 和诊断，不改变 owner 活动版本。
owner 中旧 episode 仍遵循原租约；要采用新核心，应使用已有完整重放或明确迁移机制。
真正的闭环中，修改策略会改变未来观测，需在新闭环任务上另行评价。
本次只使用 NumPy 后端，未将 SVD 和完整 replay 下沉为 HIA。

## 6. 与参数场和近期权重编辑方法的关系

仓库已有 [`observable_readout.py`](../../parameter_field/observable_readout.py)
和 [`mergeable_readout.py`](../../parameter_field/mergeable_readout.py)。
它们要求相同隐藏坐标，完整概率或二次目标有明确观察条件。
核心改变时旧 QR 摘要不会自动成为新特征摘要，必须重新获得新特征或给出正确坐标变换。
本模块解决一组有限的新旧输出等式，不解决非线性 backbone 的完整参数识别或通用 FBSDE。

[EMMET](https://aclanthology.org/2024.findings-emnlp.903/)提供等式约束批量编辑的统一观点。
[AlphaEdit](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html)
启发零空间保留，但其论文附录 B.1 的目标 value 构造仍使用梯度下降。
2026 年 [StableEdit](https://proceedings.mlr.press/v306/ma26f.html)研究 value 梯度的长期归一化与白化，
[GLIME](https://aclanthology.org/2026.emnlp-main.170/)采用偏好优化、回放及梯度约束，
均不能直接当成全过程无梯度算法。
[AnyEdit++](https://proceedings.mlr.press/v306/tian26e.html)强调长内容的结构边界，
可启发按事件或技能合同组织编辑，但它的语言表征能力来自既有语言模型。
这些文献支持受控编辑组件，没有证实把助手知识直接写成新模型权重即可获得开放域 foundation model。
