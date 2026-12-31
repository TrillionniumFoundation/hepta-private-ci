# Q4 的无折扣、按实际参考时钟及计算单位收费目标

状态：新 profile 的数学与实现合同；source-only；当前没有新 producer、reader 或参数收益实际。旧包全部保持原字。

## 1. 方法修正的直接证据与范围

旧 gamma=4/5 的两次 fresh 前向原件已保存于本包 provenance/OLD_GAMMA08_FRESH_SUMMARY.original.json，13206 bytes，SHA256 `5ad72ddf59e790cd8b0b2f2262e0a801bdd705b4c453897e56c0afe53b793972`。根报告的实际变化为：NDU 从约 −0.4797949413550308 到 −0.4797734707066488；未折扣名义质量从 −0.65765380859375 降至 −0.6576586961746216；现金费用和风险成本同时上升。这是旧目标的有效结果，不是模型质量改善，更不是新目标的收益。

已通过的 utility-clock 有限实验另有完整根准入原件；它不自动验证本篇四坐标图。这里建立新的算子、输入、baseline、候选结果、源身份和实际。既不更改旧算子，也不把旧值、梯度、Q128 三阶证书或获选参数转贴到新目标。

本 profile 的「实际」计数专指冻结参考图的边：duration 用保存的子时钟减父时钟；compute units 用实际 pre/post resource records 和预算差。它们不是实测 CPU 秒、GPU 时间、FLOPs、模型 token 或硬件能耗。价格是明确给定的效用兑换率。把参考图校准到真实生成模型仍是单独的未闭合工作。

## 2. 保留的前向模型和新的效用身份

完整前向仍来自已冻结 `physical_model.py`，20182 bytes，SHA256 `2885a606e296a17a05374e79a583d623f19d99c79784abf48fa8ee5ee5dc97fb`。每 theta 的两请求、564 节点、814 动作、104 Flow、146 Reset、416 原子全部保留。三个 theta 分别进入请求内 origin、当前条件 joint law 和四模态 exposure；外部任务 mu=(1/2,1/2) 固定。

保留原文件生成的完整 physical graph 及其旧 gamma 元数据，另作显式的 objective projection。旧 gamma 字段只作为物理父来源的一部分，绝不用于新 value/JVP/reverse。新效用 operator 为：

`ndu.q4.Gplus.duration-compute.gamma1.fixed-mu.v1`。

固定参数为

\[
h=H=\frac14,\quad \beta=\frac12,\quad\gamma=1,\quad
P=\frac1{2000},\quad c_T=2P=\frac1{1000}.
\tag{1}
\]

compute budget 初值仍8单位，Flow次数最多2，Reset fuel最多1。输出 exposure alpha 不是计算份额：本参考图没有证明改变 alpha 就改变硬件工作量。

## 3. 时点、真实计数和只收费一次

对状态 s=(request,history,n,k,b,clock,origin,z,raw) 的实际动作：

1. Stop：资源消耗1、duration0，支付 P，效用为 g(raw)−P。
2. Reset：资源消耗1、duration0，支付 P；n、clock不变，k减1，b减1；z回同一 theta 的 origin，raw carry。效用为下一值减P，没有折扣。
3. Flow：开始时支付 P 个效用单位的 pre compute charge，实际计数为 pre_resource_units=1；已知 duration 为子 clock.elapsed 减父 clock.elapsed=H，因此时间费 c_T H=P/2 在开始时扣除。原子完成后再付 r_i P，r=(1,1,1,2)，实际 child budget 为 b−1−r_i。

随机 post charge 必须与对应 child 组成同一个净 payoff。主 Flow 为

\[
Q_F(s,a;V)=
G^+_{h,\beta}\bigl(p^a_s,(V(s_i)-r_iP)_i\bigr)-P-c_T\Delta t_s^a.
\tag{2}
\]

本图 duration 不随原子或 theta 改变，所以它是确定现金平移；若后续 duration 随原子变化，则必须把对应时间费移入该原子的净 payoff，而不能只扣名义平均 duration。

状态已支付 ledger 是

\[
C_{\rm comp,paid}=(8-b)P,\qquad
C_{\rm time,paid}=c_T\,clock.elapsed.
\tag{3}
\]

这些过去费用只用于核账和报告，不能再从未来 continuation value 中扣一次。Stop fee 只在真正停止时计入；Reset不能退还预算，也不回退时钟；终端 n=0 仍保留合法 Reset/Stop 包络，但不能新开 Flow。初始 setup_fee=0 保持不变。

compute budget b约束原动作合法性，新增时间费用没有伪装为原 compute budget 的消耗；其最大剩余费用由实际剩余 n 单独给出。因此新状态的剩余总成本容量为 bP+nHc_T。每一条新 ledger 必须同时连接 budget 差、clock 差和完整费用记录。

