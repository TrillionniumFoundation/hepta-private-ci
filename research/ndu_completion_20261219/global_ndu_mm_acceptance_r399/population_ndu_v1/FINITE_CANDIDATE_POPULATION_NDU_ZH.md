# 有限冻结候选的总体终值 NDU 保证：完整证明与接口契约

状态：SOURCE_ONLY 数学与接口规格。没有新候选、训练、solver、H、Rust 或 CI 执行；没有将任何旧实验认定为满足下述统计假设。

## 1. 对象、条件与一手来源

固定非空有限候选集 \(\mathcal K\)，大小 \(K\)，基线 \(k_0\in\mathcal K\)。每个候选是完整策略版本，不只是一次输出或参数 digest。
固定共同目标、输入总体、终止规则、费用口径与单位。每策略真实净终值 \(Y_k\in[L,U]\)，\(\beta\ge0,\delta>0\)，
\[
J_k=\mu_k-\beta\delta\{\sqrt{1+v_k/\delta}-1\},\quad
\mu_k=EY_k,\quad v_k=\operatorname{Var}(Y_k).
\]
“总体”是产生未来 episode 的概率 law；有限的是候选集合，不是假定总体只有已保存的样本。
候选和评价设计须在评价数据可见之前冻结。允许先训练、再冻结候选并使用独立评价集：以下陈述可条件于训练/冻结信息 \(\mathcal F_0\)，最后对它积分。
每策略有预先确定的 \(n_k\ge1\) 个条件独立同分布净终值；不同策略之间不要求独立。后文明确配对、缺失与数值条件。

一手依据是 Hoeffding (1963), *Probability Inequalities for Sums of Bounded Random Variables*, JASA 58(301), 13–30，Theorem 2、式(2.6)、印刷页16。[H63]
已直接查看原论文 PDF 第5页（零起始页4）的定理影像。出版商摘要页本次打开失败，未将摘要或二手讲义代作定理全文。
原定理对独立 \(Z_i\in[a_i,b_i]\) 给
\[
P\{\bar Z-E\bar Z\ge t\}\le
\exp\{-2n^2t^2/\sum_i(b_i-a_i)^2\},\quad t>0.
\]
对 \(-Z_i\) 再用一次并取并集可得双侧界。本稿只借用这个经典不等式；以下中心化矩、NDU误差、选择和接口结论在此逐项推导，不声称已见于原论文或具有首创性。

## 2. 同时均值与二阶矩置信事件

记 \(D=U-L,\ a=D/2,\ c=(L+U)/2,\ X_{ki}=Y_{ki}-c\in[-a,a]\)，
\[
m_k=EX_k=\mu_k-c,\quad q_k=EX_k^2,\quad
\hat m_k={1\over n_k}\sum_iX_{ki},\quad
\hat q_k={1\over n_k}\sum_iX_{ki}^2.
\]
同一完整样本的 \(\hat v_k=\hat q_k-\hat m_k^2\ge0\)，使用分母 \(n_k\)，不是 \(n_k-1\) 的无偏样本方差。
对 \(D>0,\ 0<\alpha<1\)，令
\[
t=\log(4K/\alpha),\quad
e_{m,k}=D\sqrt{t/(2n_k)},\qquad
e_{q,k}={D^2\over4}\sqrt{t/(2n_k)}.
\]
\(X\) 的区间长度为 \(D\)，而 \(X^2\in[0,D^2/4]\)。对两者各用双侧 Hoeffding 界：
\[
P(|m_k-\hat m_k|>e_{m,k})\le{\alpha\over2K},\quad
P(|q_k-\hat q_k|>e_{q,k})\le{\alpha\over2K}.
\]
对所有 \(2K\) 个事件取并集，概率至少 \(1-\alpha\) 的共同事件是
\[
\mathcal E=\{\forall k:\ |m_k-\hat m_k|\le e_{m,k},\
|q_k-\hat q_k|\le e_{q,k}\}.
\]
不需要两统计量相互独立，也不需要策略之间独立；不同 \(n_k\) 直接使用各自半径。
也可预冻结 \(\alpha_{m,k},\alpha_{q,k}>0\)，其总和不超过 \(\alpha\)，分别改用 \(\log(2/\alpha_{\cdot,k})\)。
半径可缩成 \(\min(D,e_m)\) 与 \(\min(D^2/4,e_q)\)：这些误差本来就确定不超过对应宽度，并非无依据截小区间。

