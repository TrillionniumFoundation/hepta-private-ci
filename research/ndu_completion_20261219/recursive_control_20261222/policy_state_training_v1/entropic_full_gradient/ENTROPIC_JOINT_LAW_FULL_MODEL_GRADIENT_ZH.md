# 固定 η 的 entropic 联合律、全模型梯度与随机共享 actor

## 0. main 接点与范围

Root 已读 main 快照66837aac10f5fd6a76637a49de41470673195461及 joint_entropic.rs 的321行原文，blob95c1739f70cd8a1baeb2be15a8c8cd9574be668c；其报告是：tilted_weights 对应 counts/reward/η 固定时的 continuation sensitivity。本文接合这一明确接口，不重新遍历仓库，也不声称本人新取回该main文件。

main已有entropic联合原子DP、65/65 scoped Rust及E64自然四模态实际64前向的报告；它们不能被本研究分支的剩余缺口抹去。下文条件证明也不能反过来被写成main已完成全模型随机训练。

采用reward最大化约定
\[
\mathcal C_\eta(X\mid\mathcal F)
=-\eta^{-1}\log\mathbb E[e^{-\eta X}\mid\mathcal F],\qquad\eta>0. \tag{1}
\]
η、reward单位及外部评估固定。本稿证明有限合法程序上的公式，全部指数矩有限且严格正；没有新的科学执行。这与y-only driver \(a y(y+4)\) 的Riccati flow \(F_E\) 是不同profile。

## 1. 信息、联合law与完整程序

固定外部输入根law μ。状态/历史包括实际公开观测、联合belief、clock、paid/held预算、已commit输出、pending服务及真实公开binding。θ可进入encoder、forward、decoder、观测核、控制概率及费用，但不能把未来标签或隐藏状态交给actor。

将固定程序展开为有限公开历史树。历史h到child j的实际条件概率为p_hj，Σp=1。动作、服务成功/失败、中断、停止和终端assessment均按实际时序进入；不丢弃失败路径重新归一化。

先假设增量reward r_hj在child公开历史中已知，费用可记为负reward。终端G按原任务的联合输出assessment计算，必要时在不可再行动的终端评估层揭示标签。如果终端公开历史H_T仍不确定G，必须保留hidden assessment原子，或令
\[
V_T=-\eta^{-1}\log\mathbb E[e^{-\eta G}\mid H_T].
\]
不能以E[G|H_T]替换这个V_T再取指数，除非G条件确定；若原任务本来就以条件均值为reward，那是另一个明确任务，不是本定理的同一个G。

多个输出、费用、延迟、失败及隐藏标签的相关性均在联合law内；各模态边缘通常不确定全局指数矩。固定θ的递推是
\[
V_\ell=G_\ell,\qquad
V_h=-\eta^{-1}\log\sum_jp_{hj}
 e^{-\eta(r_{hj}+V_j)}. \tag{2}
\]
随机动作若先公开再开始服务，应先设实际动作节点再设服务节点；所有节点使用同η、真实条件law及同reward单位。

## 2. 同η的条件tower与路径指数矩

### 定理 A：条件tower与现金平移

设F⊂G，X有有限正指数矩。则
\[
\mathcal C_\eta(\mathcal C_\eta(X\mid\mathcal G)\mid\mathcal F)
=\mathcal C_\eta(X\mid\mathcal F). \tag{3}
\]
A是F可测且相关矩存在时，
\[
\mathcal C_\eta(X+A\mid\mathcal F)=A+\mathcal C_\eta(X\mid\mathcal F). \tag{4}
\]
证明：\(e^{-\eta\mathcal C_\eta(X|\mathcal G)}
=\mathbb E[e^{-\eta X}|\mathcal G]\)，再取F条件期望，用普通tower。式(4)从F可测的\(e^{-\eta A}\)可提出期望得到。两式需要同η，平移需要该层确实知道A。□

### 定理 B：固定完整程序的坍缩

令 \(R(\omega)=\sum_{h\to j\in\omega}r_{hj}+G_\ell\)，P为真实条件概率沿路径的乘积。则
\[
Z_h=e^{-\eta V_h},\quad
Z_h=\sum_jp_{hj}e^{-\eta r_{hj}}Z_j,\quad
\boxed{V_0=-\eta^{-1}\log\mathbb E_Pe^{-\eta R}.} \tag{5}
\]
证明：terminal成立。代入已成立的child路径和，每项乘真实p_hj及当前reward因子，恰好形成父节点的完整路径和。有限rank归纳到根。亦可反复用(3)–(4)。不需要把不同模态或不同输出假设成独立。□

