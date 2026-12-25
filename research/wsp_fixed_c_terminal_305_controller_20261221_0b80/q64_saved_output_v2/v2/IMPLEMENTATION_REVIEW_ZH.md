# Q64 保存输出核验：实现冻结说明

这是原 305 世界研究结束后的独立保存输出事件。当前只完成源码、固定输入清单和静态编译检查；没有执行真实候选的 Q64 构造、任何模型、LP、DP、RNG 或 HIA。原草案与已发布的 305 候选、失败结果均保留。

## 数学合同

固定唯一规则 `k=floor(2^64*x)`，不选择位数、ceil/floor 方向或 η。原 x∈{0,1} 不变；x=1 的 k=2^64 用 `always_submit` 枚举，不能截成 64 位零。中间阈值输出低／高两个 u32，执行含义是均匀 U∈{0,…,2^64−1} 下 U<k。真实均匀性、与未兑现支付的条件独立性、RNG 价格均未验证。

每根至多一个分数 cell。源码从保存的 mass/correct/canonical fee、原 η 和 x 重建线性均值与 fixed-η hinge 等式，核原字输入、cap、分数索引、a>0、d>0 和 a=λd。此为有限保存标量运算，不重新遍历路径、求解 LP、计算 PMF 或寻找 η。

只改变分数 cell 时，`ε=x−k/2^64∈[0,2^-64)`，`mean64=mean−aε`，`eta_risk64=eta_risk−20dε`。own 实际 CVaR 不重新计算，采用 `CVaR64≤eta_risk64≤原cap` 的上界。原 E6/R3 均值门直接用 mean64 的精确余量判断。

同路径、同 cell、同费用的耦合给 arbitrary-law 的均值差绝对值≤ε、CVaR95 差绝对值≤20ε。封存之后才读取原 independent 标量。其均值增量位于 `[g−ε,g+ε]`，风险增量位于 `[r−20ε,r+20ε]`：全区间满足门时标 proved；全区间严格违反时标 disproved_by_bound；否则为 unresolved。unresolved 不等于实际失败，disproved_by_bound 则有明确严格界证据。这些界不能反过来选择候选。

全 305 原轴均保留，包括 66 个固定族 own 不可能根。源码没有挑选通过世界、修改原基线或风险预算。group/split 只报告有限非负项的符号条件；不形成跨世界巨分母，也不把符号证明不足说成平均值为负。

## 物理读取边界

`INPUT_MANIFEST.json` 固定 20 个候选 ZIP、原 GLOBAL_SEAL、原完成聚合和保存标量核验的 authoritative H status。own 阶段只打开这些允许文件；没有原 world/law PAYLOAD、Checkpoint、原训练输入或 NumPy。

构造所有 305 个阈值后，依次写出并 fsync `Q64_CANDIDATES.json.gz`、`OWN_CHECKS.json.gz`、`SEAL.json`。唯一的 phase 释放点在该三步之后，才允许打开原保存标量报告及其完整 H log。此时只将 independent 原余量带入预定误差区间，最后重新核 candidate 的完整编码 hash 没变。

所有 open 都经过固定路径白名单并保存最多 256 条记录；后阶段文件在 own 阶段会被拒绝。网络和子进程入口拒绝。原审计是否成功由保存的同 job、succeeded/exit0、output_durable/output_complete、terminal_publication_confirmed、非 cancelled/非 timed_out 核验，不改写任何原回执。

## 硬资源与失败

拟在现存 ROG 保存工件旁以一个新独立目录运行此小型标准库核验。CPU soft/hard 为 30/31 s、外层 GNU timeout KILL 60 s、内部 26 CPU／45 wall 预留、AS 512 MiB、单核、nice≥15、NOFILE64、CORE0。每输入 ZIP≤4 MiB，每展开保存 case≤8 MiB；精确标量≤16384 bit，运算前保守中间整数≤32770 bit，输入整数词法长度在 int 转换前受限。

输出所有文件合计≤4 MiB，单个完整原始 JSON≤4 MiB。压缩结果保留压缩前和压缩后 SHA；普通数据写入为 END/STOPPED 预留 128 KiB。任何约束失败停止，不自动重跑，不扩大位数或输出帽。失败记录和原 H 终态共同决定事件状态；仅有 END 内容不等同于外层完整成功。

所有公共 source-only 文件会保存 Git。完整实际执行仍待父线程对本最终冻结源／协议的审阅批准；原 305 与原 cloud UNKNOWN 事件保持不变。
