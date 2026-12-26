# 联合轨迹与两步 PEN 递归 NDU 控制
版本1.1；数学与接口交付。没有执行候选、模型、训练、HIA、H、宿主命令或 ref 更新；没有读取 UJI 样本、标签、预测或质量。现有 HEADS、拆分、α、16条回退规则、fixed48与待执行UJI200均不改。并行作者已冻结的两步方案为[S1]；本稿给出其可证明范围及一般递归后继的必要条件。

## 1. 识别问题与现有 teacher 的准确边界

**各stop的边际输出/准确率不足以确定联合终端效用，也不足以确定观察后重选动作的continuation Q。** 一般非线性递归评价还需要内部信息揭示顺序或完整段算子，不能只存endpoint/duration/总费用。

原PEN teacher比边际汇总丰富：[S2]对同一完整输入分别启动stop4/6/8三个新session，核相同common4 words，然后各付一次Emit。[S3]按global digit/pair/stop联结保存。因此，在固定确定性模型/数值profile、准确索引、相同前缀及可分离child条件下，可重建冻结样本上的联合终端表。它不授予Emitted→Ready恢复权限，也不识别未记录的随机故障或completion时延law。

须分三种结论：
1. 固定有限样本的完整同源行可计算一个冻结policy的逐样本联合终端损失，无需输出独立性。
2. 未观察任务的条件价值需要条件样本设计/模型假设、coverage与误差界，fit表和ridge residual本身不足。
3. 真正执行必须从真实Ready session出发，保留全部预算/paid/failure/clock及新计算费用；离线联结不是原生路径验证。

## 2. 最小真实控制图与精确状态

先付两个begin和两路各四个point，到真实Ready的44，paid_mask=0，未提前计算任何decoder。每个宏动作是同一child连续两次原Refine，逐次核view，首错停止。

| 当前决策状态 | 左 | 右 | 不可借用的路径 |
|---|---|---|---|
| 44 | 64 | 46 | 不可免费预算未选支 |
| 64 | 84 | 66_LR | 48不可达 |
| 46 | 66_RL | 48 | 84不可达 |
| 84/66/48 | Emit(0)→若需head0→Emit(1)→若需head1 | 无第三次分配；每步首错停 | 已Emit的child不可重开 |

成功路径均为2begin/12point/2原paidEmit。64与46是不同stage；66_LR/RL不能仅凭计数相等就合并完整state。学习提前Emit不在此目录。

[S1]已固定hybrid decoder：stop4/6保留原paid head后追加冻结PNPSH001新头，stop8用原paid F32。84/48各有1新F64 head，66有2个。feature仍F32(sum/8)+last，不改sum/k。新critic feature224维=32个已知原坐标+两路96个已计算F32状态词，不是旧192维common4。

令h为合法可观察计算历史；状态必须分为权威D与可学习z：

| 字段 | 必须精确 | 可学习范围 |
|---|---|---|
| task/model/decoder/numeric/catalogue | 全身份、外部效用与单位 | 不允许换目标冒充改善 |
| input/encoder context | 完整绑定、已知信息时序 | 付费feature投影；充分性需另证 |
| cursor/mode/stage | 两路point、Ready/Emitted/Failed、active_cell | 不压缩权限 |
| neural state | 原私有voltage/filtered/sum/last、decay/spikes/events | critic可投影，不能覆盖真实state |
| resource | 15维limit/used/remaining/held；额外head/critic/IO账 | 未来核可估计，当前账不可预测替代 |
| paid/completion | paid_mask、output/attempted words、produced/delivered区别 | 内容可投影，存在性/身份精确 |
| timing/history | deadline、paused local clock、LR/RL、未决调用 | 未来时延law需单独识别 |
| risk capital | 每原根权重顶点/每输出承诺 | predictor不能自动当上界 |
| belief | 必要隐藏任务/目标/累计量的条件law | 有明确表示/更新误差才可压缩 |

全部原坐标请求初始已知；[S4][S5]是确定性计算，不存在已实现的内部Brownian。可测性不禁止程序免费计算未来，因此admissible program还须限定Refine/feature/critic/decoder/查表及费用，不能仅靠filtration表述。