不同路径在不同停止时刻结束也成立，但terminal必须是实际停止assessment。补零reward吸收节点可用于记号，不能计成实际服务、终止后继续flow或免费Emit。无界停止需另证指数可积性与合法极限交换。

若根已有非平凡公开I0，(5)先条件于I0。更早完整程序还需真实公共前缀、取得I0的费用及其law；E[V(I0)]不自动等于更早起点的CE。

### 固定continuation的灵敏度

固定p、r、η，记c_j=r_hj+V_j，则
\[
\beta_{hj}=\frac{p_{hj}e^{-\eta c_j}}{Z_h},\quad
\beta_{hj}\ge0,\quad\sum_j\beta_{hj}=1,\quad
\frac{\partial V_h}{\partial V_j}=\beta_{hj}. \tag{6}
\]
单节点child sup误差非扩张：U≤V+ε、V≤U+ε，单调性及(4)给|T(U)−T(V)|≤ε。这不是对错误law或错误reward的同样无缺陷界。

关于固定p下的c向量，Hessian是
\(-\eta(\operatorname{diag}\beta-\beta\beta^\top)\)，故为凹；关于概率p的Hessian则为
\(ww^\top/(\eta Z_h^2)\)，其中w_j=e^-ηc_j，故在其域上凸。两者复合到神经θ后不保留一般凹/凸性。main固定counts/reward/η的tilted_weights只覆盖(6)的这一部分。

## 3. 随机动作：两种不同的根目标

给定公开历史h，真实选择概率为α_h(a)。令
\(M_h(a)=\mathbb E[e^{-\eta R_{\rm remaining}}\mid h,a]\)，
\(Q_h(a)=-\eta^{-1}\log M_h(a)\)。
动作公开后的合法continuation仍在M中。同η程序的选择节点满足
\[
V_h=-\eta^{-1}\log\sum_a\alpha_h(a)M_h(a)
=-\eta^{-1}\log\sum_a\alpha_h(a)e^{-\eta Q_h(a)}. \tag{7}
\]
它一般不等于Σaα_h(a)Q_h(a)。

**最小反例。** η=1，两动作给确定reward 0、−log4，概率各1/2。则
\[
\sum_a\alpha_aQ_a=-\log2,\qquad
\mathcal C_1(R)=-\log(5/2)<-\log2. \tag{8}
\]
指数矩只是1和4的均值，没有浮点近似。线性平均CE可以被明确选作另一种外层效用，但不是同η的完整lottery CE。

seed早公开不自动把更早起点的CE变成线性均值。评价点在公开之后时得到条件CE；比较公开前完整程序时，须用原规定的根聚合和真实选择成本。

固定各动作continuation且无额外耦合约束时，ΣαM≥min_aM，故(7)最大值可由最佳确定动作达到。这不证明共享参数、风险预算或整段生成训练可以逐节点独立最优。风险约束可能要求混合，共享参数也会同时改变多个M与α。

### 3.1 shared actor不是任意局部随机化

真实behavioral actor可在实际决策点抽样，多节点共享参数/特征函数。另一类是起点只抽一次全局key→action表，随后服从同一binding；后者应对整张表的law求导，不能把每次访问当独立抽样。

仅key→action部署类的互斥后续分支若共享key，各自独立选动作通常不可拼接。固定程序的(5)仍成立；最优策略DPP另需pasting或全局binding兼容，不由CE tower单独保证。

### 3.2 联合law不能换成边缘乘积

取η=1，reward \(G=-\log2\,(e_1+e_2)\)。两输出边缘错误率均1/2。错误完全相关时指数矩(1+4)/2=5/2；错误互补、每世界恰错一个时指数矩恒2。CE分别−log(5/2)、−log2：风险边缘相同，全局效用不同。联合原子DP保留的正是这种差别。

## 4. 不能直接坍缩的三个边界

### 4.1 时变或状态变η

令X取0、−log4，各概率1/2。内层η=2、外层η=1，且中间无新信息，则
\[
\mathcal C_1(\mathcal C_2(X))=-\tfrac12\log(17/2)
\ne-\log(5/2)=\mathcal C_1(X). \tag{9}
\]
因为17/2≠(5/2)^2。故相同真实law并不足以保住不同η的tower。

状态变η也一样：先公开S，S=0/1各半；S=0终值0，S=1继续上述X。S=1的内层η=2，根η=1。nested矩为
\(1/2+\tfrac12\sqrt{17/2}\)，
而同η=1的完整终值矩为7/4，两者严格不同。

