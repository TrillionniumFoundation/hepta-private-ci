# SequenceCellHeadV3：bias 精确写入、真实分数变化与整数边界

## 1. 审查结论与证据范围

本报告逐步对应当前 `model_worker_sequence_v3.rs` 的实际 `score_head` 路径，并核对 `B3_PARAMETER_MATERIALIZATION_DESIGN.md` 中 Q32→Q24 和 whole-head norm 的设计。只读源码，没有修改被冻结的 7 个 Rust/BUILD 文件，没有运行 Rust、HIA、provider 或 publication owner。附带 Python 使用精确 `Fraction` 复核少量数学边界，不代表编译资格、生产执行、学习样本或效果提升。

最需要补入后续实现与验收的结论：

1. Q32 raw delta `d` 可精确写为 bias 的 Q24 整数变化，当且仅当 `d % 256 == 0`。还须独立检查非零 Update、完整 proposal、真实 baseline、真实 norm，以及新 bias 在 `[-8Q,8Q]` 内。
2. **即使所有行均未被裁剪，`score_next = score_old + delta_q24` 也不恒成立。** 末尾采用 nearest ties to even；半整数均值遇到奇数 delta 时，变化为 `delta−1` 或 `delta+1`。
3. 若逐行原值与新值都在范围内，且 delta 为偶数，或最终均值不是半整数，则恰好等量平移。有效行数为奇数足以排除半整数。
4. 输出本身对所有合法输入一直在 `[-8Q,8Q]` 内。这个输出范围保证来自逐行 clamp，不能证明逐行未裁剪，更不能替代新 bias 的构造器范围检查。
5. 单一真实 whole-head layer 的 global 2,500 ppm 限制，精确等价于 `160000 * delta_q24² <= Σ parameter_q24²`。分母是实际 baseline 的全部 `4*width+1` 个参数，不能只取 bias 或接受调用者自报的放大值。

这里的对象是 Sequence Reader 的一个标量 `score_q24`，不是其他 CellHead 的 action/value/uncertainty 数组，也不是路由发放条件。以下推导不授予 selection、FinalUse 或外部动作许可。

## 2. 源码对应关系

本轮读取基线为 `079a89e8b0dc18b7b3ac67614453c6badc859322`；head 工作区文件包含已冻结 canonical codec 的模块声明，原数值路径未改。以下路径均相对于 `codex-rs/`，行号对应末尾记录的实际文件哈希。

| 位置 | 实现事实 | 本证明使用方式 |
|---|---|---|
| `hepta-infer-worker-host/src/model_worker_sequence_v3.rs`，22–26 | `Q=2^24`、`B=8Q`、width≤512、heads≤32、pairs≤2,000,000 | 数值、形状和预算上界 |
| 同文件，123–162 | 四向量同宽；系数在 `[-Q,Q]`；bias 在 `[-B,B]`；六个绑定 digest 非零 | 合法旧、新 head 的前提 |
| 同文件，163–203 | 原 head digest 前像包括绑定、attention、四向量和 bias | 更新仅改 bias 时仍须重算真实身份 |
| 同文件，223–243 | width、六个 profile digest、modality 相容；causal 与 bidirectional pair 计数 | 保留输入身份与注意力策略 |
| 同文件，250–309 | shape/content/freshness/compatibility/budget 先验；随后运行数值头 | 数学比较不跳过入口拒绝 |
| 同文件，339–360 | 每行四个 dot；masked 行跳过 | 构造与 bias 无关的行投影 |
| 同文件，368–391 | 非负注意力权重；逐项精确加法；正分母平均，否则 relation=0 | 构造与 bias 无关的 relation |
| 同文件，392–400 | `/2` 朝零截断，之后加 bias；逐行 clamp；累计；末尾 ties-to-even 除法 | bias 变化的完整公式 |
| 同文件，404–428 | dot 是先完整求和、后一次舍入；`round_div` 为 nearest ties to even | 不允许用逐项量化或 floor 替代 |
| 同文件，433–448 | coordinate bucket 给出正 distance，最大 1,000,001 | 权重无负值、无除零 |
| `hepta-infer-core/src/sequence_feature_v3.rs`，20–25、119–201 | rows 1..256、width 1..512；mask 0/1 且至少一个有效行；feature 在 `[-B,B]`；masked 数值/坐标归零 | `1<=n<=256`；数组、坐标和 i128 上界 |
| `hepta-types/src/fixed.rs`，14–25、48–58 | Q32 raw 是 i64；乘法兼容语义朝零截断 | delta 先精确整除，不能另加量化 |
| `hepta-plasticity/src/parameter_v2.rs`，155–185、242–353 | 正 baseline 分母；delta 非零、有 bounds；平方和与 checked ppm 比较 | 真实 norm 绑定与原门槛 |

