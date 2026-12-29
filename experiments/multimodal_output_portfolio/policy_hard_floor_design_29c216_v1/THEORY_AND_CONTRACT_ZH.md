# 原 NDU 不变的 policy-only hard-floor 控制器建议

本包是源码/公式建议，未运行任何候选、梯度、FD、参考数值或新 cohort。基线是 portable V1R2 实际执行源；它保持 eta=4、rho=1/20、kappa=1/32、P=1/2000、H=2、115词、五动作、原 F 逆及逐层费用位置。只建议改变训练方向和有限步接受规则。原 actual 与负结果不改。

实现必须保留原常量/原词：原NDU用binary64 PRICE，external路径fee用QPRICE的Fraction后将完整net转F64。两者不得借本修订合并重算。公式可分别应用于一致的名义实数或冻结常量的实数解释；源码模式A直接消费原net F64常量，未声称逐次机器舍入可微或名义/word-real完全相同。

## 1. 适用图：完整路径的 hard terminal 对 policy 参数固定

每行 i 有21条终止路径：root Stop 一条、一次refinement后Stop四条、两次refinement十六条。令 p 表示路径，n表示它经过的decision节点，a表示所选动作；forced leaf不额外调用actor。

本实验仅学习policy参数θ。给定公开input、warmup和离散动作路径后，每次raw←(raw+input)/2、硬字节、路径长度与费用都不依赖θ。因此

\[
L_{ip}(\theta)=\sum_{(n,a)\in p}\log\pi_\theta(a\mid s_{in}),\qquad
h_{ip}=G_{ip}-P(w_i+k_p+c_p)
\]

中h为常量。w是warmup数，k是refinement数，c是actor数；完整保留root Stop 1P、一次refine后Stop 3P、两次refine 4P。不能把期望费用移到CE外，也不能删除各row不同的warmup费。它虽在单row路径偏导中是共同偏移，仍改变跨row CE权重。

一旦学习generator、改变raw transition、action graph、终端字节或θ相关的路径费用，此处“terminal固定”的梯度就不完整；必须重新加入相应导数或硬边界处理，不可直接外推到一般decoder。

## 2. 精确路径law的外部hard CE梯度

保留原normalized-log CE的分子和分母：

\[
H_i=-\eta^{-1}\{\operatorname{LSE}_p(L_{ip}-\eta h_{ip})-
\operatorname{LSE}_p L_{ip}\}.
\]

定义alpha=softmax(L)，beta=softmax(L−eta h)，则

\[
\nabla H_i=-\eta^{-1}\sum_p(\beta_{ip}-\alpha_{ip})\nabla L_{ip}. \tag{1}
\]

这是有限实数函数的精确导数。在理想归一路径律下E_alpha(score)=0，但实现仍保留alpha分支，与原normalized CE接口一致；不能依赖保存F64质量恰好等于1而删除一条链。

原policy logits为ell_na=eta[LOW+SPAN sigmoid(z_na)]，z_na=θ_a·f_n+b_a。状态/feature对policy θ固定。对一条路径：

\[
\nabla_{\ell_{nb}} L_{ip}=1_{n\in p}(1_{a_p(n)=b}-\pi_{nb}).
\]

令w_ip=−(beta−alpha)/eta，B_na=Σ_{p含(n,a)}w_ip，则每节点完整logit条为

\[
\bar\ell_{na}=B_{na}-\pi_{na}\sum_b B_{nb},\quad
\bar z_{na}=\eta\,SPAN\,s_{na}(1-s_{na})\bar\ell_{na}. \tag{2}
\]

共享115词梯度逐节点累加bar_z乘feature，以及bias条。不能只累加实际选中动作而漏掉softmax denominator；不能只保留root条而漏掉四个child policy。硬terminal不反传，但改变路径概率的所有节点都反传。

上下文权重mu固定、同原48训练行、eta=4：

\[
H=-\eta^{-1}\log\sum_i\mu_i e^{-\eta H_i},\quad
\omega_i=\frac{\mu_i e^{-\eta H_i}}{\sum_j\mu_j e^{-\eta H_j}},\quad
\nabla H=\sum_i\omega_i\nabla H_i. \tag{3}
\]

mu规范化。omega是链式法则的当前导数系数，不再对它额外求一次导数。源实现可复用原model.aggregate的value/posterior逻辑，但须新保存本次hard-context原返回；不能伪装成原NDU context。基于正精确路径概率的此推导不涉及REINFORCE采样方差，也不要求对hard round求导。

