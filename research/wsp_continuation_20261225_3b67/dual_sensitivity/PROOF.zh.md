# 保存对偶所揭示的预算、目标与信息边界

状态：来源固定的事后数学推导及一次纯Fraction资格协议。没有新增LP、world、PMF、模型、策略或部署；原目标/预算/权重均未修改。文中显示小数来自已保存record，仅便于阅读；新阈值须以资格程序产生的完整有理数为准。

## 1. 区分三种障碍

1. 表示/实现限制：具体159 head或当前state是否能表达一个已给定控制策略。
2. 预算矛盾：即使允许所有同信息历史策略，某个风险分支也不存在满足预算的策略。
3. 共同目标冲突：有合法且预算安全的策略改善primary，却损害secondary；扩大网络或放宽某些预算不能消除指定目标的冲突。

已保存证书给出具体区分。U11中心证书六个预算乘子全部精确为0，而两gain权重为omega0≈.7649145054021415、omega1≈.23508549459785852，和严格为1。其近零上界不依赖这六个预算；在固定eta1/eta1分支，即使移除六个预算，证书仍成立。

low Farkas的两个gain和四个tail-cut乘子均为0。六预算中仅risk0≈.5448621233114288、mean1≈.355589989822184、risk1≈.023913179973502518非零。它证明该分支的预算冲突，单独改变J中的价格不能消除同一预算冲突。

high上界的预算乘子只有risk0≈.20466674261932827非零；gain权重仅secondary为1，并使用primary严格尾与secondary弱尾行。不能把low的原因复制到high。

## 2. 有效对偶给出有限改变量的必要条件

考虑原x>=0、tau自由的矩阵Aeq v=b、Aub v<=d。保存的权重y自由、w>=0已精确核验C=Aeq^T y+Aub^T w，并只用原质量行修复。现在只把预算右端改成d+E delta，delta>=0，矩阵系数、T、K、fee、call及目标不变。原权重仍合法，所有列不变，组合右端恰为B+w^T E delta。这是有限改变量的有效不等式，不要求最优基稳定或数值微分。

六坐标顺序为(delta_mean0,delta_risk0,delta_calls0,delta_mean1,delta_risk1,delta_calls1)。delta_mean是允许均值下限降低的量；其余是允许上限增加的量。因此三种预算右端都增加相应delta。

### 2.1 low分支

令DF=−BF>0，BF≈−.03159140971177836。任何新可行点必须满足

a delta_risk0+b delta_mean1+c delta_risk1 >= DF，

其中(a,b,c)为三个精确乘子。违反时原Farkas组合仍严格负。各单轴必要放松分别为DF/a、DF/b、DF/c；零权重坐标单独放宽任意量，也不能消除该分支的这张证书。等号只使这张反证不再严格，不证明可行或正gain。

### 2.2 high分支

令UH≈−.022840112330540095，h为保存risk0乘子。原分支内总有tau<=UH+h delta_risk0。达到给定t的必要条件是delta_risk0>=(t−UH)/h；要使上界严格大于0须delta_risk0>−UH/h。其他五预算坐标不改变这张上界。

### 2.3 center分支与加权权衡

U11的六预算权重为0，因此同分支内的tau<=U保持不变，U约1.655913901558302e−14。更强地，去掉gain行的tau书写后，原列非负证明给出

omega0 DeltaJ0+omega1 DeltaJ1 <= U。

两omega是对偶分离超平面的权重，不是从数据学得的law先验。若要求primary增益至少t，则secondary增益至多(U−omega0 t)/omega1；当右端负时，必须允许相应secondary损失。此结论同样不依赖六预算。


## 3. 从分支条件走向全域条件时，哪些覆盖可以继承

原完整276点筛选仅在原primary预算及原J不变时把正增益候选约束到primary eta=1。不能把更改预算或目标后的策略直接塞回旧筛选。特别是185–191七点原来使用受约束的精确修复对偶，并非无约束Bellman上界。资格程序绑定原screen/source，仅摘取已有端点和来源；不新增扫描。

