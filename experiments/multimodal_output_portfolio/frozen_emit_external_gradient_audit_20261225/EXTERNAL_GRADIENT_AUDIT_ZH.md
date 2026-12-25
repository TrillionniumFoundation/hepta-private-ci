# Frozen Emit 78维：外部可行性目标及其完整VJP合同

本片是独立源审计和数学核对，不是新训练源。未导入模型、读取训练结果数组、执行新forward/gradient/资格，未修改原固定Emit或weighted reference。作者/root已报告32次更新及最终Emit3选择；本片不重复这些运行，也不独立认证尚在归档的结果数值。

## 1. 当前真实外部目标是什么

已读 `weighted_control_core`、`weighted_control_qualification_support.path_law/external_net_ce`、`weighted_control_objective` 及现有完整adjoint。每个输入i具有21条完整终止路径h：root停止、4条一次refine后停止、16条两次refine后强制停止。物理路径质量为

\[
P_{ih}=\exp(\mathrm{log\_reach}_{ih}+\log\pi_{ih,E}),\qquad
\sum_hP_{ih}=1.
\]

log_reach已经含沿途actor动作概率与实际visible-kernel符号概率。每条路径的真实cap40抽象账是

\[
c_h=.0005(4+18|h|),\qquad |h|=0,1,2, \tag{1}
\]

即4、22、40单位。一次refine为controller1+selected kernel1+QVI16；终止actor1+两个头2；encoder/初态1。强制停止层也付controller。全树训练的21头/20条16tick边是离线计算，不按一条路径费用冒充在线工作量。

每个节点的 `conditional_terminal.terminal` 已完整积分十类token输出与固定三原子目标joint law：

\[
G_{ih}=-\frac1\eta\log\mathbb E[e^{-\eta R_{ih}}\mid x_i,h],
\quad R=\tfrac12\mathbf1\{\text{token}=Y\}+\tfrac12(1-\mathrm{MSE}_{64}),\quad\eta=4.
\]

图像仍是连续sigmoid补全；本研究没有执行实际PNG编码。目标law由同一 `FrozenAffineLawMap.bind(observed)`给出，生成树及actor不读取真实Y。当前visible kernel是单独声明的状态依赖合成随机结果law，不是经验证能揭示Y的新观测通道，因此同一输入的目标law并未随创新符号重新Bayes更新。

真实外部指数矩及负CE损失为

\[
Z(\theta)=\frac1n\sum_{i,h}P_{ih}(\theta)
 e^{-\eta(G_{ih}(\theta)-c_h)},\qquad
J(\theta)=\frac1\eta\log Z(\theta)=-\mathrm{CE}_{ext}. \tag{2}
\]

相同η使先在terminal积分、再在路径和context积分与完整联合law等价。它是pooled root CE，不是平均各context CE。现 `external_net_ce` 用独立stdlib积分，并与 `root_physical_flat_ce_diagnostic`核对；这个诊断和原非熵NDU不是同一个函数。

## 2. 现有训练为何还缺一条外部约束导数

原 `Evaluator.assess(gradient=True)` 只调用 `weighted_control_adjoint.gradients`，返回原非熵NDU损失的完整梯度再取78坐标。`projected_search`沿NDU上升方向尝试固定步长，只把external CE不低于**当前点**作为接受过滤；它没有沿外部可行性目标求梯度，也没有在训练中保证先达到Emit3门。

原NDU的中间值由weighted cubic隐式核给出，其terminal loss credit总量可以小于1；偏好ρ/c/A的state导数也进入梯度。式(2)没有这些隐式偏好项。仅更换根context权重后复用原adjoint，仍会误传cubic收缩和preference-state导数；不能得到所需外部梯度。

需要一个独立外部目标/VJP，复用同一完整物理tree和已经算出的joint terminal，但换成式(2)的全部路径credit。旧NDU梯度继续保留，供可行后优化原目标；不是把原目标改叫entropic CE。

## 3. 路径风险权重与terminal cotangent

令

\[
s_{ih}=\log P_{ih}-\eta(G_{ih}-c_h),\qquad
w_{ih}=\frac{e^{s_{ih}}}{\sum_{j,g}e^{s_{jg}}}.
\]

这是整个n×21集合的一次稳定logsumexp posterior，所有正支持权重为正，且总和1。第一导数为

\[
dJ=\sum_{i,h}\left(\frac{w_{ih}}\eta\,d\log P_{ih}
                         -w_{ih}\,dG_{ih}\right). \tag{3}
\]

