# One-hot 严格 margin 与双 u64 构造独立复核

## 结论与阅读范围

两份冻结证明在其声明的输入域内成立，未发现需要修改原稿的数学错误。本次接受的是有界整数判据、双 word 算术构造以及原有限核查记录的一致性。没有执行原检查脚本，没有新增算术实验，没有运行 Rust、HIA、模型或训练器；原结果也没有被修改。

全文审阅的两份对象是 `local-read-onehot-margin-integer-bound-v1/PROOF.zh-CN.md`（6,171 B，SHA256 `a36fea04b1cbec6f13db4a14e2cceba492710e16d4ba22f47f8258743d4f6105`）与 `hia-u64-strict-margin-construct-v1/PROOF.zh-CN.md`（6,180 B，SHA256 `7332bb1aa371b872a5e3b03fb74566161a8826e1fce3bde055fa471c53e1d33e`）。同时全文读了 7,964 B 的自编核查脚本、PLAN、原终态与结果索引，并对原 RESULT 的全部 448 条合法记录和 13 条非法记录做只读结构与身份核对，未重新求值 candidate/reference。

实际源码复核包括完整 `cell_head.rs`、`cell_head_ridge_certificate.rs` 与 `cell_head_dual_types.rs`。HIA 的阅读范围是已固定 `CURRENT_CORE.md` 的 scalar instruction、类型与控制流相关条款；其完整字节核 hash，但这次没有重新逐字阅读整份 56,879 B 文档，更没有读取未取得的编译器实现正文。全部大小、SHA256、Git blob 和具体来源路径见相邻 `READBACK.json`。

## 1. 原数值语义与严格不等式

`CellHeadV1::evaluate` 先检查 batch 的 encoder、generation、Cell 成员与宽度，再以 i128 形成每一行的 `bias * Q + Σ feature * weight`，最后一次除以 Q。所有行必须落在 `[-8Q,8Q]`，uncertainty 还必须非负。对真实 one-hot 输入 `Q e_c`，结果恰为 `B + W_c` 个 Q24 tick，除法没有余数；这不豁免输出范围和冻结 uncertainty/abstain 的检查。

原 SUM-ridge 目标对全部受训参数（含 bias）以同一 `λ=L/Q>0` 正则化。若同一真实量化候选的可信证书满足 `J(Wq)−J(W*)≤G`，则强凸目标给出 `||Wq−W*||_F≤sqrt(G/λ)`。对一个 one-hot 加 bias 的输入，其向量范数为 sqrt(2)；对两个动作行之差，再用两行的平方和界，得到成对分数误差至多 `2 sqrt(G/λ)`。因此候选唯一赢家的真实 margin `M/Q` 严格超过此数，即足以保持相对于该同目标无约束实数最优点的赢家。

将上述严格条件平方时两边非负，且 M 必须先验证为正，所以没有反向或新增解：

\[
M/Q>2\sqrt{GQ/L}
\iff L M^2>4Q^3G
\iff G<(L M^2)2^{-74}.
\]

这里 `4Q³=2^74`。不能漏掉 Q 的幂，也不能把 G 的 mantissa 单独当成 gap。M 来自已经成功的原求值，而不是仅由参数范围推断。若动作只有一个，第二大分数不存在，调用方需另定该退化情况，不能凭空构造本证明的成对 margin；本证明讨论的是已经存在并验证的正 margin。

## 2. u128 判据的所有机器宽度

成功 logits 给出 `1≤M≤16Q=2^28`，实际 dual plan 和 certificate 入口均要求 `1≤L≤10^6Q<2^44`。故

\[
A=L M^2\le10^6\,2^{80}<2^{100}.
\]

按 `(L*M)*M` 顺序，第一步小于 `2^72`、第二步小于 `2^100`，均严格小于 u128 上限。虽然由前提已证明不溢出，实现保留 checked 运算仍合理，拒绝非法输入不能变成饱和或 wrap。

原 `CellHeadRidgeGapUpperBoundV1` 内部字段 private；其非零构造会约去 mantissa 尾部全部零位，零固定为 `(0,0)`。现有 `is_at_most` 在 i64 中比较 `exponent+bitlen`，等阶才左移较短 mantissa，最多 127 位且结果仍至多 128 位。因此调用 `gap.is_at_most(A,-74)` 无需先构造可能很大的右侧乘积。

要把 ≤ 改成严格 <，以 `z=tz(A)` 比对 canonical 阈值 `(A>>z,z−74)` 并排除相等，逻辑完全等价。A 正且小于 `2^100`，故 `0≤z≤99`，指数 `−74…25` 可安全转换。G=0、M>0 时接受；M=0 不满足唯一赢家前提，必须先拒绝；恰等于阈值时拒绝。不能用 `(A−1)2^-74` 代替严格阈值，否则会丢掉阈值前方的合法非整数 dyadic gap。原例 A=2、G=3·2^-75 正确说明了这一区别。

## 3. 五个 u64 乘法与进位的全域核对

令 B=2^32。先求 `S=M²≤2^56`，再分解 `L=l0+B*l1`、`S=s0+B*s1`。实际界是 `l0,s0<B`、`l1<2^12`、`s1≤2^24`，四个交叉积分别严格小于 `2^64,2^56,2^44,2^36`。加上 S 的一次乘法，一共五次；这个计数只包括乘积 A 的构造，不包括 bitlen、分支、比较、验证、证书形成或 HIA 真实成本。

