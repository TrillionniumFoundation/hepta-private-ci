# 固定公共状态、STOP 与递归 NDU：收缩、改进和状态契约

状态：独立 SOURCE_ONLY 数学稿。没有运行模型、数值参考、solver 或 H，没有修改冻结实现。本稿证明实数递归目标的条件结论，不把有限 binary64 菜单或自动微分接线通过升级成全域包围、真实 law 认证或全模型最优。

## 1. 固定目标与符号

S 是有限公共状态集合，对全部合法后继支持封闭；每个 s 有有限合法继续动作 A(s)，并总可 STOP，值为 G(s)。取有限 B≥0，G(s)∈[−B,0]。若要求有限完成，终端状态只能 STOP，实际时钟/预算须进入状态，见 §5。

每个 (s,a) 在执行前公共信息中确定：Δ_sa≥Δ_min>0、单位时间成本 c_sa≥0、完整条件后继 law p_sa（p_i≥0、精确 Σp_i=1）、固定 β_sa≥0 和 next-state 映射。law 不依赖待求的价值向量。固定偏好参数 ρ>λ≥0；本稿不允许为了改进而任意改标签或改变目标。

\[
H_\Delta(v)=(1+\Delta\rho)v+\Delta\lambda\log\cosh v,
\qquad h_\Delta=H_\Delta^{-1}.
\tag{1}
\]

风险 F_sa 输入完整有序后继值。当前桥的实数对应式是

\[
m=\sum_i p_iY_i,\quad W=\sum_i p_i(Y_i-m)^2,\quad
F_{\Delta,\beta,p}(Y)=m-\Delta\beta(\sqrt{1+W/\Delta}-1).
\tag{2}
\]

完整共同 law 的方差不能拆分后丢协方差。源码稳定式 penalty=βW/(sqrt(1+W/Δ)+1) 与(2)相同，不能漏掉 Δ 或改风险单位。

确定成本的 backup 为

\[
Q_a(V;s)=h_{\Delta_{sa}}\{F_{sa}((V(s_i))_i)-\Delta_{sa}c_{sa}\},
\quad (TV)(s)=\max\{G(s),\max_{a\in A(s)}Q_a(V;s)\}.
\tag{3}
\]

c 是**单位时间成本**；现有 NodeInputs.additive_reward 是已积分有符号加项 k_add，接线为 k_add=−Δc。累计终值中扣过的费用不能再扣一次。随机 Done 费用必须保留真实 joint law 和事件位置，不能硬填共同 c，或在 h 返回后随意减费。

效用、clock 及 logcosh/sqrt 中常数 1 的归一化均沿冻结 profile。改变效用或时间单位必须一致转换整个模型，不能只换 Δ 标签或成本数字后继承本证明。

## 2. 风险条件：正 marginal 不足以单独推出 κ

在证明所需的共同凸域 D 上，要求 F 可微且

\[
\partial_iF\ge0,\qquad\sum_i\partial_iF=1,\qquad F(t\mathbf1)=t.
\tag{4}
\]

归一化来自 cash translation：F(Y+t1)=F(Y)+t。严格正边际只用于严格改进传播；收缩仅需非负。沿线段积分(4)得

\[
|F(Y)-F(Z)|\le\|Y-Z\|_\infty.
\tag{5}
\]

全空间上的序单调和 cash translation 也可直接证明(5)。仅有正导数的 F(Y)=K EY、K>1 是反例，其 Lipschitz 常数为 K。

对(2)，令 s_r=sqrt(1+W/Δ)，有

\[
w_i=p_i(1-\beta(Y_i-m)/s_r),\qquad\sum_iw_i=1.
\tag{6}
\]

必须证明 w_i 在整个所需域非负；保存点一次检查不够。Y∈[−B,0]^n 时 βB≤1 是简单充分条件，βB<1 给正质量 atom 严格正；这不是唯一准入证明。实际 profile 可使用其已证明的完整 innovation 门，不由本稿另设或放松参数。

域合同有两种：F 全空间满足上述条件，则各算子作用于完整 R^S；或只在指定域成立，此时所有比较策略的条件 continuation、backup 和中间向量都必须留在该域。一个充分合同是每个 Q_a 保持 I=[−B,0]^S：G∈I 且 0≤c_sa≤ρB−λlogcosh B 即可。带 STOP 的 max 保持 I，并不单独保证任意坏策略的 Q_a 保持 I。不能静默 clip 数值来补这一前件。

对固定 p，另有全空间充分门。令 z_i=Y_i−m，0<p_i<1，由 Σp_i z_i=0 和加权 Cauchy 得 W≥p_i z_i²/(1−p_i)。因此

