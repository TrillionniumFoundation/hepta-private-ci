# 固定免费 bypass 与可学习 query decoder：可行性、梯度退化及训练合同

状态：纯理论及接口提案；本目录没有模型执行、训练、gate 求界、求解器或新数据读取。原 Optional 资格、保存联合律、baseline、价格和确认集均不修改。这里的“免费 bypass”仅指**免于额外 gate/query 计算费用**，baseline 自己的 encoder/parent/head 成本仍完整计入。

## 1. 必须区分的三个策略合同

已资格 Optional400 的真实 static 入口是 stop19：encoder1、parent16、head2，无 gate、K、child、implicit H。原 paid-gate 入口停止需20，查询需37；有限反事实图同时计算停止和两个 query child，实付57/context。query 的 future value 为 T_e−18c，当前值为 H(T_−−18c,T_+−18c;p,f)−19c；static 是 T_B−19c。H 不平移不变，停止不得插入 dummy H，也不得把18c从 H 内移出。c 为既有 binary64 价格字0.0005对应的实数；精确保存律按该原字的有理数解释。

因此必须区分：

1. **已实现 baseline B**：确切旧权重、旧可见信息、旧评分合同和19的路径收费。
2. **离散 bypass 标签**：部署清单预先选择 B 时，实际直接调用原 static 入口，不调用已训练 gate 或 query decoder。
3. **混合策略的选择装置**：若每请求实际计算 gate，必须收费。原 sigmoid gate 的 g=0 端点仍是 stop20，不能改名为 B19。

将 B 加入原策略类首先得到不交并
\[
\Pi_{\rm enlarged}=\{B\}\cup\Pi_{\rm paid\ gate(20,37)}.
\tag{1}
\]
它足以提供固定baseline可行策略，不自动实现成本19/37的免费逐请求混合。

下文的
\[
M(g,\theta)=(1-g)M_B+gM_Q(\theta)
\tag{2}
\]
有明确前提：动作选择装置无另计的抽象费用，或者其全部费用已分别包含在R_B、R_Q中；选择不窥见未来目标、观察或输出。若两个分支每次额外共同支付h，则正确的是
\[
M_{\rm paid}(g,\theta)=e^{\eta h}[(1-g)M_B+gM_Q(\theta)].
\tag{3}
\]
不同分支附加费h_B,h_Q须分别乘e^{ηh_B},e^{ηh_Q}。选择装置的硬件时间、内存、随机数和字节操作仍记账；抽象价0不等于硬件免费。

原动作族准确写成stop20/query37；新B19/Q37理想彩票若要执行，必须另立profile及物理调用证据。也可始终保持(1)，先离线选定B或某个付费gate，避免把未实现选择装置塞进旧价格合同。

## 2. 概率、信息和可微性假设

I是请求开始时完整公开信息，分布固定为μ；Y是未知目标。所有候选使用同一I、环境P(Y|I)、合法预算和奖励规则。query通过已付费用的环境通道K得到事件E，再生成O；bypass不取得E。g(I)在E、Y、未来O出现前可测。模拟Y及ScoreSupport只进入环境和离线评分器，不进入gate或生成器。

基线参数、模型身份、输出律、费用和目标参考固定为B。第一阶段θ仅含query独占decoder参数，不影响B、共享frozen prefix、μ、P(Y|I)或K。允许输出概率和生成值依赖θ；共享encoder/moving baseline另见第8节。

净奖励R_A=quality_A−C_A，C_A包含实际路径全部收费。η>0固定，合法参数/原子满足L≤R_A≤U，故指数矩严格正有限。有限支持、概率/奖励在参数内点连续可微，导数可交换求和；一般分布需要可积支配。支持改变、量化阈值、零事件和部署拒绝点不由该可微假设覆盖。

定义
\[
m_B(I)=E[e^{-\eta R_B}\mid I],\quad
m_Q(I,\theta)=E[e^{-\eta R_Q(\theta)}\mid I],\quad
M_B=E_\mu m_B(I).
\]
标量g与I无关时，M_Q=E_\mu m_Q给出(2)。一般可见gate为
\[
M(g,\theta)=M_B+E_\mu[g(I)\Delta_\theta(I)],\qquad
\Delta_\theta=m_Q-m_B.
\tag{4}
\]
外部CE=−logM/η是NDU优化的约束，不能把非熵NDU改名为CE。

