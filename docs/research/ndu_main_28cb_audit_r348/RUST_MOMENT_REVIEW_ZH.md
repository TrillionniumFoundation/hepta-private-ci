# main 28cb5519 的有限／随机 NDU：独立源码与保存结果审阅

## 结论及审阅对象

本次在固定 main `28cb55193e2fb9373c293635dd464d9910f3790b` 上，审阅相对 `a809850338fd53a8474991415adb501df5b9981e` 的 563 个路径：`rust_moment_ndu/finite_horizon_ndu_v1` 203 件、`stochastic_finite_ndu_v1` 351 件，以及 `hepta-bellman-operator` 的 9 件 Rust。全部路径的 Git blob、字节数与 SHA256 已逐件接合；共 2,316,254 字节，398 个不同内容对象。逐路径范围、实际阅读方式和限制见 `SEMANTIC_COVERAGE_LEDGER.json`，不能把字节核验等同于每份证据的独立数学证明。

结论是：**这组新增代码确实实现并实际运行了一个有界、给定精确有限模型的 NDU 规划器；其保存资格支持该限定接口，尚不能直接作为真实四模态 controller 的完整接合。** 在所读生产算式、精确 ticks 准入、最优值与已选完整策略的分别包围中，没有找到确定的数学或实现反例。实际正常门与保存的有效／拒绝菜单有完整接合。真正未闭合的是公共信息与模型来源准入、同 episode 费用与失败进度、真实 clock／随机费用、提前 STOP、真实生成器动作和共享参数可实现性。

这不是要求重写已通过的数值核。最小下一步应是一个受现有 owner/account 约束的真实模型适配层，在明确支持的固定时步、共同费用率、有限公共状态子集上先接入；其余语义不得靠填入均值、私有 state label 或把 WAIT 当 STOP 来省略。

本次没有候选导入、Rust 编译、测试重跑、原生调用、模型、优化求解、H 调用或普通 Git ref 写入。执行过的本地程序仅解析已经保存的 JSON/TSV、比较原字节、做有理数表内算术及精确文本 patch 接合，没有重新计算非线性参考根、exp/log/sqrt 或策略值。

## 一、可独立确认的真实结果

| 范围 | 确定性 finite | 随机 stochastic |
|---|---:|---:|
| 完整 crate 正常测试 | 105 PASS，0 skip | 110 PASS，0 skip，包含前述 105 项 |
| 本次增加的 Rust tests | 6 | 5 |
| 独立原生有效案例 | 20 | 26 |
| 独立原生拒绝案例 | 12 | 22 |
| 已保存 Fraction 策略行 | 264 | 36 |
| 已保存 Decimal 策略行 | 256 | 139 |
| 有效案例累计 work | 201,896 | 148,980 |
| 单案例 work 范围 | 7,846–10,673 | 14–6,953 |
| 所保存资格程序耗时 | 4.058883167999738 s | 4.021535874999245 s |
| 原生 ELF 大小 | 23,645,016 B | 23,738,064 B |

这些是原保存结果，不是本次新执行。两组共 46 个有效、34 个拒绝调用和 695 行独立策略表；不能把共享的 105 个正常测试再计成额外不同测试，也不能把 695 行参考表称为 695 次原生运行。

确定性 ELF 的 SHA256 为 `ca7ae31b490aa7e9cde54610768b0a061e97208f978778df01f3949c871e5321`；随机 ELF 为 `16c438c52bee83a2459d6a69160c3bb1ee5e16b1080e5aafa8ef8f60e558aab2`。二进制本体不在这 563 件 Git 资料内，原件保留于 ROG；本次只接受各原回执对同一 ELF 的身份接合，没有重新读取或执行它们。

确定性实际的 127 个冻结源输入、随机实际的 148 个冻结源输入，分别与各 TEST、FIX、BUILD、科学阶段的首末字节 pin 完全相同。固定 head 的源闭包共 149 个不同查询结果，全部原字节接合。确定性编译时 `lib.rs` 是 14,553 B 的历史对象 `7504e7493b36e373710717a21ab5e1fef8c4148d`；当前随机版是 14,835 B，不能拿后者倒填确定性编译身份。该历史 blob 在本地 Git 中缺失一次；通过只移除当前 lib 中精确五条 stochastic 注册，恢复结果完整 Git SHA1 和 SHA256 均匹配历史冻结值，过程和最初 missing 事实已保留。

