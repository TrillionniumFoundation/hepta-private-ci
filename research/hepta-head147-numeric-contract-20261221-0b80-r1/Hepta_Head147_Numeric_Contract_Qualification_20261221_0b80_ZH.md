# 147 头 safe-anchor 数值合同：数学补充与一次合成资格

## 结果与范围

唯一事件 `wsp0b80-head147-numeric-contract-toy-v1` 已完成，原工具终态 exit 0。12 个固定合成检查全部符合预定结果，其中包括 3 个必须拒绝的 primal/dual 负例。**0 实际 147 参数候选、0 模型/encoder/训练/DP、0 optimizer 迭代、0 新世界、0 原生 HIA 调用**。这是数值合同和核验逻辑的工程资格，不是模型准确率、回报或风险提升。

完整数学在 `NUMERIC_CONTRACT_SUPPLEMENT_ZH.md`；来源、原始输入、源、旧稿、冻结协议、两份独立静审和全部结果均保留。未修改原 305 或 safe-anchor 科学协议。

## 新增数学合同

1. 将观察父 gap 定义为两个保存 F64 输出字的精确差 m，则实际候选间隔为 `m + exact delta·(psi_a0−psi_b) + e_c(a0)−e_c(b)−e_p(a0)+e_p(b)`。若原 gap 字段经过 F64 相减，还须加 `m−mhat`；规划点与存储点不同时也须加入其坐标差项。没有假定 BLAS 归约树或自造误差常数。
2. 对 C={A delta>=b} 与 P=.5||delta−d||²，合法 lambda>=0 的 dual 为 `D=lambdaᵀ(b−Ad)−.5||Aᵀlambda||²`。原/对偶可行性独立通过后，`gap=.5||delta−d−Aᵀlambda||²+lambdaᵀ(A delta−b)`，且距离平方至多 2gap。它只约束连续代理的投影最优点。
3. 较小索引的 unsafe 动作需要严格正 margin；`m/2` 用 Fraction 保留，不能因 subnormal 量化变零。候选保存为 F64 后的父中心半径独立核验，不能由连续投影范数不增直接代替。
4. 给固定的可加调用计数增加父策略一步非增条件，并与 reward/同一个 pooled 父 eta 的 hinge 条件合取。结论限于同 law、有限终止 DAG、完整 fee/history 状态和事前固定混合。开发177通过不代表305、未来世界或生产总体。调用次数也不等于物理时间/货币成本。

## 保存结果

| 固定合成检查 | 观察到的结果 | 限制 |
|---|---|---|
| `(1+2^-53)+(-1)` | sequential binary64 为0；精确和为2^-53。另动作2^-54使实际父winner1、理想winner0 | 显式toy，不是实际checkpoint观察 |
| 同词、另一toy归约 | delta=0，观察父gap2^-54，误差差−2^-53，实际候选gap−2^-54 | 明示不同toy producer，不冒充同BLAS重放 |
| 观察gap另一次相减 | 精确差1+2^-53被舍入为1，漏项为2^-53 | gap字段的舍入需单独计入 |
| 最小subnormal的一半 | 精确2^-1075>0，F64存储为0；严格门拒绝零gap，量化非严格门会接受，first-legal赢家为unsafe index0 | 不能以“很小”抹掉严格tie条件 |
| F64存储球 | 连续delta/rho=3·2^-54恰在球上；保存候选后delta=2^-52超球 | 存储半径是独立门 |
| 精确2D最优点 | P=D=1/2，gap0 | 合成连续QP |
| 同QP可行非最优点 | P=13/16，D=1/2，gap5/16，已知距离平方1/8<=5/8 | 有界并非精确最优 |
| 不可行primal | algebra gap=−3/16，拒绝，最优性界字段null | 残差公式不替代可行性 |
| 负lambda | algebra gap=2，拒绝 | 正gap也不使负lambda合法 |
| 负A的一维点、零系数可行点 | 原/对偶相等、gap0 | 检查号向和退化行 |
| 空C且gap0 | primal不可行，拒绝，最优性界字段null | 零gap单独不能准入 |

实际 5 个 toy F64 字共40B先落盘、fsync并完整读回，再判是否满足预期；SHA `fcc25c1477b7cb936a396669f54369a0e18d7a77408a8a55052b5ff71e3f4ef7`。异常平台也会保留实际字，不改变数值门追求通过。

## 固定身份、成本和执行证据

- source：17,582 B，SHA `04b37a357a5c693c9a47c269f1e5d60b924389fb3631c83752032907bf3bf3af`。
- frozen protocol：4,897 B，SHA `dead8b90d5797bbe2b377f1547914638a799bf4a279d9276890ca991c9c699d3`；相对被审 draft 仅 status 改为 FROZEN_APPROVED_ONCE。
- 完成12检查、7个QP点、5次显式builtin float加法、2次Fraction到float转换，未执行搜索或求解。
- 单CPU affinity0；进程 RLIMIT_CPU 5s、AS256MiB、单文件64KiB；Python guard9s，外部 KILL timeout10s；合计192KiB写前上限。实际输出8,607B，峰值RSS快照20,096KiB。
- post-fsync进程CPU快照0.853233s，Python guard内wall快照0.659894179s；二者在终末stdout flush及解释器teardown之前，不冒称全进程结束时间。原执行工具wall为0.902194126s，exit0，未触发外部timeout。
- 原执行receipt的chunk为82ca94。API返回完整781B**合并输出**，没有分离stdout/stderr字段；保存原receipt及其原字符串，不虚构两个独立流。合并输出SHA `333ac5e1ca9c17f903c8f2d716925efc6edba55893b8a4b11ee92c8bbbc43540`。
- RESULT.json：7,667B，SHA `ce4f3d7c683c882bc73b9ef64a12ae1a5d2ebf6ddaf7176d2aad1d8179ff4a5a`。后验只核保存JSON、哈希与raw hex，没有重跑算术或夹具。

## 仍需真实事件独立闭合的门

这些结果没有给出实际 NumPy/BLAS 全域误差界、任何147参数修复、真实 head forward、完整费用扩展、own/independent law质量或NDU价格。真实候选仍须绑定父/候选字、固定特征与参数顺序、原字Fraction约束/dual/半径，以及实际producer的完整声明域赢家安全门。新hinge/calls值若要计算必须另计DP/计算；本次结果不能充当那些执行资格。