这是否定一般恒等式，不是否定所有退化例外：条件确定reward时η不起作用；若连同reward单位作专门一致重标定，也须另外证明对应等价式。不能只改η却继续沿用(5)。

### 4.2 服务Riccati flow不是固定加性费用的CE

取确定终值G=-2。entropic CE仍为-2，但在terminal之前插入预先承诺的Riccati服务，并在后向递推作用F2，得到
\(F_2(-2)=-8/3\)。
没有新增reward时，它不是同一个R的路径CE。

也不能用一个独立于continuation的固定费用k解释所有值：CE现金平移是V−k，而F2(0)−0=0、F2(-2)−(-2)=-2/3，要求两个不同k。某个单独策略可被事后拟合一个费用，并不构成所有策略的同任务等价。

因此在服务中混用Riccati、或使用另一个非现金平移边界J时，须按实际复合算子求值和求导，不能默认保留单一全路径指数矩。特殊J若能化成某种合法moment核，也要另证该核及原任务身份。

### 4.3 隐藏past reward与普通belief

(4)只可提出当前信息已知的past reward。若已发生但不可见的费用/奖励与隐藏状态、未来结果相关，普通belief \(b_t(z)=P(Z_t=z|H_t)\) 未必充分。相关的风险敏感充分统计可能需要
\[
\xi_t(z)=\mathbb E[e^{-\eta R_{<t}}\mathbf1_{\{Z_t=z\}}\mid H_t]. \tag{10}
\]
两个历史可有同b而有不同ξ，因此过去与未来的联合指数矩不同。若past reward在H_t中已知，ξ=e^-ηRpast b，才可把公共因子提出并用b表示剩余问题。

这不妨碍对完整总R使用条件tower；它阻止的是在压缩状态中无依据地作cash translation或独立化。未公开终端label的处理同第1节，不能先求普通均值后再取指数。

## 5. pθ、rθ、Vθ的完整导数

### 定理 C：有限合法程序的全梯度

假设θ在一个邻域内保持共同有限合法程序结构，p_hj(θ)归一化且可微，r_hj、terminal G可微。所有状态依赖均取总导数，η固定。若使用score，还要求相关p>0且支持稳定。则
\[
\nabla V_h=\sum_j\beta_{hj}(\nabla r_{hj}+\nabla V_j)
-\eta^{-1}\sum_j\beta_{hj}\nabla\log p_{hj}. \tag{11}
\]
无需除以p的原式为
\[
\nabla V_h=Z_h^{-1}\sum_j e^{-\eta(r_{hj}+V_j)}
 \{p_{hj}(\nabla r_{hj}+\nabla V_j)-\eta^{-1}\nabla p_{hj}\}. \tag{12}
\]
定义完整路径Pθ、总reward Rθ及
\[
\widetilde P_\theta(\omega)
=\frac{P_\theta(\omega)e^{-\eta R_\theta(\omega)}}{Z_0}.
\]
则
\[
\boxed{\nabla V_0=
\mathbb E_{\widetilde P_\theta}
 [\,\nabla R_\theta-\eta^{-1}\nabla\log P_\theta\,].} \tag{13}
\]
零质量分支应保留
\[
Z_0^{-1}\sum_\omega e^{-\eta R_\theta}
 \{P_\theta\nabla R_\theta-\eta^{-1}\nabla P_\theta\}, \tag{14}
\]
及其合法延拓/单侧条件，不能产生0/0。

证明：对(2)的正有限Z逐项求导，再乘−1/(ηZ)，即(11)–(12)。对定理B的有限路径和作同样运算即(13)–(14)。局部导数递归展开也恰好给同一结果：沿路径的β乘积等于P exp(−ηR)/Z0，Z在中间节点逐个抵消。因此它与完整轨迹枚举一致。□

这些是当前同一θ的导数和权重，不是两个策略之间的secant。若根条件于I0，公式也条件于I0；更早前缀继续进入完整P、R。

### 5.1 Encoder、forward、decoder与费用

例如x0=eθ(o)，固定分支上的forward为x'=fθ(x,a,ξ)，则
\[
\nabla x_0=\partial_\theta e_\theta(o),\qquad
\nabla x'=\partial_\theta f+D_xf\,\nabla x
\]
并在真实连续控制也随θ变化时加入D_af·∇a。给定branch label时
\(\nabla p=\partial_\theta p+D_xp\,\nabla x+D_bp\,\nabla b+\cdots\)；
reward/decoder/commit/费用也有相应chain rule。隐藏posterior的归一化导数不能省略。