`normalizer_digest` 在本算子中只作为身份相容字段，不在 `score_head` 内再次执行 normalizer。另一个实际数值归一化分母是每行的 `weight_total`；bias 不进入它。不能从 digest 相等推出某个未经核验的上游归一化算法已经执行。

## 3. 完整数值公式

记 `Q=16,777,216`，`B=134,217,728`。所有下列量使用 Q24 **raw 整数**，不是浮点实数；输出真实数值再除以 Q。

令 `C_B(x)=min(B,max(-B,x))`；`R(x)` 为最近整数舍入，精确半值取偶数；`Z(x)` 为朝零截断。snapshot 的有效行集合为 A，`n=|A|`，且 `1<=n<=256`。width 为 w。

每行四种投影分别为：

\[
q_i=C_B\!\left(R\!\left(\frac{\sum_{k=1}^{w}W^q_k x_{ik}}{Q}\right)\right),
\]

key、value、local 投影 `k_i,v_i,l_i` 同式。累加项全部是精确 i128 整数，**不是**每一项乘法先 Q24 舍入，再累加。

令 `J_i` 是被当前 attention policy 允许的有效 source：causal 取 `j<=i`，bidirectional 取所有有效行。coordinate distance `D_ij` 沿原 modality bucket 计算，`1<=D_ij<=1,000,001`。定义：

\[
s_{ij}=\operatorname{clamp}_{[-Q,Q]}\!\left(R(q_i k_j/Q)\right),\qquad
\omega_{ij}=\left\lfloor\frac{Q+s_{ij}}{D_{ij}}\right\rfloor\ge0.
\]

这里可写 floor，是因为 numerator 非负；Rust 整数 `/` 与 floor 在这一处一致。它与后面的带符号 `/2` 不同。

\[
z_i=\sum_{j\in J_i}\omega_{ij},\qquad
\rho_i=\begin{cases}
R\!\left(\frac{\sum_{j\in J_i}\omega_{ij}v_j}{z_i}\right),&z_i>0,\\
0,&z_i=0.
\end{cases}
\]

`z_i=0` 是真实可达路径，不应加强为“所有合法行均有正分母”。bias 不改变 `z_i`，故也不改变走哪个分支。

令

\[
a_i=Z((\rho_i+l_i)/2),\quad c_i(b)=C_B(a_i+b),\quad
T(b)=\sum_{i\in A}c_i(b).
\]

实际输出恰为

\[
\boxed{F(b)=R(T(b)/n).}
\]

源文件末尾还有一次 `clamp(-B,B)`。因为每个 `c_i(b)` 在 `[-B,B]` 内，均值也在该区间；B 是整数，nearest rounding 不可能越过整数端点。所以在这些合法前提下，末尾 clamp 不改变结果。逐行 clamp 仍然会改变结果，不能删去。

### bias 不变量

两次比较必须保留同一 snapshot 的完整值、mask、行序、coordinate 和 identity，保留 head 的四组权重、width、六个 binding digest、modality、attention，只将 bias 从 b 改为 `b+δ`。

于是所有 `q_i,k_i,v_i,l_i,s_ij,D_ij,ω_ij,z_i,ρ_i,a_i` 均逐项相同。masked 行保持跳过；causal 和 bidirectional 各自的 pair 数不变；上游 dot/similarity 即使发生 clamp，也不破坏这一 bias 不变量。证明只需分析 `c_i` 与最后的平均舍入。

## 4. 精确变化定理与证明

### 4.1 含任意行裁剪的精确公式

定义 `Δc_i=C_B(a_i+b+δ)−C_B(a_i+b)`。则

\[
\boxed{F(b+\delta)=R\!\left(\frac{T(b)+\sum_i\Delta c_i}{n}\right).}
\]

