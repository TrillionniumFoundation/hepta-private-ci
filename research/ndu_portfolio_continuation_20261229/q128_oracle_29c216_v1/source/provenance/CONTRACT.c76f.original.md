# 动态输出控制与联合训练：最小实现契约

状态：SOURCE_ONLY_IMPLEMENTATION_CONTRACT。本文定义待实现的接口与固定有限规格，不是已运行软件、正式 H normal 或实际结果。actual=null；root_approval=false；independent_runtime_admission=null。本文对应最终 THEORY_ZH.md Git 0b884591051446ee9f449b80cd91fb7641b110bb，保留旧 bb65/07d689 作者稿、d850根审修订和精确差分。

## 1. 目标登记：先冻结求解的对象

本契约的新目标是 ndu.output-control.finite-h-fuel.Gplus-gamma.fixed-mu.v1：
有限请求 x 的外部权重 mu 固定；每请求由 encoder 形成自己的完整初态；Flow 使用概率约束 Gplus 后乘 gamma=(1+rho h)^(-1)；即时 Reset 不折扣且严格减少 fuel；Stop 终止；terminal reset 允许并按 fuel 顺序封闭；费用位置见第4节。

不得把当前 main fc449 的“128固定经验原子的一次 pooled H inverse”或 ecbec main V2 的“有界 clip/H inverse”改名为此目标。实际比较必须保留 operator_id、root_aggregation、clock、fee placement、state/action schema。旧 common U、逐模态内容与低成本对照作为独立评估指标，不覆盖原结果。

三种概率分开：

- physical P_vartheta：实际生成器、可控 sampler 和当前状态诱导的条件 law。
- predictive Q_phi：用于规划或校准的估计。提高它的预测 utility 并不证明物理 P 的质量提高。
- risk q：Gplus 的对抗权重/value cotangent，通常不同于 P；绝不能用它替换实际抽样 law 或名义可达性。

一个共享 tensor 同时参与 P、Q、encoder、decoder 或 actor 时，仍须分别登记语义路径，最后才汇总同一参数的导数。参数共享不消除校准义务，也不把 predictive Q 自动变为真实 P。

## 2. 现有训练到新图的准确接点

所有“当前”描述仅绑定 main fc44989916a2832869db235845924ad403825b2d；完整来源和函数正文在审计 blob 91bde69f8fa4b4107b93a39649671eddd688b1c6 / 原40封套索引 aa33261c19a0aefdc644cae2c38b7552c00e211f。本契约不重复扫描或运行这些源码。

| 已有入口/数据 | 当前合法行为 | 后继需要的最小接口 |
|---|---|---|
| qualify_training → training_experiment.run → training_runner.run_arm → training_updates.update | 固定128经验原子的整law前向、同代分块replay、共同基线选步 | 新目标与完整节点图登记；每候选保持相同外部mu/inputs/费用规范 |
| training_law / training_implicit_ndu._ImplicitNDU.backward | 底层已有 value、softmax-logit、rate 三个导数；上层冻结logits/rate | 保留原adapter；另注册Gplus-gamma节点，不能重写原profile冒充兼容 |
| FrozenCotangents / training_cotangents | 固定p下的continuation种子 | GraphCotangents：逐节点value、law/logit、费用、根种子和累计omega |
| training_passes / replay_gradient / chunk_surrogate | 对fresh continuation与冻结种子点积 | 对fresh primitive的value、law/logit、费用等分别点积；完整重复child和共享参数累计 |
| training_models / context_stream | 可训练encoder、recurrent body、真实decoder、context head；两个模态模型分离 | 明确请求状态、条件law/action接口；context head不能仅改名policy/law head |
| parameters/Fence | 同代参数、buffers、模式、输入和RNG身份 | 增加真实state/cache/history/budget/fuel/action mask、联合atom顺序、参数alias与noise counter |
| training_updates / training_meter | 原六固定步长与原资源账；拒绝不退款 | 新图的新预算和原件；同一新目标own值严格区间门，不借旧计数资格 |

固定经验 p 时 Dp=0，当前只训练 value 路径并无概率导数遗漏。可学习条件 P 的接线才需要新增 law replay。仅将128请求的 logits 解冻，会改外部任务分布，不能称为请求内生成 law 学习。

模型更新与 critic 更新也必须分开：decoder 改变真实输出及回报的推前分布；只更新 V_hat 网络不会自动改善任何真实输出。当前源已更新 decoder，不能称它只训练 critic。

