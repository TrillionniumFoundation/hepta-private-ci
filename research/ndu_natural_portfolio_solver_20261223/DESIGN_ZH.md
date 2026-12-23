# 固定生成器上的有限输出组合求解器

**可先实现一个有严格作用域的控制子问题：输入已审的完整公开历史后验图，在固定生成器、训练 cohort、预算和 terminal-only entropic CE 下，求连续公共策略的 LP 或原 16 格计数格式的公共表策略。** 两个策略类须分别标记，不能冒充共享神经模型或一般递归 NDU 的全局最优。

本文只读取源码、schema 和既有数学说明，没有打开真实后验输出、自然 bank、媒体或训练结果，没有运行求解器。已冻结的 32 步能力恢复协议及任何已有科学源不修改。

## 1. 已有理论和实际接线

[QUALITY_FEASIBILITY §7](../ndu_natural_phase_20261223/QUALITY_FEASIBILITY_AND_TRAINING_ZH.md) 已给出 occupancy-LP 等价性；[OBSERVABLE_POSTERIOR §1–8](../ndu_natural_model_law_20261223/OBSERVABLE_POSTERIOR_ZH.md) 已证明公开历史后验、精确非二进制质量及 t16；[FRAMEWORK §7–10](../ndu_continuation_20261223/FRAMEWORK_ZH.md) 已区分仿射 NDU、熵特例与一般递归。这些不是本文的新结果。

本文新增的是实际 schema 到求解矩阵、完整可行性/最优性证据及可执行接口的设计：

| 已有对象 | 可用字段及边界 |
|---|---|
| a237 PosteriorModel | cohort、source_laws、decision_states、root_distribution、posteriors、conditional_laws、terminal_public_state_id、fixed_actor_projection |
| PublicDecisionState | 完整 PublicHistory、ActorObservation；model_identity/public_state_id 仅作全局绑定和寻址 |
| ActorInputs | 只有 history、observation；没有 context、目标、隐藏 sign 或来源标签 |
| PublicConditionalLaw | 五动作之一、原 actor units、完整 ConditionalAtom；model_mass 为精确 Fraction |
| ConditionalAtom | 配对 original_atom、公开 successor、私有 source/successor_source；不可分别平均奖励与后继 |
| 59df 每批原件 | 八份 original_trees、TYPED_LAWS、POSTERIOR、FIXED_ACTOR_PROJECTION、BINDING_AND_COVERAGE |

来源为 [types](../ndu_natural_posterior_20261223/posterior_types.py)、[constructor](../ndu_natural_posterior_20261223/posterior_constructor.py)、[driver](../ndu_natural_posterior_driver_20261223/posterior_driver.py)。接入须绑定完整 SHA：posterior a237258c11ed076f763fd7d7c4f9337f91e1bc2308d42732b33ab512caffe889、typed law 5eb39b93ad50763872155fff4e702c4c944e817891ce225bd6c35644d48323b0、driver 59df215de5342c681cb44c3eaf0c04fdc597591b41df1daca12654af87907236、reader b86afcde5c42a76e519301ecbeb2fc80dcb0b43551a4390d65de9bd967e75665。

## 2. 固定模型与信息边界

令 $\mathcal H$ 为完整公开历史状态集合，当前每状态保留五动作，剩余 refinement 预算为 2 或 1。refinement 严格减预算；STOP 终止并保留未用预算；预算耗尽后没有新 actor 决策。

根公开组分布为 $\rho$。核 $K(e\mid h,a)$ 是模型概率质量，不是样本频数。每个原子保留公开后继 $s(e)$；终端还保留私有来源/cache、逐模态质量 $q_{em}$、失败指示 $f_e$ 和净回报 $r_e$。非终端 $r_e=0$；终端一次支付完整 $G-\mathrm{fee}$，continuation 为零。

当前图至多 72 个公开决策状态、360 个状态动作，共 648 个来源原子，其中 64 非终端、584 终端。公开合并会减小状态数，不能预填某次实际分组数。8192 只保证**原固定 actor** 的投影分母；任意新有理策略的叶质量不必仍在该格上。

更换公共策略时后验保持不变，依赖固定物理核、完整公开动作/观察历史、决策前零累计奖励。同一历史内原 actor 乘积是共同因子，条件化时约去。允许零概率动作时，未到达历史的核来自已覆盖物理来源的反事实定义，不是已经观察的事件。