这是将真实行贡献相加得到的恒等式，对已裁剪、进入裁剪区、离开裁剪区均适用。它没有把 nonzero parameter update 等同于 nonzero score update。

### 4.2 逐行未改变原值时，末尾舍入的精确修正

充分条件是对每一有效行同时满足：

\[
-B\le a_i+b\le B,\qquad -B\le a_i+b+\delta\le B.
\tag{U}
\]

等于端点允许，条件的含义是 clamp 没有改变任何行值。此时 `Δc_i=δ`，因此 `T(b+δ)=T(b)+nδ`。

采用**欧几里得**商与余数分解 `T(b)=nq+r`，`0<=r<n`。对负 total，不能直接用 Rust 朝零 `/` 和带符号 `%` 代替此定义；需要 `div_euclid/rem_euclid` 或等价推导。设 `p(k)=k mod 2∈{0,1}`。

若 `2r!=n`，最近整数唯一，平移整数 δ 不改变取整相对位置，故：

\[
F(b+\delta)=F(b)+\delta.
\]

若 `2r=n`，均值为 `q+1/2`。旧结果为 `q+p(q)`，新结果为 `q+δ+p(q+δ)`，所以：

\[
\boxed{F(b+\delta)=F(b)+\delta+p(q+\delta)-p(q).}
\tag{T}
\]

由此得到精确等量平移的充分条件：U 成立，并且 δ 为偶数，或旧均值不是半整数。n 为奇数时不可能有整数 r 满足 `2r=n`，所以自动消除最后的 tie。δ 为奇数且发生 tie 时，q 偶数给 `δ+1`，q 奇数给 `δ−1`；正负 δ 均适用。

**不能把这个输出性质升级成 materializer 的额外必要条件。** `d % 512 == 0` 对应偶数 Q24 delta，可以方便设计一个等量输出测试，但 `d % 256 == 0` 的奇数 delta 仍是精确合法的参数更新，是否接受仍由原 proposal/norm/bias-domain 条件决定。

### 4.3 可检查的逐行范围与聚合输出范围的区别

令 `a_min=min_i a_i`、`a_max=max_i a_i`。同时要求 bias 自身合法时，对本 snapshot 定义：

\[
L=\max(-B,-B-a_{min}),\qquad
U=\min(B,B-a_{max}).
\]

b 与 `b+δ` 都在 `[L,U]`，恰好表达 bias 域和条件 U。对一组已绑定的 protected snapshots，可取这些闭区间的交集。它不推广到任意未来输入，也不代表收益、长期 retention 或评估独立性。

只检查 `-B<=F(b)+δ<=B` 不够：不同的行可以在平均前发生裁剪，平均仍在范围内；第 7 节给出实际合法头反例。

### 4.4 单调性与有限变化界

`C_B` 和 nearest ties-to-even rounding 都单调。若 `δ>=0`，逐行 `0<=Δc_i<=δ`，所以 `F(b+δ)>=F(b)`；负 delta 对称。输出可以完全不变。

对任意整数 δ，即使发生裁剪，也有：

\[
|F(b+\delta)-F(b)|\le
\begin{cases}
|\delta|,&n\text{ 为奇数，或 }\delta\text{ 为偶数},\\
|\delta|+1,&n\text{ 为偶数且 }\delta\text{ 为奇数}.
\end{cases}
\]

证明：当 `δ>=0`，旧均值 x 与新均值 y 满足 `x<=y<=x+δ`；由单调性将新舍入夹在 `R(x)` 与 `R(x+δ)` 之间，再用式 T。负 delta 交换旧、新端点。偶数平移使 parity 完全相同；奇数 n 排除任何半整数。raw 界除以 Q 即为真实分数界。这一界在无裁剪的单行或半整数双行例子中能达到。

## 5. 整数容量、width、attention 与输出域

以下上界基于原 constructor/build/evaluate 的真实前提，覆盖每一个部分和；不依赖正负项互相抵消。

