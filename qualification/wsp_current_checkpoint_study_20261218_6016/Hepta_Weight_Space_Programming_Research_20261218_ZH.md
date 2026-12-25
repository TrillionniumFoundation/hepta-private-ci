# Hepta Weight-Space Programming：当前结果、方法与剩余问题

整理日期：2026-12-20（America/New_York）。本报告集中呈现当前结论；V97及以前的逐次推导、失败、来源和交付记录保留在[固定历史版本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8eb55e912cfd17d006e3807dec5988c454afdb32/qualification/wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md)。生产者文件中的其他日期只作为原始元数据保留。

## 1. 当前结论

**直接权重编辑已经修复了具体、可重复的 Hepta Neuron 缺陷；尚未证明它能全面替代训练，或已提高 Pocket4 的真实交易收益。** 已完成的实质工作包括：修复保存精度引起的动作翻转；完成 Continuation Q 与 Belief 的四臂消融；把联合编辑的五个退化世界分解到共同决策和后续访问路径；完成真实候选写入、模型评价、质量失败逆向恢复的 HIA 事务接合。

本轮固定 B49、缩放 Q147 的唯一候选已完成实际机器验证。它消除了原五个联合退化世界，但全部76,984个状态的动作都与B-only相同，354个完整世界／环境律PMF也逐一相同。“修掉联合退化”已经实现，“修复后保留Q的额外收益”仍开放；参数距离小或teacher样本通过不能代替能力保留。

| 工作 | 当前实际状态 | 意义 |
|---|---|---|
| Pocket4检查点 | 身份未变；114完成、2失败、0运行、0准入 | 当前没有持续运行中的训练；行情和窗口分别受阻 |
| Q147存储修复 | RN32保存后的原Actor和完整根分布通过 | 精度缺陷已修复，仍有逐世界尾风险增加 |
| Q/B四臂消融 | 同一177开发世界、76,984状态、两法则完成 | 单臂提升不能推出联合提升，已定位负交互 |
| 固定B射线修复 | 1,236 teacher全过；153,968 Actor、708 PMF完成 | 五个旧退化归零，但策略等同B-only |
| 新64世界 | G完整；首片E00在前向前因Intel／AMD合同差异拒绝并正常释放 | 零新增质量结果；数值接口仍需解决 |
| 新GPT对Adam | 原114实体四格式对照、八组干预完成 | E3跨格式门失败；Adam固定端点通过 |
| 新32实体 | H3正常T4执行、完整原件、297项独审及根重算完成 | 两主格式严格分28／31／26；仍是同H2已曝光样本 |
| 固定B凸投影 | 一次实际求解；保存后19行精确半余量失败 | 原动作约束零违规；未进入机器质量评测 |
| 四约束首次分歧 | 推导、独立审阅和3,072组精确资格完成 | 同时约束均值、完成、调用、pooled风险；尚非真实世界结果 |
| HIA | V13r3原生参数／预算操作、实际质量及自动inverse完成 | 仍含Python模型和控制层，不是完整HIA原生WSP |

各模型族、数据与运行合同分别保留。研究没有写入Pocket4生产权重、启用自动交易或发送broker订单；解析任务收益、语言模型问答和真实交易收益之间不互换结论。

## 2. Pocket4：真实检查点与运行瓶颈

本次完整读取控制、评价、输入状态并取得adapter摘要。adapter为9,988字节，SHA256为`94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`，与研究冻结对象相同。多文件分别读取，不构成跨文件原子快照。[本轮只读结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v97_6016/pocket4_readonly_v97/READONLY_FINDINGS_ZH.md)

训练状态为`HOLD_NEW_TRAINING_FORWARD_WINDOW`，阻塞为`TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT`和`HOST_FULL_MEMORY_PSI_PRESSURE`。可用内存16,392,159,232字节超过8GiB数量门，但full-memory PSI avg10=0.51、avg60=1.56，压力门仍未通过。现有材料不能把压力归因于某个具体工作负载。

输入进程显示RUNNING，数据为`CAPTURE_UNAVAILABLE`：当前片段35次失败、零报价，失败为`SOCKET_CONNECT_FAILED`。活动预测worker为零，历史observed=1,005、censored=3,431、rejected=71；自动交易false、订单零。缺少有效输入不能作为某种权重编辑改善或损害市场预测的证据。

114个完成job不等于同一模型累计更新114次。原lineage表明各job从配置父模型起步并重置optimizer；重复epoch也不增加独立样本。权重研究、行情恢复、窗口排期和前瞻效力分别验收。

### 参数语义与容量

