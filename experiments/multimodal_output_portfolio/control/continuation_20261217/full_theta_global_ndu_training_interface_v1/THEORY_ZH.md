# 可行性恢复之后：真正全局递归 NDU 的训练与推理接口

## 0. 结论与范围

现有研究确实同时生成并保留文字、图像、音频、视频。初始生成四份 payload；每次 refine 只替换其中一个；终点仍含四份输出，最多 refine 两次。剩余核心缺口是：在同一个正常验收、全部原质量约束都满足的共享 checkpoint 上，以完整公共历史图的递归 NDU 为目标开展公平训练，并让推理消费相同数值合同。[S01–S04]

最近正常独立接收的第一轮 anchored 半步是 d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b，79/96 项原质量门通过，thetaF=null；尚有音频14项、视频3项未满足。本稿不填第二轮未来结果，不改任何冻结作业。三臂训练必须先消费一个新的、正常独立验收的共同 thetaF，不能把 partial anchor 改名成可行点。[E01–E03]

这是静态数学与接口设计，没有 H、模型、科学程序、求解器或 ref 操作。“全局 NDU”指完整生成过程上的共同目标，不是非凸共享参数问题的全局最优证明。INTERFACE_SPEC.py 是声明接口，尚不是已实现训练器。

## 1. 固定当前真实计算

### 1.1 共享初值、状态和四输出

输入已是四个768维F32 embedding；model.initial 以四组768→4 tanh adapter和mask形成十六维 c=h0。没有在线基础encoder forward或其联合训练。当前四保护块为adapter_w、adapter_b、head0_w、head0_b；保留它们意味着c和文字head不更新。完整布局仍为十六块827123个F32参数，其余十二块535203词可变化。[S01]

文字head使用持久c；其他head用当前h。innovation为0时private=h，否则private=tanh(h+sigma*delta)，sigma=±1、delta_i=(2i−15)/240。policy读取h、两维预算、mask；advance读取h、动作、真实解码反馈、预算、mask。target、packet ID、评价器不是真实tree builder的输入。[S01,S02]

每context物理树含76次head（其中19次文字）、9 actor nodes、8次advance、73个终点。八个训练context共享同一theta。同一checkpoint内相同public key必须有相同actor状态、概率和合法菜单；不同checkpoint之间重置该表。[S02]

### 1.2 联合质量、一次费用与Q32

\[
 g(q)=\tfrac18\sum_{m=0}^3q_m+\tfrac12\min_mq_m .
\]
文字用真实byte编辑距离；非文字用真实离散样本归一化平方误差，audio span=65535、image/video span=255。这个指标联结四项失真，尚不证明跨模态语义一致性。[S03]

终点只扣一次费用：
\[
 f_0=10/64,\quad f_1=15/64,\quad f_2=19/64,\qquad r_\ell=g(q_\ell)-f_{d_\ell}.
\]
结构失败实际reward=−1。递归终值是原ties-to-even Q32：
\[
 \phi_\ell=2^{-32}\operatorname{round}(2^{32}r_\ell),\quad
 |\phi_\ell-r_\ell|\le2^{-33}.
\]
不能再在每层添加相同fee而仍称原目标。[S02,S03]

### 1.3 三分配律

p是从实际F32 actor字按合法动作精确有理归一化的概率：

* continuous_q：五动作时q_j=(1+11p_j)/16。
* fine64_q：Hamilton把p分配到N=2^60个latent配额w，再q_j=(N+11w_j)/2^64。名称fine64不意味着latent N=2^64。
* legacy_hamilton16：每个合法动作先给1个基本配额，剩余16−|legal|按Hamilton分配。五动作是十一份剩余配额，不是十六份。

tie沿原最小索引规则。当前continuous/fine合同要求所有节点五动作合法，否则整律unavailable，不删context或局部平均。原质量门为8×4×3=96坐标。[S04]

### 1.4 递归NDU和公共分组