## 4. Bellman 与固定策略的同目标定义

记 S_s=g(raw_s)−P，Reset child 为 R(s)。完整有限状态 Bellman 为

\[
V^*(s)=\max\{S_s,\;V^*(R(s))-P\ (k>0),\;
Q_F(s,A;V^*),Q_F(s,B;V^*)\ (n>0)\}.
\tag{4}
\]

固定 own policy V^pi 在每状态只选它自己的动作，而且所有候选动作记录仍以同一张 V^pi 表的 children 评估。外部目标为

\[
J_\theta^\pi=\tfrac12V_\theta^\pi(x_0)+\tfrac12V_\theta^\pi(x_1).
\tag{5}
\]

不存在额外 initial G+，也不训练跨请求的 mu。新 optimal 表只是有向区间包围；其 first-max-lower 标签不是精确最优策略证明。若要报告一个可执行 lower，须把这个完整标签表当作独立 policy，用自己的 children 重新计算全部 own 值。

每条 Flow 使 n减1，Reset使k减1，rank=2n+k严格下降，故有限图递归给出唯一 value；这不需要 gamma<1 的无限期压缩。有限动作的数学最优策略可逐状态取 argmax；本实现的区间 hint 与此精确选择须区分。神经/共享参数的全盒全局最优不由此推出。

## 5. 新现金盒的完整归纳：不能沿用旧界

令

\[
D_{n,b}=[-1-bP-nHc_T,0].
\tag{6}
\]

质量 g在[−1,0]；每个保存状态有 b≥1，合法 Stop 可以支付 P；Flow/Reset 的每个后继都保留至少一单位可行 Stop 预算。完整 physical builder 和独立 graph reader 分别核这项条件。若允许 b=0 仍执行付费 Stop，(6)下界便可能失败。G+全域单调、现金平移且在min和max之间。按rank归纳每个动作、所有固定策略及 optimal value 都在对应 D 内。

- Stop：g−P≥−1−P≥D的下端，且≤0。
- Reset：child的 b'=b−1、n'=n，所以 child−P≥−1−bP−nHc_T；上界≤0。
- Flow：每原子的 b'=b−1−r_i、n'=n−1，故

\[
V(s_i)-r_iP\ge -1-(b-1)P-(n-1)Hc_T.
\tag{7}
\]

G+保持这个公共下界，再扣P+Hc_T，恰得(6)下端；净 children 与所有费用的非负性给上界0。这里严格使用概率约束 G+ 的常数保持、全域单调性和对角输入核：若每个净 child 都至少 L，则 G+(p,children)≥G+(p,L·1)=L。没有使用一般不成立的「风险调整值至少等于均值」或漏计累计风险。这里证明的是各合法动作映入其相应盒，不仅是 max 之后的数组。

因此全路径总成本不超过8P+2Hc_T=9P，root value下界为−1−9P。费用不能省略后再套原旧盒。

Flow的净 children 振幅可取公共上界

\[
D_F\le1+7P+Hc_T
=1+\frac7{2000}+\frac1{4000}=\frac{803}{800}.
\tag{8}
\]

这里用 b≤8、n≤2，而不是把旧2007/2000抄过来。post_units=2的原子多花P，但其child少一单位剩余预算，两项在(7)中严格抵消。时间费的新增项来自至多剩余一个 Flow，不是两个。

对均值m、S=sqrt(1+Var/h)，有

\[
\frac{q_i}{p_i}=1-\frac{\beta(v_i-m)}{S}
\ge1-\beta D_F\ge\frac{797}{1600}>0.
\tag{9}
\]

原物理 law 仍有 p_i≥23/128，因而 q_i≥18331/204800。新全参数盒仍处在 G+=G0 的严格正支持域。本结论仅对本篇固定 h、beta、全部所列费用/步数/预算成立；若改价格、时长、horizon、beta，必须重做域证明。

有向区间值只与已证明 D 做非空交集；这是包围收紧，不是人为 clip 修改目标。交集空立即拒绝。

## 6. 无折扣的前向–后向随机递推

对固定可预测历史策略，前向过程由实际四原子 law 推进 z/raw、n/b/clock；Reset 走保存的同 theta origin，零时间但严格减少fuel。设 Flow 的净值 X_i=Y(s_i)−r_iP，m=E_pX，风险额

\[
\mathcal R=h\beta\bigl(\sqrt{1+\operatorname{Var}_p(X)/h}-1\bigr).
\]

本正支持域内的后向递推是

\[
Y(s)=E_pX-P-c_T\Delta t-\mathcal R.
\tag{10}
\]