奖励表只供离线训练模型/评价。默认拒绝 eval prefix 进入训练或 actor 工件模式。目标知情 held-out 诊断若另行允许，应使用独立模式，不能称部署策略。禁止按 private occurrence/context/sign 选动作，禁止只按当前 latent 并组，禁止把来源/cohort 标签作为特征。全局模型 SHA 可以是工件兼容性门；实际查表键必须由 ActorInputs 重新构造，未知键明确拒绝。

## 3. 连续公共策略的 occupation-LP

令 $x_{ha}\ge0$ 为实际物理 law 到达历史 $h$ 并选动作 $a$ 的质量，$d_h=\sum_a x_{ha}$。有

$$
d_h=\rho(h)+\sum_{g,a}x_{ga}
\sum_{\substack{e:s(e)=h\\e\ {\rm nonterminal}}}K(e\mid g,a),
\qquad
t_e=x_{h(e)a(e)}K(e\mid h(e),a(e)).
\tag{1}
$$

图无环、预算有限、全部分支终止，故 $\sum_{e\ {\rm terminal}}t_e=1$。这些是物理质量；不能用乘了 $e^{-r}$ 的风险倾斜质量检查失败率或普通模态均值。

保留原正支持的连续类 $\Pi_{\rm floor}$ 满足 $\pi_a(h)\ge1/16,\sum_a\pi_a=1$，对应线性条件

$$
x_{ha}\ge d_h/16.
\tag{2}
$$

另外固定终端失败谓词及全局约束：

$$
\sum_e t_ef_e\le\delta,\qquad
\sum_e t_eq_{em}\ge\ell_m,\quad m=1,\ldots,4.
\tag{3}
$$

$\delta=0$ 是每个正质量终端的硬完成；平均模态下界不表示逐输出达标。若要逐终端质量阈值，须另将违约条件编入 $f_e$。谓词、$\delta$ 和 $\ell_m$ 均在实际求解前固定。

固定风险参数 1 的 terminal-only CE 最大化等价于

$$
\min_x Z(x)=\sum_e t_e e^{-r_e}.
\tag{4}
$$

约束系数全为有理数，指数只在固定实数目标系数中。须先混合全部 context 的终端质量，再求一个 CE，不能平均各 context 的 CE。

**命题 1。** 式 (1)–(4) 与固定有限模型上的连续随机公共策略精确等价。给定策略可前向得到 occupancy；反向对 $d_h>0$ 取 $\pi_a=x_{ha}/d_h$，零访问处任取合法策略。拓扑归纳恢复相同完整 law。有限可行多面体紧，非空时最小值可达。因此 LP 的全局最优性只属于这一固定模型、策略类和约束。

原全正支持下所有列出的状态都可达。若将来去掉 floor，零访问处理和合法菜单必须另定。全局机会/均值约束还耦合不同历史：最小版本输出完整承诺表；中途重规划不能忘掉已分配风险/质量预算，重新套用根阈值。

## 4. 不用指数计算即可确定的不可行性

**命题 2。** 仅看硬完成、保留每动作至少 $1/16$ 时，可行当且仅当所有 584 个来源终端都完成。因为根 prior、物理核及全部动作质量均正，任何失败来源在所有允许策略下都具有正质量。若全部完成，则任一策略的失败质量为零。其他模态均值约束仍可能使整体不可行。

当前每个具体 context/创新来源的最小无条件质量为

$$
\begin{array}{ll}
\text{根 STOP:}&(1/8)(1/16)=1/128,\\
\text{一次精修后 STOP:}&(1/8)(1/16)(1/2)(1/16)=1/4096,\\
\text{两次精修:}&(1/8)(1/16)(1/2)(1/16)(1/2)=1/8192.
\end{array}
\tag{5}
$$

该界同时适用于连续 floor 类和 16 格类，不因后验出现 $1/3$ 或 $1/6$ 而改变。有失败终端时 $\delta<1/8192$ 必不可行；大于该数不是充分条件。全部根缓存未完成时根 STOP 总失败质量至少 $1/16$；若只有 prior 总质量 $p$ 的根缓存未完成，则至少 $p/16$。

所有可达文字头都为空时，任何固定生成器控制都失败。改变 decoder、初值、支持、预算或增加修复动作是另一个模型，不能隐藏在 fallback。更精细的最小失败率可将 LP 目标换成 $\sum_e t_ef_e$，完全用有理数求解。无 floor 新策略类可作安全动作反向可达性，但不适用于原全正支持。

## 5. 16 格公共表与连续 LP