由此可给两项有限范围的全域必要条件，均要求目标t>U，且所有未列明合同保持原样：

- 仅降低secondary均值下限delta_mean1：primary筛选不变，secondary风险上限不变，原192点覆盖不变。center仍<=U，high仍<0。因此必须进入low分支且delta_mean1>=DF/b。
- 仅提高secondary风险上限delta_risk1：设原下一支撑原子eta_next为ordinal192，gap=eta_next−原真实cap。只要delta_risk1<gap，原192点仍覆盖。若还小于DF/c，low仍矛盾，center/high也无目标t>U。因此delta_risk1<min(gap,DF/c)时目标不可能。跨过此阈值只表示这份排除不足，不表示有解。
- 原调用上限是7，固定horizon的策略最多进行7次逻辑调用。仅提高该上限不增加策略类。增加horizon、改变call计数或费用属于另一个问题。

所有cap使用保存的真实有理数，不用十进制21/20替换。0<t<=U仍是旧近零证书未排除的正区间；不可把本节写成精确零收益定理。

## 4. 原coin策略给出“改变目标”的充分见证和严格价格边界

固定已资格的K=427465620、q=K/2^32、原续行、两law PMF和三预算。根基线为SUBMIT_0，不是动作0的STOP。令各law相对自己的SUBMIT_0有

g_l=Delta mean_l−(1/4)Delta CVaR_l−(1/100)Delta calls_l。

原保存记录有g0>0、g1<0，且两law三预算均通过。资格只读取这些已保存指标、精确分数和eta1分段身份，不重新生成policy/PMF/VaR。

将风险价从1/4降低s>=0、调用价从1/100降低r>=0，保持物理风险预算和策略不变，则新目标相对其重新计价基线的增益恰为

g'_l=g_l+s Delta CVaR_l+r Delta calls_l。

两law的CVaR及calls增量都正；g0已正。因此这个固定策略的严格共同改进等价于

s Delta CVaR_1+r Delta calls_1>−g1。

边界等号是secondary零增益，不是严格改进。单价变更的必要量在该固定策略/指定价格族内仅有infimum；不声称所有策略上的全局最小修改。预声明的两项新目标是(风险价1/4,调用价7/1000)和(风险价1/5,调用价1/100)，全部保留并以原分数复核。原目标仍原样记录失败；不将新目标的正增益写成原NDU改善。

另可计算使w*g0+(1−w)*g1=0的w。它是两个law的J的加权和边界；不是混合PMF的CVaR，也不是估计或选择环境先验。CVaR对分布混合的行为不能以“分别安全”代替重新核验。

## 5. 明确外生上下文的必要信息量：修正后的三分支证明

### 5.1 假设与参考策略

增加episode开始前的信号S。在law l下S的分布为nu_l，给定law后S独立于原环境的潜变量及随机驱动。共同策略可使用S、同一canonical history和独立内部随机种子。原T必须仍是给定完整canonical history后的条件转移核，原K必须仍是给定完整history及终端动作后的条件收益核；不能由聚合经验表自动推出这两个条件。

记delta=TV(nu_0,nu_1)，约定TV为事件概率差的上确界，范围[0,1]。构造参考策略：两law都令S~nu_0，其他控制及环境规则完全相同。它属于此前已覆盖的共同历史策略类。law0全轨迹分布不变；law1全轨迹分布与实际新信号策略的TV至多delta。后一句由对信号的同一个law1轨迹概率核的TV收缩得到，也可由信号最大耦合后复用相同环境/策略随机性证明。

给定任一有界轨迹函数f，有|E_actual f−E_ref f|<=osc(f)*delta。终端损失在[Lmin,Lmax]，Lmin=−1，Lmax是原完整支撑ordinal275；逻辑调用数在[1,7]。令R=Lmax−Lmin、N=6，得到mean变化<=R delta、calls变化<=N delta。