冻结adapter六张量合计2,379个F32因子参数：scorer.1为2×768／4×2，scorer.3为1×768／1×1，act_head.2为1×64／2×1。末端输出为ACT／ESCALATE。scorer的概率、差值、熵进入ACT头；detach阻止梯度，前向依赖仍在。ACT／ESCALATE不是Call／Put，解析Neuron的Q147/B49实验也不能替代这份Laya adapter的实际修改。[冻结语义映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/960d11519ff82c94d582d41c59c6a26e8d102cd1/qualification/wsp_research_continuation_20261220_v89_6016/checkpoint_rank/CHECKPOINT_SEMANTICS_AND_REPAIR_SCOPE_ZH.md)

对指定的“恢复父ACT层响应、保留当前PRICE层响应”约束，原精确整数子式与满秩结果给出最小实数适配秩4；rank≤3即使同时改两因子也不能精确满足。保守平方误差下界仅约1.036×10^-16，不能据此声称近似差距很大。rank4比rank2多1,544参数，比较须计入容量差。[实际秩诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/960d11519ff82c94d582d41c59c6a26e8d102cd1/qualification/wsp_research_continuation_20261220_v89_6016/checkpoint_rank/RESULT_REPORT_ZH.md)

## 3. 解析正确到端到端收益之间的缺口

解析算子值还经过状态表示、动作解码、策略访问、费用与终端支付，最后进入总体风险聚合。平均局部误差小、teacher一致率高、根动作正确，都不能单独保证完整路径价值。

| 模块 | 已定位的问题 | 修复的实际验收对象 |
|---|---|---|
| 状态表示 | 固定特征可能无法分开指定目标；原Q与八槽分别有精确不可实现见证 | 区分反例的新信息、完整表示原字和联合可行点 |
| First-Passage／Reset | 继续频率与转移改变会打开父策略未走的路径 | 候选转移、费用、吸收条件、横截余项与完整分布 |
| Call／Put | 解析终端读出和WAIT／READ／REPAIR有不同语义 | 真实映射、终端符号、停止／继续共同排序 |
| Belief | 固定终端排序留有Q无法消除的缺口；与Q叠加有负交互 | 校准、终端排序、两法则价值及共同决策面 |
| Continuation Q | 极小保存误差可跨动作边界；共享权重未必实现逐状态理想策略 | 实际格式、first-legal argmax和完整路径PMF |
| NDU | 均值增加可伴随pooled尾风险增加，调用少也不自动更好 | 全局风险、调用价格、完成要求和全部负回归 |

原R3／P196／八槽族有两个独立见证：旧99行见证消去Q系数，说明新增槽为零时任意q都不可能完成原目标；新两行见证消去槽系数，说明固定原q时任意z也不可能。因此两种单块修改都不能满足同一完整目标。联合Q+八槽在原预算下尚未被必要界排除，但实际唯一LP达1,000次迭代上限、`x=null`。这不是可行解，也不是联合不可行证明；不应再训练已被排除的单块支持。[完整来源及后继](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/960d11519ff82c94d582d41c59c6a26e8d102cd1/qualification/wsp_research_continuation_20261220_v92_6016/neuron_joint_q8_v95/RESULT_REPORT_ZH.md)

主分支固定Belief的策略上界显示：总均值缺口约0.116499／0.122485，终端排序必留缺口约0.006861／0.007630，其余主要仍在Continuation。该上界放宽了策略实现能力，不能宣称147维头已能达到。[原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a464d36b5caf5d6e3ac2f9697a2e714301f60ac4/research/wsp_frozen_belief_ceiling_20261222_a467/RESULT.zh.md)

## 4. 存储修复和完整四臂比较

### 保存格式就是模型的一部分

实际只把原成功F64端点的Q147舍入到F32，使45个动作变化、两法则BAD=45／44；相对父E6均值优势变为约−0.005828／−0.005380。根动作可能仍正确，损害发生在后续可达分歧。

后继固定原父中心、目标和半径，加入事先确定的RN32保护余量，得到唯一最终保存端点。147字经独立整数最近偶数检查；父与候选153,968次Actor通过、两法则BAD=0，354个新完整PMF逐世界等于旧F64成功端点。方法没有神经网络反向传播，但有显式二次目标解析梯度与数值优化。[精度因果报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/960d11519ff82c94d582d41c59c6a26e8d102cd1/qualification/wsp_research_continuation_20261220_v91_6016/precision/PRECISION_CAUSAL_REPORT_ZH.md)、[实际修复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/960d11519ff82c94d582d41c59c6a26e8d102cd1/qualification/wsp_research_continuation_20261220_v92_6016/quantization_repair/RESULT_REPORT_ZH.md)

### 同一177个开发世界的全部端点

L为learned环境律，I为independent环境律。风险是全部世界等权混合支付分布的CVaR95损失，不是每世界CVaR平均。这些是已曝光开发结果；Adam为原冻结参考端点，没有匹配全部发现信息与历史计算预算。[四臂原结果与独审](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/960d11519ff82c94d582d41c59c6a26e8d102cd1/qualification/wsp_research_continuation_20261220_v96_6016/RESULT_REPORT_ZH.md)