局部节点w_i≥0、W>0、p_i=w_i/W：
\[
 \mu=\sum p_ix_i,\quad v=\sum p_i(x_i-\mu)^2,\quad U=F^{-1}(\mu-\alpha v).
\]
mean为alpha=0,F=id；recursive_mean_variance为alpha=1/4,F=id；
implicit_cubic_q8over9为
\[
 \alpha=1/4,\qquad F(u)=9u/8+u^3/64.
\]
即Profile(beta=1,cubic=1/8,dt=1/8)，不同于旧HIA toy的cubic1/32。[S04,S05]

每个root public class先按实际child public key合并物理分支，组内按真实到达质量计算条件NDU，再将子组值和所有STOP终点组成根NDU；根类按context数/8加权。不能先独立求每模态/每物理分支后任意平均。只有确认八个root各不相同时，才等于八个context根值平均。若用单一GraphSpec容纳多root，最上层虚拟混合节点必须是mean/F=id；不能再施加一次implicit，否则会多出一层风险/折扣。[S04]

实际evaluator要求全部phi∈[0,1]；负净值/failure=−1记录为domain unavailable，不clip、不平移。signed扩展是另一合同，不可直接拿当前bridge冒充。[S04,S06]

## 2. 恢复和优化的分界

恢复当前排序H=max_i(kappa_i−Q_i)_+、S=sum_i(kappa_i−Q_i)_+。它不是J_NDU，也不是通过数。同一批已验full有86/96通过、H≈2.3725383e−7；half79/96、H≈3.73182635698e−8。按预冻结H再S选half符合合同；不能把通过数更多当旧选择算错，也不能把H下降写成NDU已优化。[E01–E03]

只有全部原门满足才能产生thetaF。下一独立任务应为
\[
 \max_{\theta\in\Theta}J_{\mathrm{implicit,primary}}(\theta),\quad
 Q_{c,m,\ell}(\theta)\ge\kappa_{c,m}\quad(\text{全部96}),
\]
并保留box4、四保护块、原theta0总半径、合法输出和实际domain。Q≥当前thetaF逐坐标不回退不是原kappa；如新增必须预声明且各臂相同。

本稿提出具体primary为实际legacy_hamilton16下的implicit_cubic_q8over9，终端原Q32净收益；三律/三profile全部报告。不事后挑律或平均profile，也不用H/S代替主效用。此primary是未来任务的明确设计选择，未改变当前作业。若ROOT选择continuous作为另一研究primary，须执行前另冻，不能沿用本稿字段后改解释。

## 3. 共同thetaF上的三臂与有限优化

### 3.1 公平起点和目标

准入需完整独立receipt、checkpoint、layout、theta0、原有理96门、三律可用、全部终值domain、文字/保护/范数/公共分组。normal布尔本身不构成证明。三臂逐字同一seed，seed包含于每个候选家族。

| 臂 | 提案目标 | 真实选择目标 |
|---|---|---|
| M | 四输出同一净收益mean | 同律真实期望Q32净收益 |
| N | 同一完整图implicit NDU | 同律真实递归implicit NDU |
| R | mean下19/64−fee(depth) | 同律expected fee最小 |

R终值∈[0,9/64]，只是mean情形最小费用的仿射改写，不能套到implicit。R是资源诊断，不替代完整mean强基线。

### 3.2 同一48列提案空间

在thetaF重新做每context三非文字质量×continuous/legacy两声明代理族，共48个native F32 VJP。fine质量代理用continuous导数并单独锚定真实fine常数；实际fine逐条验收。text零导数/等号行保留。三臂共享投影四保护块、box headroom及精确dyadic L2缩放后的48列B，不复用旧anchor梯度/Gram。

新增每context三个全局目标VJP，共24，按固定顺序F64累加/8形成三个共享梯度。质量48+目标24=72次VJP。重算48×48=2304唯一质量收缩、3×48=144目标收缩，总2448个长度827123收缩；96行完整映射。它是共同有限子空间，不是535203自由词任意优化。目标在此空间无改进应报告容量限制，不能称全类最优。N臂不私加方向/修复/迭代。

### 3.3 三次目标LP，不能继续最小化恢复t