展开 LS 后，低位 d0 是 p00 的低 32 位。下一列

\[
t_1=(p_{00}\!\gg32)+(p_{01}\bmod B)+(p_{10}\bmod B)<3B
\]

包含全部三项，`d1=t1 mod B`，其进位为 `t1>>32`。再下一列

\[
t_2=(p_{01}\!\gg32)+(p_{10}\!\gg32)+p_{11}+(t_1\!\gg32)<2^{37}
\]

给出 d2 与 d3。因此 `d0+B*d1+B²*d2+B³*d3` 精确等于 A，没有漏进位。所有中间相加也在 u64 中。最终两个 word 的 OR 拼接操作数占互不重叠的位；输出 hi<2^36，lo 为合法 u64。脚本的 candidate 采用这些小乘积与显式进位；Python 任意精度乘积仅用于独立 reference 和结果记录的等值核查。

## 4. 全 i32 指数、canonical 域与双 word 左移

新接口提案将原指数 e 编成 `E=e+2^31`，输入验证保证 `0≤E≤2^32−1`。N=0 必须 E=2^31；非零 N 必须低 word 为奇数。普通零不另行左移。这个 biased 表示不等于既有 wire 类型，可以在明确端序和类型的边界由 i32 二补码翻转符号位转换，不能直接 retag 旧 bytes。

非零时比较 `TN=E+bitlen(N)` 与 `TA=2^31−74+bitlen(A)`。前者小于 `2^33`，后者亦为正且小于 `2^33`。二进制有效位阶不等时即可确定严格大小；无需按极端 i32 exponent 构造巨大整数。位阶相等恰推出 `e+74=bA−bN`，只把较短 mantissa 左移差值即可，差值至多 127，结果位长不超过较长者。

对左移 0、1…63、64、65…127 的四分支，原证明和脚本一致。s=64 或 s>64 时，位长前提保证原 hi=0；s>64 仅调用 `lo << (s−64)`。在 1…63 分支，低 word 丢弃的位进入高 word；高 word 丢弃的位由宽度前提证明为零。`CURRENT_CORE.md` 的 `int.shl/shr.checked` 实际定义是检查 count 在 `[0,width)`，左移按固定字宽丢弃高位，并非检查数值左移不溢出。因此脚本的 word mask 与该条文一致，也确实没有执行 shift-by-64。

pair 的无符号字典序与 128 位正整数顺序相同。最终用严格 <，所以相等一定拒绝。所有零、等号、极端指数和最高位边界均由上述代数论证覆盖；有限案例没有取代全域证明。

## 5. 原有限核查的准确证据等级

原 PLAN SHA256 `059cda86fc2da43b47c06245055b54c067af5999cd5ec3edd5d3f6aa8fefe2a9` 绑定脚本、两证明和原源码。脚本 SHA256 `bbd8bab9530a27679a6bbedec37ab39f003646c0e9af3555541e3b59bafea1df`；原 RESULT 165,433 B、SHA256 `2969544bb28204cdab1c181a367dfb3bdb7657c06d853e18aaa709683c6fdfa2`。原终态 exit 0，448 条合法记录全部报告 candidate/reference 相等且乘积一致，13 条非法输入全部报告拒绝。72 个阈值及邻居、120 个全指数/大 mantissa、96 个等阶对齐、160 个固定 seed 案例之和与 PLAN 一致。本次只读核了这些原记录及 hash，没有再次运行它们。

reference 的极端指数分支也是充分的：e<−256 时 N<2^128，故 gap<2^-128，而阈值≥2^-74；e>256 时 N≥1，故 gap>2^256，而阈值<2^26。边界 −256 与 256 仍按 Fraction 求值，没有大移位或浮点下溢作为 oracle。

原脚本记录的主体墙钟约 0.005963494 秒、进程 CPU 约 0.004583189 秒。计时在 PLAN/源 hash 验证之后开始，在结果 JSON 序列化与文件写入之前结束。它不是完整进程启动时间，不是 HIA runtime 性能，不是模型训练速度。外层 terminal 的本次工具返回耗时也不能替代脚本主体计时。

## 6. 不能由本审继承的资格

实际 certificate 是对同一 parent-bound statistics、明确 L、完整量化 candidate、相邻 generation 与冻结尾部的条件数值上界，authority 为 DENY_ALL。外层 certificate 字段本身公开，不应信任任意来路结构；即使 gap 类型不能从外部任意构造，也可能从另一个对象搬用一个数值，因此必须沿真实绑定路径重算或验证。

两份证明没有新建 solver、没有扩大 L2 one-hot 输入的信息量，没有证明 teacher competence、泛化、动作实际成功或 PoUW utility。它们也不证明 self-hosted v9 已接受该 CFG/循环、HIA ABI 已定义、编译器按文档正确执行，或者旧 UNKNOWN 作业可以判为成功。实现时仍需要独立版本化接口、实际绑定调用方、原范围检查和完整原门；本次没有把任何待运行测试登记为 PASS。

**独审结论：接受固定域数学与原有限核查记录的一致性；SOURCE/MATH REVIEW ONLY，项目与 HIA 执行资格保持 OPEN。**