| 中间量 | 绝对值或区间上界 | 直接含义 |
|---|---:|---|
| 单个 dot 原始乘积 | `Q*B=2^51` | i128 乘法安全 |
| width≤512 的完整 dot 累计 | `512*Q*B=2^60` | 逐项 i128 加法安全 |
| dot 除 Q 后、clamp 前 | `512*B=2^36` | round_div 的 i64 转换安全 |
| 四投影结果 | `[-B,B]` | 后续统一界 |
| query*key 原始乘积 | `B²=2^54` | i128 安全 |
| similarity 除 Q 后、clamp 前 | `2^30` | i64 安全 |
| 相似度 clamp 后与 weight | `s∈[-Q,Q]`，`0<=ω<=2Q=2^25` | 非负权重 |
| 每行 weight_total | `256*2Q=2^33` | 无累计溢出；0 分支显式处理 |
| weighted_value 原始累计 | `256*2Q*B=2^60` | i128 逐项乘加安全 |
| relation | `[-B,B]` | 正分母时是非负权重平均的舍入；零分母为 0 |
| relation+local | `[-2B,2B]` | `/2` 朝零后 a 在 `[-B,B]` |
| a+bias（行 clamp 前） | `[-2B,2B]` | i128 加法安全 |
| total | `[-256B,256B]=[-2^35,2^35]` | 最终平均安全 |
| 最终 score | `[-B,B]` | 最后一层 clamp 对合法路径冗余 |

最大 `round_div` numerator 绝对值是 `2^60`，不会碰到 `i128::MIN` 的 abs 问题。最大 divisor 为 `2^33`，所以 `2*remainder<2^34`；`quotient+increment` 及乘 signum 均安全。带符号 `/2` 必须保留朝零语义，例如 `(-1)/2=0`，不能改成 floor 得到 -1。

coordinate 的 x/y 均≤8192，spatial 差总和≤16384。temporal 是两个 u64 的 abs_diff，除以 100,000 后再加 spatial/256，仍远小于 u64 上限；最后 bucket cap 保证 distance 在 `[1,1,000,001]`。因此这些 modality 分支不会引入负权或除零。

n≤256 时，一头最多 65,536 个 bidirectional pairs 或 32,896 个 causal pairs。32 头的理论 bidirectional 总数 2,097,152 仍不会溢出 u64，但会超过原 2,000,000 fence 上限而正常拒绝。bias 不改变 pair 数或 budget outcome。不能把该预算拒绝记为数值成功。

这些结论只说明被实际入口接受的、合法形状和范围下的算术行为；不把绕过 constructor、损坏内存或未通过当前身份/时效验证的输入纳入成功域。

## 6. B3 精确物化与真实 whole-head norm

### 6.1 Q32→Q24 的必要充分条件

原 bias 表示真实数 `b/2^24`，proposal delta 表示 `d/2^32`。新值能精确成为某个整数 `b_next/2^24`，当且仅当：

\[
b_{next}=b+d/256\in\mathbb Z\quad\Longleftrightarrow\quad d\bmod256=0.
\]

于是 `δ=d/256`。负数同样先检查整除；不得使用移位、朝零截断、浮点或 clamp 把不能表示的 delta 改写后仍复用原 proposal 身份。Update 还要求 `d!=0`，以及 `-B<=b+δ<=B`。

`d=i64::MIN` 可以整除 256，但对应 `δ=-2^55`，必不在合法 head 的最终 bias 范围。若先走原完整 proposal verifier，`d²*10^12` 会触发 checked u128 overflow 并返回 Arithmetic；它不是一个可以宣称已通过 proposal 的更新。`i64::MAX` 则不满足整除。

对于两端 bias 都合法的更新，有 `|δ|<=2B=2^28`、`|d|<=2^36`，因此整数加法和原 norm 左侧乘法均在类型容量内。实际实现仍保留 checked 运算，以明确拒绝不受这些前提约束的请求。

### 6.2 固定一个真实 whole-head layer

将 baseline 四个投影数组与 bias 的 `4w+1` 个 raw 参数统一记作 `x_j`。定义：

\[
N=\sum_{j=1}^{4w+1}x_j^2,\qquad
D=\sum_j(256x_j)^2=256^2N.
\]

N 的单位是 raw Q48；D 是当前 `baseline_squared_l2_raw_q64` 的单位。真实分母必须由已绑定 canonical baseline 解码后重算；不得遗漏任一投影、用候选 norm 代替 baseline norm，或添加无关 layer 放大 global 分母。bias-only delta 的 Q64 平方为 `d²=256²δ²`。

原实现检查 `d²*1,000,000² <= D*ppm²`，不是比较未平方的量。对恰好一个 whole-head layer，约去公共因子，得到：