A为保存质量线性化，d=kappa−Q(thetaF)≤0，v_j=B^TgradJ_j。各臂各一次相同标准LP：
\[
 \max_c v_j^Tc,\qquad Ac\ge d,\quad\|c\|_1\le1 .
\]
原d下c=0可行；text无strict Slater不影响非空紧多面体有最优值。一次数值infeasible不能证明原问题无解。正dyadic尺度只用于数值求解，验收回原A,d,v。

标准split变量c=c⁺−c⁻可用96个非负变量、96条质量行加1条L1行；所有零/text行仍保留来源。各臂一次HiGHS-ds、同4秒/10000 iteration/单线程上限，不因某臂提前结束给另一臂追加调用。

保存F64系数后精确核L1、Ac≥d和目标内积；原点值0，若保存proposal的v_j^Tc<0则按预定规则选零方向，不把负值当比原点更优。预定径向修复可用负Ac_i给lambda≤d_i/Ac_i；d_i=0且Ac_i<0时只能退至0。任何缩放后重验实际保存词。无返回/失败出口为原点，保存失败并完成同样三端点菜单，不追加LP。

任意有理z≥0给保存LP的上界
\[
 U_j(z)=\|v_j+A^Tz\|_\infty-z^Td,
\]
因为可行c满足v_j^Tc≤(v_j+A^Tz)^Tc−z^Td≤U_j(z)。可行值v_j^Tc给下界。该gap只认证保存线性代理，不认证硬codec NDU最优。small-matrix删项、容差和warning均保存，原单位有理门不能被其替代。

### 3.4 九端点与强mean比较

每臂lambda={1,1/2,1/4}。九checkpoint在任何新actual score前全部冻结。保护块原字copy（包括负零）；自由词按冻结F64乘加、box、F32 RNE。每候选相对原theta0完整距离重新精确核，不能把半径重置到thetaF。

rho先由thetaF的原点距离给出，并为F64形成和F32最终写入留余量。若该reserve不能给正rho，只报本提案合同无法移动，不证明原可行集无方向，不扩大1/8。

全部候选真实四输出/三律/96门重建。proxy证书不替代actual，也不额外否决真实可行endpoint。无改善保留共同seed。M按mean推荐，同时保留其完整合格家族在primary NDU上的最强竞争者。宣称N胜mean必须
\[
 L(J_N(\theta_N))>\max_{\theta\in{\cal F}_M}U(J_N(\theta)),
\]
覆盖三步长和seed。区间重叠报not-separated，不用lower排序冒称精确最大。R完整报告primary值与费用，但不替代M。

## 4. 全链导数：现有模块、组合缺口与新代理

### 4.1 已有模块不等于组合已执行

recursive_ndu_adjoint/neural_ndu_bridge已有固定GraphSpec的terminal/raw-edge伴随；旧shared_ndu_step把两张量接Torch VJP，但反馈是冻结实际值。anchored_restoration_proxy已加入六条非文字首层feedback derivative，但只输出六个质量标量，new_NDU_inverse_calls=0。旧model.soft_partition用指数终端surrogate，不是implicit递归。这些不能合并描述为已经执行了“完整feedback全局NDU训练”。[S01,S05–S09]

旧from_checkpoint默认冻结policy115；新工厂须显式开启应训练自由块，核完整16块布局。保护adapter/text意味着基础encoder和c不训练；transition、其他三head、policy须保留同一theta计算图。

### 4.2 固定图的伴随公式

局部s=F'(U)=9/8+3U²/64：
\[
 \partial_{x_i}U=\frac{p_i[1-2\alpha(x_i-\mu)]}{s},\qquad
 \partial_{w_i}U=\frac{(x_i-\mu)-\alpha[(x_i-\mu)^2-v]}{Ws}.
\]
[0,1]、alpha=1/4时前者非负。raw权重导数含归一化并满足sum w_i partial_w_i U=0。floor-mixture q不是raw softmax logits，不能漏其链式因子。[S05,S06]

全局incoming adjoint累加所有父边，故
\[
 dJ=\sum_\ell\bar\phi_\ell\,d\phi_\ell+\sum_e\bar w_e\,dw_e
\]
再经同一参数VJP。组内raw leaf mass与根group mass同时依赖theta，二者都要回传。公共别名、重复入边、共享head/flow不能复制成独立可选参数。