## 3. 方差与 NDU 的统一误差

在 \(\mathcal E\) 上，由 \(|m_k|,|\hat m_k|\le D/2\)，
\[
|v_k-\hat v_k|
\le|q_k-\hat q_k|+|m_k^2-\hat m_k^2|
\le e_{q,k}+D e_{m,k}.
\]
定义 \(\phi(v)=\beta\delta(\sqrt{1+v/\delta}-1)\)。对 \(v\ge0\)，
\[
0\le\phi'(v)={\beta\over2\sqrt{1+v/\delta}}\le{\beta\over2}.
\]
所以 \(\hat J_k=c+\hat m_k-\phi(\hat v_k)\) 满足
\[
|J_k-\hat J_k|\le r_k:=
e_{m,k}+{\beta\over2}(e_{q,k}+D e_{m,k}).
\tag{1}
\]
这证明了根提出的误差式；不需要 \(\beta D\le1\)，也不要求方差有正下界。
可以将方差误差项再与 \(D^2/4\) 取小，因为两方差均在该区间；两种界的交集仍有效。
若 \(D=0\)，所有 \(Y_k=L=U\)，\(v_k=0,J_k=L\)，所有统计半径为零；不要计算含零分母的 Hoeffding 表达式。
若 \(\beta=0\)，\(J=\mu\)，二阶矩不是目标所必需；若接口仍计算它，必须如实计入而不能宣称风险项工作已发生。

## 4. 可实现的矩矩形外界与精确包络

下文省略下标 \(k\)。由统计事件得到
\[
\ell=\max(-a,\hat m-e_m),\ u=\min(a,\hat m+e_m),\quad
q_L=\max(0,\hat q-e_q),\ q_H=\min(a^2,\hat q+e_q).
\]
物理矩条件是 \(m^2\le q\le a^2\)。令
\[
I=[p_-,p_+]=[\ell,u]\cap[-\sqrt{q_H},\sqrt{q_H}],\quad
\mathcal M=\{(m,q):m\in I,\ \max(q_L,m^2)\le q\le q_H\}.
\]
真实矩在 \(\mathcal M\) 内。若收到的区间使 \(\mathcal M\) 为空，应报告不一致；应保留不一致状态、定位来源或区间计算错误，再修正对应输入。
令 \(s_-=\min_{m\in I}m^2,\ s_+=\max_{m\in I}m^2\)，跨零时 \(s_-=0\)。准确的矩域方差极值为
\[
v_-=\max(0,q_L-s_+),\qquad v_+=q_H-s_-.
\]
证明：给定 \(m\)，方差范围为 \([\max(0,q_L-m^2),q_H-m^2]\)，再对 \(I\) 取极值。
利用 \(J\) 对均值递增、对方差递减，易实现的外界是
\[
c+p_- -\phi(v_+)\ \le J\le\ c+p_+-\phi(v_-).
\tag{2}
\]
它忽略均值与方差的关联，故不必紧；可与(1)区间取交。

如需 \(\mathcal M\) 上的精确包络，定义
\[
f_q(m)=c+m-\beta\delta\{\sqrt{1+(q-m^2)/\delta}-1\}.
\]
对固定 \(m\)，函数随 \(q\) 非增；但对固定 \(q\)，未必随 \(m\) 单调：
\[
\partial_m f_q=1+{\beta m\over r},\quad
\partial_m^2f_q={\beta(1+q/\delta)\over r^3}\ge0,\quad
r=\sqrt{1+(q-m^2)/\delta}.
\]
例如 \(c=0,a=1/2,q=1/4,\beta=4,\delta=1\)，将 \(m=-1/2\) 增至 \(-2/5\) 会使 \(J\) 下降；故不能默认取矩矩形两个角。
当 \(\beta>0\)，下界精确为
\[
m_*=\operatorname{clip}\!\left(-\sqrt{{\delta+q_H\over1+\delta\beta^2}},I\right),
\qquad \underline J_{\mathcal M}=f_{q_H}(m_*).
\tag{3}
\]
其来源是凸函数 \(f_{q_H}\) 的唯一可能驻点及端点截取；驻点在可行区外时取最近端点。若 \(\beta=0\)，下界为 \(c+p_-\)。
上界令 \(g(m)=f_{\max(q_L,m^2)}(m)\)。在 \(|m|\ge\sqrt{q_L}\) 段它是 \(c+m\)，在中段是凸函数 \(f_{q_L}\)，因此
\[
\overline J_{\mathcal M}
=\max_{m\in T}g(m),\quad
T=\{p_-,p_+\}\cup(\{-\sqrt{q_L},+\sqrt{q_L}\}\cap I).
\tag{4}
\]
每段的最大值在端点，集合 \(T\) 覆盖这些端点；无须迭代优化器。

