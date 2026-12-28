# Belief 权重联合约束：64 开发 / 128 确认实验

## 结论

本次真实 E6 checkpoint 实验完成了 64 个开发世界、128 个确认世界、12 个比较臂与两个评价 law。主要发现是：概率校准、停止边界和 Call/Put 符号需要共同约束；把逐状态修复压回共享 49 个参数后，当前教师所选动作分支不能全部实现。LP 已把冻结凸拟合目标求到可精确验证的全局最优附近，所以失败不能简单归因于求解器精度或训练不足。

**新纯权重 LP 与固定配置 Adam 的确认效果接近，没有直接编辑优于梯度训练的证据。** 两者整体混合收益和尾部风险改善，但都存在个别世界退化，开发集原始 Actor 校验也失败，因此不满足严格非退化部署条件。在线联合投影效果更好，但额外依赖父策略参考与约束计算，属于运行时控制器，不能计作同成本纯参数提升。

本实验研究 Hepta Neuron E6 renewal checkpoint，不是 pocket4 HeptaTrader 模型或实盘收益验证。生产参数改动为 0，资源价格仍为 Unpriced，未宣称生产 NDU 增益。状态表示、First-Passage/Reset、Continuation Q 在此次编辑中受保护，未把已有解析正确性当作端到端收益证明。

[RESULT_SUMMARY_PUBLIC.json](results/RESULT_SUMMARY_PUBLIC.json) 保留全部汇总；[WORLD_METRICS_PUBLIC.json](results/WORLD_METRICS_PUBLIC.json) 保留逐世界指标。新增分析只消费已封存输出。

## 1. 身份、抽样与信息顺序

冻结协议 SHA-256：f91d69794557cf03fefc9e21ecf1289c5221ca29ed18e612e687a97ca57d74b8；原科学源 pin：f3f73e2a24371ddea2d72e50733649bb4c50d298。后续仓库 main 前进没有改变科学方案。E6 输入 SHA-256：e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4。

正式 HeptaRuntime Colab 请求 belief-joint-dev64-confirm128-7b12-v1，云作业 90eab988-36ae-4598-b355-45dc48050693，submit_attempts=1。初始 qiqian plan 因 ACCOUNT_OR_REQUEST_BUSY 失败，官方 inspect 为 REQUEST_NOT_FOUND，entropy=0；改用 eligible 的 sunfo 账户，保留同一请求、source、bundle 和科学协议。CPU600 私有输入合同与 attestation 均保留。

运行开始于纽约时间 2026-12-22 20:32:35。环境：1 CPU 核、单线程 BLAS、Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3。完整科学流水线 CPU 188.771073426 秒、墙钟 203.271745377 秒，包括载入、开发、拟合、确认和汇总，不含打包与后续独立诊断。

- 历史 6032 世界包含原 5520 和已见 Fresh512；Fresh512 属于 discovery，不再当未见测试。
- 开发 64 世界，原 IID/OOD 各32；确认128世界，两域各64。每个 proposal 有独立保存的128-bit seed，每阶段固定排除集，阶段内 peer 重复保留并计数；四个 reporting group 不替代独立世界种子。
- 确认集合排除历史6032及全部开发内容签名。OOD 是相对原 E6 训练域；本轮编辑器已见该域32开发世界，因此不是本轮编辑器的零样本 OOD。
- 教师只读 checkpoint 解析 bank[7]、公开规则和已完成历史。候选生成不读独立 truth law 的预测/评价结果。
- 候选在确认 entropy 前冻结；所有128世界的完整动作表在任一评价 law 计算前封存，并读回核对 SHA。
- learned 使用 checkpoint 解析模型，independent 使用独立生成 law；全 DAG / 完整 payoff PMF 无轨迹采样与剪枝。全部128×2×12=3072个 PMF 的正质量、总质量1、均值、CVaR、最坏支持值均复核。
- 全部世界 completion=1。有效组以 baseline 合法性固定，不把亏损世界重分类为无效。确认结果已曝光，不能用于修参后再称未见验证。