离散动作按固定outcome坐标求导时，抽样变化进入其score，不对离散a虚构pathwise导数。合法reparameterization可以改用固定基础噪声，把变化转到状态/reward导数；不能同时重复计算同一个抽样law的完整score和同一变化的pathwise项。

观测partition改变、硬argmax/量化/stop边界切换不由“有限菜单”自动变得可微。要么证明所需局部margin与支持/partition稳定，要么使用合法密度/边界项或有限完整候选比较。不能把未定义导数置零。

### 5.2 若还改变η

若整棵树仍用同一个可微η(θ)，每个θ点仍可坍缩，但完整导数另有
\[
\frac{\nabla\eta}{\eta}
 \{\mathbb E_{\widetilde P}R-V_0\}. \tag{15}
\]
这是由−logZ/η的商法则得到。各节点不同η时只能逐节点保留对应项，通常没有一个根tilted路径式。

main固定η时(15)为零。为提高数字而自由改变外部偏好η不是同一任务的训练改善；若η本来是任务允许的真实控制，允许域、代价和目标身份必须事先规定。

## 6. Tilted occupancy与共享actor的score项

现在只让θ改变真实actor概率αθ，给定完整历史/动作后的环境、reward、decoder及费用固定。所有实际抽样位置的score为
\(s_h(a)=\nabla_\theta\log\alpha_\theta(a|k_h)\)。
完整路径score是这些实际项之和。由(13)，
\[
\nabla V_0=-\eta^{-1}
 \mathbb E_{\widetilde P}\sum_{h\ {\rm visited}}s_h(A_h)
=-\eta^{-1}\sum_h\widetilde d_h
 \sum_a\widetilde\alpha_h(a)s_h(a), \tag{16}
\]
其中
\[
\widetilde d_h=\widetilde P(h\text{被访问}),\qquad
\widetilde\alpha_h(a)=\frac{\alpha_h(a)M_h(a)}{Z_h}. \tag{17}
\]

证明：对有限路径和交换求和次序，再按是否到达h及其动作条件化；未到达节点不贡献。θ共享意味着这些项都对同一个参数求和，不能每个key独立优化。□

过去reward在h中可见时，运输可写为
\[
\widetilde d_h=
\frac{P(h)e^{-\eta R_{<h}}Z_h}{Z_0}. \tag{18}
\]
真实概率、过去费用和未来moment均在其中；不是普通访问频率，也不是Riccati祖先F_y乘积。隐藏past reward时使用完整联合加权或(10)，不冒用(18)的标量past因子。

局部Σaαasa=0，所以
\[
-\eta^{-1}\sum_a\widetilde\alpha_a s_a
=\sum_a\alpha_a s_a A^{\rm ent}_h(a),\qquad
A^{\rm ent}_h(a)=-\eta^{-1}\{M_h(a)/Z_h-1\}. \tag{19}
\]
这个精确advantage一般不是Q_h(a)−V_h。替换成普通value advantage需另外给近似误差或极限条件。

同一key可以聚合多个历史的梯度贡献，但权重必须保留各自tilted occupancy与条件moment。单纯将所有同key样本等权平均、或把隐藏world条件值交给actor，不是(16)。若是一开始随机抽整张共享表，(16)应改成该一次真实抽表law的score；后续确定binding不产生新的独立score。

tilted law只是计算梯度的数学重加权，不是已允许的新环境law或免费可执行policy。不能把物理actor改成αtilde却仍使用旧P/旧风险结论。全模型θ还要加(13)中的pathwise reward/状态/费用导数和非actor转移score；(16)不能替代它们。

若原根目标选的是Eμ[CE(R|I0)]，而不是公开I0前的完整CE，应按该外层均值求导。二者不能用同一个跨输入tilt互换；必须先固定所比较的global任务。

## 7. 风险仍按原law计算

输出j的错误指标e_j定义在完整路径上。真实风险
\[
R_j(\theta)=\mathbb E_{P_\theta}e_{j,\theta}
\]
不使用tilted law。可微条件成立时，
\[
\nabla R_j=\mathbb E_{P_\theta}
 [\nabla e_{j,\theta}+e_{j,\theta}\nabla\log P_\theta]. \tag{20}
\]
证明：直接对有限ΣP e求导。这与(13)中的指数权重不同。