这些界对“仅已知此支持与矩矩形”的任意law是紧的：若 \(|m|<a\)，混合确定值 \(m\) 与均值同为 \(m\) 的端点law \(\{-a,a\}\)，可以取得任意 \(q\in[m^2,a^2]\)；端点 \(m=\pm a\) 只允许 \(q=a^2\)。这只是矩可实现性证明，不宣称某候选策略或物理输出混合能实现包络端点。
有理/浮点实现必须对对数、平方根、截取和(3)(4)值给向外包络；按显示小数直接代入不能保留置信含义。

## 5. 选择后有效、求解误差与安全替换

设最终有效区间为 \([\ell_k^J,u_k^J]\)。同一 \(\mathcal E\) 上所有区间同时覆盖，故任何依评价数据选择的 \(s\in\mathcal K\) 都有
\[
J_s\in[\ell_s^J,u_s^J],\qquad
0\le \max_{k\in\mathcal K}J_k-J_s
\le\max_{k\in\mathcal K}u_k^J-\ell_s^J.
\tag{5}
\]
选择后不需再乘一个 \(K\)；联合覆盖已支付有限集合的选择代价。

若实际评分 \(\tilde J_k\) 有确定数值误差 \(|\tilde J_k-\hat J_k|\le\nu_k\)，设 \(R_k=r_k+\nu_k\)。
求解器须针对同一完整集合保证 \(\tilde J_s\ge\max_k\tilde J_k-\varepsilon_{\rm solve}\)。
取真实最优 \(k^*\)，插入经验评分得
\[
J_{k^*}-J_s
\le R_{k^*}+(\tilde J_{k^*}-\tilde J_s)+R_s
\le\varepsilon_{\rm solve}+R_{k^*}+R_s
\le\varepsilon_{\rm solve}+2\max_kR_k.
\tag{6}
\]
统计、数值、求解误差分别列账。若求解器已有原经验目标的有效上下界，其gap可作已包含数值误差的求解误差，不重复加入。
只对已返回子集求argmax、把未返回候选当失败，或拿其它surrogate的最优性，不能直接满足此前件。集合之外的最优差距不在(5)(6)内；另有类逼近误差时须单独证明再相加。

对基线 \(k_0\) 与阈值 \(\tau\ge0\)，只在
\[
\ell_s^J>u_{k_0}^J+\tau
\tag{7}
\]
时声明：在共同统计事件与其它前件下，真实净NDU改善严格超过 \(\tau\)。
保守点值检验是 \(\tilde J_s-\tilde J_{k_0}>R_s+R_{k_0}+\tau\)。等号不支持严格改善。
最大化lower也受(5)保证，但未通过(7)时不能以经验点值更好代替安全替换。

“安全”仅指冻结目标的数值比较。真实CURRENT/CAS、权限、可行性、预算和回滚仍是独立前件；置信区间不签发部署授权。
费用须按同episode的随机联合关系进入 \(Y=Q-C\)。共同随机费用不能从方差中删去：若 \(C\sim Bernoulli(1/2),Q_0=0,Q_1=C-1/2,\beta>0\)，真实 \(Y_0=-C,Y_1=-1/2\) 的风险排序与删费后的质量排序相反。
替换本身若有未入 \(Y\) 的成本、延迟或状态变化，应重新定义净终值或证明额外误差；相同费用digest不能消除这项义务。

## 6. 配对、冻结与未完成样本

一个充分配对设计是：episode向量 \((Y_{1i},\ldots,Y_{Ki})\) 跨 \(i\) 独立同分布，同一向量内部可任意相关。
所以同episode共享输入、随机源或共同费用不会破坏上述联合界；同policy内部的采样前件仍须成立。
不同 \(n_k\) 可使用评价前规定的前缀或索引集，允许交叠。重复episode、同capture的相关窗口、同一持续隐状态、按结果提前停止/补样，都不能仅凭“多行”或不同ID认定为iid。
本契约不含依结果停止的time-uniform保证；如需那种模式，须另证置信序列或预声明有限检查时点的联合界。