对明确的Optional根彩票偏好，令V_B为吸收停止值、V_Q为含原implicit H的query NDU，根聚合参数ζ>0固定（原实现ζ=η=4）：
\[
Z=E_\mu[(1-g)e^{-\zeta V_B}+g e^{-\zeta V_Q}],\qquad
{\cal N}=-\log Z/\zeta .
\tag{5}
\]
这是有限策略彩票扩展，不是连续资源敞口，也不是一般NDU唯一允许的随机策略法则。

## 3. 可行锚定理及其准确范围

设约束CE(P)≥CE(B)，等价M(P)≤M_B。若策略类包含确切B，B本身满足硬预算和输出合同，则可行集合非空，B取等号。定义良好的精确最大化问题，其最优值或上确界不低于N(B)。若参数/策略域紧、包含B、约束闭且目标连续，最优值还能达到；否则这里只保证非空及上确界比较，不保证算法找到最优解。

证明只用B在同一环境下与自身完全相同。无需query更强，也无需先估计总体M_B：实际B与参考B是同一个物理随机核及费用时，相等是结构事实。实现须验证身份，不能用近似CE数值冒充baseline。BareBaseline必须是独立合法标签，不能先要求一个未使用的query提案通过准入；否则无效query参数仍可阻断B，集合包含只是纸面上的。完整反事实图内设g=0，也不等于实际跳过query的bypass。

若要求
\[
CE(P)\ge CE(B)+\delta,\qquad T=M_Be^{-\eta\delta},
\tag{6}
\]
δ>0时B不再可行，整个类仍可能为空。绝对门槛高于CE(B)、预算小于B费用、额外前处理费或baseline身份变化也会破坏锚。

固定θ，每个可见context独立选择g∈[0,1]时：
\[
\min_g M=E_\mu\min(m_B,m_Q).
\tag{7}
\]
逐点选择较小矩达到该值；有限context没有可测选择困难。含B使δ=0时(7)不超过M_B；若m_Q>m_B几乎处处，任何在正测度上真正query的策略都严格违反baseline门槛，只剩g=0边界。加入B关闭的是“全类空域”，不凭空创造有用query。

共同标量g的可行区间：
- δ=0且M_Q>M_B，只能g=0；
- δ=0且M_Q≤M_B，全部g∈[0,1]可行；
- δ>0须M_Q≤T，且g≥(M_B−T)/(M_B−M_Q)；M_Q>T则无可行g。
前提均为完整成本已进入两矩。

仅pooled M_Q≤M_B可保证共同标量g，不能保证任意依赖I的gate。若逐条件m_Q≤m_B几乎处处，则所有合法可见gate可行；在g>0且严格较小的正测度集合上得到严格CE增益。后者是强充分条件，不应当作训练容易满足的假设。

## 4. g=0 的query学习梯度为何消失

B固定、θ为query独占参数、gate不依赖θ时：
\[
\nabla_\theta M=E_\mu[g\nabla_\theta m_Q],\qquad
\nabla_\phi M=E_\mu[\Delta_\theta\nabla_\phi g_\phi].
\tag{8}
\]
\[
\nabla_\theta CE=-\frac{E[g\nabla_\theta m_Q]}{\eta M},\qquad
\nabla_\theta{\cal N}
=\frac{E[g e^{-\zeta V_Q}\nabla_\theta V_Q]}{Z}.
\tag{9}
\]
g≡0时，query参数的外部CE、NDU及任意有限乘子的拉格朗日梯度全为0。对最大化问题L=N−λ(M−T)，λ≥0也不能消除乘g结构。

这是目标及信息合同的结果，不是自动微分坏掉。有限sigmoid参数只给0<g<1，确切B甚至不在此参数族中；g趋0时query梯度通常按g缩小。用阈值或浮点下溢将g写成0，不能冒称原光滑族仍具有完整边界梯度。离散B标签必须显式保留。

即使远处存在优于B的可行query，一阶联合优化也可能停在baseline脊面：g=0时全部θ给出同一输出及目标，当前query风险更差时增大g先违反约束。该现象不证明全域最优或训练不可能。约束资格退化、非凸物理图、局部KKT与有限回溯都不能保证绕过平坦区。

若g=g_φ(I,θ)，必须另加E[Δ_θ∇_θg]和(5)相应gate项。显式恒定bypass模式无这条路径；θ依赖软gate不能假称固定g。所有裁剪、门槛和非光滑分支另作边界合同。

## 5. 反事实branch训练解决信用缺失，不保证能力

