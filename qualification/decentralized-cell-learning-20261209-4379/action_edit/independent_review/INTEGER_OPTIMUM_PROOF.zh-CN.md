# 原冻结动作契约的整数全局最优值

## 结果

对指定 parent head、原 16 个完整 3072 维特征、2 个动作、32 坐标 mask、15 个原 guard 与 1 个原 target，实际整数更新的最小最大绝对幅度精确为

**K_opt = 11,442,199 个 Q24 单位。**

已有严格下界达到这个数，新构造的整数可行见证也达到同一个数。所有 action 参数盒、向零截断、score 范围、15 个 guard 的原动作与 logit 漂移界、target margin，以及 value/uncertainty/abstain 数值保持均已独立检查。[E1–E4]

这项结果更新了先前 `INDEPENDENT_REVIEW.zh-CN.md` 中尚有 78 格差距的阶段状态。其连续 LP 证明和比较公平性讨论继续成立；旧阶段记录保持原字节。

**最优性只属于原始冻结特征点合同。** 新见证的最小 guard gap 为 1，target gap 为 65,536，最大 guard 漂移为 4,194,304，恰好触及原门。这里没有证明特征扰动鲁棒性，也不能把这个最优值应用到后来增加半径 r=32 整数 feature-box 的更强合同。更强合同需要自己的可行性、最优性与原生验证。

## 1. 不依赖浮点优化器的全局整数下界

取保护行 `router_fit-sql_counts-01`，要求保留 action 0，整数 score gap 至少为 1；取 target `router_select-sql_counts-01`，要求 action 1，整数 gap 至少为 65,536。

Q=2^24。用 U_{r,a} 表示原生除法之前的完整整数累加器；用 d_{a,j} 表示整数权重增量，包含最后的 bias 坐标。原生输出是 `s_{r,a}=trunc0(U_{r,a}/Q)`。

对任意整数 U,V 和 m>=1，若 `trunc0(U/Q)-trunc0(V/Q)>=m`，则 `U-V >= (m-1)Q+1`。同号时直接取各自截断区间的端点可得此式；跨零时实际差至少 mQ，仍满足。完整符号证明见前一审阅第 4 节。[E1]

因此两个合同必要地要求

`(U_target,1-U_target,0)+(U_guard,0-U_guard,1) >= 65535 Q + 2`。

由原完整整数输入独立计算：

- parent 对应累加器组合 `C = -91,111,899,538,735`；
- 32 个 mask 坐标的 target/guard 整数特征差为 g_j，bias 的差为 0；
- `sum_j |g_j| = 4,029,444`。

加入更新后，左侧恰好为 `C + sum_j (d_1j-d_0j) g_j`。若 `|d_aj|<=K`，则该项至多为 `C + 2 K sum_j |g_j|`。这对每个整数候选都成立，不要求候选属于旧 LP 的充分域，也不要求它靠近某个 LP 活动面。

所以

`K >= (65535 Q+2-C)/(2 sum_j |g_j|)`

`= 30,737,131,463,099 / 2,686,296`，

再按 K 为整数向上取整，得到 `K>=11,442,199`。该式与先前完全有理数 primal/dual witness 对必要放松给出的下界逐项一致。输入常量、全部 g_j、整数分子分母和比较均保存在 `NECESSARY_DEFICIT_CUT.json`。[E1,E2]

## 2. 首次完整 SMT 查询与固定活动面的失败

首次 SMT 协议在执行前冻结。使用现有 Z3 4.15.4、97 个数学 Int 变量、32 组精确向零截断分支、完整参数/score/guard/target 约束，查询 `t<=11,442,199`。没有浮点或机器整数近似。

该查询在 **60.019624 秒**后返回 `unknown`，原因是 `timeout`。原始结果和实际执行的 SMT-LIB 均保留。它没有给出 UNSAT，没有改变下界，也没有证明全局问题不可行。[E3]

随后考察一个具体构造面：62 个饱和 delta 固定为必要 LP 见证的正负 K，仅允许索引 31（action 0 bias）和 42（action 1 的 mask 坐标 10）变化。两者在 hard guard/target 上的整数系数都是 Q。该面的第一次整数参考点有 hard gap 和 65,536，低于需要的 65,537。[E2]

不能未经符号检查就使用 `trunc0(U+BQ)=trunc0(U)+B`：跨零时这条等式可能失败。本次解析论证先使用另一个 guard `router_fit-sql_counts-00` 的 action 0 输出下界 8,836,915，推出相对 bias 位移 `B>=-1,558,936`。由此 hard guard/target 的 action 0 累加器下界分别是 4,122,563,043,027 和 57,143,764,833,576，均为正。target 的 margin 再迫使 target action 1 累加器至少为 58,243,262,971,904，进而使 hard guard action 1 至少为 4,122,560,505,378，也为正。

因此任意可能满足全部原合同的该面成员，在四个 hard logits 上均落在正号区间，整数平移可以严格消去：

`(s0g+B)-(s1g+V)+(s1t+V)-(s0t+B)=65,536`。

合同却要求该和至少 65,537，故**这个固定 62 坐标的面**不可行。全局问题仍可在面外找到可行点。完整整数论证留在 `FIXED_FACE_INFEASIBILITY_PROOF.json`。[E2]

## 3. 冻结的 11 次整数构造

根据 hard pair 的精确特征差，mask 坐标 19 的 `g_19=-5`，可用很小的整数内移调整截断余数。先冻结第二阶段协议：在 K=11,442,199 上，按 `u=0,1,...,8192` 的固定顺序，将 action 0 的该坐标从 `+K` 改成 `K-u`；按明确的整数公式修复一个 guard 下端和公共 bias；遇第一个完整整数合同通过的候选即停止。最大预算 8,193 个候选，未反复改变超参数。[E4]

