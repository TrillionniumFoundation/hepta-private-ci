# 联合律准确采样与连续时钟：独立源码／数学审阅

## 1. 结论与精确版本

**条件性源码准入。** 未发现声明输入域内要求修改整数采样／分类算法或 functional checker 数学比较的确定错误。225 位全域表示及必要性、四 limb 比较/掩码、准确阈值网格 TV 界及两个 G 常数成立。时钟原稿的盒内收缩推论遗漏“候选 V 同属该盒”的明示条件；根已补充，并把采样前提明确成给定当前历史/law 后的条件联合均匀。本审阅核对了两项精确修订，其执行算法未变。

正式 carrier 的硬限、目录持久化、失败前缀和平台单件产物限制仍是后续实际入口的要求。本报告不将未审载体或 HIA 核称为通过，不将局部 Taylor 一致性提升为原系统的一般 QVI 收敛。

本轮 **0 候选函数、0 functional checker、0 项目函数、0 RNG、0 H、0 科学进程、0 Git ref**。仅读取/保存原字、AST/来源元数据及纸面推导。

| 文件 | 初审 Bytes / SHA-256 | 修订后 Bytes / SHA-256 |
|---|---|---|
| SAMPLING_THEORY_ZH.md | 6288 / `efc398bc7fa6706944d83f29f843d45d0182e76fdaa907327fb99225c7a3fd3e` | 6670 / `46c261c85b4f8a7337da6976913a585dc934da9d00fb41770addef406f423285` |
| exact_joint_sampler.py | 5252 / `17d6543ee35e0e8d28c3c2c1755ecc26c6b843fd68071126da2b97f16af97206` | 5403 / `2dd38ba3890e711d9d4c2dbf7594394227b9b9f413e2bff7b9056b4d0a0e32ed` |
| check_exact_joint_sampler.py | 7273 / `bdcad73dafe070337f6b74e6ebcfd99d4c1335d4c47f121b64b5fc37635ba842` | 原字不变 |
| FUNCTIONAL_RUN_CONTRACT.json | 1260 / `6f1977c69adb275e9474ce6c8479d228c15b2092bfdf25643df6043d60dd2cdc` | 原字不变 |
| CLOCK_AND_NDU_LIMIT_ZH.md | 11370 / `b3ccd4baa8024dd1a8ceb46aab9ea2af39b42fa862d601cef15d3cd6a2a34df5` | 11443 / `bcc65fed7c08fd9af642584e53bb71882c1067c44934423135866c11a1e2d503` |

初审完整原字在 `originals/`，精确修订在 `corrections/`；原路径/稳定读取 token 在两个 readset 中。另全文保存 f4cb 的 `jw_contract`、`jw_law_risk`、`jw_transition` 和实际 `qvi_batch.py.txt`，四件均与完整 f4cb MF 条目逐字一致。此限定源核不冒充重审整个 f4cb。

## 2. 225 位表示、正性与必要性

允许区间的 binary64 biased exponent 为 1019..1022。令完整有效数为 s，无偏指数 e∈{−4,−3,−2,−1}，则

\[
u=s2^{e-52}=\frac{s2^{e+4}}{2^{56}}=m/M,\qquad M=2^{56}.
\]

`word_to_grid` 的 sign/exponent 检查、整数左移与最终区间检查与之逐项相符；没有浮点除法。上界还需要最后的整数界，源码做了它。NaN/Inf、正负零、负数、subnormal、错误字节长度与区间外词均拒绝。该命题只说所有合法原词落在网格上，不说区间内每个整数 m 都是可达 binary64。

令 d=m(M−m)n(M−n)、D=2M⁴=2²²⁵。四项主项除 D 是独立 Bernoulli 乘积，再加 (−d,+d,+d,−d)/D，恰为父 κ=−1/2 的四原子律，原子顺序一致。和为 D；两边际分子为 m·2¹⁶⁹、n·2¹⁶⁹，因为 D/M=2¹⁶⁹。`Law.check` 从原词重建权重、全部阈值及边际，不只查总和。

正性下界正确：

\[
p_{++}=uv[1-(1-u)(1-v)/2]\ge(1/256)(287/512)=287/131072.
\]

