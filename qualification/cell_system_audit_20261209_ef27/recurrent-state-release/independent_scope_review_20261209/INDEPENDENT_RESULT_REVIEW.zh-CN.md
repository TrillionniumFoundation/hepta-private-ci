# CD=0 归档结果：独立数学范围与指标审阅

本次审阅读取已经完成的 Colab 实验原件，没有重跑模型、BPTT 或优化器。原 `DERIVATION.zh-CN.md`、预执行注册、worker 和原只读 verifier 均保持不变；一般的 `rank(U′)≤5` 推导也没有被改写。本报告给出该具体 active 构造更紧的上界，并区分实测、精确矩阵事实与尚未验证的任务能力。

## 1. 已完成的机制结果可信到哪一层

归档含三核 GRU、diagonal-SSM、CfC 各四臂，每臂恰一次原 cold Adam。保存的事件流与汇总独立一致：12 次 Adam、24 次 BPTT、51 次 forward、66 次 head、117 次 recurrent step；样本工作量分别另记，不能把 batch 视为单样本。原冻结 verifier 实际报告 5816 项检查、0 项失败。本次逐项读回这些状态，并独立从 NPY 原始 Float64 字节计算 clone gaps；全部与原报告一致。

| 核 | active bias gap | active fresh-zero state gap | 同核最大实测负控 state gap | 最小 active state gap / 预定最坏控制预算 |
| --- | --- | --- | --- | ---: |
| GRU | 约 0.00599999907–0.00599999908 | 约 0.00161364344 | 1.11969359×10⁻¹² | 741.09 |
| diagonal-SSM | 约 0.00599998742–0.00599999949 | 0.000119999388–0.002999990747 | 2.08166817×10⁻¹² | 59.11 |
| CfC | 两个分支均约 0.00599999947 | 约 0.00599998147 | 8.32667267×10⁻¹² | 3071.20 |

active 不只是位级尾数差：三个核均越过先定的正下界及控制噪声预算。零 D、`DJᵀ=0` 的非零 null D，以及平衡教学信号控制没有可比的 recurrent 分化。非零 loss 与 by 更新也说明负控不是“完全没有学习步骤”。

这支持的命题是：**在这套固定 cold fixture、实际原源码和一次非零分类 loss 的条件下，函数保持的初始 state→head 扰动能够把真实 recurrent 梯度导向复制流形之外，产生远高于数值负控的 bias/state 分化。** 它不单独支持历史维数增长、可用读出、任务优势、持续学习或 RSI。

原完整核验已经覆盖梯度及原 Adam 数学。此次审阅没有重新执行那份完整 verifier，也没有把读取其 5816 项通过记录算作 5816 次新增独立实验。`review_archived_result.py` 只用 Python 标准库解包 NPY、比较字节、核计数与 Fraction 消元。新增 source 调用、optimizer step、远端 job、独立科学确认样本均为 0。

## 2. 实际即时读出限制是 rank 4

原一般推导采用 `rank(AUJ+D)≤rank(U)+rank(D)≤5`；这个上界正确。但当前 active 的特定形式还有额外结构。令 `k=[1₄;−1₄]`、`J=[I₄ I₄]`，则

\[
D=\rho k1_8^T=\rho k1_4^TJ,
\qquad U'=AUJ+D=(AU+\rho k1_4^T)J.
\]

所以理想实数矩阵本来就有 `U′=[B B]`，秩至多 4，而不是需要用到一般的 5。此次进一步核了**真实保存的更新后 Float64 矩阵**：三个 active case 的第 `i` 与第 `i+4` 列逐项相等，Wh 前后 NPY 字节也相等。取归档数值为精确 dyadic，三个 8×8 state block 的 Fraction 秩均为 4。

上界见证是四对重复列，下界见证统一取零基行 `[0,1,2,3]`、列 `[0,1,2,3]` 的 4 阶子式：

| 核 | 子式 determinant 的近似值 | 完整精确分子/分母 |
| --- | ---: | --- |
| GRU | 0.054718302952562754 | `REVIEW.json → arm_reviews → gru__active → rank_lower_witness` |
| diagonal-SSM | 0.06848187463511672 | 同文件 `diag_ssm__active` |
| CfC | 0.13763416860785352 | 同文件 `cfc__active` |

