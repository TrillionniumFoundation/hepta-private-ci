# Q48 正权聚合与 renewal 计数风险：10d5dcf 固定增量审计

## 1. 截止、结论与实际审阅方式

**固定截止：`10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0`；比较基线：`c2ac0ba882a14cf3fff6d838cba6daa81ebee54b`。不追随之后 main。** 本报告审阅新增 Q48 目录的 6 文件、renewal risk 目录的 18 文件、两份指定数学／独立审阅稿，以及 CPU driver、workflow 和相关固定回执。

结论：Q48 质量、正性、权重扰动及整数累加界成立，保存结果支持 **195/195 项本地检查**；renewal 的外生分段计数风险、倾斜状态和一阶总导数实现与数学式一致，参考精度修订后的保存结果支持 **1550/1550 项本地检查**。未发现这两个限定数值接口中的 P0/P1。发现 **一项 P2：sparse CI 可静默缩减“旧材料未变”的核验集合**，详见 §7；不否定已有完整本地结果，也不等于已观察到新 CI 通过。[Q48 源][q-compiler] [risk 源][r-model] [workflow][workflow] [旧材料 gate][r-frozen]

本次仅用固定 Git blob、JSON、ZIP、SHA-256 及对已有数值的有理数／十进制算术核对；未导入或执行两目录的模型、资格脚本，未运行训练、HIA、Rust、CI 或新科学实验。旧通过数是读取的已有执行，不是本次重跑。唯一新增文件为本报告；没有修改原件、ARCH 或其他报告，没有 push。

## 2. Q48：量化误差计入了什么

### 2.1 固定 F64 输入的精确质量与正性

`compiler.py` 将输入 F64 逐个转换为精确 `Fraction`，固定 151 个严格正权重。令其精确总和为 `S`、归一权重为 `u_i=w_i/S`、`M=2^48`；先取 `floor(Mu_i)`，再按小数余量降序、原索引打破平局，分配剩余整数质量。因而 `sum q_i=M`，且每项与归一权重的偏差小于 `1/M`。再加归一化偏差，得到

\[
\sum_i|q_i/M-w_i|<151/M+|S-1|.
\]

这包含**实际离散权重和质量归一化**的误差，并非只计算理想量化位数。实现重新检查整数权重严格正、总和精确为 M、实际 L1 距离不超过声明界和 `1e-12`。对于会把某个权重变成 0 的其他正输入，它选择拒绝；没有证明任意 151 个正 F64 都能在 Q48 保持严格正。[compiler L26–L49][q-compile] [冻结协议][q-protocol]

本次对保存的 151 个整数及原 F64 表作精确有理数核对，确认：

| 项目 | 固定结果 |
|---|---|
| 输入解析结果 SHA-256 | `51dbefeffef009b093179292f4b20966025ca8ff23e9ccc821912552d5514e1b` |
| 整数质量 | `281474976710656 = 2^48` |
| 最小整数权重 | `7658771`，严格正 |
| 实际 L1 距离 | `9652847409 / 75557863725914323419136 ≈ 1.2775437172252042e-13` |
| 含质量归一化的 L1 界 | `40552326851 / 75557863725914323419136 ≈ 5.367055770409723e-13` |
| Q24 最近舍入负对照 | 2 个原正权重变为 0 |
| 两个旧锚点的实际 F64 漂移 | 最大 `2.3314683517128287e-15` |
| 2002 个固定日期的新旧核差 | 最大 `6.5384980416083316e-15` |

源结果身份、rates 数组完全未改、L1 实测和界的有理数值均与保存结果匹配。48 位的选择来自事先规则 `151*2^-p<1e-12`，本输入额外的质量归一化项也在实际 gate 中核验；不是在执行结果上搜索更有利位数。[结果][q-results] [资格 L18–L48][q-qualify]

### 2.2 全时间权重界不等于完整核误差界

对于**不改变且非负**的衰减率、实数 `t≥0`，`exp(-lambda_i t)≤1` 给出新旧指数和的全时间绝对差不超过上述 L1 距离。这个结论仅针对同一固定指数库的权重变化：原解析目标逼近误差、rates／指数计算／状态推进的量化及浮点误差须分别计入；有限日期上的 F64 测量也不是这些附加误差的全域证明。[README L18–L25][q-kernel-bound]