\[
\begin{aligned}
\text{per-layer }5,000\text{ ppm}:&\quad40,000\delta^2\le N,\\
\text{global }2,500\text{ ppm}:&\quad\boxed{160,000\delta^2\le N}.
\end{aligned}
\]

因此 global 限制更严格，精确整数许可上界为 `|δ| <= isqrt(N)//400`。这不是把 norm 检查替换成浮点近似，而是对固定一层、精确可表示 bias-only profile 的等价化简；保留原 verifier 的全部其他验证。

候选 head 的真实平方和可另行一致性复核：`N_next=N+2*b*δ+δ²`。原相对步长限制不要求该值单调下降，也不意味着 loss 或任务效用改善。

width≤512、权重≤Q、bias≤8Q 给出：

\[
N\le(4\cdot512+64)Q^2=594,475,150,812,905,472,
\]

\[
D\le2112\cdot2^{64}=38,959,523,483,674,573,012,992.
\]

最大 D 乘以 `5000²` 为 `973,988,087,091,864,325,324,800,000,000`；合法端点 delta 的最大 `d²*10^12` 为 `4,722,366,482,869,645,213,696,000,000,000,000`，都小于 u128 上限 `340,282,366,920,938,463,463,374,607,431,768,211,455`。无效的任意 i64 delta 仍可能使原 verifier 的 checked 乘法拒绝，不能省略这些检查。

### 6.3 离散网格带来的真实候选限制

若 `N=0`，当前 V2 分母拒绝，whole-head 也不能制造正分母。若 `0<N<160000`，不存在任何非零、精确 Q24 bias delta 能通过该单层 global trust region。`N=160000` 时刚好可接受 `δ=±1`，还需满足 bias 域和原 delta bounds。

另一方面，norm 合法不保证精确可表示：仅 local raw=2，其余参数为 0，则 N=4；Q32 raw delta=1 满足 `1*10^12 <= (4*65536)*2500²`，却不满足 `%256==0`。B3 按设计应明确拒绝，不可在物化时静默改为 0。

## 7. 少量有意义边界反例与检查结果

本轮精确有理数脚本执行一次，**10 个 score 数学 fixture + 8 个 norm/materialization fixture 全部符合预期**。所有 score fixtures 均满足本报告的数值 head/feature 域，更新精确可表示、新 bias 合法、真实 whole-head norm 在原限制内。它们可以配合正常非零身份字段构成合法纯数值输入；脚本不声称实际创建过 Rust 身份对象或获得 provider 授权。

除另述外，使用 Text+Causal，width=1，query/key/value 为 0，local=`Q`，每个 feature 数值都是 raw。

| 边界 | 精确观察 | 排除的错误结论 |
|---|---|---|
| features `[0],[2]`，bias `0→1` | a=`[0,1]`；均值 `0.5→1.5`；score `0→2` | 未裁剪不保证 score 增量=1；此例 norm 与 `%256` 均通过 |
| 同 features，bias `1→2` | 均值 `1.5→2.5`；score `2→2` | 非零参数变化不保证分数变化 |
| 同 features，bias `1→0` | score `2→0` | 负方向也有 ties-to-even 修正 |
| 同 features，bias `0→2` | score `0→2` | 偶数 delta 消除 tie parity 修正 |
| 3 个有效行，另有一个合法 masked 零行，bidirectional | score `1→2`；pairs 保持 9 | 使用有效行数，不能用数组总行数判断 parity |
| features `[4],[-4]`，bias `B−2→B` | a=`[2,-2]`；旧行贡献 `[B,B−4]`，新为 `[B,B−2]`；score `B−2→B−1` | 旧 score+δ=B 合法，仍不能保证逐行未裁剪或等量平移 |
| feature `[-1]`，bias `0→1` | local=-1，`(-1)/2` 朝零为 0；score `0→1` | 不能把带符号 `/2` 改成 floor |
| query=Q、key=-Q、value=Q、local=0，feature=Q | similarity=-Q，weight_total=0，relation=0；score `0→1` | 分母严格为正并非合法性前提 |
| width=2、local=`[Q,Q]`、feature=`[B,B]` | local dot 先得 2B 再 clamp 为 B；score `B/2→B/2+1` | 上游 clamp 不破坏 bias 不变量 |
| width=4、local 每项 Q/2、feature 每项 1 | dot 先求和得 2，再一次舍入；score `1→2` | 逐乘积 round(.5) 再累加会错误变 0 |

