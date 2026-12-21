# 当前 NDU actor 是动作 law，还是同时配置的 portfolio 权重？

## 结论

当前 actor 的五个概率是“修订哪一个模态，或 STOP”的 categorical law，不是把同一份资源同时分配给五个随机收益的持仓权重。固定子价值、合法域和自由 simplex 的单节点松弛，确实有确定性最优动作。但“当前风险只惩罚动作随机化”过强：实际冻结树显式保留每次修订的两个 ±innovation 分支，并以各1/2计概率；公开 alias 类还可能混合不可辨认的 context。没有执行 RNG 不等于没有建模的机会不确定性。

准确说法是：当前 variance 惩罚给定有限轨迹 law 下的标量净质量分散，包含动作抽样、固定创新分支及公开信息混合所产生的分散。它没有把 actor q 实现为 Merton 式同时持有随机收益向量的控制，也没有独立估计并控制跨输出收益协方差矩阵。终端本身确实同时含四个输出，且 joint quality 有最弱模态耦合；这与“q 是 portfolio 权重”是两件不同的事。

本稿为 T 独立源码/纸面检查，0 H、0科学/模型/solver/测试/ref。没有新数值实验，不改任何 κ、law、费用、半径、筛选或已保存结果。

## 1. 真实源码证据

| 固定源 | 本次关键阅读 | 语义 |
|---|---|---|
| recursive_ndu_adjoint.py，12d44ff17840810bf24348e1d89343cb5563cf9f | 全230行，特别65–140、167–229 | 归一非负edge weights后计算scalar mean/variance及隐式逆；自身不生成噪声或模型输出 |
| neural_ndu_bridge.py，9ec11c09d1b2016801296f6d8518a77df92aaa7b | 全177行 | caller提供终值和raw edge weights；按节点归一、全DAG伴随及同θ链式收缩；不独立优化节点 |
| neural_media_tree.py，ae8ae423f7811f6b896e9da2039fe07a426b9b0f | 35–159、217–304、364–474 | 四初始输出、两次最大refine；动作和±sign分支，76payload/73leaf；q只决定law/count |
| actual_ndu_assessment.py，496220f29ebef58f818ae9a0331ce38c8f664295 | 52–285 | 三law、每次chance除2、Q32净质量、公开组条件化、α=1/4和F=9r/8+r³/64 |
| neural_media_model.py，281650ab9c84f747bf87d44b771c5837e12ae51b | 76–108 | policy=softmax(1.5tanh(logits))；head由state/mode/sign生成，advance由action/feedback生成 |
| neural_media_codecs.py，1e6ede5207f0a41ab642e5d551460e025e1b5f97 | 155–184、263–290 | 给定head确定性编码/评分；joint=sum(q)/8+min(q)/2；depth费用一次扣除 |
| joint_ndu_bundle.py，629c309072f0d4a79d86c4131af92b53462667b6 | 397–580、663–763 | 两遍first emissions、同公开类tensor复用、固定anchor反馈混合、同θ的quality与edge VJP |
| primal32_adjoint64.py，6072b1074c5e68543b494dda9a62709d829f7ca4 | 230–306 | F32 primal/F64 lift；head无概率数值参数，flow依赖公共反馈 |
| R4 parent，1dc9bfa669c2e06c9853cdca07766a2ae8146186 | 433–514、779–947、1528–1764 | 实际枚举全部树、全profile比较；当前restoration按H/S而非NDU排序，objective arms=0 |

### 一个 action 实际做什么

tree364–457先对四模态各生成一次。root actor可选0..3修订其中一项，4为STOP。选a与sign s后只替换当前四payload中的第a项，使用其已解码feedback推进h1，再允许一次动作b及sign t。每片叶仍含四个payload。不存在把q的五个坐标作为五种输出的线性组合系数传入decoder。

给定固定θ、embedding、完整动作/符号路径，head、codec、feedback和target质量都是确定的。可是只给定动作a时，±1两个head输入仍被模型枚举为不同机会结果；它们可能恰好相同，也可能不同。actual assessment113–125明确：
第一步reach=q0[a]/2；第二步refine的每个sign再乘q1[b]/2；STOP没有该步额外sign。
这是一套固定条件公平sign的有限机会模型，不是实时抽样；其概率和扰动幅度没有在本稿中获得经验校准。源码还规定同公共历史不可使用隐藏sign/context标签选择不同actor。

### q 有没有直接改变 decoder 的其他数值路径？

在实际tree中，policy返回值只进入integer_policy、节点记录和路径count；emission和advance不接受q。完整树枚举顺序也不由q裁剪。冻结θ并只替换action law，所有原payload/feedback/分组的生成值可以保持不变，变化的是路径权重。原神经head中policy_b.new_tensor之类调用只是创建固定delta的dtype/device载体，不把policy_b数值或q加入head。

但是改变共享θ不是这种独立“只换q”的操作：adapter/flow/head可同时改变h、媒体、feedback、下游policy和literal alias。因此不能用fixed-payload松弛证明某个θ方向保持decoder或配额。冻结policy权重也不保证q不变，因为输入state会变化；固定q更不自动证明Hamilton/fine配额或公开分区未变。

joint lift的canonical feedback对同公开类使用固定anchor conditional coefficients（397–422、493–509）；这些不是实时actor q回流decoder的新资源分配通道。之后graph的edge weights和terminal值仍共享θ，必须加总两路VJP，不能把二者当独立可控参数。

## 2. 固定子值的单节点命题