这里的“精确”指真实有限函数的解析公式，不指任意F64程序的机器导数、严格exp区间或所有参数点的数值资格。新增源码只能在新profile中由完整保存链与固定FD作有限资格。

## 3. 原NDU梯度保持完整

J(θ)仍是原递归NDU。它包含每个child policy、F逆导数、action CE、context CE与原费用；使用原model.reverse+aggregate的完整链。不能用冻结Q的policy score-gradient替代J的全导数。外部H与递归J不是同一个函数，F逆/rho/kappa使它们一般不能用terminal loss的tower塌缩。

新增梯度g_H仅提供训练约束方向和验收信息，不改eta/rho/kappa、不把hard目标替换成训练目标、不把现金移层，也不删除Stop。

## 4. 一个可直接实现的共同方向与HOLD

令g=∇J、h=∇H，M为预先固定的正定对角度量，第一版建议M=I，避免重新归一化不同block破坏约束。若b=hᵀMh>0，令

\[
\lambda=\max(0,-h^TMg/b),\qquad d=M(g+\lambda h). \tag{4}
\]

则hᵀd≥0。若交叉项非负，gᵀd=gᵀMg；若负，gᵀd=gᵀMg−(gᵀMh)²/(hᵀMh)≥0，最后由M内积Cauchy–Schwarz。h=0时取d=Mg，但有限hard门仍不可省略。g=0、d=0或无法得到严格gᵀd>0时HOLD。若g和h完全对向，(4)可能给零方向；不自动改变目标求“看起来有改进”。

只允许对d做一个共同正比例缩放，例如令权重/偏置两个block范数都不超过1；不能分别再次归一化两个block。保持θ∈[−4,4]^115：计算沿d的最大合法步长alpha_box，并从

`alpha1=min(1/16, alpha_box/2)`、`alpha2=alpha1/2`

两者顺序选择，重复浮点owner不得重复评分。alpha_box=0、无正有限step、finite检查失败或方向内积因舍入出现错误符号均明确HOLD，禁止坐标clip后继续假称原方向可行。这个简单规则可能拒绝其它算法能找到的方向；状态应叫“本预声明规则没有接纳方向”，不是全局不存在改进。

## 5. 有限候选验收才保护硬指标

每臂从零初始θ0开始，新完整训练before记录J0、H0。最多16个更新轮；每轮最多2个固定规则候选。candidate在全部48训练行上得到完整新图/路径与两个context返回，原件先写入、完整读回，再判断。

建议固定Armijo系数sigma=1/4，接受第一个满足以下条件的候选：

\[
J(\theta+\alpha d)\ge J(\theta)+\sigma\alpha g^Td,\qquad
H(\theta+\alpha d)\ge H(\theta_0). \tag{5}
\]

并且profile、train row顺序、owner输入、费用/偏好/量化/transition/路径全集身份相同，所有值有限，owner在box内。第一个不满足即保留原失败返回，再尝试唯一第二候选；两个都失败即停止该臂训练并保留当前owner/HOLD。不会换方向、扩候选网格、自动延长epochs或使用evaluation值。每个被接受点都满足训练hard floor，J单调上升；归纳基础是θ0本身。有限候选可能全部失败，这是合法结果。

式(4)只有一阶性质，hᵀd=0时二阶项可使任何有限小步hard下降，故不能省略(5)。已经得到的原V1R2 after低于初始hard floor，不能直接当新运行的可行起点。建议同零初始新实验，旧结果继续作为阴性对照。

### 计量保证必须分型

模式A：以完整原F64返回比较(5)，保证的是“本profile的保存训练指标不低于其原初始返回”。保留原词、精确比较和gate，不以容差把负差当非负；它不声称真实实数CE的严格界。

模式B：若要实数CE保证，须有独立已准入的J/H区间及梯度/Armijo误差口径，至少要求H_trial.lower≥H0.upper。若还要保证真实Armijo不等式，充分门为J_trial.lower≥J_current.upper+certified_Armijo_upper，右侧必须用真实sigma·alpha·gᵀd的上界。没有这个导数界时，可另用预声明严格J区间增益门，而不能冒称真实Armijo。没有严格区间不能把A自动升级B。当前包没有实现区间求值器，不以bool伪装证明。式(4)的方向证明针对真梯度；有限FD不能单独把机器bar升级为全参数域的真梯度证书。

本建议默认A为实际指标的最小接口，B另需独立source/qualification。两者都不以训练MSE代替uniform误差。

## 6. 冻结的有限工作量建议