p-- 对称，异号原子至少1/256。它比父1/512界更强；阈值严格递增，±1 检查点均在合法范围且不跨另一阈值。每个56位因子之积 d<2²²⁴，主项<2²²⁵，安全相加上界<2²²⁶，256位无符号中间量足够，不依赖溢出取模。

取 m=n=2⁵²+1（1/16上一个ULP），四因子均奇，d奇、主项偶，所以四权重均奇，约分后分母仍2²²⁵。固定 b 位均匀输入的确定分类器只能产生整数/2ᵇ 概率，b<225不能准确实现此例。必要性明确限于固定长度均匀输入，不排除可变长度或平均更少随机位方案。

## 3. 四 limb 和随机性接口

`limbs256` 的 tuple 是最低有效 limb 在前，`from_limbs256` 以 Σ limb[j]·2⁶⁴ʲ 还原。`less256` 在任何提前返回前验证全部八个输入 limb，排除 bool，再从最高 limb 比到最低。相等返回 False，故累计阈值相等时进入后一原子，四个半开整数区间各有准确的 w_i 个输入。

根先前修复的“高位先决定后未核低位”问题不在本次原字中，不把它记成新发现。当前 Python 乘加使用 bigint；四 limb 只实现拆装、输入检查和比较。121个进位边界**比较**不能被称为 HIA 四 limb 乘法/加法已经验证。

四个词的256位中，低三个词提供192位，最高词低33位补足225位；其余31位由掩码删除。每个225位结果有2³¹个前像，所以联合均匀下无偏。修订已明确：给定含当前 u/v、已构造 law 及既往可见结果的历史𝓕_t，R_t须条件均匀；四词须条件联合均匀。由此

\[
\Pr(\mathrm{atom}=i\mid\mathcal F_t)=w_i/2^{225}.
\]

仅各词边际均匀不足：四词若都复制同一个均匀u64，低225位只有至多2⁶⁴个结果。仅R总体均匀也不足；如果历史已揭示某位，它的条件分布已变。修订关闭的是前提表述，不是验证了任何实际 RNG。无未来事件信息被授予 actor。

一个后续 ABI 注意点：`threshold_u64le_hex` 是低 limb 在前、每 limb 用 `format(x,'016x')` 表示整数数码；不是 `struct.pack('<Q',x).hex()` 的八字节转储。当前分类算法不受影响，HIA/consumer须以 `int(text,16)` 理解数值或明确另标编码；不要因字段名含 le_hex 而反转每个 limb 的字节。

## 4. TV 与 G 常数

b位网格 j/2ᵇ 对准确阈值 F_i 使用严格 `<`，累计概率为 ceil(2ᵇF_i)/2ᵇ。三个内部累计误差均在[0,2⁻ᵇ)，两端为零；原子误差是相邻累计误差之差。因此 TV≤3·2⁻ᵇ 是安全界。先浮点舍入概率/前缀和的额外误差不在此界内，原文正确保留了该限制。

固定 v∈K、宽度 L=17/16，归一化概率切向梯度可取

\[
g_i=v_i-\beta(v_i-\bar v)^2/(2\sigma),\qquad\sigma\ge1.
\]

其振幅≤L+βL²/2。利用 ΣΔp=0 的 TV 对偶，\(|\sum g_i\Delta p_i|\le\operatorname{osc}(g)\mathrm{TV}\)，没有额外因子2。沿概率线段积分，flow beta1/2给1377/1024，initial beta1/4给2465/2048；h通过σ进入，没有漏掉h。

原盒内βL<1使候选q非负且和为1，故此域可与G⁺接上。预测值越盒或更换算子仍需自己的域检查。准确整数采样只将这个概率网格误差项置零，不消除其它值、状态、critic、hard质量或primitive误差。

## 5. 功能检查与资源

独立 oracle 以 Fraction.from_float 解读原binary64词，再按父四项公式构造概率，未从候选权重自证。先逐项核权重，再检查阈值/分类，依赖关系正确。覆盖网格、五处边界±3ULP、四指数段mantissa极端、全部anchor两两组合、阈值±1与等号、低225位/忽略高位、最坏奇分母、121个limb比较、12坏概率词、4坏R和2坏limb例。

