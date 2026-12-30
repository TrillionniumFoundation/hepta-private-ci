> 交付状态：当前锁定源码、纯数学结论与K定义澄清均通过独立静态审查。本文件是面向阅读的汇编，冻结数学原件、旧稿、差分、八份Git原字源码与全部审查原件保留在配套私包。
> 冻结正文 SHA256：c41ded0bc4b706c3d5ff157beb62805148dfabf8991d31df76bbf7c6e1862569。终审 SHA256：534445d92738f0b00f6bd0863fa2fcbf240dfea6294db00b2fb0bfb004642902。
> 本阶段没有运行模型、Actor、DP、求解器、Rust接口、HIA或新训练；它为后续NDU接口接入提供正确数值与目标合同。

# 当前 NDU 与权重编辑的目标绑定：量化比较和实际接入边界

本稿以 2026-12-21 当前 main 6007681c4e37a4d99ea03890a670628737e0cb5f 为源码依据。它是纯源码核对和数学推导，不含新模型、Actor、DP、参数候选、训练或原生执行。独立数学审查与实际互操作另列，不能把本文当作已完成的质量准入。

## 1. 已核的当前源码

| 源码 | 当前 Git blob | 与原 dd25 审计关系 |
| --- | --- | --- |
| docs/learning/NDU_FBSDE_SPEC.md | d7ecc62df03eb1cf9456787b5cc7d916c414b258 | 完全相同 |
| codex-rs/hepta-ndu/src/recursive.rs | e471d92e69c160f9f5c82727e1ce6b7a1be0ed2d | 完全相同 |
| codex-rs/hepta-ndu/src/group.rs | 5557036931785474c250d74253cac1226d8104fe | 完全相同 |

这三件由 GitHub API 在当前 main 原字取回。当前仓库新增提交不表示这三个NDU契约已改变。完整随机FBSDE规格与当前标量零噪声递归函数必须区分。

原 recursive.rs 接收1至512个有序事件，固定外部目标、episode、系数、单位、独立terminal结果及上下界的身份。每事件含instant、discount、event和preference身份；discount限制在[0,1]。它反向执行Q32 ties-to-even乘法、整数加法和同一上下界截断，并返回全部值与projection次数。身份摘要由调用方提供；纯函数自身不验证外部观测者或行为真实性。

## 2. 候选选择并不等于六动作 argmax

Q147核的规则是按数字动作0…5取第一合法最大分数，动作0在原任务中为STOP。group.rs的规则不同：它先按net选择合法非abstain候选，同分按candidate_id字典序；只有剩余物理预算为正、net严格为正且严格超过abstain的net时，才建议继续，否则建议abstain。

其中net=continuation_value−current_value−cost−risk，四项均为调用方给出的Q32值。cost和risk要求非负；实际物理预算以microseconds另计。group入口并不从模型权重推导这些数，也不把cell.value或uncertainty自动变成校准好的质量界。

因此不能把六个Q分数直接填入该候选接口并声称原策略等价。尤其是：

- 权重编辑的abstain应代表保持既定baseline artifact，不自动等于任务动作STOP。
- 若Q已经包含后继费用，再填入同一费用会重复扣除。risk额外惩罚也会改变原目标。
- 数字动作tie和候选ID字典序tie是两套约定，adapter必须明确映射。
- 物理计算时间与效用cost是不同单位；一个微秒预算值不能直接填进Q32效用栏。
- 固定177世界的均值、pocket4预测的负raw Brier以及一般递归NDU是不同估计对象，不因同名utility就可互换。

## 3. 对权重候选的一个明确特例

在外部目标、单位、数据窗口和估计方法都固定的候选级比较中，可以令current_value表示baseline效用，continuation_value表示候选效用，cost/risk仅表示该固定效用合同规定的新增项。保持baseline候选的current与continuation相同，额外项为零，其net为零。于是group建议继续恰要求估计的净改善严格为正，且资源还有余量。

这只是如何正确表达一个已定义的候选级比较，不证明估计正确，也不完成原规格要求的独立未来candidate LCB > baseline UCB、旧任务保留、支持与其他门。已花费的实验工作和未来需要预留的执行工作分账，不能反复扣同一物理工作，也不能把已发生消耗抹掉。


## 3A. 当前已存在的多法则、费用和图接口

当前 main 还导出了 information_action.rs、sngr_graph_shadow.rs 和 sngr_affine_shadow.rs。不能把旧的标量递归实现当成当前全部 NDU 能力。已经核到的接入点如下：