8 个 norm/materialization fixture 分别覆盖：norm 合法但正/负 delta 不可表示；零 delta 不属于 Update；local raw=399 与 400 对应第一步 Q24 delta 的拒绝/边界接受；全零 head 分母拒绝；bias=B 的正向更新虽通过 norm 仍越界；i64::MIN 整除通过但 checked norm Arithmetic 与 bias 域均拒绝。

这些是同一数学推导的边界检查，不能算成新的独立训练任务、发现性实验样本、生产 consumer 通过数量或 RSI 改进证据。实现者已收到两个 rounding 反例与逐行 clipping 反例，以便在独立候选代码中验证真实原 kernel。

## 8. B3 实现可直接采用的承诺范围

纯 materializer 可以承诺：确切保留原 binding、width、四组投影与 attention；仅按可表示非零 delta 改 bias；最终 constructor 域合法；重算真实 canonical bytes/身份和真实 whole-head norm。它不能承诺所有输入的 score 都改变，更不能承诺 score 按 delta 等量变化。

若为真实 consumer 验收设计一个“精确变动一个 Q24 单位”的正向案例，取一个有效行、远离逐行边界的输入即可排除最后平均 tie；同时保留本报告的双行 tie 和 clipping 反例，以防未来重构把实际整数语义改掉。没有理由为了得到漂亮的等量输出而修改原 `round_div`、静默变更 proposal delta 或放宽 norm。

即使两个候选数值 score 相同，bias 的 canonical bytes 已变；head digest 与包含它的 observation identity 必须沿现有规则重算。不能把相同 score 重新标为 NoChange，也不能复用旧 selection/FinalUse token。字节身份变化、参数域合法、实际执行授权与效用改善仍是不同命题。

## 9. 可复核文件、命令与身份

文件均在独立 workspace，未改研究目录或冻结源码：

- `SEQUENCE_BIAS_SCORE_PROOF.md`：本报告。
- `check_sequence_bias_bounds.py`：精确有理数检查；先核对下表来源哈希。
- `sequence_bias_bound_result.json`：每个 fixture 的完整输入、投影、中间行、normalizer、total、分数、norm 与容量结果。

复核命令：

```bash
python /workspace/scratch/e6465dee9d0c/check_sequence_bias_bounds.py \
  --repo /tmp/hepta-cell-e6465-repo \
  --design /workspace/scratch/e6465dee9d0c/B3_PARAMETER_MATERIALIZATION_DESIGN.md \
  --output /workspace/scratch/e6465dee9d0c/sequence_bias_bound_result.json
```

结果文件 SHA-256：`5e35d37ba69abb2dc77b61bac8c82a7ab425a2867c78e3103dc44caf9e2ee72e`。脚本自身 SHA 存在结果文件的 `script_sha256` 字段。该脚本不会编译、调用执行 owner、安装依赖、访问云运行时或更改 repository。

| 来源 | SHA-256 | 读取方式 |
|---|---|---|
| `model_worker_sequence_v3.rs` | `33efe070bfead36aa45d4d27392e9fb71ec305a798298c4e02b0ca64c56e0f49` | 工作区完整文件 |
| `sequence_feature_v3.rs` | `47f4b4a7306da26721ab9746eff3c3c8d19dcb47f5b98667e3cc3a592698b1b7` | 固定基线 git show |
| `fixed.rs` | `f779edacd5aea64356628e9bb23d51ae13b0f163f0e1b211044b3a37a20cb3bc` | 固定基线 git show |
| `parameter_v2.rs` | `471c1d6d7137c1ba3c9a9d750b7402e211a3acf50ac9d03e5c6b8f476ca0dd77` | 工作区完整文件 |
| `hepta-plasticity/src/types.rs` | `5a88896813b7253fb763990ea8fc560e3649c46c1c1aef0c1d15d80bc68cc6c0` | 工作区完整文件 |
| `B3_PARAMETER_MATERIALIZATION_DESIGN.md` | `8895c47cebd58600bca4ae7d2011535f68b1ebff467e704f52b23201c2c2ba47` | workspace 设计快照 |