这不是全域枚举；全域依据仍是整数恒等式和比较证明。没有随机频率、HIA机器核或线上生命周期测试。

| 项目 | 静态上界 |
|---|---:|
| set 去重/过滤前 anchor 尝试 | 15+5×7+4×8=82 |
| pair cases | 6724 |
| 每 pair 边界点 | 11 |
| 三种分类调用总上界 | 221892 |
| 单行 | 4096 B |
| 推导 case 文件上界 | 27541504 B |
| 显式文件 cap | 32 MiB |

坏概率词另记列表，不增加 `exact_assertions`；该计数器也不包括所有内部 need。RESULT写入在全部case、负例及whole case SHA回读之后，未见提前写成功或截断负例。

120秒只在每对case开头协作检查，尾部和阻塞I/O不受该检查保证。合同180/60 work/close、240总限、CPU180/210、256MiB/单CPU仍需正式outer落实。成功路径fsync两个文件但未fsync目录，异常路径没有独立PROCESS/STATE或强制fsync完成前缀。外层须保存日志/退出状态、源前后与已完成耐久前缀；硬终止不能保证完整RESULT。

根另报告正式Colab CPU600单件上限4MiB，并已授权独立≤3MiB连续分片adapter。原数学输出上界可能超该单件帽；正式carrier不能直接声明27MiB文件可作为单件导出。adapter需另审完整offset/SHA/EOF及失败保全，当前数学peer没有把未读adapter算作通过。

## 6. 时钟与随机状态的实源核对

父 `jw_contract` 的 TICKS16、FLOW_H1/4、DURATION1 和 `jw_transition.physics` 的16条真实q.step调用一致。vendor的DT=.0125、TAU=.1、CELLS8/ACTIVE40/AGE8组成8+320+64+8=400状态。SIGMA=.25进入DIFFUSION、right/left/KILL；step显式查非负和CFL。

给定状态、参数和held input，qvi.step是确定更新；active/age/escape是质量分布，boundary是边界状态，没有随机微观轨迹调用。原稿区分“微观扩散算子存在”和“400维分布状态是否另受宏观共同噪声驱动”，这是正确且必要的。

名义实数时钟为物理16/80=1/5、风险1/4、actuator1，比值5/4。不能把binary64的`.0125`或`.2`原词声称为分母80/5的精确有理字；它们与新实数族仍要分栏。原稿最后已明确固定浮点精度不能无限缩步替代实数极限。

FIFO源逐步前移age，把新events注入末槽、旧首槽释放active；按离散事件边界定义8槽对应8DT。WAITING依赖DT，DELTA/MISSING依赖TAU。保持8槽缩小DT会缩短延迟，保持.1的确定延迟需细化age或引入历史状态，不能维持原400ABI却冒称同一延迟极限。空间格的CFL/正性也需要相应重证。

## 7. 局部生成元两命题

### 7.1 有界随机drift族

完整状态一步为 \(x+\delta b_i+O(\delta^2)\)，且b和测试函数一二阶导数一致有界时，每个值增量为 \(\delta\nabla V\cdot b_i+O(\delta^2)\)，方差为O(δ²)。由

\[
\sqrt{1+s}-1=\frac{s}{\sqrt{1+s}+1}\le s/2
\]

风险改正绝对值≤βVar/2，除δ后趋零。概率依赖当前x/a不破坏这一步条件矩结论。父boundary velocity是RELAXATION×(bounded target−boundary)，在sigmoid前放大输入并不推出sqrtδ状态位移。

必须对完整状态满足一步小增量，不能忽略O(1) actuator输出变化或FIFO shift。原稿已明确此条件，因此未错误宣称当前完整f4模型直接具有漂移极限。

### 7.2 新共同噪声族

标准化Bernoulli后Eξ=0，

\[
R=\begin{pmatrix}1&r\\r&1\end{pmatrix},\quad
r=\kappa\sqrt{u(1-u)v(1-v)}\in[-1/8,0).
\]