guard 修复取使 `router_fit-python_interval-00` 的 action 1 到达声明下界所需的最小非负整数增量。本次是将参数索引 42 增加 1。随后由 hard guard/target 推导 action 0 bias 的可行整数区间，取其中距零最近的位移，再检查全部 16 行。

实际只检查了 11 个候选：u=0..9 时 hard gap 和为 65,536，没有共同可行 bias；u=10 时该和变为 65,537，bias 位移取 +5，全部合同通过。32 个原/新完整 head 参考前向又独立检查了所有 3072 维整数乘加及每一步 i128 范围。

新见证的 `max |d_aj|=11,442,199`。结合第 1 节对所有整数候选成立的下界，原冻结数值合同的整数全局最优性闭合。

可交原生 materializer 的原始 request SHA-256：

`08fdaf7605b1cb3b8cf11f00e9c000e00c577b3805800f58d1f0f31f5c22841f`。

## 4. 完整 SMT 固定见证验证

第三阶段沿用首次完整的原生整数约束，只追加 64 个 delta 等式固定新见证。Z3 返回 **SAT**，solver wall 为 0.079302 秒。该结果的作用是验证已构造的候选满足完整公式；全局最优性来自“独立全局下界 + 同值可行见证”，并不来自固定点 SAT 本身。[E5]

随后另一份无 Z3 的 SMT-LIB 解析器用 Python 整数逐条求值：全部 **495 条断言**通过；全部 64 个 delta、32 个 score 与原完整 head 的独立整数计算一致。它还把旧 HiGHS 可行整数点代入首次未固定的公式，全部 **430 条断言**通过，作为编码正控制。[E5]

Z3 文件前后身份一致，没有改 HIA 服务、分支或依赖。所有声明都使用数学整数；参数与输入边界保证部分累加和绝对值不超过 `(8+64*4096)Q^2 < 2^127`，因此此处无界整数关系也覆盖受检原生 i128 算术域。

## 5. 完整成本与比较边界

以下时间属于不同阶段，包含关系必须保持。它们不能拼成通用训练加速倍率。

| 阶段 | 观察 |
|---|---|
| 首次完整 SMT 求解 | wall 60.019624 秒、process CPU 60.005441 秒；UNKNOWN/timeout |
| 该远端 runner 全部工作 | wall 60.168658 秒，包含该求解 |
| 11 候选整数搜索内部循环 | wall 0.000129053 秒；全部 11 次尝试保留 |
| 构造脚本完整本地命令 |工具回执 wall 0.153912495 秒，包含装载、准备、搜索和完整头参考复核 |
| 固定见证 SMT 检查 | wall 0.079302 秒、process CPU 0.079377 秒 |
| 固定见证远端 runner 全部工作 | wall 0.256900 秒，包含该检查 |
| 无 Z3 的独立模型复核命令 |工具回执 wall 0.170144134 秒 |

精确 LP 审阅、第一次未修复固定面诊断、解析推导、传输、代码编写等也属于本次发现与审阅过程；当前没有整个研究会话的完整 CPU 计量。已记录的内部循环时间只描述该循环。两次 SMT 查询中的首次超时始终计入审阅记录。这里没有新增 encoder、teacher、模型训练或 backward 调用。

原 HiGHS、SLSQP、六组 Adam 的全部执行记录继续保留。四次 paired solver 的同问题、公平性与实际目标差见先前审阅：SLSQP 的整数幅度 11,442,292、旧 HiGHS 为 11,442,277、此次严格整数最优见证为 11,442,199。这三个候选的构造方法、搜索成本与最优性依据各自陈述；均不提供新数据或新泛化证据。

## 证据定位

- [E1] `INDEPENDENT_EXACT_REVIEW.json`；包含所有充分/必要 LP 的精确 primal/dual witness 与四次 paired solver 独立复算。
- [E2] `integer_smt_v1/{NECESSARY_DEFICIT_CUT,FIXED_FACE_INFEASIBILITY_PROOF,LOWER_FACE_REFERENCE}.json`。
- [E3] `integer_smt_v1/PROTOCOL.json`、`RESULT_REMOTE_ORIGINAL.json`、`EXECUTED_QUERY_REMOTE_ORIGINAL.smt2` 与原始工具回执。原结果 SHA-256 `8e916dccfb0fc9e2d0951458417bd840f49bd0422699e1afa6481e5a3bc5e3ae`。
- [E4] `integer_constructive_v2/{PROTOCOL,RESULT,SELECTED_REQUEST}.json`。RESULT SHA-256 `680045ff3db88444d39551678d74ffb4bb006327ab0646d56f6c30accda3ed3b`；协议在执行前冻结，所有 11 次尝试均在 RESULT。
- [E5] `integer_smt_verify_v3/{PROTOCOL,REMOTE_RESULT,REMOTE_SAT_MODEL,INDEPENDENT_MODEL_REVIEW}.json` 与原实际 SMT-LIB。SAT 原结果 SHA-256 `7f7cc037680e9eba3f29d1aa348716f5e291b565d9e2e4aeb8fb47dbe9c6b07d`；独立模型复核 SHA-256 `4b6a4bdee2774c9a9ab0d8757aa6aa2e8203004e3698f6cc279d6424f6c9b8c6`。

原生 artifact 产生、digest、process 与 cold replay 的完整原件由 materializer 交付；本审阅数值最优性与那些运行时身份记录分别绑定到同一个 request SHA。新增 feature-box 鲁棒合同另行验证。