候选版本在评价之前冻结是关键。若评价集参与训练、生成新candidate、挑选报告的候选集合或按结果删除episode，不能再仅按最终小 \(K\) 和completed样本数套本界。
冻结完整候选族之后再在其中选择是允许的；在评价上生成任意新网络/连续混合权重不自动属于该有限族。
本稿没有声称旧训练、验证、视频或保存law的数据满足这些设计条件。

Pending、Censored、Unknown都不是零净终值。只保完成样本得到的通常是 \(Y\mid completed\)，不等于目标law。
最小完整模式要求：每候选冻结的全部 \(n_k\) 个episode都有对应、同单位、同policy版本且已终止的净终值；拒绝缺行、重复、事后删行、未经批准的cohort变化。
全active Decision集合完整只能证明账本前缀的枚举完整，不能证明iid、外部总体覆盖或所有费用已经结算。

一个可单独实现的保守扩展是：预先计划的全部 \(N_k\) 个潜在净终值确实存在且iid，并能逐条提供必含真值的区间 \([l_{ki},u_{ki}]\subseteq[L,U]\)。
对缺失行可用整个已证明支持盒，但不能据此宣称有实际观测或付费回执。其成立依赖真净终值定义和支持界；尚不知最终费用上限时不能使用。
令 \(z_{ki}^\pm=l_{ki}-c,u_{ki}-c\)，对潜在完整经验统计量有
\[
\hat m_k\in[{1\over N_k}\sum_i z_{ki}^-,{1\over N_k}\sum_i z_{ki}^+],
\quad
\hat q_k\in[{1\over N_k}\sum_i\min_{x\in[z^-_{ki},z^+_{ki}]}x^2,
{1\over N_k}\sum_i\max_{x\in[z^-_{ki},z^+_{ki}]}x^2].
\]
再在这两个区间两端加减以 \(N_k\) 计算的Hoeffding半径，接第4节即可。
因为潜在完整样本统计量被确定包含，删失机制可依赖结果而不需要另假设MCAR；概率界应用于潜在完整iid样本，绝不是completed-case样本。
这项扩展没有被当前 exporter 实现或认定可用；若潜在样本/净终值/支持前件无来源，状态应为未闭合。

## 7. 单位与可审的有限精度实现

若净终值单位是 \(u\)，则 \(m,e_m,J,\tau,\varepsilon_{\rm solve}\) 为 \(u\)，\(q,v,e_q,\delta\) 为 \(u^2\)，\(\beta\) 为 \(u^{-1}\)。
即使全部量已无量纲归一化，也须冻结尺度，不能直接接另一单位的费用或方差。
正尺度变换 \(Y'=sY+b,\ s>0\) 同时取 \(\delta'=s^2\delta,\beta'=\beta/s\)，才有 \(J'=sJ+b\)，误差亦按 \(s\) 缩放。

主文是实数公式。保存FixedQ32/FP原字值的精确有理数只保证该字值目标的算术，不自动保证物理真值无误差。
对数/平方根近似须向外；经验固定容差不是置信度或数值误差证明。

可选纯有理保守半径：对精确有理 \(0<\alpha<1\)，选整数 \(T\ge1\) 满足 \(4K\,2^{-T}\le\alpha\)。
给每策略有理 \(\rho_k\ge0\)，核 \(\rho_k^2\ge T/(2n_k)\)，取 \(e_{m,k}=D\rho_k,e_{q,k}=(D^2/4)\rho_k\)。
因为 \(e>2\)，联合失败概率至多 \(4Ke^{-T}\le4K2^{-T}\le\alpha\)。可再按第2节作确定宽度截取。
它比对数公式保守，是可实现选项；未运行或验证任何具体资源帽下的实现。
可先实现(1)(2)及有向风险根，再单独接精确包络。无论采用何法，都保存舍入界和拒绝前缀，不因区间太宽而删样本或改参数凑接受。
若原观测只以额外失败概率 \(\eta\) 被区间覆盖，应另计总失败预算（并集至多 \(\alpha+\eta\)），不冒充第6节的确定包含输入。

## 8. Owned scalar exporter 的最小真实接入契约