## 3. 九个拟实现的窄接口

下列函数名是本契约的拟定接口，不声称已存在于 main 或已实现。

1. encode_request(x, parameters, initial_metadata) -> InitialStateRecord。
   保存请求身份、实际初态、参数generation、完整origin状态、预算/clock和外部mu引用。可训练encoder只接入该请求的真实初态，不能改变mu。

2. action_catalog(state) -> ActionCatalog。
   列出全部注册Stop/Flow/Reset、可见输入和合法mask、实际费用/资源、终端规则。禁止读未来hard质量来决定可见actor的动作集合。

3. expand_joint(state, action, parameters, noise_spec) -> JointTransitionRecord。
   每个atom保存 p、原始事件、实际物理驱动、child状态、费用和资源扣减；alpha和计算份额必须真正进入物理计算。不能只生成law而保持所有后继完全不依赖alpha。

4. evaluate_own(graph, complete_policy) -> OwnValueTable。
   每一选中Flow必须使用同一policy的全部own children；Reset、Stop与费用依原目标。不可达节点可保完整表作审计，但不能混入另一policy的child。

5. evaluate_optimal_enclosure(graph, frontier_bounds) -> OptimalBounds。
   完整动作表或每个未展开动作的合法包络。只有子图展开时明确 restricted optimum 与 full optimum；own upper不是optimal upper。

6. graph_cotangents(graph, own_values, fixed_policy) -> PrimitiveBars。
   固定可微分支、h/beta/外部mu，逐risk节点保存q与中心化psi，按完整DAG求omega；相同child与共享节点累计。它不把hard argmax ties当普通可微点。

7. pullback_primitives(same_generation_operands, frozen_bars) -> GradientRecord。
   按真实primitive依赖反传encoder、state、law、decoder和共享参数。必须同一Jacobian，不仅同一最终数值；旧keep_live=False不能被追认为有可消费tape。

8. propose_and_evaluate(baseline, direction, finite_step_registry) -> CandidateRecord。
   每候选从同一原点出发，重新生成自己的物理图与own值；保留所有拒绝结果、花费和恢复记录。没有数据支持的尺度/误差界保持null。

9. certify_candidate(baseline_intervals, candidate_intervals, scope) -> decision。
   输出ACCEPT、HOLD或REJECT_INVALID。ACCEPT必须同目标 L_candidate^own > U_baseline^own；最优表上界、FD吻合或训练loss下降不能替代。

## 4. 数据结构与费用账

### 4.1 身份与状态

每个节点必须有：
node_id、request_id、parent/history identity、state schema、remaining n/k/budget、clock、raw/output/committed-prefix、encoder origin、source/parameter/input generation、target-open状态。

history tree ID可以阻止浮点相等误合并。若真正共享一个child，须保存完整同一状态/费用/未来law身份并在adjoint累计；相同文本label不足以合并。

ActionRecord包含：
action_id、type、可见feature原件、legalmask、计算份额u、输出份额alpha、路由/mask、时长、noise schema、费用与实际资源价表。目标/未来质量不进入可见feature。

### 4.2 完整联合结果

JointTransitionRecord按固定atom顺序保存：
nominal p或生成它的原始logits、atom label、child_id、实际child原件、pre/post资源、pre/post效用费用、实际计算输入及返回ACK。

同一行全部 p_i>=0、和为1。p_i=0仍可保留已注册atom，但若后继方向将它激活，必须有相应child/费用/物理生成定义，不能仅补一个概率数。

四模态的全部边际不能唯一确定joint law。必须保留实际联合atom/相关结构；不能用边际乘积静默替代。risk q=0不代表名义 p=0，也不代表该物理分支可以被删除。

### 4.3 两份账与恰一次费用

所有资源扣减逐坐标有限非负；所有c_setup、c_pre、c_post、c_reset、c_stop有限非负；g有限但可带符号。

预算按实际未折扣 r 扣减，不退款已发生工作。效用分别为：
Stop = g-c_stop；
Reset = V_child-c_reset；
Flow = -c_pre+gamma Gplus(p,V_child-c_post)；
root = sum_x mu_x(V_root-c_setup)。

后置随机费用属于atom，不用mean费在risk外替代；确定后置费可凭cash-additivity移出Gplus，但仍乘gamma。Reset不恢复已提交prefix、n、预算或已付费；重置哪个cell/cache/raw字段必须逐字段规定。

