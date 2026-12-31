# Temporal V2 HIA 候选：独立静态审阅

任务日期：2026-12-29。审阅对象是下表列出的工作树字节快照，不以移动中的 main 或 Kepler 的后续结果代替版本身份。本报告仅新增本文件；未修改 HIA 源码、合同、数值说明或 ARCHITECTURE_AND_RSI.md，未运行生成器、Rust、HIA admission/verify/emit/evaluate 或数值实验。

## 1. 结论与严重性

**在所读 Core 的声明语义及有效输入域下，未发现新的算术、eager 中间溢出、舍入方向、循环终止或拒绝路径写出缺陷。** 人工审阅覆盖生成器对应实现和实际持久化 Core 的全部 7 个 block、421 条静态操作；另外用只读 JSON/字节检查核对身份、计数、现存数值字段的编码及 batch 索引。该审阅是源级论证，不是官方 admission，也不是机器码全域 refinement 证书。

| 分类 | 严重性/状态 | 具体位置与结论 |
|---|---|---|
| 算术与控制流 | 未发现新增实现阻塞 | [G] L74–111、L128–224；[C] 的 calc/divide/finish/write/reject。下文列出全域界和不变量。 |
| 既有资格边界 | **P1：完整资格仍有阻塞**，非新增算术 bug | [G] L324–326 将 lowering_refinement 列为必需；[B] 内嵌正文 L108–116 明确排除当前 foreign-buffer/一般循环候选的独立 refinement，成功的有限 native 检验也不能关闭该门。 |
| Golden 独立性 | 有限、算法层面的独立参考 | [G] L236–314；[V]。直接大整数分子没有复用候选 limb/除法算法，但与候选共用生成脚本，不能称为独立生产链或不可回写证明。 |
| 输入时钟 | 需维持现有适用域区分 | [G] L284–287；[N] L22。dt=u64::MAX 是 helper 扩展域，不是非零严格递增 u64 公开时钟的可达差值。 |
| 架构文稿 §4.2.1 | 条件性数学结论成立，无需修正公式 | [A] L122–143。统一动作分数误差、精确 argmax、同动作输入确定性等前提不可省略；没有据此得到当前系统的实测 L、δ、gap 或闭环资格。 |

不把 Kepler 正在进行的执行写成通过，也不建议绕过 profile、删除必需 claim 或放宽 gate。真实执行结果、正式证明支持范围和本报告的源级数学判断应分别记录。

## 2. 实际读取的身份

以下 SHA-256 均由本轮直接读取文件字节计算。generator、Core、golden 与 source_manifest 中相应记录一致。Core 是单行 JSON，后文按 block id 和从 0 开始的操作序号定位。

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| [generate.py][G] | 17559 | 3d377597cf485d6e84908b6d726daa45090aeecdfe705e3395de917b2cb61afd |
| [candidate.core.json][C] | 47962 | e87fd4c4ec9126178141a9ed8f46069a0c38a014d9ad6ca224f90098ed146f04 |
| [golden.json][V] | 162725 | 2eb61bfbebd76dc4f7ae1b34ebb2a2866ed56d39af23c3fe258e4d97e0ed805d |
| [source_manifest.json][M] | 7276 | 4142662828d219c6b335fd1078e10cc6141ab9086d39f58e0ef7bc83792fbd8a |
| [NUMERICS.md][N] | 7890 | 79a93d98ad62b0a1957a2239a88972bbdc317befc38697acf05f156f865b367e |
| [ARCHITECTURE_AND_RSI.md][A]，本次仅复核 §4.2.1 | — | e9cf10ac930786e8b4b5e5541feb36c18236e24b4cfae353f8d45001b6f70666 |

结束前复核时，HIA 四文件及 NUMERICS.md 的 SHA 均未变化。root 并行更新使 ARCHITECTURE_AND_RSI.md 全文件 SHA 从 b93e4f23f3c87b9e189b51b754abddeec70c260599b5b2d35d3c48b060862c84 变为上表值；本次覆盖的 §4.2.1（L118–144）逐字相同，复核结论不变。本报告没有扩大为对该文件其他改动的审查。