| 环境律 | 端点 | 均值净收益 | pooled CVaR95损失 | 平均调用 |
|---|---|---:|---:|---:|
| L | 父E6 | 0.2041383001 | 1.2177112185 | 4.4358739611 |
| L | Q147 | 0.2103088363 | 1.2147730915 | 4.3865494318 |
| L | B49 | 0.2150544999 | 1.2157732498 | 4.3207430725 |
| L | Q147+B49 | 0.2173019928 | 1.2122378783 | 4.2624905510 |
| L | Adam | 0.2117703826 | 1.2181839383 | 4.4668250347 |
| I | 父E6 | 0.2124574115 | 1.2170004344 | 4.4357832777 |
| I | Q147 | 0.2185856899 | 1.2141175285 | 4.3864829769 |
| I | B49 | 0.2259207030 | 1.2150682974 | 4.3206507741 |
| I | Q147+B49 | 0.2279755716 | 1.2114841411 | 4.2624841509 |
| I | Adam | 0.2199272369 | 1.2175875791 | 4.4667867605 |

四臂实际307,936次Actor、1,416个完整PMF，另有76,984次表示／隐藏核对；科学CPU19.9572秒、wall20.2165秒。B相对父每法则23根均值改善、154相等，没有均值下降及逐世界CVaR增加；Q为11根改善、166相等，但各有两根CVaR增加。QB在L上五根、I上四根均值下降，各有三根CVaR增加；最坏development_165下降−0.186770／−0.226254。B相对Adam仍有11个世界均值更差，QB为13／12个。总体最好不能抵销这些回退。

### 共同决策与访问路径的精确分解

令p、q、b、qb为四策略，d为各自访问量，a为相对父价值的逐状态优势。均值和调用分别满足

\[
J_{qb}-J_q-J_b+J_p=d_{qb}(a_{qb}-a_q-a_b)
+(d_{qb}-d_q)a_q+(d_{qb}-d_b)a_b.
\]

三项是共同决策竞争、Q访问变化、B访问变化。五个负世界、两法则均以精确有理数验证。development_172的−0.06恰为竞争−0.03加B访问迁移−0.03：联合继续进入新收费路径。CVaR不作这种可加路径分解。[实际机制结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/960d11519ff82c94d582d41c59c6a26e8d102cd1/qualification/wsp_research_continuation_20261220_v96_6016/causal_joint_regressions/RESULT.json)

## 5. 新射线修复：消除退化，尚未保住Q增益

固定B49后，沿父Q到原Q147方向构造唯一射线。原1,236条teacher和五个负例首分歧状态给出4,133个精确仿射约束，含2,000个严格比较。用原F64字对应有理数求可行区间，取预声明中点，只做一次RN64保存；没有根据质量试第二个系数。[提案与约束范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v97_6016/fixed_b49_q147_ray/README_FIXED_B49_Q147_RAY_ZH.md)

\[
\lambda=\frac{42330102486896522577}{16442056237676974716691813}
\approx2.574501745706056\times10^{-6}.
\]

实际cached-head的1,236条teacher全过，原Actor的153,968次完整前向、76,984次额外表示／隐藏检查、708个完整PMF通过冻结门。来源、数值映像、保护参数前后通过。原五个退化世界回到父根值，五个首分歧动作恢复。

**ray与B-only在全部状态上的动作差异为零；每法则177个完整PMF也相同。** 它保留B的有限开发收益，没有显示Q的额外能力。全状态BAD仍为L=1,001／I=902，不是全状态局部最优。完整机器whole-process CPU12.767606757秒、wall13.101783062秒；teacher另计CPU0.176925366秒。[完整机器验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v97_6016/fixed_b49_q147_ray_machine/README_RAY_MACHINE_VALIDATION_ZH.md)