law-TV界的值域针对实际 V_child-c_post。只核V_child在K不充分。若另允许signed cost/subsidy，必须另给完整不变域；不得沿用本规范的非负费用证明。

## 5. 训练目标分成三条

### 5.1 真实可控生成过程

固定请求mu、输入、费用和终端质量定义，目标是最大化真实执行policy的J(vartheta,theta)。通过生成器/encoder参数改变实际 P、状态或output时，梯度包含它们全部真实路径。新generation的实际P与旧P不同，旧校准样本不能无条件复用。

对离散动作actor，固定已选policy的条件导数不等于argmax的全导数。Straight-through可另作候选方向，但只是一种surrogate。候选必须经相同真实J重新评分或严格误差转移门。

### 5.2 预测law

Q_phi拟合真实P应使用合适proper score等统计目标并保留完整可见/分析信息流条件。不得将“把Q预测成更有利结果”直接称为实际输出改进。main V2已有选择前可预测行、世代固定、缺失补全与共同事件合同；本契约引用这些条件，不把有限训练NLL当uniform TV界。

联合更新共享参数可能同时改变P与Q。每个loss项的语义和来源须登记，gradient相加不证明校准自动保持。

### 5.3 Critic与规划

critic可以拟合固定policy own值或完整Bellman值，但标签类别必须明确。平均残差平方不是统一误差界；只有全部有限状态已穷尽、真实残差与权重w_s>=w_min>0均有准入时，L=sum w_s r_s^2才给max|r_s|<=sqrt(L/w_min)。

critic只能给有误差说明的规划建议。严格策略改善需要完整同目标own值门；最优Bellman表只给矩形控制类最优，未证明共享actor可实现时不能当部署策略值。

## 6. 反向与共享参数：完整但不双计

固定h/beta/gamma、atom、可微policy分支和图结构。对每个risk行保存：
p、v=V_child-c_post、q、psi、centered_psi=psi-sum p psi、全部支持/根见证。
beta=0使用q=p、psi=v；p=0不计算q/p，按正部密度延拓处理可行单侧方向。有限softmax logits只覆盖内点。

Flow给child的种子为omega*gamma*q；给实际logit的是omega*gamma*p*centered_psi；给c_pre的是-omega；给c_post_i的是-omega*gamma*q_i。
Reset给scalar child的种子为omega，费用为-omega；R与同W origin的物理状态路径仍要反传。
Stop的终端质量/codec只在实际允许的微分条件下反传；固定hard质量表的导数0必须标为conditional hard-held-fixed。
root期望种子为mu，setup种子为-mu。外部mu不得训练。

相同child多原子、相同共享节点多父、相同W多调用全部先加和。局部b若已含完整child神经链，再沿scalar A传播一次会双计。建议scalar own-value图将child作为明确占位变量；physical primitive图随后按完整冻结种子重放一次，保存切线/余切的真实输入与输出关系。

重参数化路径与score路径必须由同一生成表示导出：基础随机数与参数无关、真实输出可微时可走pathwise；显式参数化概率需要law项。不能把两种等价采样表示各自的同一密度变化重复相加。只抽一条名义路径时，未知非线性未来值/风险cotangent未必有无偏估计，本初版只承诺完整有限原子枚举。

可训练h、beta、rho或lambda不在本版。main V2适配器固定h=1，H(u)=(1+rho)u+lambda logcosh u、kappa=(1+rho-lambda)^(-1)。若另建一般H_h，须另operator_id与费用时钟。unclipped Reset的unit导数不能扩展到clip饱和/拐点。

## 7. 控制解与共享actor的两个不同问题

完整有限表可按rank精确Bellman递推；带同层循环时采用THEORY第6节的逐动作不变域与0<=kappa<1。仅max Bellman不变不足以保证任意policy可评价。

在共同域中，真实residual epsilon与sigma-greedy缺口给C(2epsilon+sigma)；它不是每步都改善。精确policy improvement须T_new V_old>=V_old，或另用实际own区间门。ties保留旧动作，预算耗尽不编造最优。

共享actor要额外检查可表示性。对以(feature,合法mask)为真实可见输入的查表类，每个同feature、同mask类需有共同最优动作。若严格只读feature且mask并非它的函数，应按feature本身分组，公共动作还须在类内所有mask合法且最优；不能把pair-input表的充要条件偷换成feature-only条件。共享masked线性score还需完整有限margin不等式。输入encoder之外，可见budget/fuel/已提交状态或历史可作为合法记忆；最优标签、未来质量不能作为在线feature。特征不同不自动保证线性可分。