费用已经在s中；固定路径的c_h不依赖连续参数，不再另减/加平均work的梯度。路径概率变化对更深费用的影响已经包含在score项中。

原 `terminal.pullback(leaf, weight)` 明确接受对-G的非负loss credit，所以直接传终止路径的w_{ih}。不能传整棵子树权重、再乘reach，或重加一份token score；terminal函数已经包含token输出概率及目标law的倾斜posterior。全部terminal credit之和应为1，不应沿用旧NDU只要求≤1的收缩解释。

这些w是第一VJP的已求cotangent系数，不再对它们额外求导；额外求导会把一阶链重复计算。

## 4. 完整actor与visible-kernel score链

对某节点k，令A_{ika}为所有最终路径经过该节点、当下选动作a的w之和。a=E时只等于本节点停止w；a=A/B时等于两个符号child全部终止后继w之和。令T_{ik}=Σ_a A_{ika}。这些权重已经含完整前缀，不再乘actor policy或符号概率。

非强制层的actor是π=F+S softmax(logits)，F=1/16、S=13/16。其精确logit cotangent为

\[
\bar z_{ika}=\frac S\eta\,\mathrm{soft}_{ika}
\left[\frac{A_{ika}}{\pi_{ika}}
 -\sum_b\mathrm{soft}_{ikb}\frac{A_{ikb}}{\pi_{ikb}}\right]. \tag{4}
\]

这不是普通softmax的A−Tπ公式。可用原 `actor_pullback(node, A/T, -T)` 实现同一代数，但要明确T的非零准入与数值处理，或直接实现式(4)。depth2强制Emit必须直接返回零actor cotangent，不能对policy的零位做除法。

对某refine动作，p为冻结visible kernel在当前真实state/encoded/clock上的plus概率，W_+、W_-为经过对应child的全部终止w之和，则

\[
\bar p=\frac1\eta\left(\frac{W_+}{p}-\frac{W_-}{1-p}\right). \tag{5}
\]

把它传给原 `FrozenVisibleKernel.pullback`，得到15维可见特征cotangent。原p具有1/16支持下界。不能用原weighted implicit kernel的probability derivative替代式(5)：那个导数含非熵children/innovation惩罚，属于不同目标。

本外部目标的直接preference-state cotangent严格为0，因为ρ/c/A映射没有参与式(2)。这不等于整个boundary cotangent为0：terminal head、actor状态、visible-kernel状态及后继carry仍共同贡献它。

## 5. 物理、初态、encoder和输入链必须保全

可以复用现adjoint的物理下半部分，但不能复用其非熵credit生成部分。每个目标的完整逆序应为：

1. 每个节点用w调用joint terminal pullback，累加head_w/head_b、可见copy输入及目标law-map输入cotangent。
2. 将terminal readout、式(4)的actor feature和式(5)的visible-kernel feature cotangent合并。readout前8维按2/SPAN进入boundary；encoded5维累加xbar；stage/budget是这个固定有限图的常量坐标，不求连续离散深度导数。
3. 从深到浅，对20条原QVI trace分别 `q.pullback(..., terminal=state_bar)`。累加完整body梯度与所有父carry数组，不能只传boundary而丢active/age/escape；不能只保留一个child的carry。
4. 每条边的held input为encoded+.25*tanh(driver_raw[a-1]+sign*DELTA)。每tick输入cotangent相加后，一支进入encoded，另一支经稳定tanh导数进入正确action/sign的driver_raw；四种signed支路都要保留。
5. 全部child carry归根后，只调用一次 `q.initial_pullback`，包括B3 deposition到初始boundary的链。该函数仅把base初态参数梯度写入body68:76，不允许再额外回传一遍deposit。
6. encoded处将各held-input、actor、kernel与initial input bar合并，再经稳定tanh导数回encoder及observed；mean是冻结原件，不能把当前输入扰动解释成重新估计mean。
7. observed总梯度还包含terminal直接copy和 `provider.pullback` 的law-logit/support依赖，最后把缺失输入位设零。当前masked-completion律令可见输出与可见目标一起复制输入，这些相应MSE项为零/相消；仍应保留完整合同，而非据单个fixture删链。

完整九块F64梯度通过shape/finite检查后，才用 `Anchor.restricted_gradient` 抽出body[:68]和driver_raw[2,5]。冻结actor/head/encoder参数不意味着它们对状态的导数可以删除。特别是depth1的actor和visible kernel会随着这78坐标造成的物理state变化而变。

若同一个assessment同时需要NDU和external两条梯度，共享已算tree/terminal可以避免重复forward，但两个reverse或一个明确的新多cotangent实现都必须如实计费。不能把实际第二次20-edge reverse写成零成本，也不能再一次初始化物理tree来求同一约束。