定义独立的query训练目标
\[
{\cal L}_{Q,\rm risk}(\theta)
=\frac1\eta\log\frac{M_Q^{\rm train}(\theta)}{M_B^{\rm train}}
=CE_B^{\rm train}-CE_Q^{\rm train}.
\tag{10}
\]
固定B时，其θ梯度没有部署gate的g因子。部署仍保持B时，离线付费运行query反事实可得到decoder信用；不必先把未获风险准入的query部署给用户。

(10)仍可能梯度0、局部停滞、参数盒无可行query或预算耗尽。未通过预定完整费用风险门，应保留B和全部负结果，不能降baseline、减query收费、改target law或在evaluation之后改规则宣布闭合。

正确pooled目标为
\[
M_Q^{\rm train}=\sum_i\alpha_i m_{Qi},\quad
{\cal L}_Q=\frac1\eta\log\sum_i\alpha_i e^{\ell_i}
-\frac1\eta\log M_B,\quad \ell_i=\log m_{Qi}.
\]
条件logmoment的梯度权重为α_i e^{ℓ_i}/Σ_j α_j e^{ℓ_j}，不是等权mean conditional CE。高风险context得到较大权重；改成后者会改变问题。

完整反事实律为
\[
m_Q(I,\theta)=\sum_{y,e,o}P(y\mid I)K(e\mid y,I)
\pi_\theta(o\mid I,e)e^{-\eta R_Q(\theta,I,y,e,o)}.
\tag{11}
\]
生成器只读I、已付观测e及合法后验，y只用于离线评分。有限精确枚举有
\[
\nabla m_Q=\sum w_\theta e^{-\eta R_Q}
[\nabla\log w_\theta-\eta\nabla R_Q].
\tag{12}
\]
query独占head且parent/channel冻结时，P、K对该θ导数确为0，但token概率score和连续图像reward路径都保留。“channel参数冻结”一般不意味着dK/dh=0；θ若可改parent，事件概率、后验到child值/held input和dK/dh必须回传。NDU梯度还需implicit H完整导数；外部风险梯度不能拿H偏好导数替代。

decoder训练不意味着可以从旧输出表推出任意新θ的输出。可缓存确实不随θ变化的真实full400特征，但新decoder、token概率、reward和完整矩必须重新评价。反事实标签/事件必须来自授权训练数据或已验证模拟环境，不能猜出未知真实Y或把未取得的观察当实际K返回。

若最终使用离散PCM、PNG或确定token选择，连续decoder的pathwise导数不自动等于离散生成图导数。soft训练、随机输出score及实际payload评价分别定义；straight-through只能标surrogate。旧Optional连续评分或保存net reward字不能静默升级成已验证的自然四模态codec。

## 6. 可检验的两阶段训练与部署分离

**Phase I：query可行性恢复。** 冻结B、评分/价格/law/参数盒，优化(10)或等价的明确违反量，每个提案不按当前部署g缩放梯度。优化器、步数、回溯上限、全候选/失败计费及终止规则必须在新执行冻结前固定。未通过完整费用的预定风险门，不给query部署资格。

**Phase II：同一固定baseline门内最大化原NDU。** 在可行候选上优化或选择NDU，风险仍独立评价。可学习query参数和可见gate，但每次接受都重新核完整混合矩及实际支持路径费用；Phase I的query pooled改善不免除gate相关性检查。若同时有M_Q≤M_B且pooled query NDU高于baseline NDU，则任意共同标量g>0都是可行且严格改善NDU的充分条件。这是由(2)(5)推出的条件命题，不是现有权重已满足的结果。

**候选菜单**始终包含原B。训练、被拒提案、counterfactual评价、校准、导出及保全全部保存，不能只报最终胜者。按预先固定规则在校准上选一次，再冻结policy/weights/law/fees；evaluation只报告。已见development数据不变成新holdout；本目录不授权读取原确认集或自行采新数据。

精确有限保存律可用严格有理或外向矩界作接受；不分离就是未证通过。未知总体需独立校准或law转移界。含B经验菜单只保证经验最优不差于B，不保证总体候选改善；真正返回同一个B的结构等价仍成立。

例如预先固定K个候选、独立n个样本、完整reward∈[L,U]，配对
D=e^{−ηR_P}−e^{−ηR_B}
的范围宽度为2w，w=e^{−ηL}−e^{−ηU}。单侧Hoeffding及K重比较给出
\[
E D\le\overline D+w\sqrt{2\log(K/\alpha)/n}
\]
同时概率至少1−α。条件是候选与验证样本独立、环境正确、全成本和停止规则预定；参与本设计的旧validation不能追认独立性。未知law、非独立样本或重复选择另需证明。本目录没有执行这个统计门或请求新数据。