总质量为 1 保证当前聚合是凸组合；若把指数和解释为卷积核，单位 DC 增益还涉及核的积分，不能仅由系数和等于 1 推出。此编译器没有新增精确 MEM 状态或动力学实现。

### 2.3 signed i128 累加范围与输出舍入

接口要求 `q_i` 为严格正 Python 整数、总和 `2^48`，且 raw Q61 状态为整数、`|X_i|≤2^64`。对任意部分和集合 I，

\[
\left|\sum_{i\in I}q_iX_i\right|
\le2^{64}\sum_{i\in I}q_i\le2^{112}<2^{127}.
\]

因此每个乘积和任意顺序的累加部分和都在 signed i128 范围内，不依赖正负抵消。末次除 `2^48` 使用双符号 ties-to-even，raw 输出仍在 `[-2^64,2^64]`，相对**已编译权重的精确聚合**，物理 Q61 舍入误差至多 `2^-62`。Python 任意精度整数是本次执行参考；这不是 i128/HIA native 的执行回执，也不保证 raw 状态能放入 signed i64。[compiler L52–L70][q-aggregate] [README L27–L38][q-integer-bound]

若比较对象是**相同已存 raw 状态**、但使用原 F64 权重的精确实数聚合，还须加入权重误差。由于 `|X_i/2^61|≤8`，本次可由已核对数据推出

\[
\left|\widehat y-\sum_iw_iX_i/2^{61}\right|
\le8\sum_i|q_i/M-w_i|+2^{-62}
\approx1.0220351906205978\times10^{-12}.
\]

若改用声明的 L1 上界，右端约为 `4.293644833168213e-12`。这是对现有数据的误差预算换算，不是新增测试。状态本身的量化／演化误差尚未包括；随后投影到 Q24 时，最近舍入另加至多半个 Q24 LSB，向零截断另加小于一个 Q24 LSB。不能把仅有的 `2^-62` 或 F64 锚点漂移当作完整输出误差。[Q48 当前投影说明][q-integer-bound]

## 3. renewal：计数风险、导数及外生边界

数学对象是 ready/inactive 两状态的重复 renewal 计数，初始计数为 0。固定恢复率 `rho=0.5`，实现域为 `h,a0∈[0,1]`、每段 `T∈[0,1000]`、共同 `eta∈[0,8]`；hazard 和分段边界为外生确定量。倾斜质量 `v_R=E[exp(eta N)1_R]`、`v_I=E[exp(eta N)1_I]` 的生成元为

\[
A_\eta(h)=\begin{pmatrix}-h&\rho\\he^\eta&-\rho\end{pmatrix}.
\]

跨段的有序矩阵乘积保留计数通过 ready 状态形成的相关性。实现递推 `ell=log(v_R+v_I)` 和 `a_tilt=v_R/(v_R+v_I)`，而不是错误地把各段当作独立计数。源码的有理化 lambda、`expm1/log1p` 和 ready 更新式与数学稿一致；由 `q≥-lambda/D>-1/2`，其归一化分母大于 1/2。[数学稿 L7–L43][r-theory-state] [model L95–L132][r-step]

当 `a0=0,T` 很小时，logMGF 主项为 `h*rho*expm1(eta)*T²/2`，两个一阶闭式项的抵消会丢失它。当前实现按 `T*(rho+h*exp(eta))≤1/8` 选择 18 项非负 uniformization 增量递推，分别计算物理项和倾斜－物理差项，再用 `log1p`；没有把小但非零风险替换为零。`_Jet` 对所实现的公式／有限级数显式传播一阶导数，没有调用生产矩阵指数或有限差分。有限级数截断、浮点舍入以及支路边界仍不同于精确实数解析式；当前有限资格没有证明整个 F64 域的统一误差界。[model L15–L64、L98–L125][r-model] [小时间协议][r-small-time]