## 2. 数学接口与条件保证

输出 head 共196个 F64，允许写入144:192及195，即48个 Belief 权重加bias；保护其余147个参数。新 LP 与 Adam 都相对父 body 满足每坐标 |δ|≤1/16，最终 F64 body 用 exact Fraction 差复核。状态表示、mass/bank、前三个 Q 输出、mask 不变。六动作分数为

\[
[0,Q_1,Q_2,Q_3,1-2p,2p-1].
\]

最后两项为 Put / Call，合法动作采用最早 argmax，故动作区间必须保留开闭端点。概率改变量小不意味着动作不变。

父概率 \(p_0\)、候选 \(p\)、真实 posterior \(q\) 的期望二元 Brier 差为
\[
\Delta B=(p-p_0)(p+p_0-2q).
\]
对整个 \(q\in[L,U]\) 非劣的概率区间为
\[
I_B=[0,1]\cap
\begin{cases}
[p_0,2L-p_0],&p_0<L,\\
[2U-p_0,p_0],&p_0>U,\\
\{p_0\},&L\le p_0\le U.
\end{cases}
\]

联合守卫保护父 continuation/STOP 动作；父终端 Put/Call 可改符号，但 Put→Call 要求 \(L\ge1/2\)，Call→Put 要求 \(U\le1/2\)。最终结果在真实 F64 decoder 上再次验证。

**条件定理的前提**是状态、转移、费用、合法性、continuation 头不变，且每个可达状态真实 posterior 在区间内。此时停止路径与费用相同，仅把相同终端费用下的错误符号质量移到正确符号，得到 payoff 一阶随机占优，故均值不降、loss-CVaR不升。单独 Brier 改善或仿射平均收益优势不能推出 CVaR保证。

本次区间是 bank[7]±1e−10 向外舍入的 learned-law 数值包络；不是 independent law 的统计置信区间，也不是全浮点链的形式误差界。unknown_joint 用[0,1]，其鲁棒 Brier 区间只能是父概率单点。joint 指三类约束联合，不是同时修改 Q；若以后改 Q/表示，必须显式保留真实父动作和父 state，不能用候选 Q 生成虚拟父策略。

## 3. 相同参数域与目标

64开发世界得到466个父结构可达状态、923条数值 logit 不等式。教师为 old49 proposal 的 joint 投影，每状态固定教师选中的一个动作分支。共享49维变量优化

\[
f(\delta)=n^{-1}\|\Phi\delta-t\|_1+
100m^{-1}\sum_i\max(0,(A\delta-b)_i)
+10^{-6}49^{-1}\|\delta\|_1,\qquad|\delta_j|\le1/16.
\]

LP 与 Adam 的输入、变量、box、目标相同。Adam 为冻结单配置：8192步、lr=.01、β=(.9,.999)、ε=1e−8；无确认后调参，不是全网络 BP 或多配置搜索，也不是 matched-compute。

| 方法 | 含义 |
|---|---|
| parent | 原父策略 |
| old49 / old_gradient49 | 已有直接修复 / 梯度对照 |
| lp49 / adam49 | 本次同49参数、box和目标的 LP / 固定 Adam |
| brier_only | 仅鲁棒 Brier |
| stopping_only | 仅保护父停止类别 |
| joint_no_sign | Brier + 停止，去掉符号安全 |
| joint | old49 proposal + 三约束 |
| joint_gradient | old_gradient49 proposal + 三约束 |
| unknown_joint | [0,1] 区间的身份对照 |
| analytic_joint | bank[7] proposal + 三约束 |

后七臂是在线控制器，其额外父参考与 guard CPU 单列。

## 4. 完整确认结果

均值含仿真任务规定的 action fee；loss-CVaR95 为损失最坏5%平均，越低越好。表中 CVaR 来自**所有世界等权混合 PMF**，不是逐世界 CVaR 平均。all组固定64 IID +64 OOD，JSON保留分域、四组和全部168条汇总。表用显示小数，判断使用有理数或定向区间。