## 7. 成本不能在训练和推理之间消失

原已实现full counterfactual图为57/context，在线paid gate单路径为20或37，static为19。新理想B19/Q37混合若合法，平均抽象work为19+18g；原paid gate为20+17g。两个平均式都不能替代指数矩内逐路径收费，也不能替代硬预算的每条可能路径上限。

实际训练可共享一次parent/初态，或在只训练query head时缓存不随θ变化的child特征。这是物理复用：必须绑定输入/模型/law/feature/版本，列出首次生成缓存的全部代价及每次命中；不能把已计算branch当成免费的观测。改变影响缓存的参数后，旧缓存不能冒充新query物理结果。

优化及反向计入离线训练ledger；部署只走所选实际路径。总资源至少拆为：
缓存/特征准备 + 全部训练提案forward/reverse + 全部校准/evaluation + 导出/保全 + 实际部署请求。
宣称摊销成本须另给固定服务请求数N及训练成本/N，不能无条件摊到无限请求。抽象work、CPU/墙钟/内存/字节、外部观察费用是不同列，不相互替代。

本理论不把57/context枚举说成在线37，不把baseline自带19叫0。在线预算限制实际允许路径；离线枚举两个child不能算作单请求的两条免费轨迹。

## 8. 共享encoder、共享head与移动baseline不同

θ若改变baseline自身，则
\[
M=E[(1-g)m_B(\theta)+g m_Q(\theta)],
\]
\[
\nabla_\theta M=E[(1-g)\nabla m_B+g\nabla m_Q+
(m_Q-m_B)\nabla_\theta g].
\tag{13}
\]
g=0时总体梯度通常是baseline梯度，并不为0；只有query独占方向仍无信用。固定baseline权重也不等于其对输入I的VJP为0。

若门槛也取移动baseline M_B(θ)，约束差为E[g(m_Q−m_B)]，g=0总等号，但仅比较同时改变的参考，不保证不差于原θ_B。可以把baseline变坏而让query相对它合格。若参考固定为原M_B(θ_B)，g=0的新baseline不一定可行，必须真实比较，不能detach基线梯度后套固定锚证明。

最小实现应冻结原847参数中一切影响B的块，并给query独立decoder头；原共享head_w/head_b不能原地更新。共享prefix复用同一owner/carry的条件是完整参数和物理状态相同。query若有另一个可学习encoder/parent，不能同时要求任意新θ与原B共用未改变prefix；须分开模型/owner并完整收费额外初始化、编码和gate前处理。保留baseline权重文件本身不证明实际bypass没有先运行query前缀。

## 9. 与固定保存律gate界的关系

saved_law_bound.py的SHA为7a5bc5368efcd47a6698f05298ddcc8d0e281f62ab9e196a03feef88e5ddcbc7。它定义180个保存F64原子的显式条件归一化law：两context等权，stop20/query37保留联合target/event/token及原net reward；B19由stop20净奖励加确切PRICE定义。该源在本代理读取时尚未执行；root随后报告其唯一首次运行与独立精确读回完成。本目录不重复该计算，也不据其反馈改公式。

固定law的原gate最优矩是E min(m_stop20,m_query37)。若各context query矩严格较大，最优gate为stop20；由B的定义，CE_B−CE_*恰为PRICE，这是该law上的实数恒等式，不是对原F64 evaluator末位的声明。若最佳矩大于M_B，原收费gate族不可行；显式加入B使扩大类可行。学习decoder改变输出law，必须重新取得新θ的物理输出、评分及全成本；旧180原子的数值界不直接覆盖新θ，也不证明未知总体真律。

## 10. 最小闭合目标

第一步不是宣称全模态训练更好，而是可审的最小新profile：

- 原B身份及真正static路径保持；
- query独占参数在部署g=0时仍可获得离线counterfactual梯度；
- 外部风险和原NDU梯度独立；
- 全部候选重新作完整成本评价，含B菜单封存后才部署；
- failed/infeasible/not-certified保留，不能自动改baseline、预算、信息或奖励。

接口、执行前必须固定的字段、解析失败例另列。当前没有可调用训练器、资格器或数据读取入口，也没有预先宣布性能优势。