已审固定来源是main554上的exporter包331f41f637284f90ad153c450cf5094fe0898fba，消费者补充de5b75bebd41800d7298117b6a822486cbd87707。
实际路径为 codex-rs/hepta-agentd/src/shared_terminal_scalar_export.rs；接口包括OwnedScalarExportRequestV1、FrozenOwnedScalarExportV1、OwnedScalarObservationV1。
同writer freeze→read保留原记录、完整active Decision cohort、原单位和Pending/Censored/Unknown。
Terminal只称UnclassifiedObservedScalar；CreditBatch保留来源，不等于paid cost。

拟新增的消费层须接以下冻结对象。这是新接口建议，不是声称仓库已实现：

| 字段组 | 必需内容与拒绝边界 |
| --- | --- |
| comparison | 唯一候选列表、基线、共同objective/终止规则、原支持与单位来源、β/δ/阈值 |
| policy | 代码/参数/checkpoint/控制器版本、随机性和停止规则；评价中变化须拒绝 |
| sampling | 评价前cohort、每策略计划n、采样单位、配对索引、独立/同分布设计来源 |
| terminal | 全episode索引、原记录/字值/时间/来源及状态；未分类值不得标net_terminal |
| cost | 真实质量与全部费用的同episode联合对齐、单位换算和结算状态 |
| arithmetic | 原统计量、α分配、半径构造、向外数值界与失败前缀 |
| selection | 所选版本、完整K的经验求解误差、统计区间及(5)(7)实际比较 |
| owner | currentness/撤回/可行性/预算/CAS证据，独立于统计比较 |

第一模式仅接全部预定episode已取得真实净终值的完整cohort。
否则明确报告未分类scalar、费用未结算、cohort不完整、iid设计无来源、candidate未预冻结或支持界无依据，不将声明或digest当实测。
第6节缺失模式须独立实现与审阅；不能把Unknown/Pending/Censored转0或改为completed子集。
撤回后须重查真实owner，不悄悄改n/cohort/receipt维持旧结论。immutable导出是历史事实，不是持续current授权。

建议结果名为ConditionalFiniteCandidateNduBoundsV1，保全输入身份、全部矩/方差/J区间、统计失败预算、数值界、求解界、selected版本和未闭合前件。
可返回under_declared_assumptions的数值比较；不能从它生成actual_coverage_verified、paid_cost_verified或policy_activation=true。
真实语义/采样/付费证明由对应owner提供，正常授权及CAS在比较后另行完成。本稿没有替这些owner签发任何证据。

## 9. 特殊缺失公式与论证边界

若中心化支持为 \([-a,a]\)，冻结cohort共 \(n\) 条，恰有 \(k_{\rm miss}\) 条无精确值，已知行和为 \(S_m\)、平方和为 \(S_q\)，则第6节化为
\[
\hat m\in[(S_m-k_{\rm miss}a)/n,(S_m+k_{\rm miss}a)/n],\quad
\hat q\in[S_q/n,(S_q+k_{\rm miss}a^2)/n].
\]
这是未知完整样本统计量的确定包络，仍使用原 \(n\)，之后膨胀 \(e_m,e_q\) 接矩矩形；缺失机制任意不改变包含关系。
前提仍是真净终值在该cohort逐条预定义且具有证明支持。当前UnclassifiedObservedScalar以及不确定paid cost不满足这个语义前件的自动推论。
当全部缺失时包络通常只能给宽的支持信息；不得把“界有效”解释为有收益、可替换或已有观测。

本文新工作是把经典独立有界和不等式组合到：中心化二阶矩、NDU的显式误差与精确矩包络、有限集合选择/求解/安全替换、完整cohort缺失和真实owner接口。
它不提供普适神经网络总体泛化、非IID置信序列、未观测动作支持、真实成本结算、生产激活或对现有实验的追认。
本交付没有执行任何candidate、训练、测试、solver或新资格；所有式子是解析推导，不是有限菜单PASS。

## 来源

[H63] Wassily Hoeffding, “Probability Inequalities for Sums of Bounded Random Variables”, Journal of the American Statistical Association, 58(301), 1963, pp.13–30. DOI: https://doi.org/10.1080/01621459.1963.10500830 .
本次直接查看的一手原文影像：https://www.cs.rpi.edu/academics/courses/spring06/random/hoefding.pdf ，印刷p16 / Theorem2 / (2.6)。
只采用该原定理及其取负后的双侧版本；其余各式证明均在本文给出。没有整篇转载或把二手解释当作原证明。