g的超梯度为1/8+xi_m/2，xi非负、和1、只支撑最小proxy质量集合。唯一最差模态得5/8，其他1/8；tie规则须预声明和功能验证。质量凹性不使theta、变化概率或硬Q32目标凹。[T01]

### 4.3 joint bundle的最小新增输出

build_joint_bundle从同一thetaF和一次捕获reference返回：

1. 73×4质量proxy，明确每终点共同四输出；
2. 73个terminal Q32锚、物理路径概率和公共组raw weights；
3. 固定GraphSpec、完整cohort alias成员、原F32 commitments；
4. 六条非文字可微feedback链、文字固定反馈；
5. 质量48行与三个objective seed的同一参数排列。

非文字soft样本按原codec尺度：audio=32767*raw，image/video=127.5*(raw+1)。feedback连续尺度audio=32767/32768*raw，其他=raw，均沿原十五bin均值加有效标志。anchor forward复制真实F32 feedback，含负零。[S08,S09]

对primary legacy，声明一个新的值锚定、概率连续proxy：
\[
 \widetilde q_n(\theta)=q_n^H(\theta_F)+q_n^C(\theta)-q_n^C(\theta_F).
\]
anchor恰为legacy配额概率，导数来自continuous floor-mixture。qH≥1/16使其在足够小邻域内为正且和1。它不是Hamilton导数；端点必须恢复实际整数law，负proxy质量不得clip。

质量和净终值可以采用
\[
 \widetilde q_{\ell m}=q_{\ell m}^{hard}(\theta_F)
     +q_{\ell m}^{soft}(\theta)-q_{\ell m}^{soft}(\theta_F),
\quad
 \widetilde\phi_\ell=\phi_\ell^{Q32}(\theta_F)
     +g(\widetilde q_\ell(\theta))-g(\widetilde q_\ell(\theta_F)).
\]
原phi已含一次fee；差项只含g。非dyadic质量常数的F64是proxy表示，actual仍用有理数；Q32锚本身可精确表示。固定图的实数公式在anchor等于原NDU，binary64求值残差单列，不能声称bitwise等价。

新的质量代理也要采用此处明确的同一feedback/概率图重新算48 VJP；不能一边新objective、一边复制旧legacy-cell矩阵并称同一代理。fine行的continuous导数仍显式属于近似，不能声称fine配额导数。

reference不能在theta变化后重新捕获再用于“同一目标”有限差分。已有anchored_feedback是声明的连续surrogate VJP，含F32 forward/real derivative约定，不是RNE导数；固定14功能例只验过该原语，尚未验证本新bundle。[S09]

### 4.4 public别名还必须共享tangent

不同innovation可量化为同一public bytes，而unquantized feedback导数不同。anchor forward相同不意味着tangent相同。

新接口固定每个anchor child class G的共同proxy feedback：
\[
 \widetilde o_G=o_G^{hard}
   +\sum_{n\in G}\rho_n^F[s_n(\theta)-s_n(\theta_F)],
\]
rhoF是原anchor条件prefix law，和1且之后固定。G的成员共同消费同一张量及c/action/mask，因此advance的值与tangent共享。key含action，不混合不同动作；text class导数为0。固定root类按完整cohort先统一，不能逐context定义冲突的公共节点。

此规则使连续提案的共享结构明确，仍不把它称为原硬observation kernel的精确导数。若尚未实现/验证alias tangent，bundle必须标incomplete；不能从已有六个质量VJP自动推断全局公共语义。

## 5. 四种离散性与真实验收

* Codec：strict hard cell内feedback常数；边界不能照搬普通双侧导数。anchored只给候选方向。
* Hamilton：固定floors/winners时legacy概率常数，跨cell跳变；十一剩余配额和tie逐候选精确重算。概率proxy不消除此跳变。
* Q32：阶梯函数。2^-33终端误差界不是Q32梯度证明；NDU终端Lipschitz界还要求相同图/law，不能跨分组直接套。
* Public partition：每个F32候选重建全cohort root/child类；unchanged只是诊断，不证明整条参数线同cell；changed也不暗改原科学门。