| 接口／结论 | 准确范围 |
|---|---|
| `step` Jacobian | 两个输出 `(logMGF, tilted_ready)`，`2×4`，列为 `h,a0,T,eta`；端点按连续单侧延拓解释。 |
| `sequence` Jacobian | 列为 `initial_ready,eta,h[0],T[0],…`；代码传播旧 tilted-ready 对所有既有参数的导数，添加当前段及共同 eta 的直接导数，累积 logMGF 导数。 |
| `risk` | `eta>0` 为 `ell/eta`，`eta=0` 返回物理计数均值。没有独立 risk Jacobian；固定正 eta 的其他参数偏导可除 eta，学习 eta 需商法则，零点右导数需 `Var(N)/2`，当前接口未提供。rho 也不是可学习参数。 |
| 外生与反馈 | 当前是外生分段 law 下期望目标的一阶导数，不是单条采样轨迹梯度。hazard 依赖随机发放历史、参数改变事件 law／分段选择时，这个两变量递推不自动闭合。 |
| 风险与资源 | Jensen 给出 `E[N]≤ell/eta`；确定分段 hazard 可用非齐次 Poisson 提案给出上界 `sum(h_k T_k)*expm1(eta)/eta`，数学稿用总 T 的较宽界亦正确。此界不说明路径上 `N≤T`，计数是否表示能耗／错误／任务损失须另定义。 |

接口边界、风险导数缺口以及反馈限制均已在原稿和 README 中明示。本结果没有提供一般非 entropic NDU、随机读出 B 与计数的联合任务效用、全模型训练或权重直接求解。[model L135–L168][r-sequence] [数学稿 L45–L69][r-theory-scope] [README L16–L18、L110][r-readme]

## 4. 两次失败与改参考是否合法

### 4.1 失败没有被改写为通过

| 原阶段 | 保存事实 | 本次核对 |
|---|---|---|
| 第一次执行 | `qualify()` 返回后 JSON 序列化遇到 `int64`；exit 1，未写出完整结果，数值通过状态不可恢复。 | stderr、归档 qualifier 和 model 摘要与回执匹配。首／次 qualifier 唯一差异是给每项 `passed` 显式套 Python `bool(...)`；不为此次赋予推测的通过数。 |
| 第二次完整执行 | **1546/1550**，四项失败完整保留。三项为 `T=0,a0=0` 的 mpmath 相对误差门失败；一项为长段序列 Jacobian 的缩放误差 `5.328602031982672e-9>2e-9`。 | 失败与最终结果的输入网格、72 组高精度输入、5 序列、全部 check 名称／容差一一相同。 |
| 修订后的完整执行 | **1550/1550**，`oracle_revision=2`。 | 生产 `model.py` 与失败归档逐字节相同；更新的是参考算法及其冻结／来源字段，没有改生产公式或数值门。 |

三个真零参考失败输入为 `[h,a0,T,eta]=[.1,0,0,8]、[1,0,0,1e-5]、[1,0,0,8]`。归档保留相对误差为 1 的失败；不能把参考的微小数值噪声当作真实非零导数。[首次回执与 stderr][r-first] [完整失败结果 L1–L60][r-failed] [修订协议][r-revision]

### 4.2 修订是有独立依据的参考精度修复

零时刻参考改用生成元恒等式 `d_T v=A p`：`ell_T=1^T A p`、`a_tilt,T=(Ap)_R-a0*(1^T A p)`。这实现原协议已规定的数学真零规则；不是放宽门限，也不是将任意近零结果截为零。[原协议 L65–L101][r-oracles-protocol] [qualify L77–L106][r-mp-reference]

长段参考修订对**所有**网格及序列统一按矩阵 1-范数选择二分次数，使缩放矩阵范数不超过 1；在小矩阵上调用 SciPy `expm/expm_frechet`，再递推 `M←M M`、`L←L M+M L`。这仍是独立于生产闭式／正增量公式的矩阵参考，不按观测到的误差选择特例回退。Frechet 参数方向把数值 shift 固定，得到的是乘了相同比例的未移位导数；时间方向使用 `A@M`。因此没有遗漏需要另加到当前 Jacobian 的 shift 导数。[qualify L32–L74][r-matrix-reference] [ORACLE_REVISION_V2 L8–L24][r-revision]

独立 80 位未缩放矩阵诊断保留了两类证据：原常率大参数 Frechet 的相对误差约 `5.32896e-9`，另一 block-enlarge 方法还达到约 `1.96883e-8`；修订参考的对应误差降至约 `1.56351e-16`。对于真正失败的序列最后 `h[2]` 分量，本次只对保存值作十进制对照：生产值 `18806.440795919363` 相对保存的 80 位矩阵值误差约 **`1.13768e-16`**，原参考 `18806.440695701996` 的误差约 **`5.32889e-9`**；修订参考的保存诊断为 **`2.73119e-16`**。这支持“旧参考精度不足”，而非以生产输出自证正确。[原诊断][r-diagnostic] [修订诊断][r-refined-diagnostic] [独立矩阵诊断源码][r-diagnostic-source]