定义

$$
\Pi_{16}=\{\pi(a\mid h)=k_{ha}/16:\ k_{ha}\in\mathbb Z_{\ge1},
\ \sum_{a=1}^5k_{ha}=16\}.
\tag{6}
$$

每历史共有 $\binom{15}{4}=1365$ 个候选向量。这是原计数**格式允许的自由公共表**，没有附加共享 neural actor 的可实现性条件。

### 5.1 无耦合约束时两类的最优值相同

对后继指数矩，令

$$
Q_a(h)=\sum_e K(e\mid h,a)
\begin{cases}e^{-r_e},&e\text{ 终端},\\M(s(e)),&e\text{ 非终端}.\end{cases}
$$

若无额外跨状态 chance/模态均值约束，或已证明所得最优表也满足它们，则

$$
\min_{\pi\in\Pi_{\rm floor}(h)}\sum_a\pi_aQ_a
=\frac{\sum_aQ_a+11\min_aQ_a}{16}.
\tag{7}
$$

证明是先给每动作 $1/16$，再把余下 $11/16$ 放在最小矩动作。该极点计数为一个动作12、其余1，恰属于 $\Pi_{16}$。反向归纳得到两个表策略类的相同最优值。它正是已有 oracle/t16，不应泛化成“所有整数问题都困难”。

数学递推需 $O(E+5|\mathcal H|)$ 次核求和/比较，当前 $E=648$；区间重叠时保留数值上下界，不捏造唯一最小动作。硬完成已被排除时，不能继续把无约束最优称为可行解。

### 5.2 全局约束会产生真正的整数区别

LP 未包含

$$
16x_{ha}/d_h\in\mathbb Z.
\tag{8}
$$

连续 LP 不可行可以排除 $\Pi_{16}$；连续 LP 可行不能证明 $\Pi_{16}$ 可行。LP 最小指数矩是离散最小矩的下界，其 CE 是离散最大 CE 的上界。

一个与原质量/费用形式相容的单剩余步例子：缓存质量为 $(0,1,1,1)$，四输出均结构完成；三个非文字精修不改质量；文字精修改成 $q_T=1/63$。STOP 回报为 $9/64$，非文字精修为 $5/64$，文字精修为 $r_T=5/64+5/(8\cdot63)<9/64$。

若要求该条件问题的文字均值至少 $1/630$，则 $\pi_T\ge1/10$。连续最优取 $\pi_T=1/10$，另三个精修各 $1/16$，余量给STOP；16格最优必须取 $\pi_T=2/16$，故把更多质量从更好STOP移到较差文字精修，指数矩严格更大。这是源级条件反例，不是对实际八行结果的陈述，也未被执行。

直接舍入连续表会改变后继 occupancy，不能保证约束继续成立。开始时混合若干16格表，按公开历史条件化后的动作概率也可能不再是 $k/16$；不能借这种混合偷偷移除式(8)。

### 5.3 完备离散方法和停止边界

可固定历史顺序，对1365计数向量作 branch-and-bound。已固定节点加入 $x_{ha}=(k_{ha}/16)d_h$，未固定节点使用连续floor LP；每节点给可靠下界或不可行证据。完整表按有理核前向传播，核全部约束及目标上界。

最坏枚举量 $1365^{|\mathcal H|}$，不承诺72状态实用。资源截止须返回 incumbent 和未探索分支的全局下界，或“尚未找到可行计数表”，不能冒称最优/不可行。无耦合约束走式(7)；连续最优所有正访问比例若恰在16格上，可验证后继承相应界。

即使穷尽 $\Pi_{16}$，仍未证明同一组 neural 参数能实现该表。原 bounded-logit/softmax/整数化和跨节点共享继续约束实际actor；改变encoder/phase/head也改变核及分组。因此不能把表策略最优标成827147坐标神经模型的全局最优或BP-free。

## 6. 数值系数和可独立验证的界

最小新profile固定 $\eta=1$、discount=1，以 original_atom.net_reward_exact 为目标，保留原Q32作回溯。若另选Q32目标，应另标；每策略CE偏差至多 $2^{-33}$，两个策略比较最多支付 $2^{-32}$。

令 $a_e=e^{-(1+r_e)}$，则

$$
\bar Z=\sum_e t_ea_e=e^{-1}Z,\qquad U=-1-\log\bar Z.
\tag{9}
$$