连续alpha控制只有在固定p、仿射atom payoff、非空紧凸可行域与凸lsc费用等完整条件下，才由全域Gplus给凹子问题；signed公式逐点合法过滤集不自动凸。神经参数vartheta/theta的整体训练没有这些有限控制全局最优保证。

## 8. 固定、可证伪的小型参考模型

以下是新的合成有限映射规格，不是原T/I/A/V真实生成器，也不是自然law校准实验。目的是逐条否证“alpha只留标签”“law与value混导”“reset物理来源detach”等接口错误。尚未实现或计算任何例子。

### 8.1 完整参数与请求

两请求x=0,1，固定mu=(1/2,1/2)；n0=2，k0=1，预算b0=8；
h=1/4，rho=1，gamma=4/5；主profile beta=1/2，另登记beta=0对照。
价格P=1/2000，setup费用/资源为0。
共享参数theta=(theta1,theta2,theta3)∈[-1,1]^3，baseline theta=(0,0,0)。
模态坐标次序固定T,I,A,V。

固定原始输出raw0：
x0=(1/4,1/4,1/4,1/4)，
x1=(1/2,1/4,1/2,1/4)。
工作初态及reset origin为
z0(x)=raw0(x)+(theta1/32)*(1,-1,1,-1)。
全部坐标在[0,1]。raw0不随theta1重权或改标签；theta1只改变该请求的工作状态，随后经实际物理转移影响输出。

### 8.2 两个真实exposure动作与联合law

A的alpha=(3/8+theta3/32,1/8-theta3/32,3/8+theta3/32,1/8-theta3/32)；
B的alpha=(1/8-theta3/32,3/8+theta3/32,1/8-theta3/32,3/8+theta3/32)。
每坐标至少3/32且和为1。所有后继必须实际使用这些数值，不把两动作归约为quarter。

联合atom固定为e0=0000、e1=1010、e2=0101、e3=1111。
p_minus=(1/8,3/8,3/8,1/8)，p_plus=(3/8,1/8,1/8,3/8)。
t_A=1/4+(z_T+z_A)/4+theta2/32；
t_B=1/4+(z_I+z_V)/4+theta2/32。
p_a=(1-t_a)*p_minus+t_a*p_plus。
z∈[0,1]^4时t_a∈[7/32,25/32]，每原子p至少23/128，全部正。theta2是真实条件sampler参数，不是只改变预测Q；theta1/theta3通过当前z也改变后续law。

对atom e_i，真实物理更新逐坐标：
z'_m=(1-alpha_m)z_m+alpha_m*(e_i)_m；
raw'=z'。alpha_m∈[0,1]保证域不变。递归n减1，fuel不变，历史追加实际动作与atom。此参考模型没有硬decoder；不能用其导数结果代替真实硬codec资格。

### 8.3 费用、Reset和Stop

Flow开始扣资源1和费用P；结束扣资源1+1{i=3}及相同倍数费用P。后者与atom联合进入Gplus，不能在外面扣平均数。
Reset支付资源1/费用P，k减1，工作z回同参数的z0(x)，raw/output和已发生历史carry，n与已付账不回退。
Stop支付资源1/费用P，取得g(raw)=-1+(raw_T+raw_I+raw_A+raw_V)/4。
n=0仍可Reset再Stop，k=0不再Reset。
两次Flow最多6资源，一次Reset1，Stop1，总8；全部声明的n/k动作都有预算可达Stop，不靠删除昂贵分支降低图规模。terminal Reset不改变raw却收费，作为合法但可能不优的动作完整保留。

### 8.4 完整树及逻辑计数

每个非终端有2个Flow动作，每动作4原子，记B=8。保持完整history树，不合并数值相等状态。
T(0,0)=1，T(0,1)=2；
T(1,0)=9，T(1,1)=26；
T(2,0)=73，T(2,1)=282。
递推是T(n,k)=1+1{k>0}T(n,k-1)+1{n>0}8T(n-1,k)。
两请求共564节点；每节点最多4选项（Stop、Reset、A、B），故完整选项上限2256；Flow risk backup上限1128，atom输入上限4512。这是纸面结构上界，不是运行测量。

### 8.5 八项固定资格任务

Q1：主profile全部own/optimal表。完整枚举动作递推；保存自己的child、全部合法选项和选择规则。所有gap/ACCEPT/HOLD依实际区间结果，不预置改进。