若只训练随机actor、readout与错误判定固定，定义
\(C_{j,h}(a)=\mathbb E_P[e_j|h,a]\)，则
\[
\nabla R_j=\sum_h d_h\sum_a\alpha_h(a)s_h(a)C_{j,h}(a), \tag{21}
\]
其中d_h是原P的访问概率，不是dtilde。全模型改变硬分类/停止边界时，eθ的可微性不自动成立；应使用合法固定outcome law的score表示、边界分析或完整候选风险比较。

根若在完整程序之间以真实权重w随机选一次，则风险是ΣwR_j(Π)，而同η根效用是−logΣw exp(−ηVΠ)/η。组件必须已经包含真实selector开销/新clock起点；不能把旧程序的无额外选择成本结果免费带入。

每输出风险预算仍需同一根μ下的条件风险界/预算分解。child资本用真实条件p分配，不用β；隐藏不可区分分支不能收到actor无法实现的不同资本/动作。效用提高、CE对reward凹或某个gradient loss下降，都不推出风险通过。

根law有不确定集合时，对旧新程序仍使用同一个μ，分别或统一核风险/效用。不能在各节点独立选择worst μ，将非矩形根约束擅自改为另一动态问题。

## 8. 状态、资源与何时有DPP

### 命题 D：条件成立时的moment DPP

若公开状态足以决定未来联合law、可行动作、费用和终端评估，且合法策略类可按这些状态拼接，固定η的无额外风险耦合问题可写
\[
Z_s^*=\min_{a\in A(s)}
 \sum_jp(j|s,a)e^{-\eta r(s,a,j)}Z_{s_j}^*,\qquad
V_s^*=-\eta^{-1}\log Z_s^*. \tag{22}
\]
证明：terminal成立。任一父策略的各child延续moment不小于对应最优Z；乘非负系数求和给下界。合法pasting使每个child最优（或统一ε近似最优）可被同一父策略实现，再对a取min，给反向界。有限菜单时直接取达到的min。□

风险约束时，应把条件风险资本及合法分配放进状态/动作；硬paid/held/clock/commit/pending状态也须保留。证明仍要求这些菜单真的可拼接。共享静态key表或受限神经参数类不自动满足这个前件；需全局绑定兼容搜索、固定全表或可实现性证明，不能凭(22)制造新策略自由度。

状态充分性是实质假设：联合belief必须包含所有影响未来law/assessment的隐藏依赖，普通encoder压缩须另证明充分或给alias/model缺陷界；第4.3节的隐藏past reward尤其可能需要风险敏感belief。多个模态独立编码不自动给联合充分性。

paid Emit只在实际合法状态发生；pending时只能使用原允许的等待/中断动作。费用和输出commit不可逆，失败/未完成输出按原任务进入terminal。不允许用事后观察恢复不存在的Ready状态。若任务允许零输出/零成本并给其最高reward，CE也会选择这个退化解；所需输出覆盖或缺失惩罚必须由外部任务规定。

随机动作概率α、互斥联合原子概率q和资源份额π可以各自归一化；实际提交的多个输出不需要也不应被强行归一成“概率总和1”。

## 9. 从冻结target灵敏度到真正训练还需什么

### 9.1 三种不同的导数

第一种是固定counts/reward/η下对continuation输入求导，即(6)。第二种是critic参数φ对冻结teacher target的监督loss导数；它训练近似器，本身不是(13)。第三种才是同一外部任务下θ改变encoder/forward/decoder/law/actor/费用的全梯度。

观察到的整数counts不因对网络作自动微分而变成已识别的∇pθ。需要真实参数化联合核、实际抽样score、合法固定随机耦合，或足以识别参数变化的资料。已有有限联合表可以精确评价该冻结law；没有另加这些条件时不能声称覆盖邻近θ的真实生成law。

可微连续decoder/reward可贡献pathwise项；离散token、服务选择、停止等通常需要其真实score或合法分支比较。改变transition后，固定旧target不再是新continuation的同law target。隐藏状态只用于合法条件推断，不能被部署actor读取。

### 9.2 Entropic梯度的小样本比值也有偏

常用自归一化式
\[
\widehat g=
\frac{\sum_i e^{-\eta R_i}
 [\nabla R_i-\eta^{-1}\nabla\log P_i]}
 {\sum_i e^{-\eta R_i}} \tag{23}
\]
一般不是(13)的有限样本无偏估计。

明确反例：η=1，reward为0、−log4，坏分支概率1/2+θ。θ=0真梯度是−6/5。单样本(23)的指数权重约掉，结果为−score，其原law期望为0。这里是解析例，没有运行新entropic fixture。合法一致性、去偏方法或误差界需要各自的支持/矩/采样条件，不能以“有tilted_weights”代替证明。