令u_i∈[0,1]固定、p在完整simplex，α≥0，F(r)=ar+br³，a≥1、b≥0。定义
B(p)=Σ_i p_i u_i−α Var_p(u)，R(p)=F^{-1}(B(p))，
并限在共同合法域。则
B(p)≤Σ_i p_i u_i≤max_i u_i。
取最大子值的vertex e_j，B(e_j)=u_j，故
max_p R(p)=F^{-1}(max_i u_i)=R(e_j)。

这是自由edge/action分布的条件极值结论；F的折扣仍存在，最优值一般不是max_i u_i本身。α>0时，等号要求所用支持上的u都达到最大值；有多个同值最大项时随机混合也可同值最优，不能声称确定性唯一。

本节点的完整表达B(p)=p·u−αp·u²+α(p·u)²，Hessian=2αuuᵀ半正定。可称B凸，不能据此直接称递增非线性F逆后的R在p上凸。

对当前actor而言，原神经参数与三law并不允许任意simplex。故这个命题首先是一个上松弛/基准，不能直接用来删除实际正支持或修改gate。

## 3. action 内仍有机会随机性时

固定公共信息h、独立动作种子、每个可干预action固定条件结果核Y_a，记μ_a=E[Y_a|h]、v_a=Var(Y_a|h)。同F和α下令F(R_a)=μ_a−αv_a。对先抽action再从其核生成的lottery，条件全方差给
F(R_mix)=Σ_a p_a F(R_a)−α Var_p(μ_a)。
所以R_mix≤max_a R_a。若α>0，等号需要所有正支持action达到相同最大R_a，并且μ_a在支持上相同；不能只凭“某个平均质量相等”得到等号。

这表明自由action lottery没有超越最佳纯action的分散收益；不表明纯action内部的创新风险消失。若某纯action的两等概率结果为u_+、u_-，则α=1/4时
CE=(u_++u_-)/2−(u_+−u_-)²/16。
除非两值相同，选纯action后仍有风险扣减。当前±innovation源码正保留了这种可能。

若随机action与隐含环境噪声有关、不同action核随p变化、action本身是同时执行组合，或允许用隐藏信息选择action，上式的条件前提失效；不能把观察条件分布冒充可干预的固定kernel。

## 4. 有限递归与可行集边界

在合法[0,1]域、0≤α≤1/2，local continuation对固定p的子值单调：
∂R/∂u_i=p_i[1−2α(u_i−μ)]/[a+3bR²]≥0。
因此在固定完整信息状态、合法动作菜单、固定transition/chance核、固定费用与终端、且策略可按每个真实决策状态独立拼接的有限时域模型里，可以用后向归纳选确定性最优action。若action内部有机会结果，比较的是其完整条件continuation值，不是挑选某个有利sign或隐藏context。

此动态推论需要无额外跨状态/参数/质量约束耦合。它不能直接覆盖本共享θ类、有限L2球、固定四保护块、公开alias共享actor或同时满足原96κ的限制。对于公共alias，必须在同一观察类上选择同一action并使用该类正确条件law，不能逐物理节点或逐hidden context任意拼接。

当前递归assessment还把同root-key的context按共同公共信息混合，对同真实输出字节的child组条件化，然后在root做NDU。core的free edge weights是比actor law更宽的接口：actor q不能分别控制每一个机会子结果，也不能自由选各组内隐藏leaf权重。只用local simplex最大值作为上界，不足以证明其能由当前actor表示。

### 原 law 的正支持不允许顶点

五个legal action时，continuous q_i=(1+11p_i)/16，故每项至少1/16；即使松弛p到vertex，q也不是pure action。fine64保留同一floor；Hamilton16每legal项至少1/16。原softmax(1.5tanh(logits))又给严格正的有限概率，不具任意顶点可达性。原参数球进一步限制了可表示的动作law。

STOP在完成四输出时属于合法菜单，但原law给其它legal action正概率，所以“STOP合法”与“概率1立即STOP可表示”不同。原所有叶域/完整性检查也不能因人为置零而删去不利叶。原质量门对三个实际law共同约束；一个自由greedy action的高标量净效用不保证每模态期望κ通过。

当前R4是restoration，不在执行逐节点greedy或NDU目标优化。NDU只完整比较，实际H/S选择规则与全部κ不因此改变；没有从本命题推出新的θF、当前sharedθ确定性可行点或自动采用动作策略。

## 5. 与物理多输出组合的准确区别

当前终端g(Q)=Σ_mQ_m/8+min_mQ_m/2确实聚合四个同时保留的输出，且最弱模态产生非线性耦合。不同有限轨迹可产生一个相关的四维质量向量；Var(g(Q)−fee)能够反映其标量结果的联合分散。因此不能说模型完全忽略了所有输出相关性。

缺少的是另一种控制语义：给定同一外生随机结果向量Y，资源/持仓w同时产生wᵀY，其方差为wᵀΣw。此时w决定物理组合，跨项covariance会出现；categorical lottery选取Y_A只含条件混合和action间均值分散，并不实现该组合。现有q没有通往这样一个组合decoder或资源收益函数的接口，未有独立外生收益向量/Σ估计与现实资源约束的实证闭环。

若将来要研究该机制，必须另行定义可实现的同时组合/资源动作、共同外生场景及输出质量/成本核，再在同实际原门下明确新协议。当前代码和既有结果只能支持本文所列有限动作/机会/公开信息law的解释，不能靠改名把它当作Merton portfolio实验。

## 审阅边界

本稿是源码支持的条件定理与语义核对，无新的数值、模拟或策略搜索。全部旧κ、域、费用、半径、三law、text等式、不可用位置与历史UNKNOWN/失败保持。R4实际最新失败仍是独立的canonical radius接口问题，本理论不把它转成科学负例或绕过修复/冷验。