`REVIEW.json` 记录了每个子式的完整整数分子、分母以及相应 Wh NPY 成员的 SHA-256。非零性来自精确分子，表内小数仅用于阅读，不用浮点 det 判秩。

因此对于任意固定/外生 action 集，连续实数参考 head 的状态依赖均经四维 `sB`；任意数量的此类查询，其即时状态 Jacobian 秩仍至多 4。仅依据该 head 既往回复自适应选 query，也不能区分同一 `sB` 的状态。直接读取完整 state 并把额外信息写进 action 的外部程序、未来新 observation、后续 Wh 训练不在这个上界内。

还可直接看到本 fixture 的 Wy 前两列始终为 0，所以每次 action 查询只有第三个 logit 随 state 改变；前两个 logit 只含更新后的 by。多个 action 可以改变可见方向，但不能绕过上述四维矩阵瓶颈。

这个论证针对归档 dyadic 系数所定义的实数参考函数。IEEE 运算的加法次序可能在数学零空间产生舍入尾数，不能把这些尾数算成稳定的信息通道，也不能把连续 Jacobian 无条件当作分段舍入程序处处存在的经典导数。

## 3. head 不是整体不变

原件显示 active GRU/diagonal 的改变参数分别为 recurrent bias、bh、by，CfC 为 bf1、bf2、bh、by。Wh/Wy 的真实梯度为零并保持字节一致，不意味着 head 输出函数完全不变；bh/by 正在更新。这也要求下一轮 D/E 草稿的读出 Jacobian使用真实后态 bh，而不能继续带入初始 0。

在平衡控制中 bh 保持不变，但 recurrent bias 可出现约 10⁻¹² 级的冷 Adam 放大残差。原 verifier 按实际二进制 epsilon 和浮点常数处理了这种残差，没有要求数值控制逐位为 0。

## 4. 对下一轮设计的影响

已经完成的 CD 实验不需要重复。下一步的可检验缺口是：分化之后是否增加独立历史方向、方向是否可在实际精度下分辨，以及真实 head 是否能够稳定读取它们。

原 d=3 只证明 clone 分化；不得借 d=4、两时步的开放集维数定理给旧实验补上 rank-8 结论。新的 `D=ρKKᵀ` 用 rank-4 反对称块释放 state→head 的结构上限，`E=γKF` 提供与其耦合的 head 信用。但即使理想 U′ 可逆，实际投影、condition number、query 集与 Wy 仍须分别核验。任务层还需普通宽 8、普通窄 4、无 D/E 复制宽 8、强普通 Bayes/controller 同场比较，并付清父体、失败、搜索、评估和读出适应成本。

## 5. 原件绑定和范围

- 完整原始 tar：272099 字节；SHA-256 `5dd20f9f16f69b18c71e3f279561e506cff1d470739eed109a7333af8e7e54c5`。
- 原 RESULT：146806 字节；SHA-256 `3f48d8b11b51a3c0db2ab63279252fc95a10c2321805fa1d0ed439c876aeef14`。
- 原只读 verifier 结果：653179 字节；SHA-256 `fad0c18e12abbf196b9faf031bfd732dabdd1c50206e9703fd0ebb955e0bebc3`。
- 预执行注册：`eb30a1ad3ce319d96b922a86bcf5be5d672d5d940e8a22617fa39a3834d6daeb`。
- 原 source：`e148c2c55312c9c71013717333c71d715502d36321855d054d810b70fa048cdd`。
- 原源码固定 [60f4d384 的 models.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/60f4d38498221be8083edd5e7ab19b8c7fcc8de8/scripts/hepta_pred1/models.py)。

实际 worker 为 Python 3.13.18 / NumPy 2.4.6，没有满足仓库 NumPy 2.3.5 pin，因此结论属于这次归档操作数的数值机制观察，不是正式 CI 资格。worker CPU 8.811925311 秒、wall 8.919810083 秒；provider 包括 tar 的完整 CPU 9.167461159 秒、wall 9.290987462 秒是不同边界，不能相加成不重复的计算总量。分配、排队与传输时间另记。

独立科学确认仍为 **n=0**。本次子式消元与指标审阅不改变这一状态。