### learned law

| 方法 | mean ↑ | loss-CVaR95 ↓ | Brier ↓ | calls | fee | 最差世界 Δmean |
|---|---:|---:|---:|---:|---:|---:|
| parent | 0.200030422 | 1.278303224 | 0.246302602 | 4.589356614 | 0.102451968 | 0.000000000 |
| old49 | 0.202845072 | 1.277159461 | 0.245348372 | 4.517752901 | 0.100072143 | -0.417802388 |
| old_gradient49 | 0.202957122 | 1.277159461 | 0.245270456 | 4.521147406 | 0.100114575 | -0.417802388 |
| lp49 | 0.200798463 | 1.273639028 | 0.245905538 | 4.558490101 | 0.100619512 | -0.006250000 |
| adam49 | 0.200818601 | 1.273705015 | 0.245837982 | 4.550677601 | 0.100570684 | -0.003672345 |
| brier_only | 0.201293391 | 1.278167917 | 0.245227196 | 4.521245828 | 0.101240330 | -0.417802388 |
| stopping_only | 0.205734760 | 1.277773704 | 0.245350014 | 4.589356614 | 0.102451968 | -0.002241658 |
| joint_no_sign | 0.205740046 | 1.277770201 | 0.245231500 | 4.589356614 | 0.102451968 | -0.002241658 |
| joint | 0.205762618 | 1.277770201 | 0.245231500 | 4.589356614 | 0.102451968 | 0.000000000 |
| joint_gradient | 0.205917099 | 1.277770201 | 0.245161389 | 4.589356614 | 0.102451968 | 0.000000000 |
| unknown_joint | 0.200030422 | 1.278303224 | 0.246302602 | 4.589356614 | 0.102451968 | 0.000000000 |
| analytic_joint | 0.211981278 | 1.276004153 | 0.243508836 | 4.589356614 | 0.102451968 | 0.000000000 |

### independent law

| 方法 | mean ↑ | loss-CVaR95 ↓ | Brier ↓ | calls | fee | 最差世界 Δmean |
|---|---:|---:|---:|---:|---:|---:|
| parent | 0.212557319 | 1.275605114 | 0.245213209 | 4.589782203 | 0.102466167 | 0.000000000 |
| old49 | 0.217328834 | 1.273723211 | 0.244075481 | 4.518038420 | 0.100086395 | -0.393371975 |
| old_gradient49 | 0.217551234 | 1.273723211 | 0.243992716 | 4.521429424 | 0.100128783 | -0.393371975 |
| lp49 | 0.213332118 | 1.270841210 | 0.244784024 | 4.558831269 | 0.100631121 | -0.006250000 |
| adam49 | 0.213345581 | 1.270922550 | 0.244708470 | 4.551018769 | 0.100582293 | -0.004526798 |
| brier_only | 0.215656083 | 1.274688444 | 0.243971132 | 4.521542210 | 0.101250627 | -0.393371975 |
| stopping_only | 0.219701491 | 1.274869984 | 0.244077953 | 4.589782203 | 0.102466167 | -0.003103496 |
| joint_no_sign | 0.219711214 | 1.274863543 | 0.243976278 | 4.589782203 | 0.102466167 | -0.003103496 |
| joint | 0.219744096 | 1.274863543 | 0.243976278 | 4.589782203 | 0.102466167 | 0.000000000 |
| joint_gradient | 0.220008884 | 1.274863543 | 0.243900963 | 4.589782203 | 0.102466167 | 0.000000000 |
| unknown_joint | 0.212557319 | 1.275605114 | 0.245213209 | 4.589782203 | 0.102466167 | 0.000000000 |
| analytic_joint | 0.228591648 | 1.272657117 | 0.242080365 | 4.589782203 | 0.102466167 | -0.035144104 |

所有方法最差支持 payoff 都为−1.62。最差世界 Δmean 衡量 world 相对自身父策略的退化，不能被整体均值掩盖。old49/brier_only 的 learned 最差世界均值下降约.4178，单独校准明显不充分。

