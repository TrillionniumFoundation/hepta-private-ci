# 三策略、两输入 interval LP：独立源码与符号审阅

## 结论与范围

限定最终交付的源码、原始字段投影、12个固定例及算术/资源合同，未发现影响正常求解或证书方向的确定阻断。primal/dual、上下可行集包含关系、baseline相关消去、同μ两顶点和零新增log的CE界均相符。

本独审未执行源码工厂、资格函数、实际LP、fresh verifier、模型或H。Root在审阅过程中另通知12例、一次真实solve及一次fresh verifier已通过，发表1275bee8aa594036ef01b129553135500b8c92c4。本报告不以通知替代源码审查，没有重跑或独立读取该新实际结果；原正负原件不改。

## 1. 固定来源与阅读

仓库TrillionniumFoundation/hepta-private-ci。索引54ccab752276d59c3bc4950cf604c79e6a1ef284，6466 B / c57dfd9a97976a69ed9a82575214a871ce6c77ea80441d63263df6d19b0efc71；清单3713e57a80a5935b7d2b96af4fef1708ad6bdedb，3204 B / 7b0615d8632614a32746147be083c0994cf648c53546ace88eedeb192ed0a344。

最终9 payload、清单、索引共95347 B；另读原六组投影、后到Root验收及原reward math/fold/compare共150893 B。合16对象246240 B，首末全文及bytes/SHA逐项相同。完整阅读203行core、102行资格、152行证明、各元数据和相关原producer三核；大数字原件按结构逐字段核对，没有求解。

core blob a5996ebf1080215d6911b2f8e746894631b5a674；资格blob 4b7f48b16dbe1a3aa909e1fdf29806b8d33a8747。逐对象pins见READ_IDENTITIES.json。

## 2. 实际六组输入接合

正常ref3877f1a5564515c334e349b77dc750515c9d65c7的SIX_CONTEXT_REWARD_INPUTS.json已独立全文读取，blob39ba5274734a56edf81170ed7a0d7c582e0ef897，115267 B / 0026a53657bb798832f42b69da347899556aac178c287485de04ef66e3e85485。其来源REWARD_RESULT为4313955 B / a363004fbe84ad26d1fbc66f29ee4d7626fda76cd562b6c59a8eaecbcc3bdc49。

逐字段核对结果：

- 六组固定baseline/mean600/full_root600各P0/P1，ID1059/205、label0/2，原组均complete且error=null。
- ACTUAL_CATALOG_INPUT每组复制的20个顶层字段全部等于原result；24个expectations完整有理记录、六个moment160记录原字串全部保留。
- 没有将comparisons.supports区间端点当成exact expectations，也没有从预览小数构造数据。
- ACTUAL_NUMERIC_PLAN两context、五项共同source/public/target/label SHA及六law SHA与原binding/target记录相等；label仅绑定离线评分来源，不作为常数root selector的输入。
- eta5、原binary64 fee精确比值、mass归一、已知linear路径/期望预算和physical/decoder未知null保持。
- 小输入32605 B、plan1613 B，共34218 B，没有删除不利策略。

后到正常ref08893881c38a8f4c2529129bf5fc7218fa95f589的ROOT_REVIEW.json同样独立读取：blobaf7a5bd2ff9f3fc216908c9dfecf72470ebe2cc0，3909 B / 613dd770a508b39219a7e568a62eaf8a49a21e817375c34efd6d2ba3f8b947de。H/request、终态/EOF、reward SHA和完整上游验收与addendum一致。旧RUN_PLAN/投影的pending是保留历史，后到addendum没有修改旧数值。

本审没有重新接收或计算4.31MB reward全原件/1920个exp。完整上游验收依赖已发表Root记录；被本包消费的六摘要及来源连接由本审独立核同。核心自己的schema/hash相等不替代此认证。

## 3. Baseline、上下方向与两个同μ顶点

π=(1−u−v,u,v)，u,v≥0且u+v≤1。完整policy的moment与普通物理概率期望按π线性混合；不混合参数、CE或图像。

build只为两个非baseline列建立差值。moment lower为L_a−U_0、upper为U_a−L_0；−Q/pixel/raw MAC从两个原exact比值先完整相减，再向160格floor/ceil。baseline系数固定0，未用U_0−L_0污染零步。gridDiff是candidate−baseline；负余数时floor减一，ceil=−floor(−a/b)，方向正确。

两输入Wε顶点恰为(513,511)/1024、(511,513)/1024。四指标各两行，加simplex三行，共11行。没有套用C512公式。质量取negative_quality；raw MAC进入硬行，normalized先与raw/18000精确交叉乘接合，不制造另一个舍入层的独立约束。

非负u,v保证FU⊆Ftrue⊆FL，且目标系数dL≤dtrue≤dU，故
min_FL dL·(u,v) ≤ min_Ftrue D(u,v) ≤ min_FU dU·(u,v)。
不要求误差独立。upper<0证保守候选严格改善；lower≥0结合baseline=0证无严格改善；区间跨0保留unresolved。两个bound-LP optimum本身不等于真实唯一最优。

## 4. 精确primal、dual与ratio

solveLP固定枚举55行对。det和两个Cramer分子正确；负det统一变号，分母保持正。每个非平行交点完整核11行Ax≤b。相同目标按有理坐标字典序，再保留原行序。

dual满足d+Aᵀλ=0、λ≥0；源码两个Cramer dual分子 b_a*d1−b_b*d0 与 a_b*d0−a_a*d1 符合此转置系统。二维顶点的最优法向可由至多两个tight法向表示，单法向情形可补零乘子；退化和零目标均不需要近似fallback。