修订在失败后提出，并由 `ORACLE_REVISION_V2.json` 单独冻结后再作最终执行。应保留“事后修复参考”的时间顺序，不能改称最初参考已经通过或全部方案最初一次成功。算法独立性也不等于所有输入上的形式数值证明。

## 5. 实际 checks、不同输入与成本

### Q48：195 是检查项数

构成为 6 项全局检查、171 个聚合输入、12 个正负舍入边界／邻点、6 个非法输入拒绝。聚合参考是精确 `Fraction` 点积加内建有理数 ties-to-even；它与生产整数乘加／余数舍入实现分开，但使用的是同一组已编译 q，不额外证明原动态状态的量化误差。最大保存累加绝对值恰达 `2^112`。环境 Python 3.12.16／NumPy 2.3.5；保存的单次资格主体耗时 **0.17293505499401363 秒**。[qualify L49–L83][q-aggregate-tests] [结果][q-results]

### renewal：1550 是门检查数

本次逐项计数得到下表，与 header 和 README 一致。主网格 432 个输入，高精度 72 个输入，二者有 **48 个重合**，合计 **456 个不同的常率输入**；另有 5 个分段序列。物理 ready 错拼接的负对照使用的配置也已在 5 序列中，不能再称独立新增样本。这些数字不是统计独立试验数。[冻结网格与序列][r-protocol] [最终逐项结果][r-results]

| 检查组 | 数量 | 最大保存误差／违规量 | 门限 |
|---|---:|---:|---:|
| 常率输出值 | 432 | `1.4008665549513483e-13` | `5e-10` |
| 常率完整 Jacobian | 432 | `5.577028179559871e-13` | `1e-8` |
| Jensen／Poisson／概率界 | 432 | `8.499879872188339e-16` | `2e-10` |
| eta=0 均值极限 | 72 | `8.499879872188339e-16` | `2e-10` |
| 80 位 log／risk／log 导数相对误差 | 72 | `4.522203301867852e-16` | `5e-12` |
| 80 位 tilted／完整 Jacobian 缩放误差 | 72 | `3.570129939981622e-16` | `5e-12` |
| 分段输出值 | 5 | `2.8263457409065044e-15` | `2e-9` |
| 分段总 Jacobian | 5 | `5.389034705543179e-14` | `2e-9` |
| 分段风险界 | 5 | 0 | `2e-10` |
| 错拼接检出 | 1 | 差 `0.3789153080531964` | 必须大于 `.001` |
| 非法输入拒绝 | 20 | 全部拒绝 | 严格要求 `ValueError` |
| 旧材料／本次源未变 | 2 | 本地两项成立 | 摘要一致 |
| **合计** | **1550** | **全部通过** | 原门限未改 |

缩放误差是逐分量 `abs(actual-reference)/(1+abs(reference))` 最大值；高精度 log／risk／log 导数另用相对误差，数学真零要求 actual 也精确为零。最小正 logMGF 参考约 **`2.5000000001245001e-36`**，返回零会失败。负对照实际为正确 `3.2271871681714406`、错误物理 ready 拼接 `3.606102476224637`，并非只有一个通过布尔值。[qualify L133–L205][r-checks] [结果][r-results]

最终环境为 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0、mpmath 1.3.0；最终单次资格主体 **3.6597171339963097 秒**，失败完整运行另记录 **4.493989139002224 秒**。最终耗时不是含全部尝试、诊断、排队和发现工作的总成本，更不是训练加速结论。没有本次新 Colab／GPU／HIA 执行。[最终环境和耗时][r-results-tail] [失败运行耗时][r-failed-tail]

## 6. 来源与历史身份：不能把不同阶段压成一个快照

本次重算：Q48 结果绑定的 compiler／qualifier／protocol 3 项全匹配；renewal 最终绑定的 model／qualifier／protocol／oracle revision 4 项全匹配；renewal manifest 的 **17 文件**及其外部数学稿、独立审阅稿 2 项也全部匹配。两份科学结果摘要如下：[Q48 格式与身份][q-format] [renewal manifest][r-manifest]