LP 整体 Δmean：learned +.0007680412983，independent +.0007747989863；Adam 为+.0007881792315、+.0007882615007。LP 混合尾部风险改善稍大，Adam 均值稍好，不构成任何一方全面胜出。独立分域配对诊断中 LP−Adam 的 IID 均值差两law均−.00009765625，OOD约+.0000573801、+.0000707313；四个95%诊断区间均含0。该推断仅针对固定checkpoint/拟合器的world泛化，不是多个训练seed的算法方差；12臂没有自动取得多重性校正的promotion结论。

joint / joint_gradient 并非只有 Brier 项变好：learned 中8/128、9/128个世界 payoff PMF 改变，其余与父完全相同；calls、fees、completion 保持父值。analytic_joint 改变24/128，但 independent 有真实退化，不能据此部署。

### 逐世界退化

下表对原封存指标用有理数比较，每行分母128。世界 Brier 汇总非劣不等于全部可达状态逐点非劣。

| 方法 | learned mean退化 | learned CVaR退化 | learned Brier退化 | independent mean退化 | independent CVaR退化 | independent Brier退化 |
|---|---:|---:|---:|---:|---:|---:|
| parent | 0 | 0 | 0 | 0 | 0 | 0 |
| old49 | 7 | 6 | 43 | 8 | 6 | 39 |
| old_gradient49 | 8 | 6 | 43 | 9 | 6 | 40 |
| lp49 | 1 | 1 | 22 | 1 | 1 | 22 |
| adam49 | 1 | 1 | 28 | 1 | 1 | 25 |
| brier_only | 7 | 3 | 0 | 7 | 3 | 7 |
| stopping_only | 3 | 2 | 43 | 3 | 2 | 39 |
| joint_no_sign | 2 | 1 | 0 | 2 | 1 | 7 |
| joint | 0 | 0 | 0 | 0 | 0 | 7 |
| joint_gradient | 0 | 0 | 0 | 0 | 0 | 7 |
| unknown_joint | 0 | 0 | 0 | 0 | 0 | 0 |
| analytic_joint | 0 | 0 | 0 | 2 | 0 | 16 |

纯LP与Adam均有1世界均值退化、1世界CVaR退化。joint_no_sign 有2世界均值退化，其中1个CVaR退化；sign 条件消除的是真实确认反例。

独立审阅的完整PMF一阶随机占优：learned 的 joint、joint_gradient、analytic_joint 均128/128，joint_no_sign 126/128；independent 的 joint、joint_gradient 经验128/128，analytic_joint126/128。独立law的posterior覆盖前提不成立，因此经验通过不能自动推广成未来保证。

## 5. 共享49参数的精确诊断

完整原始 Actor 在466开发状态上验证新body：LP教师区间失败47/466、Brier失败44/466、教师动作不符3/466；Adam分别71/466、68/466、3/466。列间重叠不可相加，这些是开发producer计数，不是确认world通过率。

LP数值线性系统有70条正残差，Adam71条；它与47个状态区间失败分母不同。一状态可编译多条不等式，且logit与真实decoder边界不同。新body实际max|δ|均.0625，保护147词不变。

### 凸局部目标已近全局最优

将F64数字精确解释为有理数，裁剪LP对偶乘子到合法区间，可得
\[
f^\star\ge-u^\top t-v^\top b-\frac1{16}\|\Phi^\top u+A^\top v+z\|_1.
\]
本次下界是
\[
136956244298472090688911985251987780901701/
2512644997344209614213558101276176473391104.
\]

| body | 精确评价目标 | 全局数值凸最优gap上界 |
|---|---:|---:|
| parent | .06394976405839349 | .009442961687493217 |
| lp49 | .05450680237090076 | 4.835754437013259e−16 |
| adam49 | .06025184576196370 | .005745043391063419 |

这是保存数值目标和box的结论，不是原Actor完整浮点语义、策略收益或生产NDU的最优证明。

### 教师选定分支不可行