实际 Core 为 hepta.hia.program.v9，函数 temporal_v2_step_be；block 顺序及操作数为 entry 8、read 40、calc 150、divide 79、finish 137、write 7、reject 0，总计 421。人工逐块对照与生成器一致；本轮没有重新执行生成器来声称可重现同一 blob。[C]；[G] L128–229；[M]。

source_manifest 的 production_source_sha256 为 e1a1f48364d34bff7d273d05292ec8b96446bf51eeaa35510ab0a80d33c84c61，生成器 L320–322 也有该断言。这是所读材料中的生产源绑定记录；本次限定范围未重新读取生产 Rust 或原始 oracle 文件，不能把记录转述为本轮对这些文件的独立验证。

## 3. 表示域、输入和输出

设 B=2^32、M=B−1、U=2^64−1、H=2^27、F=2^37、T=86400000000，D=Fd。有效域为 |X|≤2^64、|d|≤H、1≤τ≤T、1≤dt≤U。数学目标是：

\[
X'=\operatorname{trunc}_0\frac{\tau X+dtD}{\tau+dt},
\qquad p=\operatorname{trunc}_0(X'/F).
\]

| 字节合同 | 布局 |
|---|---|
| 输入恰好 40 bytes | X：16-byte BE 二补码；d：8-byte BE 二补码；τ、dt：各 8-byte BE 无符号 |
| 输出恰好 24 bytes | X'：完整 16-byte BE 二补码；p：8-byte BE 二补码 |
| 返回值 | u32；成功 0，长度/域拒绝 1–5，内部界防御 6 |

[G] L18、L129–174、L196–224、L240–242；[C] entry/read/finish/write。

状态检查接受 high=0，或 high=1 且 low=0，或 high=U，恰好覆盖整个闭区间 [−2^64,2^64]；没有错误地把正端点装入 i64。drive 的两个无符号区间同样恰好表示 [−H,H]。负端点 X=−2^64 的 low=0、幅值高 limb=1 分支正确。零幅值的负号会规范化。[C] read ops 10–29，calc ops 0–21、94–97。

这是单坐标、已有权威状态的一次更新。它没有实现 lineage 首步初始化、checkpoint/config 摘要、时钟对验证或 owner/journal 恢复，不能由其资格直接声称这些上层路径通过。输入 X 和输出 X' 保留全部状态位；Q24 投影没有作为本函数内部下一状态反馈。[G] L138–224；[N] L26–32。

## 4. 全域 limb 界与 eager 求值

候选以 3 个低位在前的 32-bit limb 表示幅值，以 5 个临时 limb 执行乘法；实际保留 4 个乘积 limb。令

\[
S=\tau+dt,\qquad N=\tau(X-D),\qquad P=|N|.
\]

则 0<S<2^65，|X−D|≤2^65，P≤T·2^65<2^102。S 用 3 limb 相加，不会在 dt=U 时先发生 u64 加法截断；乘积 guard 检查第五 limb 为 0、第四 limb 小于 64，恰好适合后续 102 bit 除法。[G] L152–174；[C] calc ops 98–149。

**select 不会豁免其已计算操作数的安全性。** signed_add 的总和、两个方向的差；除法的 c−S；以及零幅值下的 magnitude−1 都在选择前计算。逐一界如下：

| 操作 | 对所有 eager 分支成立的界 |
|---|---|
| 单 limb 相加 | x+y+carry≤2M+1=2B−1<2^33，carry≤1。 |
| 单 limb 带借位减法 | z=((x+B)−y)−borrow；第一减法结果至少 1，第二至少 0，且 z≤2B−1。即便整个多 limb 差为负也不发生 checked 下溢；其模 B^3 结果随后由 ge 选择。 |
| 乘法加已有 limb 和 carry | xy≤M²；xy+limb+carry≤M²+2M=B²−1=U。内层第一次加法也不超过该界；右移 32 后 carry≤M，归纳闭合。 |
| shift3 | 每个 limb 的 2x+carry≤2B−1；循环不变量另保证完整值小于 B^3，丢弃最终 carry 不丢数。 |
| signed_add 的总幅值 | calc 至多 2·2^64；finish 中 \(\lvert q\rvert=\lfloor\tau\lvert X-D\rvert/S\rfloor<2^{65}\)，故未选择的 \(\lvert D\rvert+\lvert q\rvert<3\cdot2^{64}\)。两者均远小于 B^3。 |
| finish 在 range guard 前的编码 | 每个幅值 limb≤M；m1<<32≤2^64−2^32；(m2<<27)+(m1>>5)≤2^59−1。即使尚未使用最后的 range guard，这些 checked 操作也不溢出。 |

[G] L74–111、L161–169、L196–217；[C] calc ops 23–97、114–143，divide ops 16–77，finish ops 0–135。

所有移位量均为小于 64 的常量，或 k&31。bitwise/wrap 操作仅用于符号字节表示和规定的模运算，不替代应为精确的状态更新。乘法中每轮写 n[i+2]=carry 的位置尚无未消费的高位项，上一轮的部分积在当前内层相应项中已加回；未见覆盖进位问题。

幅值比较从低 limb 到高 limb 更新“高位较大，或高位相同且低位已满足 ≥”，最高不同 limb 最后决定比较，初始 true 保留相等时的 ≥。没有将低位比较误作最终排序。[G] L74–79。

## 5. 102 轮除法：不变量与终止

设 P 的 102-bit 展开从 bit 101 到 bit 0 为输入；不足的高位为零。处理完 j 位后，定义前缀

\[
P_j=\left\lfloor P/2^{102-j}\right\rfloor.
\]

循环不变量为：

\[
P_j=Q_jS+R_j,\quad 0\le R_j<S,\quad
0\le Q_j\le\lfloor P/S\rfloor<2^{65}.
\]

j=0 时 Q=R=0；接入下一 bit β 后，c=2R+β<2S。令 g=1[c≥S]，则 R'=c−gS、Q'=2Q+g，保持等式和余数范围。循环中 S<2^65，因此 c<2^66；商的移位也不足 2^66，都能由 96-bit 容器精确保存。未被选择的 c−S 仍由上一节的逐 limb 无下溢构造保证安全。

left 初值 102。每轮先 k=left−1，消费 bit k；k≠0 才带 left=k 回到 divide，k=0 则进入 finish。因此恰好 102 轮；不存在以 left=0 再执行减法的路径。k∈[0,101]，index=k>>5∈[0,3]，shift=k&31∈[0,31]，四个乘积 limb 的选择覆盖正确。[G] L171–194；[C] divide 全块及 calc→divide、divide→finish 参数。

终态得到 |q|=floor(P/S)、|r|=P mod S，q 与非零 r 的符号取 N 的符号。该不变量是本报告的人工数学论证，不能转述为 HIA 已发出的终止或 native refinement 证书。

## 6. signed rounding、状态界和输出字节

写 q=trunc0(N/S)、r=N−qS、b=D+q，则完整目标分式等于 b+r/S，且 |r|<S。正确修正为：

\[
X'=
\begin{cases}
b-1,& b>0,\ r<0,\\
b+1,& b<0,\ r>0,\\
b,& \text{其他情况}.
\end{cases}
\]

实际 finish 的条件为 b 非零、余数非零、b 与 N 异号，然后将 b 的幅值减 1，再规范化零符号；这正好实现上式。比较的是 b 的符号，不是 q 的符号。b=0 或 r=0 不修正。[G] L196–206；[C] finish ops 73–112；[N] L39–59。

现存 golden 的 rows[478] 和 rows[479] 分别使用 (X,d,τ,dt)=(1,1,1,1) 和 (−1,−1,1,1)，同时覆盖 b>0/r<0 与 b<0/r>0，保存的 X' 为 ±68719476736、投影均为 0。本轮读取这些已存向量，没有重新运行其数值计算。[V]。

未截断目标是整数端点 X、D 的凸组合；向零截断仍在该整数区间内，故 |X'|≤2^64。finish 的最终 guard 恰好检查幅值高 limb=0，或高 limb=1 且低两个 limb 为零。因此有效输入下 code 6 不应可达。该结论依赖上述完整算术论证，而非缺少 code 6 向量就视其正确。

输出负数的 low=−low mod 2^64、high=~high+[low=0] mod 2^64 是正确的两字二补码；幅值投影 m2·2^27+floor(m1/32) 恰好等于 floor(|X'|/2^37)，再施加符号即向零投影。完整 16-byte X' 与 8-byte 投影分开保存，不丢失状态低 37 位。[C] finish ops 113–135，write 全块。

## 7. 拒绝路径与不写输出

entry 在任何 load 前验证输入恰好 40、输出恰好 24 bytes；长度不符返回 1。read 完成域判断后才进入 calc，域拒绝码优先顺序为状态 2、drive 3、τ 4、dt 5。calc/finish 的内部防御返回 6。[G] L129–150、L170–174、L208–224；[C] 相应分支。

唯一 store 位于 write 的 ops 1、3、5，偏移依次为 0、8、16；只有最终 range guard 成功才可进入。reject 无任何操作，直接返回状态。五次输入 load 的最后完整范围止于 40；三次输出 store 的最后范围止于 24，均受入口已验证长度约束。故所有显式拒绝路径均保留原输出；有效路径中的 checked 算术又由上文排除了中途溢出。

这是声明的同步 borrowed-buffer 合同内的结论。该合同为每次调用构造互不别名的独立 live allocation，并要求观测所有输入/输出完整字节；u64 BE store 检查整个 8-byte 范围后才写。[B] 内嵌正文 L47–70；[L] 的 buffer.load.u64.be、buffer.store.u64.be。这里没有声称操作系统故障下的跨 store 事务原子性。

## 8. Golden、来源和有限覆盖

直接参考为 trunc0((τX+dt·dF)/(τ+dt))，使用 Python 任意精度整数；不复用候选的 signed difference、limb 乘法、102 轮除法或 remainder correction。生成器对带原期望值的历史行还声明了逐项 equality 断言。[G] L236–277。

| 现存 golden 来源 | 行数 | 解释 |
|---|---:|---|
| rust_oracle | 52 | 读取原 Rust oracle 固定元组的记录 |
| reference_vectors | 384 | 从记录为 3822 行的原 reference vector 文件按固定索引抽样 |
| extra_dt_u64_max | 42 | 7 个状态 × 3 个 drive × 2 个 τ，dt=U |
| 两个显式 signed correction | 2 | 正 base/负余数与负 base/正余数 |
| 长度拒绝 | 6 | 输入长度 0/39/41，输出长度 0/23/25 |
| 域拒绝 | 7 | 状态上下越界、drive 上下越界、τ=0/T+1、dt=0 |
| seeded_direct_integer_oracle | 19 | 生成器固定种子的补充行 |
| **总计** | **512** | **499 个返回 0，13 个返回 1–5** |

[V] 的 sources、original_reference_rows、rows；[G] L279–314。这里 3822 是所读 golden 声明的原 vector 行数，不应拿其他数值资格任务的总 check 数代换。

本轮只读核对了所有现存 numeric_decimal 与 input_hex/output_hex 的编码一致性；所有拒绝行的保存输出均为原始 A5 字节（零长度仍为空）。检查没有运行候选算法或新增 oracle 实验。source_manifest 的四个 batch 各 128 个全局索引，合并恰好覆盖 0–511，无重复遗漏；这不证明 Kepler 已执行四批。[M]；[G] L330–345。

golden 保存的来源 SHA 为：

- 原 Rust oracle：81c19b44083d5d54afce723af18beb3d212d42fd6bac57aa774984001f4a5ed2。
- 原 reference_vectors.json.gz：54cccfca109128fae456d297c4a4385900f7612b64743bbf51727c618410c9c2。
- 解压后的参考内容：be37062b11c07e7fc130ec820e7043a79ce39a523fef6555063056e39e14834c。

这些是 [V] 中实际读到的来源记录；本轮未重复读取或执行这些外部来源。候选和 golden 位于同一生成器，故“独立”仅指参考计算路径不同，不能扩大为独立人员/独立工具链认证、不可回写登记或已签发的执行证据。golden 也没有穷举所有无效字节串、组合拒绝优先级或整个有效域；全域结论仍依赖源级论证和适用的正式证明，不依赖有限例子数量。

公开时钟若 1≤previous<now≤U，则 dt≤U−1。42 个 dt=U 行仅说明希望检验 helper 的更宽算术域，不证明这些行能由公开 checkpoint/clock API 发出。[N] L22；[G] L284–287。

## 9. HIA 证据层级和仍开放的门

当前 source_manifest 明确 native_execution_claimed=false。[M]。本轮未读取 Kepler 的后续 admission/verification/emission/evaluation 结果，不赋予通过计数。

生成器所定义 objective 要求 core_admission、behavior_equivalence、encoding_check、lowering_refinement。[G] L324–326。所读服务 manifest 将独立 supplied-ELF refinement 限在声明的无借用/foreign entry、无一般循环的标量 profile；本候选有 readbuf/mutbuf 和 divide 回边，超出该证明域。[P] 的 selected_capabilities/proof/validation/declaration/independent_native_refinement/proof_scope；[B] 内嵌正文 L108–116。

因此，即便后续全部有限 native 向量相符，也只能记录该被冻结输入集、Core/对象/最终 ELF 与执行合同下的有限行为证据。Core admission、同一 Core 的 reflexivity、编码重导出、有限执行相符、本报告的源级数学论证，均不能互相代换为全域 lowering refinement。按生成器声明的必需 claim，现有合同的完整 evaluation/adoption 门仍须保持未关闭；此处不提出任何降门建议。[B]；[E] 的 canonical_lowering 与 emitted_native scope。

## 10. 数值界及 §4.2.1 条件性桥梁

### 10.1 对 NUMERICS.md 的一致性检查

在相同初态、相同输入和时间序列下，HIA 候选的目标与 [N] 中 V2 整数递推一致。令 e_n=X_n/F−y_n，y 为未量化隐式欧拉参考，则

\[
e_n=a_ne_{n-1}+\eta_n,\quad
0<a_n=\frac{\tau_n}{\tau_n+dt_n}\le\frac{T}{T+1},\quad
|\eta_n|<1/F.
\]

由 e_0=0，任意变化 drive、1≤τ_n≤T、dt_n≥1 下，有限时刻内部误差小于 (T+1)/F；全时间上确界不超过该数。只读输出投影另引入小于 1 个 Q24 LSB，合计小于 1+(T+1)/F<1.629 Q24 LSB。τ 可变不破坏这个数学归纳，但不改变生产配置身份拒绝在原 lineage 上改 τ 的规则。[N] L61–101。

局部截断误差是每步 <1/F，投影误差是每次读出 <1；只有前者进入状态误差递推。该界比较的只是同输入未量化隐式欧拉，不含 ODE 离散化、输入编码、参数或闭环分叉误差。τ=T、dt=1、d=1 时 F 与 F−T 都是不动点，投影分别为 1 与 0；无严格收缩或唯一吸引子的结论依然保留。[N] L103–113。

### 10.2 ARCHITECTURE_AND_RSI.md §4.2.1：无数学错误

所读 [A] L122–143 的公式和推理正确。需按其条件性陈述理解“统一误差”：在同一有限可行动作集合上，对每个动作 a 和相关状态域中的 z，有 |\widehat Q(z,a)−Q(z,a)|≤δ；Q(·,a) 共享 L≥0 的无穷范数 Lipschitz 界，且 s、\widehat s 均在该域。于是

\[
|\widehat Q(\widehat s,a)-Q(s,a)|
\le\delta+L\|\widehat s-s\|_\infty\le E.
\]

实现选择真正的 argmax \widehat a 时，若其相对每个其他动作的实现 gap >2E，真实分数差也严格为正，故同一动作是唯一真实最优。若未能证明该 gap，取任一真实最优动作 a*，有

\[
Q(s,a^*)-Q(s,\widehat a)
\le E+
[\widehat Q(\widehat s,a^*)-\widehat Q(\widehat s,\widehat a)]
+E\le2E.
\]

该 regret 界事实上对所有 gap 都成立；文稿在分离条件不明时使用它是正确的。等号 gap=2E 只给非严格比较，不能宣称唯一动作保持。近似 argmax、不同可行动作集合或未受控的 NaN/评分路径不满足上述精确选择前提；这只是定理适用范围，不是要求新增可选工程扩展。

将 Temporal 投影界代入 ε，前提是 Q 所用状态的全部误差已被 ε 覆盖，其他状态坐标相同或另有误差界；Q24 物理尺度需乘 2^-24。δ 必须覆盖相关动作与状态域上的完整评分实现误差；单一根残差既不是自动的完整 δ，也不能未经敏感度/残差到解及分数误差的转换就替代它。[A] L120、L141。

逐步归纳同样成立：初态相同、共同外部创新，且相同动作历史确定相同的后续 drive/τ/时间输入时，先前动作一致保证下一步可用同输入 trace 界；当步 gap 门再保证动作一致。必须在首个无法证明分离的时刻停止延伸该论证。若输入还独立依赖各自量化状态，或创新未耦合，则“同动作”不足以保证同输入。该结论不是累计回报 regret、长期策略价值、实测闭环性能或 RSI 成功证明。[A] L143。

文稿已经说明当前没有任务级 L、统一 δ 和所有时刻的 gap，且没有据此关闭闭环误差或 RSI 缺口；本轮无需改动该 root 文件。

## 11. 合同身份与后续变更边界

下列是本报告主要使用的合同包装文件 SHA；其 result.content 的实际 UTF-8 SHA 也与包装中 artifact.sha256 一致。这里的内容身份检查不等于新取得服务执行/证明证据。

| 合同 | 包装文件 SHA-256 |
|---|---|
| [buffer_lifecycle_guide_body.json][B] | 5aba2d9e8269044098c519f003c2d00b6b4c3e3236fd15acc6d75a9eea8a64dc |
| [language_read.json][L] | c839f236552e8aa002bc007f4531c849b0ed1b105e036e8a7a92b38f43a96193 |
| [manifest_read.json][P] | fe8da134c41e33ee4d68c08fd6dd53d10c00428dbdd957bb302ac91917d19e42 |
| [core_language.json][CL] | 8c73956cc43db9221d59f0193d5543d8c3c802e736dc0f4c3afd2b544579a653 |
| [profile_target.json][PT] | b4189af9801f4a1f869f997139e0e0c0a8332f124dea3ae2035992b4958d372a |
| [profile_artifact.json][PA] | e41c0671f9776ca10a46505218ed5b099df963fd3c006e62f3662a3b77e2610b |
| [verification_examples_body.json][E] | 81001b5fc3642bc9d024e86ad46cf3762eace82ca016a72d6bfd2ff4c1a0912b |

本审阅只绑定第 2 节的 generator/Core/golden/manifest/数学文稿和上述合同快照。Kepler 若调整生成器、Core、字节 ABI、向量来源或合同，需按最终 diff 和 SHA 重新复核受影响结论；新增执行日志可另绑定实际工件，不应追溯改变本报告“未运行/未观察执行结果”的事实。仅有移动分支名、相同文件名或旧测试计数都不足以继承此审阅。

[G]: ../temporal_v2/hia/generate.py
[C]: ../temporal_v2/hia/candidate.core.json
[V]: ../temporal_v2/hia/golden.json
[M]: ../temporal_v2/hia/source_manifest.json
[N]: ../temporal_v2/NUMERICS.md
[A]: ../ARCHITECTURE_AND_RSI.md
[B]: ../temporal_v2/hia/contracts/buffer_lifecycle_guide_body.json
[L]: ../temporal_v2/hia/contracts/language_read.json
[P]: ../temporal_v2/hia/contracts/manifest_read.json
[CL]: ../temporal_v2/hia/contracts/core_language.json
[PT]: ../temporal_v2/hia/contracts/profile_target.json
[PA]: ../temporal_v2/hia/contracts/profile_artifact.json
[E]: ../temporal_v2/hia/contracts/verification_examples_body.json