\[
|z_i|/s_r\le\sqrt{\Delta(1-p_i)/p_i}.
\]

若每个有正质量的 atom 都满足 β sqrt(Δ(1−p_i)/p_i)≤1，则(6)在全空间非负。p_i=1 时 z_i=0；p_i=0 不需人为创建后验。这里只给可检查的充分门，不声称现有所有 profile 已逐项取得这项全域资格。

## 3. 隐式运输和 Bellman 收缩

对全体实数 v，

\[
H_\Delta'(v)=1+\Delta\rho+\Delta\lambda\tanh v
\ge1+\Delta(\rho-\lambda)>1.
\tag{7}
\]

H(0)=0，且 H 两端趋向对应无穷，故存在唯一全局递增逆。由中值定理

\[
|h_\Delta(r)-h_\Delta(r')|
\le\frac{|r-r'|}{1+\Delta(\rho-\lambda)}.
\tag{8}
\]

next-state 取值向量的 sup 距离不大于原 V 的 sup 距离。将(5)和(8)合并，每个固定动作有

\[
\|Q_aV-Q_aW\|_\infty\le\kappa_a\|V-W\|_\infty,
\quad\kappa_a\le\kappa:=\frac1{1+\Delta_{min}(\rho-\lambda)}<1.
\tag{9}
\]

STOP 的 G 是固定公共函数，其 Lipschitz 系数为零。有限 max 满足 |max x−max y|≤max|x−y|，所以

\[
\|TV-TW\|_\infty\le\kappa\|V-W\|_\infty.
\tag{10}
\]

这要求同一合法动作集、相同固定 law/Δ/c/F/G；不能在比较 V、W 时悄悄重新拟合 law 或改变动作过滤器。

全空间合同下 R^S 完备。局部合同下 I 是闭且完备，并且 TV≥G≥−B；由 F(V)≤0、c≥0、h(0)=0，TV≤0。因此 T 自映射 I。Banach 给唯一 V*，任意准入初值迭代收敛，且

\[
\|T^nV_0-V^*\|_\infty\le\kappa^n\|V_0-V^*\|_\infty,
\qquad
\|V-V^*\|_\infty\le\frac{\|TV-V\|_\infty}{1-\kappa}.
\tag{11}
\]

停止状态可直接固定 G；其行不影响 κ。Δ_min 是实际每条继续边的公共正下界，STOP 不需要伪造正时长。有限动作和有限状态只保证 max 可取、常数可统一，不自动认证状态足够或动作真实可执行。

## 4. 最优性、公共随机化和共同参数

固定公共策略 π 的算子 Tπ 在状态 s 取其指定动作或 STOP。若它满足同一完备域/自映射合同，也有唯一 Vπ。因为 TπV≤TV，单调迭代/有限截断给 Vπ≤V*。取任一逐状态达到 TV* 的动作形成 π*，则 Tπ*V*=V*；固定点唯一性给 Vπ*=V*。

对允许依赖完整历史的公共策略，必须先证明 S 是该过滤下的充分受控状态（§7）。然后有限剩余步数下由逆推知历史策略不能超过相同状态上的 Bellman 值。在无穷递归解释中，若所有合法条件 continuation 在统一有界域内，截断尾的影响至多 κ^n 乘尾值范围，令 n→∞ 得同一结论。

公共随机化也要明确其目标：若随机动作已被公开选择，后续使用该动作的 Q；选择前若按期望或一个常数保持、单调的风险聚合这些 Q，所得值不超过 max Q。于是无需随机化即可达到 Bellman 最优。若随机化被塞入另一个尚未声明的 latent law、改变 Δ/费用或披露信息，此论证不适用。

逐状态取 max 是允许 Bellman pasting 的完整公共策略类。真实共同 θ 的神经策略类未必能实现每个状态各自选择的拼接；V* 对它只是上界，不能据此声称找到了同 θ 的全局最优。训练/encoder 改变 law 或 STOP assessor 时，已经是另一个固定目标，须另作统一误差与可实现性论证。

若只证明了带 STOP 的 T 在 I 自映射，而未证明合法 Tπ 的共同域条件，(10)–(11)仍给 T 的唯一固定点，但不能无条件把它升级为整个已宣布策略类的最优值。全空间单调性，或所有合法动作对同一 I 的保持性，可以关闭此缺口。

## 5. 收缩不等于有限 STOP

单状态、λ=c=0、G=−1、Δρ>0，继续动作完全不改变物理状态或信息。等待 n 步再停的值是 −(1+Δρ)^−n，趋于零；任何有限 n 的值仍严格小于零。Bellman 固定点为 0，永远继续的策略在无穷递归解释中达到它。故若只允许有限 STOP，0 可以只是未达到的上确界；不能用 Banach 定理推出有限停时最优策略存在。

实际 NDU 若要求完成，必须固定公共 horizon/真实预算/步数资源的终止规则，例如每继续边实际时钟增加至少 Δ_min，至 T 强制 STOP。这样最多 ceil(T/Δ_min) 个继续边，有限逆推可实现最优。不能把时钟藏出 encoder 后把两个剩余时间不同的请求视为同一状态；也不能让模型免费重置 clock 或预算。若采用无穷问题，则需明确允许无限继续的递归值和终端解释，不能冒充有限生成完成。

## 6. 可认证的 baseline 改进

令旧策略 π 的真实值为 Vπ。一个同目标且可执行的新策略 π′ 若满足逐状态

\[
T_{\pi'}V^\pi\ge V^\pi,
\tag{12}
\]

则以 Vπ 为初值，Tπ′ 的单调迭代不减并收敛到 Vπ′，所以 Vπ′≥Vπ。若某状态的一步 advantage A=Tπ′Vπ−Vπ 严格正，则该状态最终改进至少 A。其他状态要严格改进，需要其合法公共后继在正 marginal 下能到达改进状态；不能声称所有状态自动严格变好。

κ 是上 Lipschitz 常数，不是下增益；不能仅由 A≥a>0 就写出改进下界 a/(1−κ)。安全结论是最终改进逐状态不低于 A。有限 horizon 用同一逆推得到对应版本。

若只有 U 和误差界 ||U−Vπ||∞≤e，且新 backup 数值近似的绝对误差≤η，则

\[
T_{\pi'}V^\pi-V^\pi
\ge \widehat T_{\pi'}U-U-\eta-(1+\kappa)e.
\tag{13}
\]

因此右侧逐状态非负是充分准入条件；严格正给严格改进。更直接比较旧/新 backup 时，由 Vπ=TπVπ 得

\[
T_{\pi'}V^\pi-V^\pi
\ge \widehat T_{\pi'}U-\widehat T_\pi U
-(\eta'+\eta_0)-2\kappa e.
\tag{14}
\]

这两个门都是充分条件，不保证检出所有真实收益。e 若来自已认证的固定策略 residual，可用 e≤||TπU−U||∞/(1−κ)；有数值误差时 residual 上界也必须包含该误差。

这些条件须覆盖当前初始支持与所有候选策略可达的公共状态，而非只覆盖训练抽样行。候选若由共享 θ 产生，直接对这个合法 π′ 检查即可；不能先逐状态挑动作、后假定同 θ 能实现。预测 law 的样本估计误差、encoder 失真和动作代价误差未包含在 η 时，(13)/(14)不认证真实环境改进。

## 7. Encoder 的受控状态契约

令 h 是实际公共历史，z=E(h)。精确 quotient 至少要求同 z 的任何两个可达 h：

- 合法动作集合与其公共实现一一对应，包括 STOP；G(h)相同。
- 偏好 profile、实际 Δ、费用记账方式、剩余预算/时钟、当前生成状态的有关部分一致。
- 对每个同一合法动作，完整下一公共 z、已公开结果/费用/时钟、终止标记及 terminal assessor 输入的**联合条件推前 law**一致。
- 若隐藏因素影响未来，z 包含对真实公共过滤充分的 belief，或有其他已证明等价统计量；不能使用未披露 outcome/source 标签来分可选节点。

只同 action 名称、同 embedding 距离、同均值或同 marginal modality 质量都不够。尤其方差风险需要共同 law 中的关联；同下一 z 路径但 terminal gross/成本不同，也不是充分状态。真实生成前缀、已有缓存/已付款信息、可用 token/服务预算和绝对/剩余时钟通常都会改变合法动作或条件 law，不能无证明丢弃。

在这些条件下，对提升 L\bar V(h)=\bar V(E(h))，有 T L=L\bar T。由固定点唯一性 V*=L\bar V*，且 abstract 公共策略可提升为真实合法策略。该等价不自动证明某个神经网络已经满足契约；保留的数据、source ID 和 same-forward tape 解决内容接合，不能代替统计充分性。

G 是同目标的公共 STOP 条件估值，不是把未观察的随机终值提前透露给 actor。若 STOP 仍有随机 assessment 或额外时长/费用，其 law 和事件 backup 必须先完整声明，不能直接当已观察的标量 G。

### 7.1 近似状态只通过同目标 backup defect 给界

保留真实合法动作对应、同 STOP/费用/clock 目标及共同值域。若在全部有关支持及所有 abstract continuation 上，逐动作（含 STOP）的提升误差统一满足

\[
\|Q_aL\bar V-L\bar Q_a\bar V\|_\infty\le\delta,
\qquad \|G-L\bar G\|_\infty\le\delta,
\tag{15}
\]

则 max 也有相同 δ，故

\[
\|V^*-L\bar V^*\|_\infty\le\delta/(1-\kappa).
\tag{16}
\]

对一个固定 abstract 策略及其合法提升，同样比较策略算子的固定点得到 δ/(1−κ)。若 \barπ 是 abstract 最优，两个界相加给

\[
0\le V^*-V^{L\bar\pi}\le 2\delta/(1-\kappa)
\tag{17}
\]

的逐状态上界。若 abstract 求解仅有 sup-norm policy suboptimality η_opt，再加 η_opt。这里 δ 已包括所要声明的模型/条件 law/clock/费用/终值/数值误差；embedding MSE 小或重建好，不能单独推出(15)。

仅有最优 max backup 的误差 δ 不足以保证提升策略的性能。例如两 action 的真实 Q 为 (0,−1)，abstract Q 为 (−1,0)，STOP=−2；两侧 max 都是 0，所以最优 backup defect 为零，但 abstract greedy 选择真实值 −1 的动作。可用一跳确定 terminal 的固定模型实现这个例子；没有数值实验。必须有逐动作或至少被提升策略的 backup 接合。

共同 θ 的受限族另行比较。若对同一参数类 Θ 中每个 θ 的对应真实/abstract 初始目标均有 |J(θ)−\bar J(θ)|≤e（如由(15)的 uniform policy 界和非扩张初始聚合给 e=δ/(1−κ)），而 \barθ 满足 sup_Θ\bar J−\bar J(\barθ)≤η_opt，则

\[
\sup_{\theta\in\Theta}J(\theta)-J(\bar\theta)\le2e+\eta_{opt}.
\tag{18}
\]

这不要求各状态独立最优 θ 可同时实现，但必须保持同一 Θ、实际初始公共支持和合法策略映射。不能把无限制 Bellman 最优减去一个网络值后，误称已经关闭参数优化 gap。

## 8. 纯 idle 的精确统一阈值

这里“纯 idle”严格指：没有新反馈、生成改进、可用动作变化、终值变化或信息收益；固定 continuation 是同一个 v∈[−B,0]，law 退化常数；唯一变化是已声明的 Δ 运输及单位时间成本 c。若等待改变 deadline 成功机会、latent posterior 或后续菜单，就不是本节的 idle。

由 F(v1)=v 与 h 递增，

\[
Q_{idle}(v)=h_\Delta(v-\Delta c)\le v
\iff c\ge-\rho v-\lambda\log\cosh v.
\tag{19}
\]

令 b=−v∈[0,B]，f(b)=ρb−λlogcosh b，f′(b)=ρ−λtanh b>0。因此对整个值域的充要条件为

\[
\boxed{c\ge \rho B-\lambda\log\cosh B.}
\tag{20}
\]

这就是题设以 k 表示单位时间成本时的 k≥ρB−λlogcosh B；它不是 Node.additive_reward 的条件。Δ>0 可约去，但这一步不授权任何随机停时目标替换。

必要性取 v=−B；若 c 低于阈值，一次 idle 后 STOP 的值严格高于立即 STOP 的 −B。充分性对每个 v 用(19)。c 等于阈值时，仅 v=−B 可取等（B=0 另为单点）；c 严格更高时全域严格下降。若 c=0 且 v<0，则等待可提高这种负值递归目标，§5 给出无限拖延极限的明确边界。

若原合法问题去掉 pure-idle 后有固定点 V0∈[−B,0]，且 idle 真正回到同一决策状态，(20)给 Q_idle(V0)≤V0。所以加回该动作仍有 TV0=V0；由唯一性最优值不变。可以合法删去此被支配动作。若相等时仍要求有限完成，应采用 STOP 的合法 tie-break，而非假定收缩会消除无穷 idle。

## 9. 时长、非半群和浮点的硬边界

Δ_sa 必须是决策前公开、固定、可核的真实时长或固定数值离散步；不能凭同一 action 名称就假定两条控制有同样 clock。式(1)通常不是精确半群。即 λ=0、c=0 时，连续两步的比例为 1/[(1+ρΔ1)(1+ρΔ2)]，一大步为 1/[1+ρ(Δ1+Δ2)]，二者不同。自由重分步会改变目标，必须冻结原时间网格及各步披露顺序。

随机未观察 Δ 更不能用 EΔ 代替。最简单 λ=c=0、两种时长 a,b 各半，令 A_1=1+ρa、A_2=1+ρb。先按各时长运输再求均值的比例与按平均时长运输的差为

\[
\tfrac12(A_1^{-1}+A_2^{-1})-2/(A_1+A_2)
=\frac{(A_1-A_2)^2}{2A_1A_2(A_1+A_2)}.
\tag{21}
\]

a≠b 时非零；对负值乘 v 后方向也必须保留。实际随机完成还可能使 Δ 与 gross、Done 费、公开信号相关，风险聚合顺序和 posterior 更不可替换。

若 Δ 已在动作前真实公开，且纳入状态，可在每个条件状态使用本证明，并要求统一 Δ_min。这是明确的条件化版本。若 Δ 只在完成时揭露，则需要另写完整事件树/过滤和对应随机时长算子；即使各 branch 有 Δ_min，也不能把未证明的整体算子直接标为(3)。若将来证明该算子确由非扩张聚合及 branch-wise κ 运输组成，可另证明其界，但其目标与事件顺序必须先相符。

本稿的 p 质量为精确 1，sum marginal=1 是实数恒等式。binary64 质量容差、rounding、近似 logcosh/sqrt 和 residual 不能自动继承恒等式。若真实 RHS 误差有误差界 ε_rhs，且真实 H 在近似根的 residual 被包围为 ε_res，则根误差有

\[
|\hat v-v|\le(\epsilon_{rhs}+\epsilon_{res})/[1+\Delta(\rho-\lambda)].
\tag{22}
\]

浮点程序计算出的一个 residual 值不是它自身的真实误差误差界。需要实际误差包围才能把(22)纳入(13)–(18)。有限 HIA 叶的 RNE 对照、同 forward 梯度接合和四个固定 P160 case 各有自己的范围；都不单独给出全部 Bellman 状态的 uniform δ。

## 10. 最小后续实现合同

一个可审阅的有限 Bellman 实现应冻结以下内容，然后才安排独立实际资格：

1. 完整公共 state ID，包括预算/clock/生成状态或经证明的 belief；固定支持、合法动作、STOP assessor、强制终止边界和真实来源。
2. 每个 action 的完整有序 joint law、成本位置、固定 Δ、ρ/λ/β、risk 单调性范围及其正下界/归一化证明。状态转移不能在 value iteration 中被重新拟合。
3. 对每个 backup 保存完整输入、root/RHS/误差包围、所选动作和 tie 规则；同一 map 的 frozen source/profile/content ID 不等同真实条件 law 的认证。
4. 明确算法终止依据：有限 horizon 的完整逆推，或使用已证明 κ 和真实 backup residual 的固定点误差门。预算不足返回未完成和前缀，不把最后迭代伪称收敛。
5. baseline 比较用同一合法策略/初始支持/目标；共享 θ 更新必须检查其真实实现，不能用逐节点 Bellman pasting 替代参数可实现性。验证集或真实反馈不能在优化中被偷用而仍声称固定 law。

不需要为本稿改 HIA schema、旧叶、原 Torch 菜单或 encoder。现有 node/pullback 接口可以作为数值 kernel，但真正的有限 state/action owner、全域 admission 和误差门仍是独立实现工作。本稿不授权新的模型或科学入口。

现有 NodeOwner 只接受求得的值在其固定 [−bound,0] 域内。若数学 max 包含更低的某个 action，需先证明其被 STOP 支配并合法省略，或提供该 action 的适用数值包围；不能把 leaf 拒绝当成任意低分。Bellman 固定点唯一也不等于最优动作唯一；STOP/action ties 可使 max 非光滑，不能凭收缩或固定分支 VJP 声称跨选择边界存在同一个参数梯度。

## 11. 来源及独立符号范围

本稿的 H、ρ>λ、固定 Δ 下界、STOP、idle 阈值任务由 Root 给定。数学式(1)–(22)在文中直接推导，不借未执行的数值测试证明。

源码对照来自已封 Torch successor fc5d8bd58e69497f4f099a7b770b87195a586568 的不变父文件：source/ndu_bridge/node.py 的完整 mean/variance、scale、penalty、rhs 与 root admission；source/ndu_bridge/pullback.py 的 w_i 以及质量观测；source/frozen_reference/scalar_control.py 的 Profile、H/H′。三文件完整 pins 另附。它们支持本稿的接口/算式映射，不替代全域数学前件。

initial_actual_peer 对(9)的条件性 κ、(20)和有限 STOP 反例作过纯符号窄核：确认固定 G/law/Δ/c、完备自映射域不可省。该回复没有读本全文、没有运行工具或数值入口，不能写成整篇同行通过。