更精确地，若数值epoch固定、H_k=F_k(x)确定且初始信息已含完整x，则σ(x,H_k)=σ(x)，所以P(Y|x,H_k)=P(Y|x)。计算出的hidden state并未增加关于标签的统计信息；它改变的是已完成计算、可用读出和有限程序的实现成本。只有明确另有随机返回/时延/输入揭示时才需相应新belief更新。不能把依赖中间feature的有效有限计算策略，说成已经获得新的外生观测或Bayes信息。

原view不是restore API。Emit不推进神经point，但会改变mode、费用及attempted logits；可投影其神经words供离线训练，不能伪造Ready receipt。全局portfolio账也不能直接与单child teacher账比较。

## 3. 四个精确有限反例
这些是解析输入/结论，未生成随机样本、未调用候选。COUNTEREXAMPLES.json给完整有理表。

### 3.1 相同两输出边际，不同联合moment
错误e_L,e_R∈{0,1}，r=1−(e_L+e_R)/2，a=exp(−η/2)，η>0。
law C：P(00)=P(11)=1/2；law A：P(01)=P(10)=1/2。
两law的q_L=q_R=1/2，但
\[
 M_C=(1+a^2)/2,\quad M_A=a,\quad M_C-M_A=(1-a)^2/2>0. \tag{J1}
\]
有理示例a=1/2给5/8与1/2；它不是η=5的实际指数，也没有新exp计算。
一般二元错误有
\[
 M=a^2+a(1-a)(q_L+q_R)+(1-a)^2p_{11},\quad
 \max(0,q_L+q_R-1)\le p_{11}\le\min(q_L,q_R).            \tag{J2}
\]
固定η下，一致的M/q_L/q_R可恢复该特定终端2×2表；独立clip分数不保证一致。恢复此表仍不恢复中间观察、时延、failure或一般多模态joint law。

### 3.2 每个固定动作的联合终端表相同，条件最优动作相反
付费动作后可见O∈{0,1}均匀，再选L/R；两个输出correctness均等于b。
world P：b_L=O、b_R=1−O；world Q：b_L=1−O、b_R=O。
两world的O边际和每个固定L/R的联合终端表均相同。policy在O=1选L、O=0选R，则P中r≡1，Q中r≡0；moment分别a²与1，O=1的最优suffix也相反。缺失的是O与动作返回/assessment的条件联合关系，不是更多优化步骤。

### 3.3 相同terminal/duration/总费用，不同内部揭示顺序
令X∈{0,1}均匀，固定有限y-only flow
\[
 \phi(y)=(y+y^2)/2=y+f(y),\quad f(y)=(y^2-y)/2,\quad y\in[0,1].
\]
它保序、Lip≤3/2且盒不变。Early图先揭示X再flow，Late图先flow再揭示X；均有一个同费用flow及一个同费用reveal、同terminal X，但
\[
 V_{\rm early}=E\phi(X)=1/2,\qquad
 V_{\rm late}=\phi(EX)=3/8.                              \tag{J3}
\]
这是两个明确有限递归图，不是PEN新增随机机制或连续NDU解析解。内部filtration不能从endpoint joint law补造。

### 3.4 原根权重族不允许逐节点换最坏law
四个等权根样本，A={1,2}、B={3,4}，损失d=(1,0,1,0)，
\(U_\epsilon=\{(1-\epsilon)U_4+\epsilon\nu:\nu\in\Delta_4\}\)，0<ε<1。
原根最坏损失为(1+ε)/2。若根用均匀law给A/B各1/2，A内用偏重样本1的条件law，B内用偏重样本3的另一个条件law，得到
\[
 {1+3\epsilon\over2+2\epsilon}>{1+\epsilon\over2},
 \quad\text{差}={\epsilon(1-\epsilon)\over2(1+\epsilon)}. \tag{J4}
\]
ε=1/512时为515/1026、513/1024，差511/525312。拼接出的分布不在原U中；局部worst-case Bellman已改变问题。

## 4. 最小联合记录与识别定理