| 当前接口 | 实际计算与边界 | 对权重编辑的用途 |
| --- | --- | --- |
| information_backup_v1 | 1…128 个分支；以 Q32 原整数的乘积累加得到精确 Q64 分子；返回原权重总和，不自动归一化 | 复用明确权重与费用时的数值备份，不能把 raw 权重和偷偷改成概率 1 |
| gross_common_keep_choice_v1 | 1…8 个独立法则身份；每个 keep 必须等于该法则 baseline；所有 proposed ≥ baseline 才选择 Proposed | 对同一个信息状态表达共同 KEEP 见证；外部仍须核验同策略、同状态及完整覆盖 |
| information_pre_spend_v1 | 当前 owner epoch、intent、model、information state、objective、theta、数值 profile 和成本/单位身份须一致；单一已注册 Maximize 轴；最坏法则增益减总费用上界严格为正 | 决定是否值得预留一次编辑循环的费用，不能以尚未付费运行的 planner 结果冒充事前已知下界 |
| InformationCostJournalV1 | 同一 owner+intent+phase 只预留一次；128 事件上限；观测超支保留；Unknown/Pending 使 observed_total 为 None | 防止漏记、重复计费或把未知成本当作零；内存日志仍需 owner 的持久化事务 |
| evaluate_sngr_graph_shadow | 有限加性 DAG，控制节点取最大、chance 节点取期望；256 节点、1024 边、深度 64；chance 权重和容差 1e−10；按节点身份缓存 | 可以验证一类有限图语义；当前 cap 与 F64 profile 不等于原 177 世界完整精确 DP |
| solve_sngr_affine_shadow | 标量全耦合、零噪声仿射 shooting 参考；最多 64 切片，奇异/跨界解耦域拒绝 | 展示有边界约束的特例；不能当成一般随机参数场求解器 |

gross_common_keep_choice_v1 与 BP4 共同安全动作的数学方向一致，但范围不同：前者接收调用方给出的单状态法则值；后者还要在所有共享同一 H 与 legal mask 的状态间求交，并遵守原保护集合和共享参数实现约束。已有 pure API 不会自动完成这些上游义务。

pre_spend 取每法则 proposed−baseline−fee 的最小值。fee 非负时，严格正净值自动蕴含所有法则毛增益为正，所以它调用 gross choice 作身份与 KEEP 等式核验后，不需要再次用 choice 枚举决定净值分支。它明确只返回 ConditionalPlan，不授予执行权限。

若一个 intent 已有任意预留事件，pre_spend 返回 UnknownAlreadyCharged。相同实验的费用既不能通过新 phase 或换 manifest 消失，也不能在已预留后再次假称“免费保持 baseline”。已发生费用和下一步增量费用须由同一核算合同解释。

## 3B. Raw 权重下的共同改进与误差传播

对一个有限无环图，令固定法则的非负边权为 w(s,a,t)，固定即时奖励为 r(s,a)，baseline 为 π₀。定义：

Q₀(s,a)=r(s,a)+Σₜw(s,a,t)V₀(t)，A₀(s,a)=Q₀(s,a)−V₀(s)。

对任意新确定性策略 π，以同一边权、奖励和终端计算的差值满足精确恒等式：

ΔV(s)=A₀(s,π(s))+Σₜw(s,π(s),t)ΔV(t)。

因此，只要候选从指定起点可到达的所有相关状态上 A₀(s,π(s))≥0，且终端差值非负，按逆拓扑归纳即得这些起点的 ΔV≥0。这里不需要行权重和等于 1；需要的是非负权重、有限无环递推、同一法则和闭合可达域。两条法则分别满足同一候选动作条件，便分别得到结论。它不依赖合并两条法则的平均值。

但误差界必须保留权重质量。取 ε,eT≥0。若每行权重和至多 m，从当前状态到独立终端边界之前至多执行 K 次非终端 Bellman 备份，每状态被选动作的优势下界为 −ε，终端差值下界为 −eT，则：

ΔV(s) ≥ −ε Σⱼ₌₀ᴷ⁻¹mʲ − max(1,mᴷ)eT。

展开精确差值恒等式：第 j 层仍活动的路径质量至多 mʲ，全部终端叶的路径质量至多 max(1,mᴷ)，后者对剩余备份层数归纳即得。STOP 若表示为即时收益加空后继，当前这一次备份仍计入 K，不能按零显式边把本次优势项漏掉。若所有携带终端不确定性的路径恰经过 K 次非终端备份，终端项可收紧为 mᴷeT；仅知“最多 K”时，m<1 的较早终止路径不能被错误衰减到 mᴷ。相同终端下 eT=0，恢复通常的局部误差路径和。m=1 时退化为 −Kε−eT；m>1 时允许放大，m=0 时约定空路径项 m⁰=1。更精确的界是原图上实际路径权重对局部误差和终端误差的和，而非把所有行粗略替换成同一个 m。