17 个源变换、52 个 hunks 已独立正反逐行重放：两组 FORMAT、两组 lib INTEGRATION、finite→stochastic 三生产文件、V1→V2 测试修订和 build runner 两文件派生。历史首次 FORMAT 因遍历归档 `.rs` 失败的回执仍在；后继将 13 件历史源封入 ZIP，原生产数学源码没有借此更换。移除 `pretty_assertions` 导入是因原 Cargo 无该 dev dependency；没有修改依赖锁。

随机 build 的原 H 为 `1a2c2e35a35-49c7-18890`，科学 H 为 `1a2c2efa340-49c7-18a0d`。原 START/STATUS 同身份、`reused=false`、`automatic_retry=false`、H0、完整耐久且已同步输出均已核。解析使用 Python 任意精度整数保留 fingerprint。确定性资料保留完整 child 日志与阶段回执，但没有在本审范围发现同等完整的 MCP 原 START/READ 分页链；不合成该范围。随机正常门日志中实际 Cargo 下载网络重试仍在，H 的 `automatic_retry=false` 不等于所有内部依赖下载从未重试。

### 保存结果的独立检查如何进行

本审阅器逐件核原 `RUN.json` 与 `NATIVE_SEAL.json`、每个 INPUT/STDOUT/STDERR pin、所有 TSV framing/标号/下一层边/计数、输出的完整输入摘要与 profile words、DENY_ALL、根／状态／动作区间和 first-max-lower 选择。拒绝调用均是实际非零返回、无 timeout、stdout 为零且 stderr 原错误保留。

对每个已保存 `REFERENCES.json`，只枚举已给动作的索引元组，不重新求值；独立核全部策略表的形状、逐状态最大值、原生所选完整策略对应行，以及每个表值对已有 root row 的接合。Fraction 行的线性残差、随机 law 的均值和方差用精确有理数核；Decimal 行只核已保存数值和原 `1e-75` allowance。全部最优、所选策略、动作根与 native 区间逐项接合。

这保留了一个必须说明的层次：Decimal100／280 或 320 次二分是已保存的高精度交叉检查，不因为本次比对就升级为其所有超越运算的外向误差证明。原生区间正确性来自单独的 scalar enclosure 算法及其 IEEE 条件，而不是以高精度近似替代证明。

原保存数据审阅第一段完成 9,583 个检查后，审阅器把随机 seal 的 `independent_references_opened` 误当作有限 seal 的 `references_opened`，触发 KeyError。原结果和源码未覆盖；最小修正后仅继续随机保存结果，完成 4,303 个检查。另 6,038 个静态 patch 检查通过。合计 19,924 条保存的通过检查记录；这是细粒度记录条数，不声称它们都是互不重复的命题。一次审阅器 schema 错误不算候选错误，不涉及任何目标重跑。

### 不能隐去的有限精度负结果

确定性 `near_tie_1`、`near_tie_3` 的已选完整策略真实差距严格为正，分别是原保存有理数

\[
\frac{2535301200456458802993406410752}{730750818665451702490757660178213618792745926657},\quad
\frac{7605903601369376408980219232256}{730750818665452189268588147818519966308890574875}.
\]

二者都在各自公开 gap 上界内。它们说明 first-max-lower 是一个有已报告损失界的部署策略选择，不是所有输入上的精确 argmax。两个正差距没有被阈值过滤或算作零。随机菜单全部保存参考差距为零，但这不推广为所有允许图精确选择最优。

随机 β=0／β>0 风险反转原区间严格分离；共同样本的正相关、独立、负相关案例也严格有序。扩大所有 counts、拆同后继 count、倒序和追加合法零 count 的已保存参考值一致到原 allowance。它们支持联合 count law 被保留，不代表已识别真实文本、图像、音频、视频的 joint law。

## 二、数学与实现的实际接合