第一版建议两个arm各最多16个center、32个trial、48训练行；中心同时求完整原NDU gradient与新增hard gradient。初始2个固定、与evaluation无关的FD方向，两目标共用每方向±端点，所以每臂4个48行端点batch。FD只在零初始执行一次，无重试或挑方向；误差是该有限方向/参数点的经验资格，不当通用导数证明。

若新的validation仍固定48行、仅before/after：

| 每臂最大项 | 数量 | 两臂最大项 |
|---|---:|---:|
| center row forward | 16×48=768 | 1536 |
| trial row forward | 32×48=1536 | 3072 |
| 固定FD row forward | 4×48=192 | 384 |
| validation before/after row forward | 2×48=96 | 192 |
| row forward总数 | 2592 | 5184 |
| 原NDU row reverse | 768 | 1536 |
| 新hard-policy row gradient | 768 | 1536 |
| 完整21-path metrics（每个forward一次） | 2592 | 5184 |

center0即train-before，最终接受trial可由精确原件引用作为train-after；明确“引用已执行原件”，不能算成新forward。表是上限，HOLD会提前停止；两臂同上限不等于实际消耗相同，必须同时报告实际calls与候选失败成本。若为了实现方便再做train-after forward，必须在冻结账本显式增加，不能藏在这里。

每row5个actor decision和20个refinement edge，故最多25,920 actor节点、103,680 refinement edges；没有新增DP或真实native。原5537/11084账本不能套用。若采用旧forward10KiB上限，仅5184个forward原返回已可能超过旧31MiB总artifact门；实际IO/fsync墙钟也不能按5.69秒CPU外推。新runner须先冻结分片/原件/closing/总资源计划，未实测之前不承诺旧540秒或旧artifact上限可行。本包没有科学启动请求。

为在新validation上继续报告原对照，另固定原训练选中的 `[0]`（不重新搜menu）和pre-entry Stop，各48个新row返回+1context，共98个baseline原语；其实际费用继续各自计量，不假称与actor等compute。按96个public row构造、5184forward、5184path metrics、1536NDU reverse、1536hard gradient、108个J context、108个H context、32方向proposal、64候选gate、8个固定FD报告和98baseline求和，这些科学原语静态上限为13,954。driver/source/retention额外记录账尚未实现，这不是最终完整Recorder总数或frame宣告。HOLD减少实际调用，失败候选全部计入已用预算。训练计算预算与每条推理路径的原现金费用分开，不能把训练拒绝成本偷偷加进或从原H/J里减掉。

## 7. 新验证的隔离

原全部96 initial states及其H≤2展开都已曝光。下一cohort必须在训练前固定、只由公开input和warmup构造可达progress状态，并与这整个旧closure逐字去重；不能只换row名称。bit patterns均已见，报告明确是新progress状态，不是自然泛化。不能按新validation值选择step、梯度方向、费率或候选。

一个具体可审的48行提议是：仍用8个已见odd-parity patterns `(1,2,4,7,8,11,13,14)`，每个配 `(2,2,0,0)` 的六个不同排列，warmup按mode升序执行。全部新行总warmup为4且恰有两个零坐标计数。旧prefix0的H≤2 closure总计数≤2；旧prefix1–4及其后续最多只有一个零计数；旧prefix5及其后续没有零。因此这48个初始状态与旧完整forward closure不相交，且是原refine机制可达状态。这里是离散计数证明，没有执行make_row/quantizer/forward。它不保证跨一切外部任务全局未使用，未来注册前仍需核同任务已有运行登记。

上述不相交指48个新initial raw/control states；部分新后继raw可能与旧叶子raw相同，不能宣称新图的所有raw都未见。例如(2,2,0,0)再refine第三槽给(2,2,1,0)，可与旧(1,1,1,0)再refine前两槽的叶子raw相同，但remaining不同。报告须区分raw重合与完整control-state重合。

本包只冻结这份新cohort建议的定义，不声称已经物化或评价。候选训练仍用原48训练行，不使用旧evaluation输出选更新；新48行只是已见input上的新progress配置。新validation的before为预声明基线，不参与接受门；after必须在完整训练决策冻结后执行。不得按新结果替换这六个配置或只报告表现好的一部分。

## 8. 实现边界

`source/policy_gradient_proposal.py` 给(1)–(4)的具体纯函数和模式A有限gate草案，只有AST静读，未调用。它不包含normal、保存器、原graph adapter、资源runner或数据producer，不能独立声明ready。需将原graph的features/sigmoid/prior、21条path及context posterior按完整原字送入；全部新返回在科学断言前持久化，失败前缀及HOLD保留。未来encoder/generator训练、不同law、不同graph均需新profile。