当评分对同一参考 Q₀ 的逐动作一致误差至多 e 时，greedy 动作有 A₀≥−2e，可代 ε=2e；该校准前提不能由解析算子正确或原生点积正确推断。若根使用非负未归一化权重 α，汇总损失还要乘 ‖α‖₁，或直接保留每根路径权重。

这是针对 raw 非负边权的补充推导，不改变此前固定177实验的法则、权重或结果。information_backup_v1 明确返回而不修正原权重和，正好要求接入方保留这一区别。sngr_graph_shadow 的概率容差仅保证在指定 F64 检查下足够接近 1；它不产生精确有理数行和为 1 的结论。


## 4. Q32净改善的数值误差

令一个Q32单位为u=2^−32，四个输入都使用同一单位，且转换未截断、未溢出。若各实数独立按nearest/ties-to-even转成Q32，每项转换误差至多u/2。group的四项整数加减在i128中精确进行，再拒绝无法放入i64的结果，故其net相对这四个实数之差的误差至多2u，不再额外收一次乘法舍入费。

这不控制效用估计本身的误差。若有真实有效的区间，应以候选效用下界减baseline上界、cost上界、risk上界形成净改善下界，再计转换误差。内部net整数为正，尤其仅为一两个Q32单位时，不能自动推断原实数目标严格改善。截断或改变单位后，必须重新核界。

## 5. 当前标量递归在Q32格点上非扩张

把Q32值写成整数raw，固定discount γ∈[0,1]、同一instant r和同一上下界。原实际一步为：

F(n)=clip(r+RNE(γn))，

RNE舍入到整数并以偶数处理恰好一半的情况。这里加r发生在乘法舍入之后，不能随意交换这两个步骤。

命题：对所有通过原输入门的整数n,m，F单调，且|F(n)−F(m)|≤|n−m|。

证明：RNE单调，γ非负，整数平移与clip都单调。若0≤γ<1，两个相邻整数输入的未舍入值相距小于1，不能跨越两个相邻半整数阈值；舍入输出的非负增量至多1。若γ=1，两个输入本来就是整数，增量恰为1。沿整数格点相邻步求和得到非扩张性，再经整数平移和clip保持。证明只涉及合法有限数值，不依赖实际模型收益。

不能将这个结论加强为γ-Lipschitz。例如γ=1/2，输入raw为1和3时，RNE分别得到0和2；输出差2等于输入差2，而γ乘输入差仅为1。该例说明ties-to-even跳变在离散域内也会破坏实数递推的收缩常数。

因此，同一已绑定事件序列、discount和上下界下，仅terminal不确定性e个raw单位经此递推不会扩大；若instant也有有界误差，逐步用非扩张性和加法三角界累计即可。此结论不比较不同路径、不同discount规则、不同单位或不同外部目标，也不涵盖一般含Z的随机FBSDE。

## 6. 用单调端点传播替代不正确的实数收缩假设

若某一步下一层真实Q32值已知落在整数区间[l,h]内，且两个端点均在原接受域，单调性直接给出：

F(l) ≤ F(U_next) ≤ F(h)。

沿同一有限事件序列反向传播上下端点，得到精确覆盖离散算子的区间。它不需要假称舍入算子具有γ-Lipschitz常数，也不需要把平均critic误差当成统一误差。

前提是输入区间本身成立、事件和系数身份相同、边界与终端语义兼容。若continuation来自未验证模型，区间传播只能忠实传播这份输入不确定性，不能凭空证明其真实性。本节 recursive.rs 实现的是单条标量零噪声路径。当前另有上文列出的有限图与仿射 shadow 接口；它们、多分支 raw 权重、候选诱导的观测律和一般 NDU 都有各自条件，不能由本节标量命题替代。

## 7. HIA评分、实际Actor和NDU比较的三层桥

| 层 | 当前可绑定对象 | 必须保留的差别 |
| --- | --- | --- |
| HIA精确评分 | F32 Q147、有界F64 H49和terminal原字、数字legal/safe mask | 精确实数分数与原NumPy归约不是同一执行语义 |
| 实际策略价值 | 唯一实际checkpoint、原Actor输出动作、固定图/法则/费用的完整值 | 固定177均值不等于真实未来效用或一般NDU |
| NDU候选级决策 | 固定objective、units、utility profile、baseline/candidate、cost/risk和物理预算 | 调用方数值与digest不自动构成外部结果、置信界或执行许可 |