| 对象 | SHA-256 |
|---|---|
| Q48 compiler | `4e45a77a88c80f9de7422e9fad054879584a476d837e23daae8d84ba722ef047` |
| Q48 qualifier | `06235516795246b463c9a7d18d2c714ca449254735d2893573d3df272ae18415` |
| Q48 protocol | `f9fe4d78ccea422ec022613dc583aad96e3cc7335be2311474d7d50f4bfcb415` |
| Q48 result | `9ed993e01027ca387e78879a8f4254f1aad82f1fb05fa0cafad2f50dfc9837c3` |
| renewal model，所有尝试相同 | `70c25323f95c5befa5a5ba13ee00797b4e243f27b93f02d61187ca7019c7f4ce` |
| renewal 最终 qualifier | `a3aa5c165355d4898ef598bb1a4d964f016139f4e5447bf3920f83e72f3838de` |
| renewal protocol | `44dd4cc248f3076e97e0064f208de78cb67ccfe92d5f3d86f7b8bf1ef8f68184` |
| oracle revision | `2069eb6e84768738b44e51b0fe1d2b397aaddadbace8ea7147047323364f491e` |
| renewal 最终 result，830,873 字节 | `87b884726bfe0c5cf079982603f5a821edbc83a0f4f94d9a9fcab9e1f70f6030` |
| renewal 失败 result，830,445 字节 | `9b73695f2842e171a597b9d2c5545bed0a7a5c398002d936d645984396dbb7d2` |

两处历史身份需要单列，均不涉及数值模型被悄悄替换：

1. Q48 的早期 `FORMAT.json` 中 README 摘要为 `9abf5470…`，对应 `fafda0b3fd1d593c5483574316be414ce3ef801f` 的文稿；当前为 `bac786c6…`，唯一后续差异是将 Q24 的笼统“约半步”改成“最近舍入≤半 LSB、向零截断<一 LSB”。因此该历史 receipt 的 6 项中当前 5 项匹配；较新的 `FORMAT_FINAL_RECEIPT_20261229.json` 已记录当前 README 摘要，代码、协议、结果身份始终匹配。[当前 README L38][q-integer-bound] [历史 formatter][q-format] [最终 formatter][final-format]
2. renewal 的失败和最终运行各自的 **39 份旧材料 before/after 都相同**；最终 39 份也全部与本截止 Git 内容匹配。但两次运行之间 `STOCHASTIC_RENEWAL_LIFT_ZH.md` 从 `90aa4958…` 更新为 `b68dd81b…`，对应已有的联合外生／条件补偿前提修复；其他 38 份相同。不能把运行内未改写成跨次 39 份全部相同。旧失败回执应保留旧稿身份，不能用最终身份覆盖。[失败旧材料身份][r-failed-tail] [最终旧材料身份][r-results-tail] [当前外生前提][lift-current]

独立审阅稿的“旧材料未变”应据此理解为各次执行内的 before/after 保持，而非上述两版数学稿之间逐字节相同。参考精度修订的合法性仍由未变生产源码、同一输入／门限及独立矩阵诊断支持。[既有独立审阅][r-independent]

所有读取到的专项 formatter 回执均为 `just fmt` 退出 0、零 formatter group；renewal 16 项与 pipeline 2 项前后及当前身份匹配。它们没有执行新的数值资格，也不能扩大为 Ruff 或全仓格式检查通过。[renewal formatter][r-format] [pipeline formatter][pipeline-format]

## 7. CPU／CI 的实际范围与一项 P2

V3 CPU driver 新增 renewal risk 和 Q48 两个 section，要求各自 `returncode=0`、`all_checks_passed=true`，且检查数／通过数严格为 `1550`、`195`。源身份表增加至 26 项；workflow 增加两个目录的触发和 sparse 路径、research 证据目录，以及固定 `mpmath==1.3.0`。CI 使用 NumPy 2.2.6／SciPy 1.15.3／Torch 2.7.1+cpu，和上述新本地资格环境不同。job 15 分钟及每个数值子进程 180 秒是上限，不是实际耗时。[driver L27–L54、L74–L110][cpu-driver] [workflow L23–L65][workflow]