### 4.1 需要的条件核，不要求全部反事实联合分布
对每个合法可达h,a，需完整联合row
\[
 K_{h,a}(o,h',\delta t,\delta w,\mathrm{status},
         \mathrm{paid/output},\mathrm{internal\ marks}). \tag{J5}
\]
同一atom绑定所有字段，不能把output/duration/failure/费用的边际任意相乘。h'由真实可见o及权威执行state构成；仅在隐藏标签上不同的atoms必须共享同一可观察child及资本，不能让atom ID变成额外观察。terminal G、逐输出assessment和完整B/microstep driver也须固定。

不必观察所有互斥动作的反事实joint law。对单一policy的递归值，覆盖合法history-action的条件联合核与顺序连接即足够。只有声明pathwise paired identity、共同seed、anchor/fallback等耦合性质时，才需附加相应coupling合同。同一条实际执行路径内的跨输出/跨时耦合则不能省略。

从行为策略轨迹估计K，还需条件可交换性/无未控制混杂、action coverage及明确采样设计；任意自适应轨迹不自动满足固定独立条件抽样。离线标签仅用于固定assessment/fit，不进入actor或样本ID查表旁路。

**识别定理。** 有限可观察history tree上，两模型有相同terminal、完整B、联合K、合法菜单及信息/费用合同，则任意相同合法history policy的递归值、风险与failure/费用分布相同。
**证明。** 终端相同。逆拓扑归纳：policy在相同可见history选同action；相同B作用于相同child值，风险/分布以相同K组合。逐层至根。不使用输出独立性或B的线性性；pasting按可观察child，不按隐藏atom。J1–J3说明若删掉不同必需部分结论会失败。□

### 4.2 原teacher可连接的具体范围
[S2][S3][S6]的行键是phase/global_digit/input，pair=i对应digits2i/2i+1，stop顺序4/6/8。A=pair[0,256)训练已冻HEADS；B=pair[256,512)拟合新suffix/root。B首对为global512/513，即teacher_06零基32/33行。risk_training_head_outputs的局部digit0不能当global0；后继必须显式保存slice起点。

final_view保存96神经词、进度/mode/费用，但它是post-Emit。offline projection保留此来源类型，只取允许神经words，不构造假Ready receipt。若固定确定性模型下相同prefix、无跨child数值副作用且真实continuation/顺序资格覆盖所需域，可按同pair联结44/64/46及终端的神经words和同一decoder输出。现有有限live资格不能自动扩为全部输入的故障/时延或数值保证。

这种联结识别冻结有限样本的数值部分，仍需真实程序提供full15账、LR/RL时序、故障、deadline和新增head/critic费用。没有观测的failure law不设0。对“只存边际”的反例不能倒称原teacher也只存了边际；真正应拒绝的是丢掉pair/trajectory key后的汇总，或把联结后的表误当可执行session/总体条件law。

## 5. 固定law上的一般递归控制

用有限可观察history DAG逆拓扑递推；若用层t+1公式则必须相邻rank，实际耗时与rank分开，不重复旧跳级缺口。动作/风险分配目录有限，值盒I_h固定。每个完整action：
\[
 B_{h,\mu}^a:\prod_{h'} I_{h'}\to I_h,\quad
 x\le y\Rightarrow B(x)\le B(y),\quad
 |B(x)-B(y)|\le L_{h,a}\|x-y\|_\infty,\quad L_{h,a}\ge0. \tag{J6}
\]
真实/model/critic与插值均在盒内；success/failure/deadline互斥完备。

可计算的有限y-only profile为
\[
 B^a(v)=\sum_i p_i\{J_i(v_{h_i})+
                  \tau_i f_i(J_i(v_{h_i}))\}.           \tag{J7}
\]
成功支用J；failure/deadline改为其固定assessment。若J保序且Lip≤L_J，f绝对斜率≤L_f、负斜率≥−L_f^-，τ_i≥0且τ_iL_f^-≤1，则差分给比较性，L≤L_J(1+τ_max L_f)；仍需逐域核盒不变。J7是指定stencil，不是任意连续BSDE的闭式；段内有信息时要展开microsteps或证明完整B的等价/缺陷。

原NF y-only定义及z/jump扩展范围由[S7]保留；新增共享噪声、reset或正时长head不能从teacher边际推得。