$r_e\in[-1,1]$ 使指数参数在 $[0,2]$，可复用已审 [audit_interval.exp_negative](../ndu_natural_phase_20261223/audit_v1/audit_interval.py) 的有理向外包围及 negative_log。新聚合必须接精确Fraction；**不能复用原 enclosure 的584个正整数/8192外层合同来伪装任意新质量**。

旧Taylor79/80、256bit、log512是固定精度。要求超过可证明精度时返回精度不足；不事后改旧核。任意新eta、隐藏中间reward或区间范围均需另一profile。

若 $a_e^-\le a_e\le a_e^+$，对同一有理可行域解两个有理目标：

$$
L=\min_x\sum_e t_ea_e^-,
\quad x^+\in\arg\min_x\sum_e t_ea_e^+,
\quad U=\sum_e t_e(x^+)a_e^+.
\tag{10}
$$

则 $L\le\bar Z^*\le\bar Z(x^+)\le U$。因终端质量和为1，将下界LP最优点代入上界目标可得

$$
U-L\le\max_e(a_e^+-a_e^-).
\tag{11}
$$

真实最优CE与返回策略的gap至多 $\log(U/L)$，用既定有理log包围独立核定。若只得到合法dual下界而未精确解完下界LP，仍有正确包围，但不自动继承式(11)的宽度保证。

标准形式 $Bv=b,v\ge0$ 中，保存全部矩阵和行列来源。有理dual $B^\top y\le c^-$ 给出下界 $b^\top y$；有理primal逐项可行给出上界候选。不可行证据可以是

$$
B^\top y\ge0,\qquad b^\top y<0,
\tag{12}
$$

因为任何可行 $v$ 都会同时要求 $y^\top Bv\ge0$ 与 $y^\top b<0$。这是精确Farkas证据，不需exp/log，也不信任浮点“optimal”字符串或近似零residual。

完备有理算法可用精确消元/phase-I simplex；或用外部LP只提出basis/dual，独立有理程序重建核验。遍历基本解也终止：rank为$r$、变量数$n$时粗界为 $\binom nr O(r^3)$ 次有理算术，不是性能承诺。最多五项全局约束时，初始占用变量至多360；增加floor/全局slack后至多725变量、437行，冗余由精确秩处理。

区间未分离时只报已证gap。精确最优需目标相等的合法证明或完整比较证据；“浮点相同”不是平局证明。整数搜索也须保留所有安全剪枝及剩余下界。

## 7. 最小 typed solver 合同

实现分两层。原件准入层读取外部 SHA 绑定的 59df 完整终态、manifest、原审计与科学包；数学层只接不可变、已验证的有限图。调用者传入一个 passed=true 字符串，不构成准入。

| 类型 | 必需字段和拒绝条件 |
|---|---|
| VerifiedPosteriorBinding | 原 driver/source/audit/archive/checkpoint SHA、process exit、batch prefix、完整原件清单和准入模式；默认只允许 train/pilot train 前缀 |
| FinitePortfolioModel | 全部公开 history/observation、root prior、五动作配对核、终止 sink、预算、来源 law 身份、奖励表示、固定风险 profile |
| TerminalAttributes | 原 source leaf/cache 的四质量、完成谓词及目标/输出来源绑定；私有字段，只供离线评价 |
| PublicCountPolicy | 每个公开 ActorInputs 键对应五个正整数、和16；完整模型兼容性门及未知键拒绝 |
| SolverResult | 明确策略类、状态、完整策略与物理叶质量、精确约束、目标包围、可验证下界/不可行证据及资源状态 |

TerminalAttributes 不能由 terminal_quality 单一聚合值反推四模态分数。应从原树和完整终端 cache 的 payload IDs 取已审字段；必要时调用固定 b86 解码审阅属于另一个明确检查步骤。新 solver 不凭来源哈希声称重新执行了神经网络、codec 或目标隔离。

所有 Fraction 以整数分子/正分母无损序列化；全部嵌套 tuple/bytes 和字段类型实际检查，不能只套 frozen dataclass 外壳。核保留一般有理条件质量，禁止转为 Q32、16格或伪造 iid 观测次数。

建议接口为：

~~~python
admit_original_posterior(directory, *, expected, batch_prefix, purpose)
build_solver_model(binding, *, completion_contract, constraints, reward_profile)
solve_floor_count(model, *, required_ce_gap)
export_occupation_lp(model, *, constraints)
verify_solver_result(model, result)
make_public_actor_table(model, result)
~~~