两个公开入口分别为 `solve_finite_moment_ndu_tsv_controlled_v1` 和 `solve_stochastic_finite_ndu_tsv_controlled_v1`。真实返回的是声明模型的 plan，含输入摘要、四个 caller BIND digests、六个 profile words、选择、最优值区间、所选完整策略区间、动作区间、根 gap 和 completed_operations；返回 authority 恒为 DENY_ALL。这些公开字段不是非伪造 capability。

对于固定正整数总 count 的 law，\(p_i=c_i/\sum c_i\)，原核是

\[
H(v)=(1+\Delta\rho)v+\Delta\lambda\log\cosh v,
\quad F(Y)=E Y-\beta\Delta\left(\sqrt{1+\operatorname{Var}(Y)/\Delta}-1\right),
\quad B_a(Y)=H^{-1}(F(Y)-\Delta c_a).
\]

费用输入是非负整数 ticks 所表示的 **费用率** \(c_a=\mathrm{ticks}/10^{10}\)，在核中仅乘一次 Δ。每个 action 的这一项是共同确定费用率；随机 outcome 不是自动具有独立完成费。profile 实数字段是其 binary64 words 的精确 dyadic 值，ticks/counts 则是精确有理数。把输入 `.1` 的十进制名义值与实际 binary64 视为同一个实数会改变边界口径，源码没有这样做。

当 \(Y_i\in[-M,0]\)、\(\beta M\le1\) 时

\[
\partial_i F=p_i\left(1-\frac{\beta(Y_i-EY)}{\sqrt{1+\operatorname{Var}(Y)/\Delta}}\right)\ge0,
\qquad\sum_i\partial_iF=1.
\]