九checkpoint冻结后用原tree/codec重建payload、decode、feedback、三律和三个profile。负值、结构失败、law unavailable与区间全部保留。只有实际有理quality、参数/文字/域等决定可行性。独立receiver重新decode变化媒体，不假定与旧基准字节相等。

九个候选全部按同样菜单cold load、同八train输入重建，再按payload/actor/terminal commitments与warm比较。cold检查在最终推荐之前，且不根据warm得分缩减；故mean家族最强NDU竞争者也获得相同冷验收。重复checkpoint仍保留对应角色/菜单；cold mismatch使该候选部署一致性门失败，不能用warm分数补成成功。heldout只在推荐冻结后共同评价，不用于步长/修复/选择；原八个participant-disjoint eval已被旧任务使用，不能称新未见测试集。

## 6. 有限菜单与尚未可dispatch的预算

* 一共同thetaF、八train context、原96门/保护/原点半径，48个共同quality方向。
* 为不改原feedback最多六次backward，quality图和objective图各建一次，均使用同一thetaF、同一references；不离开anchor recapture。十六graph，共1216 head、144 policy、128 advance。该计数以当前原八个root public key逐字不同为准，准入重新核此已固定数据事实；若未来允许root合并，应另冻完整cohort图计数，不能沿本菜单偷偷逐context平均，也不把方法不适用改称原科学不可行。
* 质量48+目标24=72 VJP；每quality图至多6次，每objective图3次。新bundle另需功能验收，旧14例不外推。
* 48列B、2304 quality+144 objective收缩；三次等额LP，各一次且同time/iteration上限，不追加。
* 九新checkpoint；72 warm tree/5472 head-codec；全部九候选72 cold tree/5472 head-codec。thetaF八个已正常树完整继承，任何新forward另计。
* 新864 quality+继承seed96=960坐标；十cohort各3law×3profile。不删unavailable；递归local/inverse按固定最大组数另冻上限。
* 72份native F32 VJP为238211424B；三份F64平均objective梯度为19850952B。dtype、None结构性零、finite、保护投影分别记录；保存字节不证明autograd/Gram正确。

不能照抄恢复器180CPU/240wall声称足够：本菜单actual树更多，另有目标VJP和三LP。COMMON_PLAN仅静态计数，H request为空。ROOT须在thetaF存在、源码齐备后预冻结科学/发布CPU、wall、内存、输出caps与当前载体资格，三臂同合同。未定资源、无thetaF或缺实现时ready_for_dispatch=false，不启动占位作业。

## 7. 推理：policy rollout与显式在线NDU控制

最小匹配推理是amortized policy：四embedding→c→四初始输出→原共享分配律→最多两refine与真实codec反馈→全部四输出。固定采样源/seed、费用、checkpoint和冷加载即可核一致性。target和bank evaluator不进入推理。[S01,S02]

它不在部署时用真实target求全局NDU最大值。实际quality需要bank target；用户推理不能使用此oracle。若要给MP1提供NDU ActionValue，需要另有仅依赖允许公共状态/请求的quality/value模型或可核目标加有界rollout；校准、联合误差、信息集与资源都需验证。目前未证明此critic与827123 checkpoint已接通。

也不能inference独立逐节点argmax后仍称同一Hamilton共享policy；这是新控制律，可能不属于当前同theta可实现集合，必须新合同与真实门。三臂比较评的是相同类中不同目标训练出的policy，不以greedy oracle替代某一臂。

## 8. 与Rust、MP1、HIA的实际差异

| 组件 | 已核功能 | 不能据此等同的部分 |
|---|---|---|
| Python NeuralMedia/assessment | 四输出、max2、Q32 net、公共递归、cubic1/64 | foundation encoder与部署连接仍缺 |
| fixed9b849 MP1.choose | 外部5 ActionValue、budget、四latent消费者 | 不生成value、不跑decoder、不求当前cubic |
| fixed9b849 recursive.rs | zero-noise scalar discounted continuation/命名投影 | 不是mean−Var/4后当前cubic逆 |
| CellHead/Q24/model port | Q24 affine action/value/uncertainty及独立加载路径 | 未证加载研究16块827123或此feedback/decoder |
| Runtime paired_ndu_gate | 有限差值统计不等式 | 不是递归效用/最优控制 |
| Runtime Bellman port | sum p*((child+reward)-fee)，再动作max | 无当前variance/cubic |
| 已有HIA Q16 Core | 二点alpha1/4，F=9u/8+u³/32，floor(65536U) | 参数/分支/精度不同；旧14参考native_calls=0 |