原soft-objective对偶给出的hinge下界为0，本身不能证明硬约束不可行。因此另对保存矩阵求两个不生成模型body的辅助诊断LP：
\[
h^\star=\min_{|\delta|\le1/16}m^{-1}\sum_i\max(0,(A\delta-b)_i).
\]
任意 \(0\le v_i\le1/m\) 给出
\[
h^\star\ge-v^\top b-\frac1{16}\|A^\top v\|_1.
\]
83个非零乘子的精确正下界为
\[
1702339951815704881913314195223002941/
5444517870735015415413993718908291383296
=.00031267046820913224.
\]
每条logit约束都放宽1e−8后，下界仍.0003126698023844158。923条约束逐条单独在box内均可行，冲突来自跨状态共享49参数。

**范围限定：**每状态只固定教师选中的一个分支；允许集合可能有另一保留父符号的分支，父概率可能在该分支可行。上述证明不排除允许分支union，不排除非平凡安全49参数修改，也不排除其他参数域。普通math.log仅生成数值候选边界，不是向外舍入的原浮点decoder形式证明。真实decoder校验优先。

有理数与乘子：[SELECTED_BRANCH_EXACT_BOUND.json](results/SELECTED_BRANCH_EXACT_BOUND.json)；代码：[selected_branch_feasibility.py](analysis/selected_branch_feasibility.py)。

### 三个教师动作不符只有两个是真停止破坏

对封存466个隐藏特征和两个冻结head做932次轻量head代数重放，未调用原Actor、未抽样。每臂原保存32个witness的动作32/32一致；最大概率差LP1.11e−16、Adam0。

| 开发状态 | 父→教师 | LP / Adam | 判定 |
|---|---|---|---|
| b1/ood/8 根状态 | Put→Call | WAIT / WAIT | Brier改善，但破坏停止路径 |
| b1/ood/11 根状态 | Put→Call | WAIT / WAIT | Brier改善，但破坏停止路径 |
| b1/ood/12 根状态 | Put→Call | Put / Put | 安全保留父符号；只是教师分支不符 |

详见[DEVELOPMENT_BRANCH_REPLAY.json](results/DEVELOPMENT_BRANCH_REPLAY.json)。任何后续允许union研究必须单独记录协议和开发证据，不能修改当前已确认候选。

## 6. 三个真实负例

以下从封存输出提取，没有用确认集修参。

**Case37：停止margin。** confirmation/b1/iid/5根状态首次分叉概率1。父p=.37954859980739464→LP p=.38071933631149757；Put分数.24090280038521072→.23856132737700486，跨过固定WAIT分数.23905200250025255，于是Put→WAIT。learned q=.3712746390875079，independent q=.36742582814839697，Brier也同时恶化。两law mean都−.00625、CVaR都+.00625、calls1→2、fee0→.00625、completion不变。这是共享Belief编辑跨越Q停止边界，不是First-Passage算子错误。详见[CASE37_LP_NEGATIVE.json](results/CASE37_LP_NEGATIVE.json)。

**Case42：校准不保证终端符号。** state423，p0=.48135864934230554→joint_no_sign p=.5046309910046655，Put→Call。learned q=bank=.4929948202734855且覆盖为真，仍较优Put。该world learned mean−.002241657512484605，independent−.0031034963249812254。这是实测的“Brier+停止保护不足”。

**Case34：law包络错配。** state424，p0=.51473760372738→analytic_joint bank=.49795862104850785，Call→Put；independent q=.5087860260733017在包络外，world mean−.0351441042932068。learned-law条件不能直接给独立law保证。Case42/34完整状态、占用与CDF证据保存在独立审阅的NEGATIVE_WITNESSES.json；本报告不重跑该审阅。

## 7. posterior覆盖与成本

| law | 全状态覆盖 | 父结构可达覆盖 | 最大bank与posterior差 |
|---|---:|---:|---:|
| learned | 57579/57579 | 961/961 | 4.440892098500626e−16 |
| independent | 0/57579 | 0/961 | .05371557151513878 |