令实际原子上的 martingale difference 为 Delta M=X_i−m，则同一等式可写成

\[
Y(s_i)-Y(s)=P+c_T\Delta t+r_iP+\mathcal R+\Delta M,
\qquad E[\Delta M\mid s,a]=0.
\tag{11}
\]

Reset为Y(s)=Y(R(s))−P；Stop为Y=g−P。每笔费用在这三种时点恰出现一次。它是本有限模型的离散 forward–backward stochastic recursion；不是已经证明的 Brownian FBSDE、跳跃BSDE comparison、连续时间控制极限或真实生成器校准。

特别地，参考模型每步固定幅度更新没有随h缩放成扩散。把 gamma设1只消除该目标的折扣；不会自动补出一个连续时间生成元。

## 7. 纯等待不再获得折扣奖励

### 7.1 终端效用原点的平移等变性

固定生成图、条件 law、动作合法集合、策略、时钟、费用和参数化；只把所有 Stop 的终端 quality 同时改为 g+c，其中 c 是不依赖状态、动作和参数的常数。按 rank 归纳：Stop 值加 c；Reset 的 child 加 c 后仍只扣原 P；Flow 的所有净 child 同时加 c，G+ 的现金平移恒等式给 Flow 值加 c。取 max 也保留同一 c。因此所有固定策略以及精确 Bellman 值均满足 V[g+c]=V[g]+c，固定 mu 和为1给 J[g+c]=J[g]+c。任意两个候选的差值不依赖这个共同终端原点。

这是效用原点平移，绝不是改变 encoder origin/z 或用它重新生成条件 law。若费用、合法动作、参数或 law 随 g 的原点变化，假设即不成立。数值包的固定现金盒只针对原 g∈[−1,0]；平移后的理论盒必须同时加 c，不能仍用旧盒裁剪。

### 7.2 同 law 耦合下的空转费用比较

设两棵有限树有保持 Stop/Reset/Flow、child 对应和同一条件概率的耦合，末端效用相同。第二棵树在每条对应边只增加非负费用，且耦合后策略仍合法。按 rank 归纳，child 弱小、费用弱大，G+ 单调性使第二个固定策略值弱小。对可对应的策略集合取 supremum 仍成立。若等待消耗剩余时长或预算，必须先核后续策略仍可行；少掉的可行动作不能被悄悄恢复。

严格性须说明到达与支持条件：当前节点增加确定费用 ε>0，则现金平移给该节点至少 ε 的严格损失；若所有对应原子额外费用至少 ε，同样成立。费用仅在某个分支严格增加，不能无条件推出 root 严格差（该分支可能不可达，或一般 G+ 的最优 q 在该分支为0）。本 profile 的已证明盒内 q_i≥(797/1600)p_i>0；对同策略的正概率可达分支，可沿盒内值线段积分 q，再沿其有限正概率祖先链传播，得到严格 root 损失。外部 mu 也须在该请求上为正。这里不以名义 p 的可达性代替未证明的风险支持。

### 7.3 固定有限 no-op 诊断

考虑完全确定的终值S、没有质量/信息改善、等待后同一S，duration H，pre/post compute各1单位。新 profile 的精确 gain为

\[
G^+(S-P)-P-c_TH-S=-2P-c_TH=-\frac1{800}<0.
\tag{12}
\]

此式对S负、零或正都相同。仅compute时为−2P，仅time时为−c_TH，两种都零时等于0。若保留gamma<1，same-cost诊断则为

\[
(\gamma-1)S-P-c_TH-\gamma P,
\tag{13}
\]

可能因S<0而转正。这是不同 operator 的诊断，不能叫旧 source 的新 actual。主图没有凭空增加可交易的 noop 动作；这些是独立有限算术检查。若等待还改变可用动作、获得信息或改变终值，其收益须在完整新模型中评估，不能用(12)把真实控制价值抹去。

## 8. 全梯度保留什么、改变什么

固定本图的h/beta/价格/duration/外部mu与固定history policy。原物理 primitive 的 dp、dquality、dz、dalpha 都是同一history下对共享theta的总导数，只消费一次，不能再沿physical parent重复回传。

正支持风险对 value 与 law 的导数分别为

\[
q_i=p_i[1-\beta(v_i-m)/S],\qquad
\psi_i=v_i-\frac{\beta(v_i-m)^2}{2S}.
\tag{14}
\]

law项在sum dp=0上可用centered psi；不能拿q替代psi。Flow的总微分为

\[
dY=-dc_{\rm pre}-c_Td\Delta t-(\Delta t)dc_T
+\sum_iq_i(dY_i-dc_{{\rm post},i})+\sum_i\psi_i\,dp_i.
\tag{15}
\]