这些是固定源码差异，不是全仓缺失证明。HIA找到正常native入口不等于本机已安装/执行；failed127与另一UNKNOWN不可互相消除。它适合先承载版本明确的局部CE/整数规则/ABI，但toy→当前递归图→张量VJP→MP1载入仍需逐层对齐。[R01,R02,H01]

## 9. 86与79的可行前沿，不改旧结论

可另建只读有限archive，保存每个完整checkpoint及(H,S,pass-count,Jimplicit,expected-fee,origin-distance)和原件。full86与half79在缺口幅度/通过数上不互相支配，保留两者有价值；不能回写旧selected、重算已执行预算或把它们称可行前沿中的已可行点。

若未来恢复使用多个anchor，须事前固定上限、每anchor等额工作、选择和原theta0总半径，不能看到NDU高就追加修复。有限Pareto archive不保证后续可行方向存在。本稿最小三臂仍从一个真正thetaF开始。

thetaF后可行家族H=S=0，效用推荐才真正按NDU/费用；“通过86或79项”不应带入可行目标臂冒充成功。旧fixed-catalog continuous box4 upper/lower不覆盖变化媒体/完整theta/新公共图，不能迁移旧gap声称本任务最优。

## 10. 实现闭合表

已有：完整共享模型/四输出tree，codec/Q32/三law/profile，有理interval evaluator，固定DAG伴随，anchored feedback原语，F32/媒体独立receiver，有限LP通道。

待实现并独立测试：joint bundle的terminal/rawweights/quality组合；alias共享tangent；legacy值锚定概率proxy；三目标VJP；目标LP而非restoration LP；九候选真实目标选择/完整mean强对照；无target泄漏的推理与可选critic接口。INTERFACE_SPEC的Protocol不冒充这些实现。

顺序固定为原件准入→候选冻结→真实输出→独立接收→报告。无thetaF、无严格改进分离、cold不一致或任何原门失败，都保留实际结果，不以代理/H/S/组件名称/未来接口把缺口写成闭合。

## 参考针

S01 model 281650ab9c84f747bf87d44b771c5837e12ae51b。
S02 tree ae8ae423f7811f6b896e9da2039fe07a426b9b0f。
S03 codecs 1e6ede5207f0a41ab642e5d551460e025e1b5f97。
S04 actual assessment 496220f29ebef58f818ae9a0331ce38c8f664295。
S05 adjoint 12d44ff17840810bf24348e1d89343cb5563cf9f。
S06 bridge 9ec11c09d1b2016801296f6d8518a77df92aaa7b。
S07 shared step bcdbd667b56a6ae5ea01c13283308801ca33bbc1。
S08 anchored quality proxy db4d5a2a4f00264b5a5f7417f05dfa40134e2832；round2锚更新b47509d1885cca302cf98d85d562e21cbb12c566。
S09 anchored feedback da83ea30476329cf4bb751005b7e6295ee08c425。
E01 独立RESULT 15ffd5caac3e08cc78a5fca72d86539a72bae335。
E02 独立RATIONAL 03e118c64fdb68a0e392672ca1f313d9f0a10325。
E03 独立STRUCTURE 16de0db489b91501bc90c01703c38a9b660d1355；ROOT接收42e44bf0795ce7676421c8d5e733faa2bffb031a。
T01 量化前fixed-p凹性/KKT 835dd910b0140bd307e30f78c38f5333e9753263（限定结论，不称当前硬目标凹）。
R01 B43主链附录88000224068844965fc78577c296f2839c7e0ddd。
R02 六项差异df6bb0cc0933b3331880ab56d45d506f21677a58，含Rust完整源针。
H01 HIA静态报告3f16fd77550a7b14f5f09f677b7ea6cfc9ecc779。
