# 原两次非负 posterior LP：独立终审

**两次原 buffered LP 均完成并返回 status 2；没有候选，也没有可直接核验的 dual/ray。原 μ 的精确不可行性不能由这两个状态直接推出。**

| 表示 | 精确核对行数 | Solver status | 候选 | 返回 dual/ray |
|---|---:|---:|---|---|
| hcsn | 354 | 2 | 无 | 无 |
| ewma | 354 | 2 | 无 | 无 |

从三个固定原 ZIP 的保存 IEEE 字值，以 Fraction 独立重建 q 两列差、原 F32 parent 两行差与旧 F64 特征的完整内积、原 μ 和 RMS 双列和；全部 LP_INPUT 精确值一致。实际 LP_ARRAYS 各项二进位也匹配规定的最后一次 F64 转换。未把舍入后的矩阵当原合同。

原 354 行的 row_id/sign/role 全保留，包括 24220104/24220105。内部 norm cap=null，最终预算=4；1.1μ 是提议缓冲。FIELDS 只有两个 parent，旧24列 bytes 不变。没有 candidate，故 candidate 的 F32 写回、gamma99 guard 和预算验收均不适用，不能记为通过。

原 RESULT SHA256 为 `882251b6d2c76bfc2b9736a7618a50a93a26d72c9b769257eba822e11f91febe`。独立结果为 INDEPENDENT_ORIGINAL_LP_REVIEW.json，SHA256 `268ef7336cdbc755f72533f9e63df0df738d7f32a73891222d5bd6fab6826fcb`。原科学 job `1a2cbb630b6-13a23-39e9`、独立审阅 job `1a2cbb9659a-13a23-3a63` 均直接查到 succeeded/exit0/完整持久终态。独立审阅新增 LP、状态重放、过滤和 seed 均为0；未读取 R4 新面板。

另行授权的 Farkas 单元单独冻结和计数。其原 μ RHS 必须由原 μ 与精确 parent score 重建；ν修正和严格 gap 必须使用原合同 Fraction 矩阵，不能使用 buffered RHS 或舍入 LP_ARRAYS。新证书不改写本单元的原结果。

## 两份最终文档

STATISTICAL_BUDGET_ZH.md、WSP_SYSTEM_DESIGN_ZH.md 已完整核对，并对照 decoder_solver、实际 RESULT/DIAGNOSTICS 和 native README。未发现实质数学错误：配对 Hoeffding / union bound、样本预算、moment→Var→F→U 误差传播、固定 law 凹性/单调门、tanh/sigmoid 凸域和 KKT 诊断界正确；结果 SHA 与正文一致。已建议 root 明确 g、盒宽 M 和 plug-in variance 符号，不改结论。

本轮 installed HIA v9 source 请求仍 UNKNOWN。ROG R2 离线 Core/native 资格不能补写原服务终态，静态 law 数值保证也不能替代实际 model/law 来源、统计保证或 owner 采用。此次没有修改原文或原包。

本报告和只读证据位于 ROG `/home/qian-qi/work/wsp-positive-belief-residual-bd719729-20261231/`。公开收据 INDEPENDENT_REVIEW_RECEIPT.public.json 使用字段白名单，不含 launch nonce 或嵌套 raw text。