### 5.1 同一root law的逐输出风险资本
固定参考ρ(I)>0；原根不确定性为U=conv{μ^ν}，只改同一根I的权重，条件环境机制固定。对j=L,R：
\[
 W_\nu(I)=\mu^\nu(I)/\rho(I),\quad
 Z_{\nu j}=W_\nu(I)\{e_j^\pi-b_j(I)\}.                    \tag{J8}
\]
b_j是冻结comparator的条件风险；PEN确定性表可用同pair错误。baseline近似/随机时需其真实条件评价或误差，不能换成另一行。

在augmented state(h,C)保留资本C^{νj}。动作同时指定每个可观察child的c_{h'}^{νj}，同一个p^ρ要求
\[
 \sum_i p^\rho_{h,a,i}c_{h_i}^{\nu j}\le C^{\nu j}.       \tag{J9}
\]
隐藏不可区分atoms的资本相同。终端C≥Eρ[Z|h]，或明确增设无控制assessment层后C≥Z。若初始C0依公开输入变化，另要求Eρ C0≤0；不能偷换为逐输入C0≤0或把root NDU写成平均conditional CE。

**风险定理。** 若所有结构可能分支都满足真实资源许可，terminal及J9成立，则每个μ∈U的两风险门成立。
**证明。** 终端上界成立。child续行条件风险≤c，则同一K下tower给当前风险≤Σpc≤C；逆拓扑至根得Eρ Zνj≤Eρ C0νj≤0。用J8还原Eμν(e_j−b_j)，对固定policy该期望对根权重线性，顶点推广到整个凸包。无逐节点换μ。□

估计q与TV(p^ρ,q)≤β时，充分门为
\[
 \sum_i q_i c_i+\operatorname{span}(c)\beta\le C,\quad
 c_i\ge\widehat R_i+\zeta_i.                              \tag{J10}
\]
因Σ(p−q)=0，减去c区间中点有|Σ(p−q)c|≤span(c)TV。q=0但结构可能的分支也需资本/资源。未知ζ不设0，ordinary风险预测不是置信上界。这里期望的传播常数是1，不是NDU的L。

### 5.2 Bellman与合法pasting
固定目标μ0。A(h,C)为已经通过真实执行预留及全部J9/J10的action/child-capital目录。要求按实际可见child拼接合法续行后，仍满足调用、可读feature和计算预算。定义
\[
 V_{\mu_0}(h,C)=\max_{(a,c)\in A(h,C)}
 B_{h,\mu_0}^a(V_{\mu_0}(h_i,c_{h_i})).                  \tag{J11}
\]
终端为固定G；空菜单为不可行，不填一个值0的假成功输出。

**证明。** 终端无控制。任一合法父policy先选(a,c)，各child值≤child最优；B比较性给≤右式。有限目录存在最大action，按实际可见分支拼接child最优策略，pasting假设给合法父policy达到右式。逆拓扑成立。风险由上节独立证明，Lipschitz不替代比较性。□

原根平均约束通常不闭于任意局部拼接，资本不能省。实数资本需另证紧性/选择；本最小接口采用有限精确有理资本目录，仅声称相对目录结果。固定ridge参数类也不自动闭于nodewise pasting，J11不是三次ridge的全局最优证明。ridge候选只据合法lift/固定policy评价和第7节门接受。

### 5.3 非矩形root稳健目标
若目标max_π inf_{μ∈U}V_μ^π，必须共享同一π。精确参考可保存整组可达函数：
\[
 {\cal V}(h,C)=\{\mu\mapsto B_{h,\mu}^{a}(v_i(\mu)):
 (a,c)\in A(h,C),\ v_i\in{\cal V}(h_i,c_{h_i})\}.          \tag{J12}
\]
一个组合对所有μ用同一action/child policy，只在根选inf值最大的成员。逆拓扑枚举恰得有限目录所有policy的值函数；无限U上的inf仍需已证求解/包络，不能只检顶点。硬风险期望线性不意味着一般递归value对μ有相同性质。

最小PEN实现可以在固定训练law上拟合一候选，再走原same-μ entropic/risk门；它不声称求解J12。

## 6. Terminal-moment critic何时是continuation
仅在合同固定同一η>0、只用终端R、没有未纳入的段driver/费用/J、且条件law一致时，
\[
 V^\pi(h)=-\eta^{-1}\log M^\pi(h),\quad
 M^\pi(h)=E_\mu[e^{-\eta R^\pi}\mid h],\quad
 M^\pi(h)=\sum_i p_i M^\pi(h_i).                           \tag{J13}
\]
这是tower；同一风险资本目录内max V等价min M。随机化必须作为真实lottery节点按同一条件law评价，不能平均局部CE。

[S1]先冻结suffix64/46，再对B的同row构造
\[
 T_{44,L}(i)=(m_{a_{64}(x_{64,i})}(i),e_L(i),e_R(i)),\quad
 T_{44,R}(i)=(m_{a_{46}(x_{46,i})}(i),e_L(i),e_R(i)).       \tag{J14}
\]
此处每组三元目标的错误必须与其对应选中action同行。它用真实冻结decoder/label终端表，不是相加两CE。固定suffix下，直接terminal m回归目标与J13的tower相容。B复用于suffix/root存在选择依赖，训练residual不因此成为独立或uniform bound。

一般递归B不满足J13：root目标是B^L_44(v_64)、B^R_44(v_46)，包括段内driver/J/时序/failure。只回填suffix最后terminal m不够，J3即反例。非平移不变driver的cost不能随意写V−cost；必须保持原效用单位及正确递归cost/J或资源状态。

[S1]六个clip scores只是提案，不保证同一个joint law、simplex或风险上界。本稿不给这份冻结源码追加未实现的一般NDU语义。

## 7. 可计算的有误差单步改进

固定同一任务、同一μ和同一合法菜单；π与σ先过真实资源/风险资本门。所有真实/model/critic及线段在共同不变盒内，uniform operator门：
\[
 |B_{h}^a(v)-\widehat B_h^a(v)|\le d_{h,a}.               \tag{J15}
\]
若使用z=E(h)，J15左侧的真实B(v)表示B(v∘E)；同一编码child必须取同一critic值，exact protected state不可混并。d分为已证representation、joint-kernel/driver、算术区间等来源；fit MSE不当这个界。J7在结构/时长/权限匹配时可用[S7]：
\[
 d\le d_{\rm rep}+(1+\tau_{\max}L_f)\epsilon_J+
 \tau_{\max}\epsilon_f+
 \operatorname{span}(\widehat\psi)\beta+\epsilon_{\rm term}. \tag{J16}
\]
同一terminal差只放inline ε_term或child e之一。任意内部filtration/duration/权限变化不由此简式覆盖。

### 7.1 Incumbent residual评价
给critic u与真实数学residual上界
\(\rho_h^\pi\ge|u_h-\widehat B_h^{\pi_h}(u_{child})|\)。
终端e_h≥|u_h−G_h|，定义
\[
 E_h^\pi=e_h\quad(\text{terminal}),\qquad
 E_h^\pi=\rho_h^\pi+d_{h,\pi_h}
       +L_{h,\pi_h}\max_{\text{structural child}}E_i^\pi. \tag{J17}
\]
则|u_h−V_h^π|≤E_h^π。
证明：终端成立；加减\(\widehat B^\pi(u)\)、\(B^\pi(u)\)，三差分别用ρ、d、L乘child误差，再逆拓扑归纳。q=0的可能child不能略掉。□

完整可行菜单interval [l_a,r_a]包住数学\(\widehat B^a(u)\)时，实际actor gap
\[
 g_h^A=\max_a\widehat B_h^a(u)-\widehat B_h^{\sigma_h}(u)
 \le\overline\alpha_h:=\max_a r_a-l_{\sigma_h}.
\]
若用最优Bellman residualρ代替直接policy residual，selected residual≤ρ+overlineα；二者择一记账，不重复加入同一个gap。

### 7.2 换动作并保留π tail
对已合法且π tail在相应child资本下仍可执行的动作σ，令
\[
 \ell_h=l_{\sigma_h}-u_h-d_{h,\sigma_h}
             -L_{h,\sigma_h}\max_i E_i^\pi-E_h^\pi.       \tag{J18}
\]
则\(B_h^{\sigma_h}(V^\pi_{child})-V_h^\pi\ge\ell_h\)。
证明：用Lip把V_child^π换u，用d把真实backup换model下端，再用V_h^π≤u_h+E_h^π；三项正好为J18。□

只改这一节点且保留同一合法tail时，ℓ_h>0给该状态改善。但64不可拿不可达48作tail；局部strict不自动是根strict，前级B可能常量或该支根概率0。

多节点改动时，g_terminal=0，定义
\[
 g_h=\ell_h-L_{h,\sigma_h}\max_i(-g_i)_+.                 \tag{J19}
\]
则V_h^σ−V_h^π≥g_h。证明将差拆为J18局部advantage及
\(B^\sigma(V^\sigma)-B^\sigma(V^\pi)\)；取逐坐标min(V^σ,V^π)，它仍在盒内，比较性和Lip给后项≥−L max_i(−g_i)_+。逆拓扑成立。所有ℓ≥0保证不下降；根strict须g_root>0或另证正传播。

已证导数界0≤m_i≤∂_iB^σ≤M_i时可用
\[
 g_h=\ell_h+\sum_i\{m_i\max(g_i,0) + M_i\min(g_i,0)\}.     \tag{J20}
\]
沿真实值线段积分；正差用m，负差用M。负项明确是带符号的min(g_i,0)，不是非负的max(−g_i,0)。重复child的逐atom式为保守下界，不声称tight；要紧界应先汇总同child。端点和线段均须在导数盒内。

另一个无需局部strict传播的接受法是分别评价两policy：
\[
 u_{\rm new,root}-u_{\rm old,root}
             -E_{\rm new,root}-E_{\rm old,root}>0.       \tag{J21}
\]
root输入揭示operator也应计入；除非确为线性期望，不能平均conditional CE。

### 7.3 同μ与风险的分开接受
一般递归的所有μ改善，需要J15–J21对完整U统一或有已证μ包络，不仅顶点。terminal-entropic特例中固定policy的ΔM(μ)=Eμ(mσ−mπ)线性，才可按同一逐样本差和认证exp区间检查有限顶点。两输出error门各自检查；M改善不蕴含二者改善。

若R∈[0,1]、η=5、所有μ的ΔM≤U<0，则
\[
 CE_\sigma(\mu)-CE_\pi(\mu)\ge -U/5>0.                    \tag{J22}
\]
证明Mπ≤1，d=Mπ−Mσ≥−U，且0≤d/Mπ<1；
\(\frac15[-\log(1-d/Mπ)]\ge d/(5Mπ)\ge d/5\)。
该导出无需新增exp/log调用；数学moments为正、原exp区间和same-μ前件仍需真实绑定。uniform root CE与此worst-same-μ下界是不同字段。

## 8. 接入已冻结PEN训练的最小算法

[S1]的HEADS永久来自A，B=[256,512)拟合，λ=1、截距不罚；不改冻结设置。

1. 准入同源teacher，按global索引形成raw[B,2,16]、states[B,2,3,96]、old_classes[B,2,3]。只训练API可见B labels；当前本数学任务不打开实际数据。
2. stop4/6用HEADS、stop8用原F32，形成每row三菜单的联合错误/moment。F64 target_words只定义训练数值；最终数学门用已绑定exp外包，不混同。
3. 分别fit64的(84,66)与fit46的(66,48)，write/fsync/full-readback后冻结；offline为root targets算两个suffix，在线只算实际到达的一支，账分别记。
4. 同row以冻结suffix选中终端三元目标拟合44，冻结bundle再cal-only选择comparator与同μgate。一般递归后继必须把这一terminal回填换成完整B backup。
5. 只有ridge residual时报告empirical proposal。要给J17/J21则补全部比较状态/完整可行菜单/共同盒的d、ρ、α与独立风险ζ。现B表不能直接称固定独立条件采样。
6. 推理从真实view取得exact protected state与224feature，付费当前stage，核选中action/资本/preflight后执行原Refine两次，逐次保存失败prefix。终端逐side执行Emit(0)→若stop4/6则head0→Emit(1)→若stop4/6则head1，stop8直接使用该side原paid F32结果；每步及其观察首错即停，不得读未选支feature或未来logits。
实际native顺序依据dynamic_pair.rs（blob506f85469dd160bd9886aa96598d0aaf8106aec3）346–350行的逐side循环及260–282行的paid读出。若head0失败，Emit(1)尚未发生：成功的side0原paid状态和新增head失败前缀保留，不能补发Emit(1)或按两次Emit收费。以head0已进入而失败的路径为例，原paid_mask为1，原readout_fma/feature_divisions仅为480/24；先做两次Emit的另一程序可已为3及960/48。因此成功数值/成功总工作相同不证明两种调度的失败、时长和费用joint law相同。

7. 候选输出和账先冻结再按原数据角色做label assessment。任一未完成/超时/late error不能删行、重试或补成fixed48成功。一般概率模型须预先有失败assessment；当前实际实验保持“未完成即不接受”的既有规则。

同一B训练后评价有限empirical table可以是确定的离线算术，但不是总体保证。完整输入在初始已知也不允许label lookup；有限DP可达的任意history表不一定能在当前ridge类和执行预算中实现。因此保持“参考目录最优”与“具体冻结候选改善”两个结论。

## 9. 资源、失败及终局范围
原成功15维上限为
\[
 (24,2,288,576,576,288,288,288,288,960,48,288,288,12,1152),
\]
即2BEGIN+12POINT+2EMIT。hit分支导致部分实际账不同。input/state复制、224feature、两stage预测、1或2新head、加载/哈希/持久化/Owner及真实时延另计。new_reward_exp=0不表示原模型exp免费。

Mode B只在共同预定绝对操作/时间/内存/IO帽内比较质量，不能由同12point声称Mode A完整成本不高于baseline。物理价未知保持未知。fixed48 matched head是强baseline；动态新增收益应对同decoder、同完整预算内合法静态比较，而不是只胜旧不匹配head。

失败保存已debit与未决held；settle前/后的不同错误不能统一退款。produced与durable delivery分开。failure/deadline若进入效用，是joint law一部分；不以成功条件化替代无条件任务。随机时长一般递归界还需同一个完整正运输Γ，不能将不同Γ的sup相加。

本稿已证明：在完整共同条件算子、same law、exact protected state、同可行目录与给定误差门下，联合识别、逐输出风险和递归改进下界可检查。
尚不能由teacher/三次ridge推出：全输入encoder充分性、条件iid、未知故障/时延模型、风险置信上界、一般连续NDU求解、完整物理成本优势、全模态或神经全局最优。没有根据未来UJI结果选择阈值或候选。

## 10. 固定来源及读取范围
[S1] 动态两步INDEX a66856cf89bf62abad44a0abd582b9ffa712b2be；合同106760a8b903b149ced23cce5abed8c47d4b3a26；331行核心1b0eb6ff65297982399f4208f3c212cf58c91c4a。本任务全读合同/核心，不是实际执行或完整outer审计。
[S2] teacher/policy bec768fe6e5a72b8d1e4a72e1af6ad9e4a489484，232行；与早期2cfab013…只有两处Result<(), String>标注，数值语义相同。
[S3] v4 artifact interface de424700818ed3f6b9b6f92460f1660b8db350aa；用于schema/行序，不当当前runtime路径授权。
[S4] hcsn_pen_portfolio.rs ac26a4f90343f55a19e6464cd8050efc78c16121，254行。
[S5] hcsn_pen_point.rs b421c3b84f95dacabecfe573ca8bff83eb82b56d，318行。
[S6] pen_stop_saved.py976f06e895f1c72ef0c393eba28d6e83ebea25ca全读；pen_stop_readout.py17510ca6f2fbea0499da40fd286ee8f97a16bfb0限feature/冻结head/target接口核对。
[S7] ENCODER_RECURSIVE_ERROR_ZH_v5.md9510d42c23872e3f8f0ec90f284d1c3da4eb8700与contract49b074ea25880c4071479cf8b595d62cdbf178b6全读，沿用原有限理论/连续稿来源范围；不新声称重读原论文。
[S8] reconciliation消费合同67fe8d3668517dbfbff6e413868ce4dab372a89c；物流准入不改变原science H1与QUALITY=false。本任务不重读大型actual、不继承未见质量证据。

完整bytes/SHA和源范围在SOURCE_BINDINGS.json。本包没有科学运行结果。