每分量绝对值≤sqrt15、最小特征值≥7/8。κ不是标准化相关系数。对新一步 \(X'=x+\delta b+\sqrt\delta S\xi\)，二阶Taylor给

\[
E[V(X')]=V+\delta\mathcal L^aV+O(\delta^{3/2}),\quad
\operatorname{Var}(V(X'))=\delta\Gamma^a(V)+O(\delta^{3/2}).
\]

四原子具有统一有界支持，余项/交叉项所需矩都受控。若只保留一般第三矩表述，可由有界一二阶导数把Taylor剩余同时界为min(C|z|²,C′|z|)，其平方≤常数|z|³，避免暗用未给出的第四矩。

取h=cδ、费用δℓ、discount1+ρcδ，风险根号参数≥1，代入方差后：

\[
\frac{T^a_\delta V-V}{\delta}
=\mathcal L^aV-\ell-c\rho V+
c\beta(1-\sqrt{1+\Gamma^a(V)/c})+O(\sqrt\delta).
\]

费用−ℓ、discount−cρV及非正风险项的符号正确。令σσᵀ=SRSᵀ、z=σᵀDV，BSDE driver随之相符。这是明确的新宏观噪声接口；没有证明原有界held-drive方程自动属于该族。合法概率质量/边界域仍需更新本身保持，不能先越界再随意clip。

组合 \(S_a=[a d_T,(1-a)d_A]\) 的协方差含a²、(1−a)²和ra(1−a)交叉项，确为同时输出过程的组合风险。随机抽取一个整体kernel是另一问题。当前a=1/2不构成连续a最优性证明。

## 8. 高阶矩、残差与修订闭合

一般偏斜Bernoulli三阶矩不消失，O(sqrtδ)生成元余项诚实。独立对称符号乘整个ξ保持协方差并消去所有奇数张量矩；有界四阶导数/矩下可提高到O(δ)生成元误差。这是八原子新law，须重列分支数/资源，不能替代原四原子实际。

原稿§6盒内收缩代数：若Tδ在同一闭函数盒上γδ收缩、Vδ为其固定点，且候选V也在该盒，则

\[
\|V_\delta-V\|\le\gamma_\delta\|V_\delta-V\|+
\|T_\delta V-V\|.
\]

使用 \(1-\gamma_\delta=c\rho\delta/(1+c\rho\delta)\) 即得原残差界。q在盒内沿两值向量线段积分、再对同一动作集取sup，确可保持1-Lipschitz，无需把值加常数移出盒。

初审指出原稿未明确候选V也属于该盒。这个条件不能由T保持盒推出：抽象例在[0,1]令T(x)=γx、盒内固定点0，在盒外另令T(2)=2；候选2残差为零却距盒内固定点2。此例说明逻辑前提必要，不是声称具体f4模型产生该现象。

根修订 `bcc65fed…` 明确“Vδ为盒内固定点；V与Vδ均属于该同一闭值盒及同一函数域”。精确diff已逐字核对，**该条件缺口闭合**。采样稿 `46c261c8…` 同时写明条件均匀和四词条件联合均匀；sampler `2dd38ba3…` 仅docstring/comments同步，去文档字符串后的可执行AST与原版相同，checker及run合同原字不变。

这些推论仍不证明一般QVI comparison、边界/终端reset、停时可达性、变维FIFO的全局极限或critic统一误差。固定费用P在T/δ次决策下约PT/δ发散，原现金有限，不能靠改δ标签把真实CPU收费缩成δℓ；固定flow horizon2也不是固定正T的细化族。原稿保留这些边界，未掩盖它们。

## 9. 冻结与后继建议

建议以修订后的sampling理论/clock/sampler和未改checker/run合同冻结科学参考；原版本及精确delta已在本peer保全。确定的整数算法本轮不需额外修补，也无需为了文稿条件重跑任何候选。

正式functional任务须另审bounded carrier与单件≤4MiB约束的分片adapter；保持完整case序列、原数学检查、whole SHA/EOF和失败prefix。后续HIA需要真实256位中间乘加/比较实现、明确limb编码及跨目标功能验证。

线上桥应保存“当前实际u/v词 → 完整整数law → 条件均匀创新 → atom → 同一实际drive/state/carry”的关系。准确采样本身不闭合无target actor选择、生成质量或整体训练。连续部分可作为新族的条件局部一致性结果推进，不能冒作原系统全局极限。