## 6. “固定Emit”对参数与对输入的不同含义

`q.initial_state`只读body[68:76]、adapter和encoded；78自由坐标全不改变初态。encoder/adapter/head也冻结，所以Emit3的state/output/目标law值、root actor与root signal对78参数均不变。这是逐源码可证的结构事实，不依赖某一次近似相等。

但是Emit3依赖observed输入。若新接口返回的是约束差而不是external损失本身，input VJP不能遗漏这一项。

设δ为预先固定margin，J_E=-CE_Emit3。约束等价写法为

\[
g_{log}=J-J_E+\delta\le0,
\quad\text{或}\quad
g_{moment}=Z-e^{-\eta\delta}Z_E\le0. \tag{6}
\]

对78自由参数，∇J_E=0，∇g_log=∇J，∇g_moment=ηZ∇J，两个下降方向仅差正尺度。尺度变化会改变固定步长的实际更新，必须在新协议中固定，不能无声沿用旧步长并假称同算法。

对输入则必须使用

\[
\nabla_xg_{log}=\nabla_xJ-\nabla_xJ_E,
\quad
\nabla_xg_{moment}=\eta Z\nabla_xJ-
 \eta e^{-\eta\delta}Z_E\nabla_xJ_E. \tag{7}
\]

“anchor固定”不能解释为对所有输入都常数。接口应明确 `external_loss_input_bar` 与 `constraint_input_bar`，以及baseline使用同一输入的真实Emit3、独立固定anchor参数。

续跑状态还有一个具体接口边界：r3恢复的Emit cache只有state.flat、encoded、outputs、law digest和metrics，不是完整反向trace。可在78不变式与root逐字比较通过后，复用当次tree.root、terminal leaf[()]和tree.encoder_raw来形成baseline输入VJP；它们对应同输入固定anchor，既不需要再执行actor/refine，也不需要重建encoder和物理初态。这个额外baseline初态反向调用仍须单列；其anchor参数bar不能误作候选自由参数bar。

## 7. 可行性恢复仍不保证动态类有可行点

旧候选池中的Emit3是实际无controller bypass；它不是当前floor actor能够精确表示的策略。把Emit3加入最终候选池保证有一个可返回baseline，却不证明78维动态参数类存在满足式(6)的点。

固定root停止概率q_i和root terminal值B_i。奖励≤1、depth1继续概率至少2F，因此不用任何新模型调用可在符号层得到必要下界

\[
Z_i\ge q_i e^{-4(B_i-4P)}+
(1-q_i)e^{-4}\left[(1-2F)e^{4\cdot22P}+2F e^{4\cdot40P}\right],
\quad F=1/16,\ P=.0005. \tag{8}
\]

q_i、B_i都对78参数固定。若某固定cohort上式(8)平均下界已经大于e^{-4δ}Z_E，则可以据该界证明这一个冻结训练类/cohort不可行；反之没有可行性结论。本审计没有把任何保存数据代入该界，也没有执行这一额外数值分析。

先减小J或g_log是合理的前瞻可行性恢复方向，再在可行域最大化原NDU。但投影梯度为零、有限步停滞、线搜索失败或32次更新仍未跨门，都不等于全盒不可行证明。新的分阶段训练必须预先固定阶段准入、最大步数、proposal、接受和selection/evaluation规则，保留负结果，不能在旧eval结果后改原研究的成功标准。

## 8. 新接口及审查重点

建议把新外部objective/VJP放独立目录，由确切tree、joint law、provider及参数身份绑定；禁止把旧NDU Objective冒充外部Objective。返回值至少明确：pooled logmoment/负CE、完整21路径概率与费用、全体terminal risk weights、九块参数gradient、外部损失input_bar、可选独立constraint contrast input_bar及实际reverse计数。

资格应针对完整外部数学函数与两类score链，而不是重复旧NDU梯度资格：完整path/joint展开核对、自由参数与输入方向差分、actor-state/visible-kernel-state/carry删链负对照、terminal credit总和1、相同输入固定Emit的78零导数及非零输入导数合同。若使用pure entropic逐层备份，它在实数中与式(2)等价；其F64结合顺序不同，不能未经对照就替换现独立flat CE的gate数值。

现有源码没有现成的完整external constraint VJP；真实缺口是这条目标导数及其资格/资源接线。原非熵NDU VJP并未因此被判为错误。所有论断限于冻结synthetic目标law、连续图像与cap40费用，未扩大为真实自然四模态或人口风险保证。