Q2：beta=0对照。复用同一physical graph/费用原件，但重新计算该独立operator的值；不能重用beta=1/2的数值或把两operator互相比较成同目标改善。

Q3：随机结束费用与确定前置费用。独立核完整atom内外位置，并保留把费用均值移到外侧的错误输入。两者若某特殊行偶然相同，不把该行计非no-op负例，须用本节固定另述反例作为拒绝输入。

Q4：共享参数固定policy的完整反向。两row使用同一预定policy：root选A；root/A/e0下一步选B；root/A/e3先Reset，再在该reset child选B；其余节点Stop。动作按已发生history预定，不读target。baseline theta=0；登记三个坐标方向和epsilon=1/64、1/128，共12个正负FD点加baseline，最多13次完整图前向、1次reverse、3次独立JVP。各theta均在可行盒。固定policy与完整最优表分开，不对max并列强算普通梯度。FD方向区间相交只为必要一致关系，不称严格导数误差界或训练改善。

Q5：Reset来源。核工作z确实回同theta的origin、raw/history/预算不回退、费用只扣一次；反向必须沿origin的theta1路径累计。末端Reset的unit scalar child与真正状态导数分开。

Q6：相关law。仅取p_minus和p_plus、测试值(-1,-1/2,-1/2,0)：两law的各bit边际都为1/2，值均值都为-1/2，方差分别为1/16和3/16，因此beta>0时风险值不同。用此固定纸面关系拒绝“边际相同所以joint风险相同”；它不是对真实模态相关性的估计。

Q7：完整Bellman residual、sigma-greedy缺口和区间门。有限n/k使用C_NK=K+sum_{j=0}^N gamma^j。保留terminal误差是否精确的区别；未达容差必须HOLD，不加深网格凑结果。

Q8：可见actor alias与合法feature lift。两行feature相同而标签需相反的固定代数输入、(1,x)在x=-1,0,1上A/B/A线性不可分、可见history-bit lift的显式score例完整保留。其标签仅用于离线可表示性检查，不能作为部署输入。此任务不自动证明Q1最优表由某个共享5x9 actor实现。

独立支持边界补充输入固定h=1、beta=2、p=(1/2,1/2)、v=(-3,0)。它核q_high=0而law-logit导数1/(2sqrt3)>0，属于另一声明算子点，不谎称主beta=1/2图产生了截断边界。
随机费补充反例固定h=1/4、beta=1/2、p=(1/2,1/2)、Vchild=(0,0)、cpost=(0,1)。此时beta乘值宽为1/2，signed支持合法；Gplus(p,-cpost)=-1/2-(sqrt(2)-1)/8<-1/2，而Gplus(p,0)-E cpost=-1/2。验收须核该输入的实际算子条件、平方见证与严格区间分离，不能单以文字当actual。

## 9. 两条数值路径的独立性合同

未来producer负责构造完整physical primitive和有向risk包络，所有sqrt必须有向端点及平方见证；可复用已审active-set数学，但须绑定精确源身份，不能只复制“passed”。

未来saved reader不得导入producer、重新执行模型或用同一求根函数作oracle。它从完整保存p/v/费用/child和端点重建：
归一化与全支持/截断条件、平方关系、完整动作表、own-child引用、reset账、固定mu；
A矩阵重复child求和、omega的原方程/逆拓扑关系、value/law两项和完整参数primitive链；
共享参数聚合、softmax中心化、beta0分支、p0可行方向的独立固定输入。

对有理核心，存精确分子分母和bit上限；对端点，验证向外包含而非只比较浮点近似。若用了浮点实际模型，必须另给实现误差合同，不能借有理参考取得F32/F64/HIA资格。

相同公式两次运行不是独立证明；同作者可用不同公式/代数路径作检查，但须披露共享输入/实现。根区间或value residual不自动给梯度误差界；若不能给独立有界误差，只输出区间关系或条件梯度，而不升级为精确真实训练梯度。

## 10. 至少十二类完整非no-op拒绝例

每例必须保留合法base原件、完整mutation、固定变异定位、期望触发关系，以及变异确实改变相应字段/关系的证据。只改digest或把缺字段填passed不算测试。