![已曝光177世界的收益与风险比较](https://github.com/TrillionniumFoundation/hepta-private-ci/raw/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v97_6016/figures/RAY_AND_FACTORS_MEAN_RISK.png)

固定有限分布上的目标为

\[
U=\mathbb ER-\kappa\operatorname{CVaR}_{.95}(-R)-c\mathbb EN,
\qquad\kappa,c\ge0.
\]

ray相对原Adam的L差值约为`0.0032841173+0.0024106885κ+0.1460819622c`，I为`0.0059934662+0.0025192817κ+0.1461359864c`。这是已测混合分布上所有非负价格的严格改善，不是总体或未见数据保证。R已计入原任务费用，c只代表另行声明的调用惩罚。

### 离原Q更近的凸投影后继

下一候选固定同一B、同一约束和原预算中心。设父Q为p，原Q为q，约束Aθ≥b，父余量α=Ap−b≥0，构造

\[
C=\{\theta:A\theta\ge b+\alpha/2\},\qquad
\theta^*=\arg\min_{\theta\in C}\tfrac12\|\theta-q\|^2.
\]

p∈C，闭凸投影唯一，且

\[
\|\theta^*-p\|^2+\|\theta^*-q\|^2\le\|q-p\|^2.
\]

理想实数Q距父成本不超过原Q，与固定B相加也保持原196维总预算上界。它距q不远于同属C的射线点，但这是参数距离性质，没有推出保留多少能力。数值求解必须给精确可行性和非负对偶下界；相应KKT条件真正核实后才称投影最优。保存与实际Actor仍需验证。[投影完整推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v97_6016/math/FIXED_B_Q147_PROJECTION_DERIVATION_v2_ZH.md)

V1在求解器调用前发现启动模块清单缺少 `_sitebuiltins`，保留失败后完成一次导入诊断；V2仅加入6份固定启动文件，科学源码、输入、目标和门槛不变。唯一SLSQP调用约0.0245秒、2次迭代，整段CPU3.3097秒、wall3.3501秒，生成一个保存候选。

实际目标J约0.0024646388，父点约0.0773476222，射线约0.0773472240；两条原196维半径与保护字均通过。但4,133条精确半余量中19条为负，最坏约−2.8871×10^-16；原first-legal动作约束违规为零。这是更强半余量准入失败，还没有实际动作或收益失败结论。不可行点的负raw gap不能证明最优，原约4.8431×10^-9的gap门槛保持不变。[源码、原失败与实际结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v98_6016/fixed_b49_q147_projection/README_ZH.md)

后继只读预检独立复算全部4,133行和原dual，证明固定全局有理数内缩虽能覆盖RN64误差，其原gap下界约9.7788×10^-7，已高于原阈值。因此没有生成这个必败候选，没有再次优化或放宽门槛。预检CPU2.3051秒、wall2.3119秒；新候选、Actor与PMF均为零。原保存候选的机器质量诊断作为另一明确范围继续准备；新64世界质量不参与选参。

## 6. 新64世界：确认与机制补充分开

G已实际生成32 IID、32 OOD世界，共55,398个law-state、60,088条边，原件完整保存。与主分支Fresh512的保存世界签名交集为零；两份5,520项排除列表虽然文件字节不同，解码集合相同。不同抽样程序下有限签名不重合不自动证明统计独立。[G结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v97_6016/neuron_G64_actual/G_RESULT_REPORT_ZH.md)、[签名核对](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v97_6016/neuron_G64_Fresh512_signature_overlap/RESULT_REPORT_ZH.md)

原整批E在CPU40.054292848秒触发冻结预算，已发生85,207次Actor、56,700次额外表示并完成33个世界。`runtime_after=null`，子科学源／输入完成后检查false，不能进入合格并集。正常外层对保存前缀字节核验true，是另一检查，不能替代缺失的子进程收尾。失败成本和原件保留。[原失败结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v97_6016/fresh64_original_E_failure/E_FAILURE_RESULT_REPORT_ZH.md)

后继只按G状态数作固定LPT分片：六片世界数11／10／10／11／11／11，law-state为9,362／8,970／8,970／9,382／9,340／9,374。每世界保留e6、rn32、Adam及两次物理law前向，各片独立完成原数值映像、输入／源前后检查、权威终态、收取和释放。独立manifest证明64世界不漏不重；失败整批前缀不复用为成功确认。

首片E00已通过正常HeptaRuntime Colab执行、收取全部25工件与2日志并确认释放。它在实际前向前拒绝：G为Intel Xeon，新分配设备为AMD EPYC。完整合同1,482个字段相同、五个CPU身份字段不同，OpenBLAS均记录Haswell。原记录未覆盖逐算子NumPy分派，因此不能从其他字段相同推导跨CPU位型等价，也不能直接删去身份门宣称原协议通过。实际Actor、表示重算、完整世界结果均为零；其余五片未派发。[完整失败及收取结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v98_6016/neuron_fresh64_shards_v103/RESULT_REPORT_ZH.md)

V的六片分析源码已完成审阅：原世界框架与精确F64字不变，合计384次DP、384个PMF与128次归因；5百万有理运算预算明确分配，统计仅在完整64世界合并后执行一次。目前没有合格E并集，故V未运行。[冻结源码与协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v98_6016/neuron_V_shards_v104/PROTOCOL_SOURCE_ZH.md)

三臂原28事件统计族不变，只在完整64世界后沿原统计源汇总一次。预声明B/QB为独立补充族，五臂机制分析不借用三臂置信区间。

五臂分析核心已实现：50字完整返回与17字节投影绑定、47保护字、四臂正交关系、父Bellman等式、候选访问下性能差分、首次分歧界、三项交互，以及IID32／OOD32／等权64的完整pooled CVaR。十个手工可解夹具全过、CPU0.039435707秒，真实确认世界读取为零。它是分析器资格，实际五臂接合未完成。[源码与资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v97_6016/five_arm_join_preparation/JOIN_PROTOCOL_V2_ZH.md)

报告分别计量“至少一个单臂改变后联合回父”与“两单臂都改变后联合回父”。Pareto至少一分量严格也不保证κ=c=0时NDU严格增加，必须按仿射系数说明。

## 7. 新GPT编辑与传统训练：完整对照的答案

固定Qwen2.5-0.5B revision、494,032,768个F32参数，支持为第14层第4234单元gate行、up行、down列，共2,688坐标。E3是新GPT提出的唯一81节点程序：对18×896观测矩阵正则闭式拟合，裁剪、缩放、RN32保存。无神经反向传播，但使用任务数据和优化；支持已由先前研究明确，不能称新的自主电路定位。

Adam用同一支持和16例，固定32步、学习率0.01，不挑中间端点。两者都满足平方范数≤4、逐坐标≤1/4，实际L2约1.2310与1.9995，接受域相同不等于实际范数或算力相同。114评价国家与训练不重合，但已多次曝光；四格式共享实体。[完整对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/960d11519ff82c94d582d41c59c6a26e8d102cd1/qualification/wsp_research_continuation_20261220_v88_6016/comparison_recovery_v2/DIRECT_VS_TRAINING_ACTUAL_ZH.md)

| 格式，每项114例 | 父作者分 | E3作者分 | Adam作者分 | E3严格首行 | Adam严格首行 |
|---|---:|---:|---:|---:|---:|
| 原模板 | 3 | 102 | 93 | 100 | 93 |
| Q&A | 1 | 67 | 66 | 26 | 36 |
| Arrow | 4 | 2 | 30 | 0 | 6 |
| Word/answer | 1 | 90 | 61 | 90 | 61 |

E3在Arrow失去父两个正确例、没有新增正确例，跨格式门失败；Adam固定端点通过六项综合门。PPL为父17.34256、E3 17.39992、Adam17.38151，均过1.02倍门。监督损失下降不能消除跨格式退化。

八个gate/up/down子集已在正常HeptaRuntime Colab T4全部执行收取。单片不增加主要成功格式的正确数；三片联合才产生主要增益。原模板／Q&A／Word三阶计数项为+100／+67／+90，Arrow有两个−1二阶项。全部八臂、严格评分、PPL、逐例记录、478项独审均保留，没有择优替换失败E3。[完整消融](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/960d11519ff82c94d582d41c59c6a26e8d102cd1/qualification/wsp_research_continuation_20261220_v92_6016/fresh_gpt_D8/RESULT_REPORT_ZH.md)

成本没有支持端到端加速：前置观察A与候选验证B的已知worker wall合计238.4870秒，另有GPT、交付失败、控制与运输；Adam训练验证144.8257秒。20毫秒编辑DAG与7.58秒内部训练不是同范围比较。B为338 forward／0 backward，C为372 forward／32 backward。

### H3：同一32实体的完整证据复现

H2曾因运输不完整未闭合。H3在正常HeptaRuntime Colab T4完成同一固定父、E3、Adam端点和同一32实体，没有重抽或重选。全部608条原始生成、224次forward、72项PPL、3次臂后恢复与1次最终行为恢复均完整收取；独立审计297/297通过，根代理另从原始文本重算全部三类分数并核对恢复后的32条token／文本。H3是已曝光H2的完整性复现，不能再计作独立未见确认。[完整报告与原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v98_6016/new32_H3_actual/RESULT_REPORT_ZH.md)

| 严格首行，每格式32例 | 父 | E3直接编辑 | Adam固定端点 |
|---|---:|---:|---:|
| 原模板 | 2 | 12 | 7 |
| Q&A | 0 | 1 | 1 |
| Arrow | 0 | 0 | 0 |
| Word／answer | 1 | 14 | 5 |
| 字段式 | 19 | 19 | 18 |
| 指令式 | 9 | 12 | 8 |
| 预声明主格式：字段＋指令 | 28/64 | 31/64 | 26/64 |

主格式E3相对父4项改善、1项回退（Comoros），相对Adam5项改善、零回退。严格完整输出与作者前缀分也全部保存；不用宽松分替代主评分，不把共享实体的六格式当作192个独立实体。相同24窗口PPL为17.34256／17.39992／17.38151，两编辑端点都较父略差。已知支持、实际范数与发现成本不匹配的限制仍成立。

![全部格式与同窗口PPL](https://github.com/TrillionniumFoundation/hepta-private-ci/raw/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v98_6016/new32_H3_actual/figures/H3_ALL_FORMATS_AND_PPL.png)

本次worker CPU119.7427秒、wall157.0430秒；包装器至fsync为158.7032秒，控制层execute209.536秒、collect12.167秒，嵌套时间不相加。新增反向传播、优化器和编辑调用均为零。这轮测得有限主格式改善，同时确认跨格式能力不稳定；它没有改变旧114实体上E3未通过综合门的事实。

## 8. 最新研究与实际复现范围

搜索截至整理日。较新论文多数仍是预印本；作者声明、源码核对、保存记录重算和本项目新模型实验分别标注。

| 原始来源 | 可用于本项目的机制 | 本项目实际范围 |
|---|---|---|
| [Sparks of Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/) | 从权重提出读、写、修补假说，代码与预算化前向参与验证 | 已做新GPT E3和固定支持八臂干预，不冒称复现作者全部模型 |
| [WeightCode](https://arxiv.org/abs/2611.25476) | 重算编辑程序与固定补丁区分 | 固定源码及机制审查，E3使用可审查程序载体 |
| [WeightBench](https://arxiv.org/abs/2611.18553)、[CoreWSP](https://arxiv.org/abs/2612.01168) | 读取、修改、质量、预算分别测量 | 未跑完整榜单 |
| [From Diagnosis to Repair](https://arxiv.org/abs/2612.14947v1) | 定位、保护、读出修改与微调对照 | 重算629会话，147 accepted中146只改输出层；缺失标签不补false |
| [WSP Toolkit](https://arxiv.org/abs/2612.22773v1) | 参数几何、支持约束和预检 | 原官方小夹具、CLI/MCP和机制记录核对；几何门不替代质量 |
| [OpenWSP](https://arxiv.org/abs/2611.36676v1) | 一次编辑、反馈搜索、功能等价置换分开 | 原文审查；没有新的隐藏支持自主定位验证 |
| [ASPIRE／G-Schur](https://arxiv.org/html/2612.29914v1) | 局部目标下补偿腾空通道，利用冗余编程 | 数学与附录阅读，推导价值加权扩展；未新跑作者21实验或实际通道吸收 |
| [零样本读取审查](https://arxiv.org/html/2611.08070v1) | 标签置换、形状先验对照 | 原文阅读；单一模型、少量无工具运行不泛化成GPT编辑能力结论 |
| [REA原始指南](https://github.com/morluto/rea/blob/main/docs/rea-guide.md) | 观察绑定目标、生产者、限制与验证义务 | 用于WSP设计；未安装REA替代HIA工具链 |
| [Tool Use and Reasoning](https://arxiv.org/html/2612.27474v1) | 将算术工具、激活访问、推理预算分别归因 | 新增原文方法及结果阅读；没有重跑14模型榜单 |
| [Turing独立复现](https://www.turing.ac.uk/news/publications/replicating-weight-space-programming-writing-and-reading-neural-network-weights) | 程序生成基线、输入层先验与读取能力分开 | 原始机构报告及论文入口核对；没有冒称已跑全部任务 |

ASPIRE的Schur补最小化指定局部重构目标，不是完整能力保持定理。附录部署蒸馏和若干编程实验明确使用AdamW，不能将21项实验统一称无梯度。对Hepta的启发是连接“腾出哪些参数”与“损失多少全局价值”，而非只看MSE。

零样本读取审查中，标签置换保留数值分组却破坏语义命名。作者明确多数配置只运行一次，只测试一个模型且不测试编辑。本项目的“自主理解”需要可重复干预、隐藏位置、等价表示对照；不能从已知索引编辑成功推断任意电路可自主找到。

WISP、FWSP、WSP-vs-GRPO、天气编辑与表格任务的原始来源及逐项范围保留在历史报告。未公开代码、摘要阅读、作者计划、保存数据重算均不写成新模型复现。

12月16日的Tool Use论文在14个开放模型上观察到明显可靠性差距；其工具成功项包含激活信息，不能统一解释为只看权重。论文也将32K与128K重试分列，并指出共享模型／提示的重复不是独立样本。Turing复现则发现部分成功更接近把程序编译成网络，输入层布局也能解释某些读取结果。由此本项目增加的设计要求是：程序本身、简单输入层读出、隐藏支持及等价置换必须分别作对照；这属于我们的实验设计推论，并非已经闭合自主电路定位。[原始来源审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v98_6016/literature/PRIMARY_SOURCE_UPDATE_ZH.md)

### 从局部重构误差到价值损失

固定环境、历史状态空间、mask与tie规则，令m(s)>0为父动作裕量，e(s)为理想分数变化，ε_machine同时覆盖父、候选的机器误差。终端tanh通道给出缩放度量D后，动作翻转由`4(‖De‖+ε_machine)^2/m^2`控制；沿父访问累加得到首次分歧概率δ上界。零裕量须单独保护。

收益支持区间长度B、调用上界H下，同一固定环境满足

\[
|U_1-U_0|\le(B+cH)\delta+
\kappa B\min\{1,\delta/(1-\alpha)\}.
\]

按访问／裕量权重构造G，Schur补补偿可最小化局部误差代理。实际候选须用自己的误差，不能把理想最小值当任意实现的上界。表示、Reset或环境核改变时，固定环境耦合证明不直接适用。完整推导保留零裕量反例，并把机器误差覆盖两端写明。[推导与边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v97_6016/math/VALUE_RETENTION_DERIVATION_v3_ZH.md)

## 9. NDU：全局风险与候选访问

有限吸收系统中，父V=r+PV，候选初始分布μ′、核P′、即时奖励r′、访问d′=μ′(I−P′)^−1，有

\[
J'-J=(\mu'-\mu)V+d'(r'+P'V-V).
\]

这保留初始表示、Reset／转移和候选访问变化。无限状态还要横截项消失及绝对可积；平均停止时间有限本身不足。此前已给反例与带权收缩充分条件，避免直接套用未验证无限和。

pooled CVaR采用全局η：

\[
F_\eta(\pi)=\mathbb E_\pi\left[R-
\frac{\kappa}{1-\alpha}(-R-\eta)_+\right]
-\kappa\eta-c\mathbb E_\pi N,
\qquad U(\pi)=\sup_\eta F_\eta(\pi).
\]

混合世界共享η，逐世界优化再平均是另一目标。用父η给候选下界时要扣父η误差、近似与截断误差。若业务要求完成任务，应预先给完成率、调用预算及风险上限，不能观察STOP最优后改变目标再声称原目标提高。

有限增广DAG上固定η可作访问流LP，正确次序为`max_η min_λ,ν`。小问题资格和主分支四硬约束参考解说明某些有限策略问题能精确求解；策略混合不等于平均权重，两法则各自最优也不代表一组共享参数能同时实现。反例、324组合资格及求解成本均在[历史数学结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/960d11519ff82c94d582d41c59c6a26e8d102cd1/qualification/wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md)。

固定主分支Fresh512提供反例：另一exact-active B49端点在512世界整体均值增加，但六个domain/law的pooled风险均增加；12项对梯度主比较的1.96SE区间都跨零。IID上平均每世界CVaR与pooled CVaR甚至符号相反。其候选身份不同于本支RN32 B49，不能替代本次确认，也不能忽略风险结果。[固定主分支研究](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f3f73e2a24371ddea2d72e50733649bb4c50d298/research/wsp_b49_fresh512_confirmation_20261222_0b80)

### 四个硬约束与首次分歧：新完成的推导

主分支四约束参考问题同时要求收益下限、完成率下限、调用上限和pooled CVaR上限。此次补全了从可行teacher到真实候选的保留条件。环境与费用固定，状态保留充分历史、Reset阶段和累计费用，两个策略使用相同可观测信息；令首次分歧概率为δ，收益支持宽B、总调用成本范围K、尾质量β=1−α，则最保守的损失分别不超过

\[
B\delta,\quad\delta,\quad K\delta,\quad B\min(1,\delta/\beta).
\]

有利修改可能在零约束余量下发生，故还构造了更精细的单侧界。固定全局η，终端向量为\(Z=(R,S,C,(-R-\eta)_+)\)。仅沿共同前缀传播，在首分歧状态s停下，按其概率w(s)累加候选动作后续可达的L／U包络与teacher条件值差。收益、完成取下界；成本、hinge取上界，风险上界仍为\(\eta+H^{upper}/\beta\)。这不要求遍历候选完整续轨迹，但要求first-hit条件下teacher续值确由同一充分历史确定。混合策略的隐藏随机种子不得变成候选可用信息，完整实现成本需另计。

独立审阅后的v2推导及Fraction实现通过9节点DAG的16策略穷举：256策略对×4个η×3个β，共3,072组；12,288个逐通道分解恒等式全部成立，165组通过充分门且无误接收。另保留CVaR混合不凸、费用历史错误合并、零余量有利修改及首次分歧后不查询候选的反例／正例。CPU约1.08秒。2,907组未过充分门不等于实际质量失败；资格没有调用Hepta Actor、真实世界或新权重。[完整推导、代码和资格结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v98_6016/first_hit_four_constraints/FOUR_CONSTRAINT_FIRST_DISAGREEMENT_v2_ZH.md)

## 10. HIA原生子系统：已实现和仍需完成的边界

Agent提出解释与编辑计划，执行系统检查支持、可行性、实际模型和全局价值，再整体采用或恢复。REA式观察记录帮助追溯证据，不能独自决定权重修改正确。

```mermaid
flowchart TD
    A[检查点和参数语义] --> B[电路假说与可行性]
    B --> C[隔离候选及完整写集]
    C --> D[实际模型与全局价值]
    D --> E{冻结质量门}
    E -->|通过| F[整体候选版本]
    E -->|失败| G[完整逆向恢复]
    F --> H[未见数据与生产验证]
    G --> B
```

V13r3在同一实际owner内完成原生预算预检、参数操作、实际质量接合。代码准入4次VM、4次native；参数路径另有2次整数预算native和4次参数native，合计native10次。质量另跑307,936 Actor、1,416完整PMF。保存格式保护候选通过两法则门；naive RN32质量失败后自动inverse，完整172,222字节父工件恢复，两个租约释放。whole wall31.098382238秒，父CPU3.7723秒，子user/system另记25.276／0.370秒。[实际HIA结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/960d11519ff82c94d582d41c59c6a26e8d102cd1/qualification/wsp_research_continuation_20261220_v96_6016/native_hia_v13r3/README_V13R3_NATIVE_PREFLIGHT_QUALITY_ZH.md)

| 子系统 | 已实际完成 | 仍需实现／验证 |
|---|---|---|
| 参数与工件 | 完整父、header、tensor范围、保护字、全写集 | 更多容器与动态结构 |
| HIA页／原字操作 | typed F64/F32正逆、finite、CAS、整数预算 | 通用矩阵和完整神经前向原生化 |
| 生命周期 | 预留、隔离、质量失败inverse、完整父恢复 | 断电、kill、并发生产服务的持久原子恢复 |
| 模型质量 | 同一候选的原Actor、两法则PMF和冻结门 | 当前仍含Python/Numpy |
| Agent规划 | 语义映射、见证导向支持、射线和投影数学 | 隐藏支持定位、跨任务选择及原生规划器 |
| 采用 | 不可变候选、逆工件、研究owner终态 | 未见数据和Pocket4实时收益后的生产采用 |

当前原生部分是页、整数与原字事务；全对象owner、Actor、PMF及部分规划仍有宿主代码。不能发布为全部HIA原生，不能宣称全局最优权重计划，也不能把正常inverse等同断电条件下的生产回滚。

## 11. 剩余问题及闭合标准

持续研究以新推导、候选、实验、反例和交付计量。没有用每小时定时任务替代研究，也不把单个长实验当作持续方法改进。以下仍是真实开放项。

| 问题 | 当前进展 | 下一项闭合证据 |
|---|---|---|
| 修复联合退化且保留Q增益 | 射线等价B；投影实际19行半余量拒绝 | 同域存储修复或明确区分的原候选机器诊断，以及完整收益 |
| 独立世界确认 | G64完整；E00跨CPU合同拒绝已收齐释放 | 数值接口闭合、完整E/V与原28事件统计，再作五臂机制 |
| GPT跨格式泛化 | D8与H3完整；H3主分E3为31/64，跨格式仍不稳定 | 事先固定的新方法及独立样本确认，全部格式和失败成本 |
| 自主电路定位 | 已知支持干预、因果分解 | 隐藏位置、无权重／置换对照、独立任务定位 |
| 状态／Reset／物理first-passage | 首分歧四约束推导与精确资格完成 | 真实状态、Reset和完整费用历史接合，实际候选及端到端实验 |
| 完整HIA原生 | 原生字事务、预算和质量失败恢复 | 原生规划、前向、分布验证、持久并发恢复 |
| Pocket4真实收益 | 身份和运行状态已核实 | 行情、时间窗、足量独立前瞻和费用后收益 |
| 总成本优于训练 | 有限质量对照已完成 | 匹配数据、发现预算、调参机会、失败成本及重复实验 |

科学结果绑定父检查点、数据、源码与实际资源身份。Git提供可审阅源码、协议投影、原质量结果、完整比较及索引；完整原权重与逐字状态留在专用原件。远端原件完整和本地运输完成分别记账。旧失败不被后继覆盖，准备阶段不写成已运行。

## 12. 复核入口与报告整理

本增量见[V98源码与证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v98_6016/PUBLICATION_INDEX.json)。上一版完整交付由固定提交[8eb55e9](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8eb55e912cfd17d006e3807dec5988c454afdb32)保留。报告沿用固定文件名和同一Library条目，当前正文更新实际状态，旧失败及历史推导由不可变提交保留。

复核顺序为Pocket4只读状态、四臂和射线原结果、凸投影精确拒绝、四约束首次分歧推导、新64世界合同失败、H3完整原件与全格式比较、HIA事务边界。模型执行、科学质量、独立泛化和生产采用分别标记；尚未完成的环节继续明确列出。