Q147精确核能表示远超Q32范围的合法合成分数，其最小格点也远细于Q32。因此不得默认把head分数转成Q32保持argmax。两个接近分数可在转换后并列，极端分数可溢出；clip是另一个合同。把评分核留在其原动作语义，把NDU用于已明确定义的候选效用比较，是一种可以逐层验证的接法。

group.rs返回advisory决策，authority为DENY_ALL。真实执行owner仍要完成物理预留、计量、当前generation与artifact一致性、数据来源和部署门。源码里的这一边界不是缺陷；将其绕过来获得“闭环”会改变原合同。

## 8. 不改外部目标的编辑与回滚合同

一个可执行的候选循环应同时固定：

1. parent artifact、允许编辑的参数组、存储格式、完整参数预算和运行generation；
2. 实际评价数据、输入过滤、observer、行为和终端结果来源；
3. 同一objective、units、utility profile、法则、费用和时间组合；
4. editor与比较方法各自实际消耗，候选选择与未来评价窗口；
5. 候选完整输出、失败原因，以及保持原parent的路径。

候选的quality记录应来自实际候选运行，并绑定上述身份。已有cached negative结果可用于验证拒绝/恢复控制，但不能当作新候选的新评价。内部critic数值上涨、NDU乘上常数或重新定义cost均不是同一外部目标的提升。

持久化权重发布和恢复还要由现有owner接口定义条件更新。若别的writer已推进generation，旧候选的回滚不能无条件覆盖新状态。应拒绝或协调该冲突；不能把内存字节恢复demo写成完成了所有生产并发与崩溃恢复语义。

## 9. 下一步可执行工作与本稿边界

先保全已固定 N2 的 N3 部分执行失败并仅补未完成的真实 Actor 与双法则值，以及已准备的原生精确评分互操作；它们分别回答机器动作、策略价值和原字算术的问题。再编译BP4共同安全动作与原保护交集，寻找有可解释目标的联合Q147/B49编辑。

NDU功能互操作若启动，应复用当前recursive.rs和group.rs的原字段、原边界、原Q32规则，选择明确的实际来源或合成资格类别，单列正常、舍入、clip、单位不兼容、资源不足和保持baseline的结果。它不能通过新增一个自造utility来宣称解决真实质量问题。

本稿没有执行上述新互操作，没有把两条固定法则改成候选自身法则，也没有改变未来效用、旧任务保留或生产恢复条件。独立数学与源码审查及K定义补充的终审均已通过；完整实现和效果仍各自以实际回执为准。

## 源码链接

- [当前NDU规格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6007681c4e37a4d99ea03890a670628737e0cb5f/docs/learning/NDU_FBSDE_SPEC.md)
- [当前标量递归实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6007681c4e37a4d99ea03890a670628737e0cb5f/codex-rs/hepta-ndu/src/recursive.rs)
- [当前group比较实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6007681c4e37a4d99ea03890a670628737e0cb5f/codex-rs/hepta-ndu/src/group.rs)

## 额外当前源码身份

| 源码 | 当前 Git blob |
| --- | --- |
| [codex-rs/hepta-ndu/src/lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6007681c4e37a4d99ea03890a670628737e0cb5f/codex-rs/hepta-ndu/src/lib.rs) | 77b4d9f9e90c3753cfcc231222f067044e41d8fd |
| [codex-rs/hepta-ndu/src/fixed.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6007681c4e37a4d99ea03890a670628737e0cb5f/codex-rs/hepta-ndu/src/fixed.rs) | eb6b1fe339c7ebdfc2d647cebebd899e7a0a507a |
| [codex-rs/hepta-ndu/src/information_action.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6007681c4e37a4d99ea03890a670628737e0cb5f/codex-rs/hepta-ndu/src/information_action.rs) | a2fff133e3a1ef65b6a353a8700a6e0f3a90c553 |
| [codex-rs/hepta-ndu/src/sngr_graph_shadow.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6007681c4e37a4d99ea03890a670628737e0cb5f/codex-rs/hepta-ndu/src/sngr_graph_shadow.rs) | b6d10c1645f6d66546bfe89e3530a5bdb4132471 |
| [codex-rs/hepta-ndu/src/sngr_affine_shadow.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6007681c4e37a4d99ea03890a670628737e0cb5f/codex-rs/hepta-ndu/src/sngr_affine_shadow.rs) | 10100ae1139fa19d983398f7e0354be80de91335 |

fixed.rs 的实际 signed ties-to-even 乘法已完整逐行核对。本文数学结论及其明确范围已通过独立审查；没有调用这些 Rust/HIA 接口，也没有新增科学评价。