最小候选先实现式(7)和精确可行性检查。若无约束候选不满足全局条件，只返回必要不可行证据或“需要约束求解”，并可导出 LP；不把某个失败候选误称整个约束问题不可行。通用有理 LP、分支定界和实际神经 actor 拟合是不同后续组件。

后验核不使用 retained_actor_units 作为物理概率；该字段只用于原策略对齐。新表须显式标成对旧固定生成器的反事实控制。原 checkpoint 包含旧 actor，新表不等于已经在该 checkpoint 上执行过的行为。前向投影仍先合并到同一个公开 child 的来流，再使用其后验，不能将整个 child 后验重复附到每个隐藏来流。

公共 actor 工件不得带 TerminalAttributes、私有 context、目标或 hidden sign。表的完整模型兼容 SHA 是全局运行门，不作为每请求可学习特征；查表依据完整公开历史及实际观测。遇到新历史应拒绝或转入另行冻结的 fallback，不能临时调用目标奖励表。

## 8. 必须保留的验证证据

首先做源级、标准库合成资格，不读新自然数据。应覆盖：

1. 完整五动作菜单、未知动作拒绝、预算严格递减、每条件核和根质量精确归一；固定 actor 回投全部584来源与8192单位。
2. 公开碰撞后的 1/3、1/6 条件质量；相同 latent 但不同公开历史不得合并；来源私有标签不进入 actor 键。
3. positive STOP 的硬完成不可能性、精确最小失败率、模态均值必要上界；一个候选失败不等于约束类不可行。
4. 无耦合时 floor 与16格的相同值；约束反例证明二者一般不同；共享 NN 可实现性未被检验的明确标签。
5. 每个指数系数的外包围、全部物理叶质量和精确约束；有理 primal/dual/Farkas 独立核验；区间重叠不伪造唯一动作或零 gap。
6. 原件外部身份、创建新输出目录、完整失败前缀、原 stdout/stderr、资源上限和终态；不能把部分输出中的 passed 字段当完整成功。

真实接线后的原件包括输入/源码前后身份、完整公开图与私有来源、全部终端属性、LP 行列含义、系数上下界、策略及584叶质量、约束余量、最优性/不可行证据或搜索 frontier。正式结果须同时显示各模态均值、joint G、费用、终止深度和 STOP 份额，不能把单纯减少精修费用写成内容质量提高。原 fee 没有 phase 墙钟成本；实际求解和部署计时另报。

返回状态至少区分绑定拒绝、profile 不支持、已证不可行、可行且 gap 有界、所需约束求解尚未实现、精度/资源截止。第一次失败及完整历史保留。该资格是固定模型后处理，不是新的生成质量实验，也不改变32步训练协议。

## 9. 一般递归 NDU 的边界

当同一风险参数 $\eta$、discount=1，且递推确为

$$
U(h)=-\eta^{-1}\log
\sum_a\pi_a(h)\sum_eK(e\mid h,a)
\exp[-\eta(r_e+U(s(e)))],
\tag{13}
$$

指数变换 $M(h)=e^{-\eta U(h)}$ 可线性递推。当前决策前 $r_e=0$、终端一次结算，特别得到式(4)。这依赖同一 terminal entropic 目标，不只是函数名叫 NDU。

若把 $\beta U(s)$ 放进相同 CE 且 $\beta\ne1$，变换后一般出现 $M(s)^\beta$；不能直接使用此线性 terminal LP。若改成根处对折扣总回报的预承诺 CE，可尝试扩展时间/累计状态，但必须另证它与目标递归的等价性。隐藏累计奖励也可能要求风险敏感信息状态，不能直接沿用当前普通后验。

一般 Duffie–Epstein 风格 driver 依赖 continuation、风险项或其他偏好参数时，应保留其自己的 Bellman/BSDE。除非证明共同的单调仿射化变换，不能替换成固定 $e^{-r}$ 目标。仿射期望 NDU 可以有另一个线性奖励 LP，仍不是本指数目标。若奖励包含依赖 $\pi$ 的 path-log/KL 项，目标系数随策略变化，也不再是式(4)的固定线性函数。

联合训练 generator 会改变奖励、后继核、公开分组和可行性；离线固定图的全局求解最多提供该轮控制基线、critic 目标或适当策略类的界。它没有关闭全模态模型联合训练、一般递归 NDU、共享 NN 最优性或 BP-free 的问题。HIA 可承接明确限定的整数计数、预算账本、查表或合格化有限算子，但本文件没有声称整模型原生接线已完成。