本profile的直接价格/time/compute计数微分为零，但期望费用并不一定对theta恒定：theta改变law和后续停时概率，仍会改变名义平均compute和duration。新报告必须给出这些费用的名义方向，不能把「direct fee cotangent为0」误写成「总费用不变」。

原始矩JVP独立计算 dm、dsecond、dvariance，再用dG=dm−beta dvariance/(2S)。另一条 reverse 以omega乘q沿所选continuation传播，以omega乘centered psi累计dp；Reset系数1，mu初始各1/2。这里原来gamma=4/5的全部flow系数必须变成1；旧梯度原字、旧Q128 oracle及旧FD余项证书都不能作为本目标证书。

全盒严格正支持保证固定policy的这些公式无阈值切换。optimal/max表只给包围，不对并列max冒作普通梯度；有限参数候选比较也不声称全参数非凸全局优化。

## 9. 名义质量、现金、duration与风险的分解

对一张完整 own policy，按名义p递推累计未折扣Q、compute费C、time费T，以及所有local risk premium的名义累计R。每状态严格满足

\[
V^\pi=Q^\pi-C^\pi-T^\pi-R^\pi.
\tag{16}
\]

Stop给 Q=g、C=P、T=R=0；Reset在child的C上加P；Flow在C上加P和名义post fee，在T上加c_TDelta t，在R上加m−G+及名义child R。全部期望采用p，不采用risk q。初始再用固定mu线性汇总。

保存完整每节点账本与每个候选的四项差值。只有名义Q严格变好才能报告该参考质量提高；NDU严格提高本身仅是本目标改善，仍可能体现风险/费用取舍。原gamma=.8不利原件始终保留。

## 10. 新的13点和完整有限候选门

新 FIXED_INPUTS 将旧13个theta坐标/顺序逐字作为参数集合保留，但其 operator/价格/费用时点/输出身份均为新定义。每点重新build完整图，不从旧端点复用值。新基点始终(0,0,0)，不是把旧目标已选theta当成已获新目标资格。

每点保存全own表、三方向moment JVP与reverse、完整费用/质量/风险账。基点另保存完整optimal enclosure、其maxlower hint对应的完整own重算，以及beta0同policy对照。正beta主目标和beta0对照分别标识。

十二候选逐一用新 value 区间比较：只有 candidate.lower>baseline.upper 才eligible。选择最大gain.lower，精确同值时按原登记顺序。不存在eligible则HOLD。不得用梯度符号或旧参数收益替代新值门。候选和参数before/after全部保存；新独立reader完整通过并由根作新 actual admission 后才可以提交参考状态。

所有名义质量、compute、duration、风险变化同时报告。此有限选择只证明本次登记候选的严格改进，不证明神经模型全局最优或所有可能控制策略已训练完成。

## 11. 新残差常数与停止界

gamma=1时不能沿用旧86/25。每条路径至多n次Flow、k次Reset和一次Stop；G+全域Linf非扩张、Reset系数1。因此包含terminal行在内的统一Bellman残差epsilon给

\[
|V-\widetilde V|(s)\le(n+k+1)\epsilon\le4\epsilon.
\tag{17}
\]

证明按n+k归纳：某行误差不超过epsilon加一个下一层最大误差，Reset和Flow各减少n+k至少1。若Stop精确且只统计非Stop残差，可用n+k。完整optimal/own与合法动作必须分别接自己的children；不能只在selected reachable子图检查后宣称全图上界。

## 12. 最小可执行方案与未闭合项

复用原字：physical_model、G+ active-prefix producer、独立平方/支持reader、通用有理区间和独立原物理图验算。新写：objective charges/完整value、moment与reverse的gamma1/新域接线、独立value/方向/账本reader、13点总producer/whole-reader、完整负例和新的本地normal。载体复用已审绝对关闭机制，但新任务/源/预算/actual；不再新增云调度层。

固定主计算为13次graph、16张全value表、26份方向表。主value endpoint数3328，其中beta0的208个不造根；正beta端点3120，加13个moment/reverse对共312根，总3432根。候选比较和noop诊断不新造根。最终源码必须逐字段核这些计数；硬帽不是运行完成保证。

完整正例/负例均不能在本地作者阶段执行来挑输入。reader必须0根、0producer/builder导入。价格校准、真实多模态decoder、可训练硬接口、真实算力份额及新连续时间极限仍未闭合；新结果不能越过这些边界。

全图枚举、求根、反向和检查器本身的离线 CPU 消耗另由 runtime 记录，绝不等于单条部署策略按本图单位付出的 compute 费用。按边的参考费用模型与离线研究资源账是两本不同且均保留的账。