对于H_eta(P)=eta+20 E_P[(L−eta)_+]，在eta属于损失区间时其振幅最多20R，故

|CVaR(P_actual)−CVaR(P_ref)|<=20R delta。

证明：两CVaR都是该有界eta区间上H的最小值，两个最小值之差不超过同一eta下函数差的上确界。这里使用的delta是明确新信号的TV，绝不是旧五个缺陷残差D；432条rho加权残差为0不表示转移核相等。

### 5.2 被纠正的推导及正确分支选择

曾考虑按参考策略的最优secondary eta套原192点覆盖。该步骤不成立：参考风险可能增大，最优eta可能越过原cap。另一种遗漏是按实际eta选分支却沿用参考策略原tail RHS；参考尾质量同样可能改变。

正确做法是按“实际新信号策略”的最优secondary eta分类。实际策略仍满足原三预算，因此可选最优eta属于原192支撑。law0完全不变；若共同目标t>U>=0，其primary正增益仍触发原276筛选，所以primary eta=1。实际secondary的三个分支为：

- low：184原子，eta∈I_-=[−1,2116691824864133/4503599627370496]；
- center：eta=1；
- high：7原子，eta∈I_+=[580063632005319885/576460752303423488,75660473739824333/72057594037927936]。

这只引用旧覆盖证明；不声称参考策略的最优eta也在其中。

### 5.3 区间风险下界与逐行RHS传递

设实际最优eta∈I=[a,b]。原interval builder的系数为每个终端条件分布上的

c_{v,a_action}(I)=min_{z∈I}[z+20 E((L−z)_+ | v,a_action,law1)]。

所有终端动作总质量为1，包含eta常数一次；非终端系数0。参考策略的C_I是这些系数的占用加权和，始终满足

C_I(ref)<=H_eta(ref)
          <=CVaR(actual)+B_I delta，

其中
B_I=20[(Lmax−a)_+−(Lmin−a)_+]。

第一个不等式是逐终端最小值不大于同一个实际eta取值；第二个是固定eta的TV差界，再在eta∈[a,b]取最坏端点a。它不需要参考策略的CVaR最优eta落在I内。

令参考区间收益替代量为mean_ref−C_I(ref)/4−calls_ref/100。使用同一轨迹上的合成评分

f_eta(L,n)=−L−5(L−eta)_+−n/100，

常数−eta/4在分布差中消去。其振幅在I内最多

W_I=R+5[(Lmax−a)_+−(Lmin−a)_+]+N/100。

所以实际J−参考区间替代J<=W_I delta。这里使用合成评分的范围，不把mean、risk、calls三个最大差当作可同时独立达到；比通用R+5R+N/100更紧。

实际VaR的严格/弱尾条件为P_actual(L>eta)<=1/20及P_actual(L>=eta)>=1/20。因此参考策略满足

P_ref(L>b)<=1/20+delta，
−P_ref(L>=a)<=−1/20+delta。

第二条的符号不能反转；两个RHS都增加delta。原原子等号分别属于weak尾和不属于strict尾，不改loss表或浮点数。

对原两law外放松矩阵，所有flow、15个z、y=rho*x−g*z>=0、非负性及mass<=8保持原样。primary一切行不变。secondary受影响的右端如下：

| 原行 | 放松的RHS增量 |
| --- | --- |
| −mean1 <= −mean_floor1 | R*delta |
| C_I1 <= risk_cap1 | B_I*delta |
| calls1 <= calls_cap1 | N*delta |
| tau−mean1+C_I1/4+calls1/100 <= −baseline_J1 | W_I*delta |
| secondary strict尾 | delta |
| secondary weak尾的负形式 | delta |

center用固定eta=1及W_C，原U11无新增tail行。actual共同增益至少t时，把参考矩阵的自由变量tau设为t，正好满足上表放松；因此可直接复用旧精确对偶的列资格。

### 5.4 三张必要证书和全域TV下界

low的gain及四个tail乘子均为0，只有secondary均值和风险行受到影响，得到