### P2：sparse 缺目录时，“旧材料未变”检查仍可通过

**位置：** `.github/workflows/hcsn-numerics.yml:35–49`；`tools/hcsn/renewal_risk_20261229/qualify.py:116–122,222–224`。

**可复核条件与原因：** qualifier 把 `tools/hcsn/stochastic_renewal_20261229` 列为旧材料目录，但 workflow 的 sparse 清单没有此目录。枚举使用 `d.rglob('*')`，没有必需目录存在性或必需文件集合检查；目录缺失时不会加入任何条目。最终只检查已枚举的 before／after 字典相等，故在该目录缺失的 checkout 中，这一 gate 可以在少核验以下两文件的情况下仍通过：

- `tools/hcsn/stochastic_renewal_20261229/RESULTS.local.v1.json`
- `tools/hcsn/stochastic_renewal_20261229/qualify.py`

其余 research 材料完整时，本地的 39 份集合会缩为 37 份，而 gate 仍占 1550 项中的一项。**这是静态、条件触发的身份覆盖缺口；本报告没有执行新的 sparse CI，也没有声称已观察到它以 37 份通过。** 已保存完整本地 39 份结果仍真实；纯数值模型及除两项身份检查外的 1548 项数值／非法输入检查不因此被反证。后续修复方向是把必需目录纳入 sparse，并在 qualifier 中检查必需路径／集合完整性；本次按只读范围不修改。[实际 sparse 清单][workflow-sparse] [枚举和 gate][r-frozen]

### 最新记录不能写成最新全 main 已绿

固定快照的 `COMPUTE_STATUS_ZH.md` 记录：八模块 run **52490923799**，源提交 **`67d1d8a964d60d55c5470eb892e291830b723748`**，在 **2026-12-29 09:27:32 UTC** 最后读取为 **queued**，尚无该次八模块完整回执。本次核对该提交的 26 项 driver 输入和 workflow，与 `10d5dcf` 对应 27 文件字节相同；这不把 queued 变成 success，也不替代整个 main 的测试。本报告不查询截止之后的状态变化。[固定 CI 状态 L23–L33][ci-status]

已有最新完整下载的成功 artifact 属于六模块 run **52483398639**、源码 **`707912548aa705b49e1f7451bd194346991e4b6e`**。本次只读该原 ZIP：202,898 字节、17 个 ZIP entries，SHA-256 **`2a10e8b011ba60b7a89947751650f0e8bf675a3150013ac7cfad6e9da23d7b1f`** 与保存的 GitHub digest 一致；`SUMMARY.json` 的 18 项源身份按**其执行提交**重算全部匹配。六模块全通过、Torch 4 项无 failure/error，runner 耗时 **7.188347973999981 秒**。其中没有新增 Q48 或 renewal risk，不能用旧 CI 的绿色替代它们的跨环境执行。首轮 theta 39/42 的旧 CI 失败亦仍保留。[成功 CI 回执][ci-success] [原 ZIP][ci-zip] [原失败保留说明][ci-portability]

## 8. 对七族／HCSN stem 的准确增量

Q48 为正谱／MEM 候选提供了固定权重库的有限精度表示及 signed 整数聚合合同，已计入权重量化和规范化，但没有提供 rates／状态推进／最终投影的完整误差预算或新 HIA kernel。renewal 为 PRED／CTRL／LEARN 的研究接口补上外生计数 law 下的非线性熵风险及一阶敏感度，已证明需要倾斜状态跨段传播；它没有完成反馈随机网络、一般 NDU、训练性能或生产采用。

可以发布的是上述具体接口、保存的本地执行、合法参考修复和固定源身份。应同时保留两次失败、CI 身份覆盖 P2、八模块截至记录仍 queued，以及旧六模块 CI 的准确来源。无需为本次审计重新运行模型或训练；新 native／反馈／整图资格须另行绑定其实际源与执行。