independent全部128世界均有正占用漏覆盖。窄数值包络失效是理论不能直接用于独立law的明确原因；扩大成完全未知[0,1]则只有身份修改。

| 工作 | CPU秒 | 墙钟秒 | 范围 |
|---|---:|---:|---|
| 开发准备 | 12.227717 | 12.347160 | 含全部相关forward、466额外represent和teacher guard |
| 约束/矩阵准备 | .019672 | .029037 | 含LP特有稀疏构造，不能全额算作Adam必需成本 |
| LP求解及可行性预检 | .352764 | .376962 | 同一冻结目标 |
| Adam8192步 | .649516 | .650017 | 固定单配置 |
| LP原Actor producer校验 | .089991 | .090731 | 466状态 |
| Adam原Actor producer校验 | .091976 | .092139 | 466状态 |
| 整个科学流水线 | 188.771073 | 203.271745 | 64开发、128确认、12臂、2law |

确认时每个新body57579次原Actor全前向；joint的57579次host guard另耗CPU9.607411秒，joint_gradient9.570542秒，analytic_joint9.655077秒，此外还依赖父与proposal前向。不能只引用LP亚秒求解时间，忽略特征提取、选择、验证和运行时控制成本。资源价格Unpriced，仿真fee下降不替代物理计算价格。

附加诊断只做精确有理数界、两个辅助可行性LP和932次保存特征的head矩阵计算，无新模型体、原Actor调用或world entropy。这些是后验机制诊断，不伪装成预注册主要结果。

## 8. 已完成与剩余缺口

| 问题 | 证据与状态 |
|---|---|
| Brier能否单独保护收益 | 真实no-sign反例；三约束条件已明确 |
| LP与训练是否同域同目标 | 同49坐标/box/目标的有限单配置比较完成 |
| 是否只是LP没求好 | exact gap≤4.84e−16，排除该局部目标的求解不足 |
| 教师选定分支能否共享实现 | exact正hinge下界，当前指定分支不可行 |
| 全部允许分支union是否不可行 | 当前证明不覆盖；独立后续开发研究不得混入本次确认 |
| learned保证是否覆盖独立law | 覆盖0/57579，analytic_joint真实退化，尚未解决 |
| 纯49参数严格非退化部署 | 开发producer失败、确认有world退化，未通过 |
| 在线投影是否同成本参数收益 | 额外父前向/guard已计账，不能如此归因 |
| 原生HIA编辑与owner回滚 | 独立工程产物需绑定实际body/seal；不替代科学quality gate |
| pocket4实盘NDU | 非此checkpoint、无此处实盘验证，不作主张 |

后续应区分：允许动作union的共享参数可实现性、可验证posterior不确定性，以及直接按完整路径风险目标选编辑。当前128确认世界已经曝光，不能供调参后再次宣称独立泛化。被拒候选未promotion到生产；没有把全部blocker宣布闭合。

## 9. 恢复与复查

新增公开代码和结果的逐文件SHA、ROG源路径、Git目标见PUBLICATION_ALLOWLIST.json。checkpoint、候选body、完整source closure、随机tape、NPZ及大型云shards不在白名单。

完整科学证据根：/home/qian-qi/hepta-belief-joint-7b12-v1.verified/full_scientific_evidence，3735归档成员已逐一核验。后续ChatGPT scratch清理没有影响ROG归档。报告与新增源位于/home/qian-qi/hepta-belief-joint-7b12-analysis。

analysis/analyze_results.py接受evidence与新的output目录，核PMF并导出统计；analysis/exact_fit_bound.py给出冻结数值目标界。selected_branch_feasibility.py、development_branch_replay.py和extract_case37.py为后验脚本，内含此次ROG根；若迁移，应明确调整路径并记录新脚本SHA，不改变科学输入/候选。

完整输入按原恢复说明和FROZEN_PROTOCOL复原，逐一核E6、parent/old head、history6032、source closure、封存动作表身份。精确界必须用JSON有理数字符串和原数值矩阵复核，不能从本报告四舍五入的数字重建。