0<=−DF+[bR+cB_-]delta，
delta>=delta_F=DF/(bR+cB_-)。

center六预算乘子都0、secondary gain权重为omega1，得到

t<=U+omega1 W_C delta，
delta>=delta_C(t)=(t−U)/(omega1 W_C)。

high的唯一非零预算乘子为primary risk，law0不变；secondary gain乘子为1。必须保留两条secondary尾RHS的贡献：

t<=UH+[W_++w_high,secondary_strict+w_high,secondary_weak]delta。

保存值中strict乘子精确0，weak乘子约18.38024052566622；不能漏掉该项。primary strict尾乘子约17.750021536436，但primary分布不变，所以不乘delta。于是

delta_H(t)=(t−UH)/(W_++w_high,secondary_strict+w_high,secondary_weak)。

三个分支覆盖所有actual候选，故对任何t>U，必要条件为

delta>=min(delta_F,delta_C(t),delta_H(t))。

资格预声明唯一显示目标t为已保存原native coin的primary增益g0；该策略原secondary增益为负，所以它只是目标大小的固定来源，不是新信号策略或共同正收益见证。此下界不构造信号，不估计现实TV，不声称充分性或全局最小所需信息量。

## 6. 记忆扩张与新增信息的区别

在旧共同canonical history合同下，额外神经元、recurrent memory、内部law-invariant随机性均已在历史策略上界范围内。由已有观测计算的额外特征不增加信息，不能绕过同一预算/目标的全域上界。旧159实现某个策略的限制与这个容量上界是不同层次。

还有一个纯控制表示命题：对原untightened控制流约束的任一精确可行(x,z)，可在tick6以前用x的归一占用构造共同Markov策略。对每个坏入边对应终端节点v，记t为该坏边的primary占用、d_v=sum_a x_va。加入一个记录“最后一条入边是否为该坏边”的bit：

- bad类别用z_va/t；
- good类别用(x_va−z_va)/(d_v−t)；
- 零质量类别任意合法动作。

原约束sum_a z_va=t、0<=z_va<=x_va保证分布合法。五个坏边各进入不同terminal v，且P0=P1=1。secondary bad质量为rho_parent*t，good质量为rho_v*(d_v−t)，于是动作占用恰为rho_v*x_va−(rho_v−rho_parent)*z_va。故这个bit足以实现该控制流投影，不要求把两law分别Markov化。bit由同一canonical history计算，不是law oracle。

若某个指定流点的bad和good两类均正且条件动作分布不同，单纯当前节点的Markov动作无法实现该特定流分解；二类区分足够。该陈述不是所有最优策略的全局最小状态维数，不给159权重或native实现。interval的C_I风险下界仍可能松弛；一个控制流可实现不等于其interval LP风险/收益评价精确。当前不构造或执行新策略。

即使获得完美law标签（但无额外潜在结果信息），共同目标仍受各law单独最优值的较小者限制。primary原单law上界P依然有效；secondary单law严格正增益见证尚未建立，不能预言law标签一定能达到共同改善。

## 7. 来源、算术与本次资格范围

保存的low、高interval对偶已由独立stdlib审计逐列重算8814列并通过66输入前后pin。新的SOURCE只解码这些已保存有理数、引用根审计、原276筛选、原coin指标/分段和原source pins；不再求解、重建矩阵或重复PMF。来源提取使用Python原JSON数值，不经过JavaScript Number。新分数保存完整十六进制分子分母、规范二进制hash、向外Q64两个十进制字符串与仅展示小数。

预算四单轴比例、两个价格边界、三固定目标×两law、三context分支全部预声明。所有输入、source和protocol须before/after一致才形成完成结论；任何失败保留中间已算条目但总calculation置空。CPU10/15秒、AS256MiB、alarm20秒；没有隐藏扩大配额或自动重跑。此处所谓“最小修改”均有明确的限定：分支证书给必要下界，固定coin价格族给严格边界，context给必要信息量；没有求出新全局最优策略。