[q-compiler]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/positive_weight_q48_20261229/compiler.py#L1-L70
[q-compile]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/positive_weight_q48_20261229/compiler.py#L26-L49
[q-aggregate]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/positive_weight_q48_20261229/compiler.py#L52-L70
[q-protocol]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/positive_weight_q48_20261229/PROTOCOL.json#L1-L26
[q-qualify]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/positive_weight_q48_20261229/qualify.py#L18-L48
[q-aggregate-tests]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/positive_weight_q48_20261229/qualify.py#L49-L83
[q-results]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/positive_weight_q48_20261229/RESULTS.local.v1.json
[q-kernel-bound]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/positive_weight_q48_20261229/README.md#L18-L25
[q-integer-bound]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/positive_weight_q48_20261229/README.md#L27-L38
[q-format]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/positive_weight_q48_20261229/FORMAT.json#L1-L28
[r-model]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/renewal_risk_20261229/model.py#L1-L168
[r-step]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/renewal_risk_20261229/model.py#L83-L132
[r-sequence]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/renewal_risk_20261229/model.py#L135-L168
[r-theory-state]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/research/hcsn_rollover_theta_20261229/RENEWAL_RISK_PROPAGATION_ZH.md#L7-L43
[r-theory-scope]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/research/hcsn_rollover_theta_20261229/RENEWAL_RISK_PROPAGATION_ZH.md#L45-L69
[r-readme]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/renewal_risk_20261229/README.md#L5-L110
[r-protocol]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/renewal_risk_20261229/PROTOCOL.json#L1-L200
[r-oracles-protocol]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/renewal_risk_20261229/PROTOCOL.json#L65-L101
[r-small-time]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/renewal_risk_20261229/PROTOCOL.json#L103-L107
[r-first]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/renewal_risk_20261229/FIRST_ATTEMPT.json#L1-L15
[r-failed]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/renewal_risk_20261229/archive_second_attempt/RESULTS.failed.json#L1-L60
[r-revision]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/renewal_risk_20261229/ORACLE_REVISION_V2.json#L1-L25
[r-mp-reference]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/renewal_risk_20261229/qualify.py#L77-L106
[r-matrix-reference]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/renewal_risk_20261229/qualify.py#L32-L74
[r-diagnostic]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/renewal_risk_20261229/archive_second_attempt/REFERENCE_DIAGNOSTIC.json#L1-L20
[r-refined-diagnostic]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/renewal_risk_20261229/archive_second_attempt/REFINED_REFERENCE_DIAGNOSTIC.json#L1-L14
[r-diagnostic-source]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/renewal_risk_20261229/archive_second_attempt/diagnose_refinement.py#L13-L53
[r-checks]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/renewal_risk_20261229/qualify.py#L133-L205
[r-results]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/renewal_risk_20261229/RESULTS.local.v1.json
[r-results-tail]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/renewal_risk_20261229/RESULTS.local.v1.json#L40445-L40543
[r-failed-tail]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/renewal_risk_20261229/archive_second_attempt/RESULTS.failed.json#L40491-L40588
[r-manifest]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/renewal_risk_20261229/MANIFEST.json#L1-L110
[r-independent]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/research/hcsn_rollover_theta_20261229/INDEPENDENT_RENEWAL_RISK_REVIEW_ZH.md#L28-L62
[lift-current]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/research/hcsn_rollover_theta_20261229/STOCHASTIC_RENEWAL_LIFT_ZH.md
[r-format]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/renewal_risk_20261229/FORMAT_RECEIPT.json#L1-L57
[final-format]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/research/hcsn_rollover_theta_20261229/FORMAT_FINAL_RECEIPT_20261229.json
[pipeline-format]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/research/hcsn_rollover_theta_20261229/ci_qualification/PIPELINE_V3_FORMAT.json#L1-L20
[cpu-driver]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/qualification_20261229/run_cpu.py#L27-L110
[workflow]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/.github/workflows/hcsn-numerics.yml#L1-L65
[workflow-sparse]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/.github/workflows/hcsn-numerics.yml#L35-L49
[r-frozen]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/tools/hcsn/renewal_risk_20261229/qualify.py#L109-L235
[ci-status]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/research/hcsn_rollover_theta_20261229/COMPUTE_STATUS_ZH.md#L23-L33
[ci-success]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/research/hcsn_rollover_theta_20261229/ci_qualification/SUCCESS_CI_20261229.json
[ci-zip]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/research/hcsn_rollover_theta_20261229/ci_qualification/success_run_52483398639.zip
[ci-portability]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/research/hcsn_rollover_theta_20261229/ci_qualification/CI_PORTABILITY_REVIEW_ZH.md#L3-L33
