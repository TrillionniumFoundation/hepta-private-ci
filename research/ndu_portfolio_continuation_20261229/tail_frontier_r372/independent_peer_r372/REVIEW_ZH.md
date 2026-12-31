# Tail-budget v1.1：独立审阅与一次固定有理数资格

## 结论与状态

原 v1.1 的 B1–B4 证明、三个原文件和 frozen 28-case 菜单已全文审阅，未发现确定的数学或实现阻断。Root 全文接纳 SOURCE_ONLY 包后，授权的唯一一次本地执行已经完成：**28/28 通过，16 个有效返回、12 个预期 ValueError 拒绝，0 failure、0 cleanup error**。没有重跑旧 tail40，也没有调用 v1.2、模型、native、provider、风险超越函数或 inverse/root 求解。

源码父包 Git blob 为 `df595b077fa05629957424c5164763e938bb57a3`，69,516 B，SHA256 `3320ad79adab90a3608c902b9263f743704707b537023a02c1aa932688d89689`。SOURCE_FREEZE 为 1,927 B / `23d9cbdbe677259fcb0ef48716b45fe3c051b63b19a407ebeaacbf33853eea8e`。该 SOURCE_ONLY 原包、原声明与原先零执行历史保持原字；本文件及 actual 文件是独立的后续记录。

## 数学与合同范围

令 `h(v)=A v+lambda*Delta*logcosh(v)`，其中 `A=1+rho*Delta`、`a=A-lambda*Delta>0`、`b=A+lambda*Delta`。对所有正、负、跨零输入，严格单调与导数范围 `[a,b]` 给出

`h_inverse([xl,xu]) subset [min(xl/a,xl/b), max(xu/a,xu/b)]`。

有符号预算乘积必须取四角点。费用区间在对应 RHS 中扣一次，不能在子节点和父节点重复扣。STOP 在本函数中与 continue 区间取共同覆盖的 hull；这个返回区间不是对任意未求解 Bellman 最优值的下端证明。实际运行也保留 `uniform_semantics_qualified=false`、`budget_termination_qualified=false` 等字段。

风险均值上下夹界需要完整 simplex law、适用的非负边际条件；不能把某个不满足单调条件的原始 mean-variance 风险自动当成合法单调 backup。零 beta 与零质量原子的处理范围保留。有限物理剩余预算的证明需要真实动作消耗、终止或 reset 合同，程序的区间递推不能自行证明这些外部语义。

T8/W 的下完成界针对相应的 lower-completion 最优问题。任意给定 `qhat` 仍需实际尾质量与 primal gap；样本中的最大跨度不能自动当成所有合法终端的统一 W。当前资格没有免费计算或全动态最优声明。

独立 v1.2 建议仍为 SOURCE_ONLY：由 `logcosh(v)>=0` 得 `h(v)>=A*v`，故对所有正负 x 都有 `h_inverse(x)<=x/A`。可以保持原下界，将区间上端收紧为 `xu/A`；lambda*Delta>0 且 xu!=0 时严格。**不能据此把全局 inverse Lipschitz 从 1/a 换成 1/A。** 原 v1.1 源和 28 菜单未改变，也没有执行 v1.2 helper。

## 固定菜单与独立预期

28 项在执行前已固定：H1–H7 覆盖正/负/跨零输入、lambda=0、h-clock=0、零参数区间及 `a=1/16` 合法边界；C1–C2 覆盖费用一次与 identity；B0–B3 覆盖 terminal-only、有符号乘积、STOP hull、两层且 clock 分离；M1–M3 覆盖 `2/35` 尾阈值、零跨度及上帽 1。X1–X12 完整保留 float、bool、反向区间、负 lambda、负 clock、a=0、负 gamma、clock mismatch、负 beta、risk-clock=0、4097 层和缺 clock 合同的拒绝。

有效返回逐字段与执行前手推对象比较，不仅检查 PASS。拒绝必须恰为 ValueError 且消息一致，不能用任何异常替代。所有 28 行完整 input、expected、actual/error 和 source 身份都在原 RESULT 中。

## 唯一执行与实际来源

独立 owner：`/workspace/scratch/282018167c22/ndu_r372_tail_budget_actual_282018_v1/RUN_OWNER.py`，5,150 B / `27ae31ebe12725bdda654163802561e8f419360f9c9e68fb0aa127bdc809a41f`。执行前另存 OWNER_SOURCE_FREEZE。唯一启动为本地 Python `-I -B` owner；其 child 使用 frozen runner，外层 30 秒、CPU 30 秒、AS 256 MiB、FSIZE 2 MiB，均不抬高继承硬帽。候选正常合作期限 10 秒。

实际 child elapsed 为 0.059832986000401434 秒；owner elapsed 为 0.28326965199994447 秒，exit 0。完整 stdout 235 B、stderr 0 B。这里是退出后完整 regular-file capture，不冒充正常远端 H 双 EOF 或 normal provider 资格。source_before/source_after 的 12 个身份在 owner 与 child 两层分别一致。

| 原件 | 字节 | SHA256 |
|---|---:|---|
| RESULT.json | 33980 | 7b6577ac24cb84b15cb88114a317c8dd382f755c9b6b1445610e43cb76510839 |
| FINAL.json | 284 | 3661c1f6577d727c1f46cf93ab8e5cd3ca887b648310de3e3b125bb2b3c7d572 |
| stdout.bin | 235 | 7b6e221bf29abadec79a7e56f1cfa50dc5689bd0caaff53a5900dbf243256fd9 |
| stderr.bin | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| OWNER_RESULT.json | 10378 | 772e5aabf1aaec136e1689d1a9b984bbb3dcce89608b47b7cb36b4dfda0125f3 |

最后 stdout 对 RESULT/FINAL 的实际 pin 与磁盘逐字一致；FINAL 单独保留结果写入之后的 final_errors，未把 RESULT 自身写入伪计入其内部计数。交付阶段只另做保存回执/身份接合，不重放上述菜单。

## 可以引用与仍未证明的事

可以引用：固定 v1.1 的这 28 个精确有理数输入与拒绝合同已单次通过，且费用/clock/STOP/未资格标志没有被隐藏或改写。不能引用为原机器 inverse 实现、连续动态控制、外部效用、预算自动终止、v1.2 或全域软件正确性的证明。