N01 外部mu改成偏向高值请求而称同任务改善。
N02 joint law用相同边际的乘积或另一相关表替换。
N03 alpha只改日志，物理z'仍用旧quarter。
N04 将q作为law cotangent，特别保留q_high=0而logit导数正的固定输入。
N05 Reset恢复n或退款预算/费用。
N06 Reset错误清空raw，或用detach/另一theta的origin。
N07 将随机cpost均值移出risk，或重复扣同一费用。
N08 own表引用optimal/另一policy child。
N09 全动作upper删掉合法Reset/Flow或用selected-action upper替代。
N10 p0处读q/p、虚构未生成的activated child，或把有限logits称为零概率。
N11 物理generation改变后无依据重用旧条件law校准。
N12 missing/null原件被补零、补PASS，或只靠局部摘要绕过完整输入/输出。

另列可见性拒绝：部署feature含未来hard reward、最佳action标签、尚未生成child。该问题与数值一致性无关，不因为梯度/区间通过而被豁免。

## 11. 结果、接受与资源边界

结果至少分别记录：
operator/root/state/fee身份；all-action optimal interval；每个真实policy的own interval；共享actor是否可实现；相同mu的候选gain interval；预测law误差/实际law来源；条件gradient范围；完整内容指标；所有HOLD与拒绝。

ACCEPT只授权其明确目标与输入域，不得扩张成全神经网络最优、自然law正确、真实codec可微或全模态训练完成。

逻辑结构上限不等于实际RAM、时间、artifact或整数bit证明。Q4的13次完整图上限为7332节点、29328选项、14664 Flow risk backups、58656 atom inputs；Q1/Q2等可共享已保存physical graph，但每个不同operator的数值计算仍另计。最终实现必须逐任务登记哪些运算复用、哪些新增，不能把共享字段当免费新实验。

本契约未提供可派发H normal：实现者还须证明每条JSON/数组/rational位长、全部完整输出字节、source/input大小和每进程资源帽。候选可采用单CPU、work120/close60/absolute180、分离producer/reader的既有有限模式，但只有精确新源、固定输入和完整计数都满足后才可注册；不自动借旧profile或云额度。资源超限应保留失败前缀和HOLD/FAIL，不能截断记录伪称完成。

关闭控制必须在工作过期或普通失败的首个保全动作前，原子发布已初始化的不可延长绝对截止，再安装不可捕获hard-close。工作到期后禁止新科学调用，但允许已写失败原件和现有记录收束。重入不得读取None截止，不得因为closing布尔值提前跳过arm；H外层总时限不能冒充内部close保证。

source-before/after、完整请求、输入pin/当前原字、真实H u64/exit/stdout/stderr、全部输出和独立reader生命周期必须分开保存。producer的数学passed不替代进程成功与完整原件，reader的自报passed不替代独立root准入。当前这些实际槽全为null。

## 12. main V2、Merton和下一真实接线的范围

完整实现应首先在同一新namespace保留上述有限原件，随后才接一个真实生成器的小型条件分支。真实接线至少需要：
可微或明确条件冻结的decoder质量路径；
实际生成law/联合噪声；
root-alpha或动态share实际改变后继state与之后law；
完整可见policy和预算；
同generation primitive/tape；
独立保存路径与同目标候选门。

任何已有keep_live=False档都只能作数值/来源参照，不能凭本契约生成live VJP资格。旧DS某些末flow在hard质量冻结条件下确实可能零梯度，不能人为给seed制造非零。

Merton类比只支持固定critic下、真实同时exposure的指定数学子问题。模态不是可任意替代或线性交易的资产，compute份额不等于output exposure。随机挑kernel与同时作用joint increment不同；law随alpha改变、非线性critic、固定启动费用或mask并集都需要重新核凹性/可行域。

## 13. 来源和交付边界

直接全文依据：
fc449完整训练接口审计91bde69f8fa4b4107b93a39649671eddd688b1c6；
固定law全局cotangent先前正文f5f94e6d42fb472644063e0b5d850631b1f8fa40；
ecbec main V2正文ae2c7420ad67ad4a83b8a425f5cb4f118e1e786e及独立review59230369ec0fe9c7f09d8d6877f21c69de7022f6；
本轮最终THEORY 0b884591051446ee9f449b80cd91fb7641b110bb；
独立域内Bellman证明cbe3f190151a6fb819e8c3c9fda073affbc8859f已全文读取，其A/B不变性区分与本文“全部policy”使用A的范围相合。

这里的八项和负例是固定待实现验收规格，没有执行、没有root批准，也没有用新目标重写旧actual。旧canonical owner 08fe的HOLD及未完成peer与本项分离保留。本文未写本地文件、未启动H/云/模型/数学程序，且不更新Git tree、commit、ref或PR。