verifyLP重核全部primal、全部dual非负、两条stationarity及
(d·p)*dual_den + (b·λ_num)*point_den = 0。
对min与Ax≤b，该dual下界为−b·λ，零gap符号正确。claimed objective另与2G缩放精确相等。fresh verifier从原输入重建两套矩阵，不信任输出的rows/trials。

同一μ下r=π0+(uA1+vA2)/A0。ratioAt下端用非baseline分子lower和baseline分母upper，上端相反；π0项精确消去，baseline=1时两端都等于1。moment下端严格正保证分母合法。

正分母线性分式在两个顶点凸包上的值，是baseline-moment加权的顶点ratio凸组合。分别取两个顶点lower的最大和upper的最大可包围真实最坏ratio。gain输出(1−r_upper)/5与(1/r_lower−1)/5，来自两条对所有正r有效的log界，负收益也不改符号。均匀根独立按(1,1)计算，没有混为分别最坏CE之差。

## 5. 十二例的独立符号预期

以下均是本审的源码/手算判断，没有执行资格函数。

| 用例 | 手核结论 |
|---|---|
| Q01_exact_feasible_mixture | quality/pixel给v≤u，simplex给u+v≤1，目标−u/4−v/2取u=v=1/2；D=−3/8，ratio5/8，CE界[3/40,3/25] |
| Q02_only_baseline | 两个非baseline的quality/pixel均变坏，强制u=v=0 |
| Q03_same_mu_cannot_use_mean_only | pixel均值虽抵消，μ0系数G/4>0强制u=0；full与baseline相同，字典序取baseline |
| Q04_correlated_baseline_and_interval_unknown | 非baseline差[−2/G,2/G]，L=−2/G、U=0；baseline ratio精确1，状态unresolved |
| Q05_negative_quality_sign_positive_fraction | −Q差+1/6；两行端分别1024 floor(G/6)、1024 ceil(G/6)，强制u=0 |
| Q06_full_column_and_negative_floor | full可行且严格更优，v=1，D=−1/2；负1/6的floor/ceil方向正确 |
| Q07_independent_full_certificate | fresh worker重建Q01问题并核完整certificate |
| Q08_wrong_context_ID | 第5组ID改变，在policy_context_order拒绝 |
| Q09_raw_normalized_mismatch | raw90与normalized91/18000在raw_normalized_join拒绝 |
| Q10_unknown_cost_is_not_zero | 未知费用填0在physical_unknown_preserved拒绝 |
| Q11_infeasible_primal | upper点u=2,v=0违反simplex，primal_rows拒绝 |
| Q12_negative_dual | primal合法但负乘子在dual_nonnegative拒绝 |

名称与RUN_PLAN全部一致。资格9次solve中6完成/3准入拒绝；3次verify中1返回/2指定拒绝，合7返回、5指定拒绝。实际阶段计划另加1次solve和1次fresh verify，总14次API。原资格/模型不被隐性重放。

## 6. 预算与失败范围

ASCII输入在解析前合计≤64KiB，verify证书也在同帽内。exact ratio分子/分母≤3584bit、单串≤900字符；加乘先核位宽，投影前交叉乘保守低于7400bit，原8192bit硬帽足够。160格及原指标范围与矩阵位界相容。

完整solve固定110 vertex pair和110 dual pair访问。交点枚举行检查最多1210，再加两套tight检查及证书各11行，正常最多1254 row checks。fresh verify为22行。每API保持200000计费算术调用、256 parses、4096 row checks；14次2.8M/3584/57344是注册上界，不是CPU指令数或已支付的实际费用。core输出1MiB、资格总输出16MiB；没有由源码上界推造墙钟或物理内存观测。

两项非阻断但必须准确标注的范围：

1. 正文“220 determinant尝试”实际应解释为110 vertex pair＋110 dual pair访问。primal非平行行对还有两个Cramer determinant，det()本体保守可至440次。实际pair计数和底层add/neg/mul计费仍分别受门控；没有把220作为错误的算术执行硬帽。无需因措辞改已冻算法。
2. 核心run捕获错误并返回rejected、first_error、phase、计费计数与complete=false，但不会返回solveLP局部全部partial trial数组。资格包装器在未预期状态/oracle失败时直接throw，不把其局部records作为结构结果返回。只能声称核心API失败账被返回；不能声称任意资格异常已持久化完整前缀。Root应保留原异常并禁止进入actual。这是现有纯函数范围，没有新持久化Owner。

正常结果保留上下LP、全部交点状态、原八hard残差、primal/dual、gap和比值界；可行无改善、包络未决、准入/算术失败分列。没有把不利full_root600列删除，也不因目标改善而隐去其硬门违约。

## 7. 保留的物理与总体目标边界

这是两个已曝光训练context、三条完整canonical law、原linear-MAC profile的有限目录。不是完整P1078/C512、heldout、共享NN全局最优，也没有root ticket实现或decoder等价。

root抽签、Q52 sampler、非线性/标量、decoder、交付完整费用仍为null。新增费用必须先进入每列moment/成本及条件law，不能填0；一般有理权重也不自动可由Q32实现。源码没有把同μ有限目录证书升级成实际全物理生成证书。

Root后到实际最优及严格列支配证据属于另一个已发表记录；本审不从通知重造数值，不重复求解。限定范围源码无需修改。

## 8. 动作

仅Git正常ref/blob全文读取、hash与字段相等检查、源码阅读、手工符号/有限复杂度核对、不可变审阅blob创建。没有H、host写入、ref/tree/commit、候选源码执行、资格、LP、模型、AD、exp/log或抽样。原冻结包与实际正负记录保持不变。