### 9.3 一个限定的局部critic误差界

固定当前p、η及真实actor score，若所有action的|chat−c|≤ε，βhat由chat按(6)形成，则
\[
e^{-2\eta\epsilon}\le\widehat\beta_j/\beta_j
\le e^{2\eta\epsilon}
\]
（仅在βj>0分支作比值）。若||sj||≤S，局部score贡献满足
\[
\left\|-\eta^{-1}\sum_j(\widehat\beta_j-\beta_j)s_j\right\|
\le\frac S\eta\min\{2,e^{2\eta\epsilon}-1\}. \tag{24}
\]
证明：指数因子比与normalizer比各位于[e^-ηε,e^ηε]；用归一化概率的L1距离≤2及逐项比值界。□

这只是同law、固定score的局部项。完整程序还要运输祖先tilted kernel误差；p、encoder或reward导数的误差另计。小MSE、值残差或normal-equation residual不控制这些C1项。前篇approximate actor–critic稿已给明确高频参数反例与保守更新前件，不能把Riccati的具体传播常数原样移到本profile。

### 9.4 具体训练与推理接线

- 数据记录必须绑定真实history/action条件联合核或完整合法轨迹、实际propensity、终端联合assessment、所有费用/失败/停止。只logged partial data时要有支持及合法识别；不补未观察counterfactual，也不要求虚构所有互斥动作潜在结果的联合观测。
- Moment critic拟合同law的正Z或对应V；计算β/actor score使用当前θ和实际可见状态。正性、数值误差、覆盖与祖先误差不能省略。
- 同时学习θ时，encoder初值、transition/observation、decoder、r及clock/stop变化按(11)–(14)求导。固定encoder上只学资源policy，仍是推理资源/输出控制，不是foundation dynamics训练闭合。
- 风险critic估计原P下的每输出条件错误，保持普通资本分解；候选冻结后用独立资料或合法全域界验风险与完整CE改善。已经用于方法选择的CAL不能重命名为独立验证。
- 推理MPC只能用当前已付费可见状态，新增critic/特征/commit工作也进真实law/费用。保留合法已承诺suffix；不能通过规划器获取免费信息或恢复已结束状态。
- HIA可约束整数概率/预算/权限/ABI和实际执行次序；它不识别pθ、reward校准、encoder充分性，也不自动证明训练收敛或性能收益。

这些条件不要求先发明新大框架；它们说明现有冻结联合核与tilted continuation导数还须补哪些实际输入，才足以计算完整训练梯度。

若已另证真实完整CE目标J在整个可行线段上的Hessian范数≤H_J，且||g_est−∇J||≤εg，则积分Taylor及Cauchy直接给
\[
J(\theta+\alpha v)-J(\theta)\ge
\alpha(g_{\rm est}\cdot v-\epsilon_g\|v\|)
-\tfrac12H_J\alpha^2\|v\|^2. \tag{25}
\]
右端严格正才提供真实改善的充分条件，且风险/硬预算另核。这一一般Taylor结论可以复用，但H_J与梯度误差必须针对本CE程序重新给出，不能继承Riccati的具体常数。

## 10. 结论范围与已执行对照

固定η、实际条件联合law、合法加性reward与真实终止语义给出了(5)的完整路径指数矩；在可微共同结构下，(11)与(13)严格一致。随机shared actor的贡献由真实抽样位置与tilted occupancy决定，风险仍按原law；主线现有entropic联合原子实现可在这个限定范围内对接。

时变/状态变η、不可提出的隐藏past reward或服务Riccati混用不自动满足该坍缩。近期ECRM/OCE/REAC等名称不能直接授予保证：须核其具体criterion、filtration、law/支持、策略类、风险/资源、数值与统计前件是否同本程序。本稿不声称已读取这些论文的新定理，也不引用其收敛/泛化结论替代上述证明。

Root唯一执行的F2 SOURCE normal75aa2525d05949ac2aa0f81e1b8b58708460e671、actual normalbe68b8f944f132e192cf2c22b5c7786c1172da30报告40/40、4次F2，证明的是Riccati代入偏差/保守步长数学例。本文只把它作profile区别的对照，不称entropic实测。本文所有entropic反例/梯度均为新解析推导，0模型/fit/采样/H/Git执行；真实多模态law识别、全模型训练和独立泛化仍须相应数据与实际实验。
