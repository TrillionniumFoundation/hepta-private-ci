# NDU 控制核的 HIA 接口与整数范围

本次读取的已安装目录为 `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`。
后端 profile 是 `hepta.hia.program.direct-linux-x86_64.v1`，外部 ABI 为整数/布尔标量输入及至多一个标量返回；其语言整数为 8、16、32、64 位，包含有符号类型。目录没有 i128 或浮点张量 opcode。独立 supplied-ELF 验证范围更窄：单一无循环的 unsigned scalar 函数，至多 16 个 blocks、64 个 operations、6 个 ABI argument words。这些是本次安装的实际声明，不能推广为所有 HIA 分支的能力。

## 1. 本轮 ridge 为什么需要保留 i128

固定 `f9f91976e15bb6af025e7192cab313d1747ae842` 中 masked learner 的合法数据满足

\[
N\le 2^{16},\quad d=D+1\le65,\quad
Q=2^{24},\quad M=8Q=2^{27},\quad
|x_j|,|y|,|\widehat t_j|,|t_{0j}|\le M,
\quad1\le P\le M.
\]

最后一维是固定 bias 特征 Q，也在这个范围内。样本数上限跨 action 共用，因此每个 action 同样满足 N 的界。Gram、右端项与 target square 的每个绝对值都不超过 `N M² ≤ 2^70`。已有合法输入就可以达到该 Gram 量级，超过 i64；直接将统计类型降为 i64 会改变拒绝域或算术结果。

对本轮部署残差
\[
R_i=-Qh_i+\sum_{j=1}^dG_{ij}\widehat t_j+NPQ(\widehat t_i-t_{0i}),
\]
有 `NPQ ≤ 2^67`、`|Qh_i| ≤ 2^94`、每个 Gram 乘积至多 `2^97`、prior 项至多 `2^95`。因此
\[
|R_i|\le 2^{94}+65\,2^{97}+2^{95}<2^{104},
\qquad \|R\|_1<65\,2^{104}<2^{111}<2^{127}.
\]

按同样的三角不等式，每个累加前缀也在这个界内。`maximum_parameter_error_q24 * NPQ ≤ 2^94`。这些是对当前明确 caps 的整数范围推导；实现仍保留 checked arithmetic，并独立检查浮点候选和量化范围。边界改变后必须重新计算，不能继续引用本界。

可行移植路线包括扩展经验证的 i128 后端，或实现有明确定义和进位检查的多字整数。当前的 64 位指令目录和标量机器验证结果没有自动证明这些扩展，也没有覆盖 Cholesky 的浮点运算。

## 2. 一个已写出的 HIA 资源核

`hia_reserve/SOURCE.json` 是 standalone Core v6，导出
`admit_refinement(budget:u64, refinement:u64, emission:u64)->u64`。
它先检查 `refinement <= budget`；失败返回 0，成功才计算 checked `budget-refinement`，再检查 emission 是否不超过剩余量，返回 1 或 0。输入成本必须采用同一已声明单位。这只决定一次 refinement 是否保留即时 emission 费用，不测量费用，也不代替动态控制求解器。

在自然数语义下，所有 `b,r,e ∈ [0,2^64-1]` 都满足：若 `r>b`，则 `r+e>b`；若 `r≤b`，减法合法，且 `e≤b-r` 等价于 `r+e≤b`。因此该 Core 对全部合法标量输入返回恰好所需的可行性判定，而且不会因先求 `r+e` 溢出而错判。此处是直接的程序数学推导，机器字节的对应仍须实际后端验证。

源字节 SHA-256 为 `ef21a35ae8597fe114f60933a0feecdda1e49aad0ba8d3f833519b2aefce3059`。
冻结 workload 包含 15 个零值、恰好预算、超额和 u64 边界案例；计划每例运行一次、无 warmup，不用于性能排名。外部模型和发现成本记为 unknown，未填零。objective 明确要求 Core admission、encoding check 和 native lowering refinement。

## 3. 当前执行状态

目录、后端与语言定义已实际读取。源、cost policy 和 workload 已取得原 artifact；objective 原请求仍没有可确认终态。2026-12-18 21:47:52 America/New_York 的健康观测为 x230 SSH timeout；截至 22:31:40 的进一步原请求观察已到达远端 helper，但返回原 job 目录不存在。同一 HIA tool、原 request key 和完全相同字节仍返回 HIA_OPERATION_UNKNOWN。原件保留于 `hia_reserve/OPERATION_RECORD.json`；没有分配替代请求，也不把目录缺失推定为执行成功或失败。此前一个无显式语言 schema 的 describe 命中了 2026-11-22 的旧失败记录；后续显式 v8 describe 已成功，旧失败不作为当前安装不可用的证据。

本轮截至这条记录未进行该 HIA Core 的 admission、机器码生成、native proof、工作负载执行或采用。15 个冻结案例不能写成 15 项已通过；代码数学推导也不能写成后端已通过。后续恢复观察时继续使用原 artifact request identity；源和 workload 不随结果改动。