而 \(H'\ge1+\Delta(\rho-\lambda)>1\)。独立 V2 profile 用 exact dyadic 乘积检查 \(\beta M\le1\)，以外向算术给不变域和逆导数上界；没有仅信任舍入后的 beta×bound 或点解器 libm。新 wrapper 只接受 \(M\le4\)，继续使用原固定 profile。

对于给定盒端点的 action，分别调用原 point solver 和独立 scalar enclosure，最终只取下端调用的 lower、上端调用的 upper。单调性保证真实 action 值在其中。最优值逐端 max 后，必须再使用该固定已选策略的后继区间独立传播；两份代码确实分别保存 optimal/policy，而非拿“最佳后续动作区间”冒充实际策略的整条值。

归纳得到根的

\[
0\le V^*-V^\pi\le\min\{M,\operatorname{nextUp}(U^*-L^\pi)\}.
\]

截断到 M 合法，因为两真实值都在同一区间 \([-M,0]\)。本证明是有限层归纳，不需要借无限时域误差除以 \(1-\kappa\)，也不产生神经参数目标的全局凹性。

精确 ticks 准入先比较 \(k/S\le b\)，再对一次 binary64 除法相邻外扩并与已证域求交；小于最小非零 tick 的 subnormal bound、u128 左侧溢出、正终端和负零终端都有明确拒绝语义。count=0 虽无数学概率贡献，仍验证其后继存在且只前进一步；相同后继重复出现合法。输入完整原字节摘要保留顺序，不把 law 倒序等价误称原字节相同。

scalar enclosure 的 cosh32 正项尾、log256 atanh 尾、平方根和 nextUp/nextDown 的条件已逐式阅读。它与 point solver 的 expm1/exp/log1p proposal 分开；点失败则整个入口失败。此独立审阅继续采用源码声明的普通 IEEE binary64、渐进下溢、Rust sqrt/nextUp/nextDown 和无 fast-math 条件，不把有限样本自动扩大为任意 MXCSR 或编译器模式的资格。

## 三、实际容量、计费单位和计数上界

本节从两个输入解析器、probe、原 scalar 循环及冻结请求逐项推得；它是源码容量界，不是新压力测试。[S1–S5、S8]

| 边界 | 两个入口的共同限制 | 随机版另有的限制 |
|---|---|---|
| 输入 | 非空、最多 2 MiB、ASCII、LF 结尾、无 CR／空格；每行最多 512 B | 每个 outcome 的 ordinal、action 顺序、总行数精确匹配 |
| 图 | 1–40 层、1–4096 状态、每层最多 128、每状态最多 16 actions；每层非空 | actions 总数最多 4096、outcomes 总数最多 16384 |
| law | 确定性每 action 单一下一状态 | 每 action 1–128 个 outcome、总 count 正且至多 10⁹，单 count 可为零 |
| 时间／终端 | 全图一个 Δ；所有边只进入下一层；只在最后一层有终端 | 同左，随机性是下一状态，不包含 branch-specific 时长或费用字段 |
| 数值 | terminal／fee ticks 不超过 4×10¹⁰；S=10¹⁰；bound≤4 | fee 还须满足 profile.reward_bound 的精确 dyadic 准入 |
| 单次 probe | 30 s cooperative deadline、10,000,000 logical operations、输出最多 8 MiB | 同左 |
| 原资格外帽 | 每个 native child 45 s；整组 qualifier 120 s、单 CPU affinity、512 MiB 地址空间 | 同左；外层 science H 与 wrapper 的独立帽见原请求，不能合并为 120 s |

normal TEST／FIX 子进程分别是 300 s，构建 probe 为 240 s；build 进程 affinity 最多 3、地址空间 16 GiB。它们不是 scientific child 的单 CPU／512 MiB 帽，也不是本审阅过程新增的资源使用。[S8]

### logical operations 的静态上界

令 N 为状态数、T 为终端数、A 为随机 action 数、O 为 outcome 总数。一次 k-atom scalar endpoint 至多计

\[
k+(2k+129)+(3k+290)=6k+419
\]

个单位：依次是构造 atoms、point solver（128 次二分上界加最后 checkpoint）、独立 enclosure（三遍 law、32 项 cosh、256 项 log 加首尾 checkpoint）。一份 action interval 计算两个端点；最优图与所选完整策略分别传播。所选 outcomes/actions 是全部 outcomes/actions 的子集，因此所有 backup 至多 `24 O+1676 A`。解析、图校验、状态／action 外循环、入口和最终 checkpoint 至多 `2 O+3 A+3 N+T+6`。随机版总计

\[
W\le26O+1679A+3N+T+6\le7,319,558.
\]

最后一步使用源码 caps、T≤N。该界低于固定 probe 的 10M operations，**并不保证所有最大图在 30 s 或 512 MiB 内成功**。字符串解析、SHA、分配、libm 和 I/O 不是机器指令逐条收费；deadline 到时仍必须正常失败。[S1、S3–S5]

确定性单 atom endpoint 至多 424，故完整 backup 至多 848。若 E 为所有确定边数、D 为决策状态数，则

\[
W\le848(E+D)+3E+3N+T+6.
\]

语法容量允许 E≤16384、N≤4096，因此“语法合法”不等于“一定在固定 10M work 内完成”。现有理论列出的 5584 边、2187 状态、37 层容量构造在这一逻辑计数界下可容纳；原实际菜单却只有至多 7 个状态，并没有执行该最大规划图。不得用 4 秒左右的小菜单耗时推断真实四模态大图延迟。[S2、S6]

### 单入口共享计数不等于全 episode 计数

生产函数确实把一个 `&mut completed` 贯穿 parse、validation、每个 point／enclosure 和末尾 checkpoint；没有在每 action 偷开计数。可是两公开入口每次都从 `let mut completed=0` 开始。`WorkControlV1` 维护 deadline／cancel／max_operations，调用者传入 completed 供 checkpoint 比较，并不持有累计 spent。复用或 clone 同一 WorkControl 不会把两个入口的各自 work 自动相加。返回 Err 也没有携带已完成的计数或部分 plan。[S1、S2、S5]

因此连续 planning、forecast、重新选动作接到现有 episode 时，必须通过原 private owner/account 统一预费、deadline、失败 poison 和执行次数；不能把多个各自 10M 的调用声称为同一个总 10M episode。这是新的生产适配条件，不否定当前“单次受界入口”的已有声明。

## 四、失败分支与证据保留

### 已经实际覆盖的拒绝

确定性 12 例分别覆盖：缺 LF、CRLF、多余空记录、非规范整数、声明 edge 数不符、自环、跳层、NaN profile、每状态 actions=17、正终端、低于 −4 的 ticks、以及精确 fee 超界。随机 22 例进一步覆盖：action／outcome 总帽、count 的 u32 溢出与总 count 超界、空 law／129 atoms、零总 count、重复 ordinal、非法零概率后继、终端负零、错误版本等。所有原 stderr 与 return code 都保留；实际拒绝均非 timeout 且没有发布 stdout plan。[S7、S9]

这组实际案例没有穷尽文件系统故障、取消、allocator failure、进程被终止、cleanup 双故障或全部 profile 极限。当前计划返回字段为公开数据，没有 caught-unwind progress API；Err 上“不返回部分策略”的行为明确，但它不提供已经扣费／完成工作的持久诊断。

### runner 中的具体保留缺口

`RUN_STAGE.py` 的正常路径先写原 stdout/stderr 文件，启动新 process group，退出或 timeout 后 kill/wait 并只检查自己的 group，确认无 live descendant 后才读产物。所保存成功回执的这一链已接合，不能把它说成从未做过进程清理。[S8]

仍有两项源码上可定位的失败保留缺口：

1. `finally` 中 kill、第二次 wait、cgroup 读、assert、日志 close 或之后的 identity 读若抛异常，可能覆盖最初异常并跳过最终 receipt。`child_limits` 只有一次 `os.write`，没有完整写入循环，且裸 close 可覆盖已有 write error。没有以 primary／late-errors 两槽分别持久保存这些路径。
2. `SCIENCE_PIPELINE.py` 的外层 `subprocess.run(..., capture_output=True, timeout=165)` 仅在正常返回后落 wrapper stdout/stderr。若它抛 TimeoutExpired，异常携带的已收集字节没有在 catch 中另行封存；内层 raw 日志可能已在，但不能据此承诺外层双流完整。其 `persist()`／异常文本写入也可能再次失败。

这些不是本轮实际 H0 的失败，也不是重新执行的理由。它们是若要把该 runner 继续用于真实 controller 时应做的最小独立 successor：记录首次异常，逐项 cleanup 后保留 late-errors，已开始调用及原日志先落盘，失败后拒绝依赖后继。新故障回归应使用 mock 或明确的新私有门，不覆盖这些原件。[S8]

## 五、真实四模态 controller 尚未闭合的接口

### 5.1 公共信息必须约束图节点与策略

四个 BIND digests 仅被解析并原样返回；本次有合法全零 BIND fixture。它们不证明 encoder、生成器、public history、真实后验或费用回执。输入节点 ID 也不会自动变成用户当时已经知道的信息。Bellman 在每个声明状态独立选 action，隐含该状态可被合法观察且可据之行动。[S1、S2、S10]

一个纸面反例足够说明缺项。两个等概率世界拥有同一公共历史，分别只有 A 或 B 能给终值 0，另一动作给 −1。取 λ=β=c=0、Δρ=1，在一条公共转移后才决策、随后终止。若把隐藏世界拆成两个可选择节点，图会在每个节点取对的 action，根值 0；合法公共控制器必须在两世界使用同一 action，其期望终值 −1/2，两次 H⁻¹ 各除以 2，根值 −1/8。数值核对输入图正确，却求解了信息更强的问题。该反例是本审的符号推导，未做模型或参考运行。

适配层至少须绑定同一公共信息下的可行菜单、joint next-state／reward law，以及终端 assessment。若合并状态，则对所有合法 action，完整后继公共状态、效用、费用和 clock 的条件联合核必须相同；仅标签相同、平均输出相同或状态 embedding 相似都不充分。

### 5.2 完整联合 law 与共享参数可实现性

随机核使用同一 atom 上的整体 Y 求 variance，没有丢掉 cross-modal covariance。但真实四模态联合事件怎样产生这个 Y、counts 是否来自同源样本、预测 law 与环境 law 的误差，均在入口之外。不能把四个边缘 law 独立笛卡尔乘积当作原联合 law，也不能把各模态单独 variance 相加代替整体 variance。[S1、S3、S7]

每状态独立 action 的最优策略类还可能大于同一个共享 θ 能实现的 controller 类。某两个不同公共状态若共享策略结构被迫使用同一 action，同样会出现逐状态最优不可同时实现。当前 plan 可用作该更宽策略类的规划值与上界基准；若要声明实际 actor 最优，需另证共享参数类的可实现性或限制规划菜单。现入口没有参数 tape／VJP，因此也没有隐式提供 encoder 全参数梯度。[S1、S2、S10]

### 5.3 时钟、随机完成费用、STOP 与预算状态

全图共享一个 Δ、每 action 一个共同确定费用率；每条边都前进一层。该设计可直接表达固定时步、合法公开有限状态和共同费用的子问题。outcome 记录本身没有各自的时长／完成费字段；随机时长不能直接填成共同 Δ，共同费用槽也不能冒充随机完成费。如果终端 Y 已经按原目标、原位置包含净费用，且这种表示保持完整联合 law，则可保留该 Y，但不得再次扣费。其他情形若通过公共状态展开表达，必须证明展开保留原公开信息、费用一次扣除的位置和真实时钟；额外边不是免费的结构符号。[S1–S4]

提前 STOP 尤其不能用 WAIT 填满最后一层。仍取 Δρ=1、λ=β=c=0，同一个 −1 assessment 经一次额外 backup 变成 −1/2。故“现在以 −1 停止”和“再等一 tick 才以 −1 结束”不同。当前只允许最后一层 terminal；生产 STOP 应使用明确边界语义或新已证明的接口，不能靠零 fee padding 偷换。

真实 budget、paid cost、elapsed clock、生成状态及必要 belief 应进入 admitted state。小型 `budget_feedback` 案例演示了已经声明的预算状态如何改变菜单，不负责验证实际 spend、异步 completion 或多请求共享资源。固定 forecast 上的计划也不能反过来给原生成器省掉已经支付的 activation 成本。

### 5.4 authority、caller 和 native 范围

本审对固定 head 的两个公开 solve 标识做只读 Git caller 搜索，结果仅为声明、exports、tests 和 example probes；没有找到其他直接使用这两个标识的 Rust production caller。完整原搜索结果已保留。这不证明不存在别名、反射、外部进程调用或今后的接线。[S10]

plan 的 DENY_ALL 必须由上层继续尊重；公开可构造字段不是采用权限。最小真实 caller 应拿实际冻结 law／profile／source／public state／legal action／cost receipt，统一 episode 预费，再一次调用规划器，最后将得到的 policy 映射到同一合法 action port。不能直接将 TSV digest 或 fixture 名称视为真实模型来源证明。

历史 routing 原件还记录了一个实际部署限制：固定随机 ELF 为 23,738,064 B，而当时被读取的 Colab private profile 单文件帽为 4 MiB、全部文件帽为 8 MiB，所以原流程没有为这个 ELF 派 Colab plan；这不是 provider 拒绝。保存的 Kaggle evaluate 为当时三个账号均 HTTP_ERROR／not ready，不能冒认当前状态。原字节没有为绕过 profile 而 strip、分片或编码成源码，本次也没有重新探测云资源。[S8]

这里的 native 是普通 Rust→目标机器 ELF 的有界资格，不能改称 HIA issued profile 的 canonical machine refinement。也不能借本项目别处的 FP64 HIA leaf、P160 实数包围或 uniform μ 来填这两个新 Rust 图的未验证部分。该菜单没有记录一份独立的 MXCSR／完整动态库闭包资格；数学保证仍带前述 IEEE 与固定源码的条件。[S5、S8]

## 六、最小可执行的后续接入范围

建议先做一个独立 SOURCE_ONLY adapter，而不更改这九件已资格的核心源码：

1. **入口准入**：固定 source/profile、公认的公共 state 或 belief、合法 actions、完整有序 joint count law、终端 assessor 和真实费用／时钟；保留原 2 MiB／capacity 门。证明所有被策略区分的 state 确实可观察。
2. **共享 owner**：按已证明的原算法上界或明确资源报价，在同一 private EpisodeCounter 预费；同 deadline／cancel 贯穿，失败／unwind 拒绝 owner，保存首次错误与已付 prefix。不能把每次入口的 completed=0 当总账户归零。
3. **先接支持子模型**：共同固定 Δ、共同 action rate、最终层 STOP，真实 rollout 确认其条件。异步时长／random Done fee／提前 STOP 是独立下一增量，先给守恒映射再实现。
4. **一次调用与回收**：记录 exact input、完整 stdout/stderr、non-test ELF 及源身份、原 request 和原失败；返回 plan 仍 DENY_ALL，不自动发布或驱动外部生成器。生产动作另由原 owner 的合法 port 承接。
5. **有意义的后继用例**：隐藏标签禁止分支、完整 joint law 相关性、费用位置／真实 clock、提前 STOP 拒绝、同账户跨两次调用、首错与已扣费保留、near-tie 正 gap。新测试针对新接线风险，不把重跑全部旧菜单当额外科学证据。

这一路线可以复用已经通过的数值核与明确 caps；也清楚说明了目前为何还不足以宣称真实四模态 controller、端到端训练或全局反馈最优。没有从本次 scope 发现需要先改 point／enclosure 算式的确定 defect。

## 七、逐路径覆盖与可复核原件

`SEMANTIC_COVERAGE_LEDGER.json` 对全部 563 件逐路径记录原 Git SHA1／mode、SHA256／bytes、分类、读取方式、具体检查 ID 和没有覆盖的事项。全文阅读覆盖九件 Rust、十三件 Python、八件理论／合同 Markdown，以及七件 parent 接口；FORMAT／DERIVATION 等变换用完整正反 patch 接合。有效 INPUT／STDOUT、策略参考、拒绝原件、阶段及 H metadata 使用各自的保存数据检查，不把另一个审阅报告的 passed 布尔当独立通过证明。

历史与纯 metadata 行明确标为保存声明／身份接合；这类行不会因为包内包含就自动成为完整 runtime 证明。三次审阅结果中的完整检查列表、一次 schema 误读、修正源码与差分全部保留。该 ledger 使“563 路径完整覆盖”可逐项核对，同时避免把所有项笼统写成全文数学审阅。

### 固定原始来源索引

以下 `[S#]` 均指固定 head／本地原件，不依赖实时网页或滚动分支。完整 path 和 pins 在 `SOURCE_REFERENCES.json` 与逐路径 ledger。原文件并未改写。

| 标识 | 固定来源 | 本文用途 |
|---|---|---|
| S1 | stochastic_finite_ndu.rs／input.rs／tests.rs 与 stochastic probe | count law、全图递推、计数、严格拒绝、输出合同 |
| S2 | finite_moment_ndu.rs／input.rs／tests.rs 与 finite probe | 确定图、ticks、近似选择、相同费用／时钟限制 |
| S3 | 原 moment_ndu.rs | point 算式、128 次求根上界、完整 variance |
| S4 | 原 moment_ndu_enclosure.rs／interval.rs／range_v2.rs | 真 residual 包围、cosh/log 尾、精确域准入 |
| S5 | 原 work_control.rs、Cargo.toml、BUILD.bazel、AGENTS.md | deadline／counter、构建边界、真实依赖与约定 |
| S6 | finite 的 THEORY／TSV_CONTRACT／PRE_RUN_PROTOCOL／README | 数学条件、声明容量、原菜单和资格范围 |
| S7 | 两组 qualifier/reference/codec 与所有保存 qualification 原件 | 46／34 案例、695 策略行、正 gap 与 joint-law 案例 |
| S8 | 两组 pipeline/RUN_STAGE/请求/回执/日志／freeze | 真实编译和科学阶段、资源、失败保留范围 |
| S9 | stochastic 的理论／合同／PRE_RUN_PROTOCOL／README | count 模型、菜单、声明限制与失败条件 |
| S10 | 固定 head 的 lib 注册差分与 CALLER_SEARCH.original.json | 公开接口、直接 caller 搜索的确切范围 |
| S11 | FORMAT／INTEGRATION／DERIVATION／REVISION 及历史 ZIP | 未删除的先前失败、源派生与逐字接合 |
| S12 | 本审 SAVED_DATA_AUDIT_RESULT.v1/v2 与 STATIC_PATCH_JOINS_RESULT | 保存数据与 patch 的独立检查原件，不是新目标执行 |

章节一的实际统计和接合来自 S7、S8、S11、S12；章节二的公式与实现对应 S1–S5。纸面反例和逻辑上界是本文的明确推导，不声称为原实验额外结果。任何后继执行均应使用新的完整源／输入／资源与输出保留绑定，原 H 与历史失败不被覆盖。
