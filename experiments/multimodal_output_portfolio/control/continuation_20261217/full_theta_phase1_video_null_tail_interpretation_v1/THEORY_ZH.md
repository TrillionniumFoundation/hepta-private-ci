# R4 video-null family：可达性、整数质量界与结果定位

本稿只解释已经冻结的 full_theta_phase1_video_null_tail_v1。没有生成系数、方向或新候选，没有运行模型、VJP、LP、codec、RREF或新数值诊断，也不改R4菜单。R3数据只是已经冷验/ROOT接收的事实，不预判R4结果。源码及证据完整针见 SOURCES.json；这里的[S1]等指其中条目。

## 1. 必须同时修复的三个缺口

提议起点full93 acac6818…未被采用；它只提供本轮forward/VJP和signed b。过滤参照仍是ROOT保留quarter 129e5fc1…，总半径中心仍为677ddee8…。full93的全部三个未过门位置均是context2/video；其原阈值共同为

κ = 364460199049 / 409101926400。

原endpoint直接保存的正缺口如下，未用近似小数代替验收。[D1]

|law|κ−Q(full93)，精确正数|
|---|---|
|continuous_q|3771935293236116272674158467472325977 / 392344685209536615263602737590731983028224000|
|fine64_q|653487789553160084144894527991733629183 / 67973716712552520458360628781826236262173900800|
|legacy_hamilton16|12949 / 409101926400|

原96质量使用各模态的精确codec质量；Q32用于另一条joint净收益/NDU与域检查，不能先把SSE质量舍入到Q32后比较κ。[S6]

因此“已有93门”没有消除三law共同可达性问题。另21个video行与72个非video行也不能从新验收中删除。原96 κ、原θ0范数、域/文本/保护及quarter filter完全不变；只有同一个λ通过所有条件才有共同可行候选，不能为三个law各挑不同λ。

## 2. 比通用全图界更窄的实际因果范围

[S2]只修改head3的48个row，其他14整块以及未选head3词全部原字copy。[S3]的h0只依赖不变adapter和同输入；首次refine的private view由h0与固定innovation生成；advance只消费该次首次payload的feedback。所有文本head始终读固定encoder memory，而不是可变h1。[S4]

在同输入、相同实际算子/运行语义、确定性执行和完整参数copy条件下，每个context可得到以下精确程序依赖结论：

|对象|应保持的部分|可能因video首次feedback变化而改变的部分|
|---|---|---|
|九个actor/state节点|root节点0、六个非video-first child节点1…6|video-first child节点7、8|
|19个text payload|全部19个|无|
|19个image payload|initial、两次image-first、六个非video-first分支的12个second-image，共15个|两个video-first分支的4个second-image|
|19个audio payload|同上15个|两个video-first分支的4个second-audio|
|19个video payload的输入view|initial、两次video-first、六个非video-first分支的12个second-video，共15个|两个video-first分支的4个second-video|

所以57个非video payload中，有49个处在此不变因果范围，另8个需要看video-first反馈。此结论不把浮点库的确定性当作未经验证的跨平台定理；它给出源码已限定条件下的排查规则：若节点0…6或这49个payload发生变化，应首先检查参数copy、输入/算子身份、捕获索引或执行语义，不能径直用“null方向效果不好”解释。

null矩阵X对应每context的两个video-first private views，即payload58/67。initial video是payload3，不在X中；second-video在各分支的first_index+7/+8，其中65/66和74/75的输入可能受video反馈影响。不能误称本family只改最后一次video：initial video也可能变化，而它在许多没有video refine的路径上仍是最终video。[S4,S5]

如果两个video-first的实际feedback RNE32向量都保持，且上述复制/执行条件成立，则节点7、8也保持。实际报告仍检查全部九节点和全部三law，不用该纸面依赖跳过计算。

## 3. 48个系数不能独立修复任意叶值

先在固定实际view、实数仿射层中考虑精确z∈ker X。第j个所选output row的变化形式是β_j c_j z；其在任意view y_p上的preactivation变化为

Δu_{p,j} = λ c_j β_j (y_p·z)。

同一row在所有context和payload中的变化共享一个系数c_j及固定view模式y_p·z。48row给48个标量自由度，并不提供19×8×48个独立样本修正。如果所有相关后继view属于rowspace(X)，这一精确null子空间的对应理想变化为零；即使某view不属于，也可能恰与本次唯一canonical z正交。

R4只固定一个canonical null射线，不搜索整个nullspace。对不同context、不同law的video质量，同一c_j可能产生相反作用。行得分采用两种c2/video梯度的最大绝对值；这是固定选择规则，不证明两种梯度同号、不证明fine64过门，更不证明其余21个video行不会回退。

实际represented B_j还包含z→F64与dyadic缩放的下溢/舍入，X B_j残差已经保存，不能在机器层把所有列都当精确β_j z。实际参数delta又经过组成、F64加法、clamp和F32 RNE。后文的质量上界与故障定位必须使用它们对应的实际条件。

在真正固定所有view与physical mass、实际非选中样本也不变的受限情形，令g_{k,law}(c,λ)为全部19个video payload中被选48样本的精确整数收益加权和。原96质量条件等价于全部24个video不等式

g_{k,law}(c,λ) ≥ κ_{k,video}−Q_{k,law,video}(full93)，

因为72个非video质量继承full93。右侧只有c2的三行是正缺口，其余21行保留真实负slack，不另加逐行质量不回退或逐payload改善要求。域、文本、范数、公开结构有效性、quarter filter与cold仍另外检查。

这给出本family精确的受限可达性条件，却没有实际求解它：所有g由同一个48维c经共享17词、真实F32与整数codec共同产生。冻结协议只求出一个c并考察其三个λ；即使三点全失败，也没有遍历整个L1系数域。相反，若某个冻结端点满足这些整数不等式及上述实际机制/原门，才有该端点的充分结论。

## 4. 精确整数质量门及一个具体的legacy预算

视频codec使用四帧32×32 RGB，总12288个整数样本。实际F32 head先转Python float，再按源码计算F64的127.5(v+1)、ties-even round和[0,255] clamp；AVI是无损的固定布局变换。质量恰为

q_p = 1 − SSE_p / B，  B=12288×255²=799027200，

SSE_p=Σ_r(z_{p,r}−y_r)²。[S1]这里的整数样本是decoded RGB语义顺序，不能直接把AVI的BGR/倒行文件偏移当sample index。

给定某样本旧残差r=z0−y、整数变化δ=znew−z0，精确改进为

B Δq = −2rδ − δ²。

例如向目标迈一步δ=−sign(r)，r≠0时收益为2|r|−1个SSE单位；离开目标则可能损失。仅看soft梯度为正、F32参数发生变化或head SHA变化，都不说明这个整数收益为正。

legacy每条物理叶mass是整数/1024：[S6]的根STOP为64k、一次refine后STOP为2kℓ、二次refine为kℓ，全部叶count和1024。若law质量可用，其video期望质量位于1/(1024B)的有理格上。full93的legacy c2缺口正好是12949/(512B)，因此消除它需要至少25898个“以1024为权重分母的SSE改进单位”。这是由已保存精确缺口和源码分母直接推出的必要离散门，不是某个样本或某个方向已能提供25898。

若物理叶mass固定，定义每个video payload的占用权重
ω_{law,p}=Σ_{leaf最终使用p} p_law(leaf)，Σ_pω=1。
令K_p=1024ω_legacy,p，则legacy所需条件为

Σ_p K_p Σ_r[−2 r_{p,r}δ_{p,r}−δ_{p,r}²] ≥ 25898。

如law变化，旧K不能继续放进该式；须使用新旧完整期望质量或显式媒体/路由分解。一般legacy新旧期望仍在同一格上，但其“改进单位”已经包含权重重分配，不能全归因媒体改善。

continuous的分母来自实际F32权重精确正规化；fine64是每节点2^64分母，两次refine及两次chance后的共同叶分母至多2^130。三law不共享一个简单的单像素收益门。legacy达到上述整数必要门也不能替代其他两law的精确比较。

## 5. 48-row的质量容量上界：只作有条件的排除证据

设S是本轮实际选中的48个sample row。假设某候选的所有实际private view、目标、完整物理叶mass与full93相同，且非选中output row的原参数及实际运算保持。此时每个video payload只有S中的整数样本可变。

对每个p,r∈S，若有经证明包含实际输出的整数可达集合I_{p,r}⊆{0,…,255}，则

U_p = (1/B) Σ_{r∈S}[(z0_{p,r}−y_r)² − min_{z∈I_{p,r}}(z−y_r)²]

是该payload质量改进的上界。没有更细的机器可达界时，可合法取I={0,…,255}，得到U_p=Σ_selected旧残差²/B。于是各law的必要条件为

Σ_p ω_{law,p} U_p ≥ κ−Q_law(full93)。

若任一个law的左侧严格小于其正缺口，则在这些固定view/固定mass/支持条件下，本family不能补齐该行。这个结论仍不排除允许feedback或law变化的原非线性问题。

更强区间的来源必须清楚。只把实数linear/tanh值套入区间，不足以约束真实F32 kernel与后续F64量化。若用连续prequantization区间，需正确处理半整数ties/parity和开闭端点；保守外包允许变松。I∩整数为空表示该矩形分支无可行输出，不能把min错误设成0。

U是把不同payload/sample视为独立可达的矩形外松弛。即便每个U都足够，也不能推出共享17词、一个c_j、总L1和原θ0球共同可实现。只有在该独立矩形上才能说“最大值正好为U”；对实际共享模型只说“≤U”。本稿没有计算R4未知selected rows的U。

同一已指定c、同一λ下，若I_{p,r}(c,λ)已经严格包住实际整数输出，改用每个集合内最大的残差平方可得质量改进下界L_p。以这些L_p加权后全部24行都超过真实signed缺口，并且固定view/mass及原其它门也已成立，就得到充分的共同质量条件。这个充分条件要求一个共同c与λ；它不能由各坐标分别存在有利整数样本推出。当前没有经证明的这些机器输出集合，因此本稿不填L_p通过。

## 6. 路由误差可以局限到两个video-first节点

在第2节的不变范围成立、各law可用且原五动作菜单固定时，root law及六个非video-first child law均保持。记q0,video为根选择video的概率，r=q0,video/2；仅两个video-first child的五动作law v_7、v_8可能改变。二次refine的±chance均分不增加TV，所以完整73叶law满足精确分解

TV(pnew,pold) = r[TV(v7new,v7old)+TV(v8new,v8old)]。

对任一模态的旧叶质量，令R_n为第n个video-first分支九叶上的max−min，则路由项

P = Σ_leaf (pnew−pold) qold

满足更局部的有效界

|P| ≤ r[R_7 TV(v7new,v7old)+R_8 TV(v8new,v8old)]。

它适用于三个实际law各自的精确概率，不把Hamilton当光滑函数；概率需要从实际F32词和原规则重建。这个界比全图range×TV更具体，但仍不说明P的符号。

若实际first反馈、state、actor、合法菜单均相同，两个TV都为零，P=0；质量差就完全来自媒体。首次payload字节可以变化而feedback RNE32相同，此时physical law仍可不变，但literal public key/分区仍可能变化。递归NDU公共条件结构与无条件模态质量不是同一个结论，必须继续实际域/分区验收。

反之，只冻结policy权重不令P=0：它仍通过变化的h1产生不同raw weights、fine64/Hamilton配额。R4没有仿射cell保护门，因此发生cell exit不能单凭这点叫实现错误；要先看是否位于上述两个可能变化节点及真实quality。

## 7. formal null与F32/feedback差异的可核定位

对一个首次video view x（17维含bias），所选row j的真实represented列为b_j，exact residual r_j=x·b_j。令c_j为保存的F64系数，令δw_j^(λ)为候选F32词减full93 F32词的精确dyadic差。定义

e_j^(λ)=δw_j^(λ)−λ c_j b_j。

则有不依赖浮点实现的精确恒等式

x·δw_j^(λ)=λ c_j r_j + x·e_j^(λ)。

右边第一项定位represented null/缩放误差；第二项囊括组成、F64加法、clamp和最终参数F32写入的误差。它可以只从已保存的X、B、c和完整checkpoint计算，不需要新VJP、LP、codec或前向。小的r_j不能保证第二项也小，更不能保证后续整数codec不跳。

若另外保存了原/新实际F32 linear preactivation u0、uλ，在同一x下定义ε0=u0−w0·x、ελ=uλ−wλ·x，则还有

uλ−u0=λ c_j r_j+x·e_j^(λ)+(ελ−ε0)。

这是把真实linear舍入分离出来的恒等式。当前正常actual TREE并不保存所有新preactivation或完整head词；invariance仅保存head SHA、完整payload、feedback与state/policy。因此不能从当前数据把最后一项数值归因、不能说所有不变性失败都是最后F32 cast，也不能用math.tanh替代Torch实际F32 tanh后宣称已定位kernel。

下一级证据应逐层读：

1. exact Xz、Xz64、XB及下溢：已有basis报告；
2. actual参数写入支持、原字copy及δw：已有checkpoint/cold参数门；
3. actual head SHA：仅完整head摘要一致性，不冒充新head逐词读回；
4. 原始payload bytes与精确质量：已有完整实际archive；
5. 首次feedback F64及显式RNE32词：已有invariance；
6. state/actor/三law物理mass与public partition：已有实际节点/assessment。

“payload不同、feedback相同”是机制层可能的成功，并非不一致；“feedback不同、state相同”也可能是flow对该变化不敏感或舍入到同词。只能沿已记录层定位最早观察到的差异，不能越过未记录的中间层作唯一因果断言。

## 8. 原冻结菜单的结果判读

|R4出口|可以得出的结论|不能得出的结论|
|---|---|---|
|准入、时间、位数、33-shift或文件帽失败|本有限程序未完整执行；按真实失败位置保留|原问题不可行、方向必坏|
|不足48个对称box row|当前固定支持选择规则不可完成|所有head方向或原θ0球无解|
|全部target score为0|保存的两个一阶媒体目标沿该canonical ray无评分信号|硬codec没有有益离散跃迁|
|LP没有数值候选或exact t仍正|当前有限模型/solver给不出零elastic证明|原非线性共同可行点不存在|
|LP exact过门，但checkpoint或所有相关codec不变|线性改善没有兑现为这些实际离散输出|扩大同方向步长一定有效|
|null residual小，但首feedback或两个child改变|实际不变性条件未兑现；按第7节分层核|仅凭residual即可断言kernel错误|
|49个应不变非video或节点0…6改变|至少一个复制、身份、索引或确定性执行前提须复查|把变化当作普通tail tradeoff即可|
|完整不变性通过但video仍未全部过κ|固定输入/固定路由的媒体修复不足；可读容量和实际整数收益|这个48-row矩形上界通过就证明存在共享解|
|某λ仍partial且quarter filter通过|可进入完整cold/ROOT接收，仍是partial|可称θF或启动共同θF三臂|
|较高pass数但quarter filter失败|按原规则拒绝，保留完整数据|用计数覆盖固定H/S排序|
|全部96及其他原门通过但cold不完整/不等|共同点尚未被完整接收|仅producer正常退出足够采用|
|同一λ全部原门、完整cold及ROOT接收通过|该共同参数点满足此次原训练门，可按既定规则标θF|全局最优、heldout/generalization或Rust/HIA对齐|

即使某点不满足算法不变性条件，只要原科学门和quarter filter成立，仍不能暗加否决；机制解释与原问题接受保持分离。

## 9. 哪些后继分析会真正增加信息

第一优先是当前已保存数据，不增加任何R4动作。若R4完整结果到达：

- 用完整checkpoint和basis计算第7节参数级恒等式。固定48row×16view×3λ×17项，主要直接dot共39168项。若独立重算XB的13056项、λc的144项、三份参数误差的2448项、参数delta与误差两组各39168项dot及名义投影2304项，合计96288个显式有理乘项，可另立100000项上限；该数字不包含GCD/规范化或完整字节身份成本。这是尚未执行的工作上界，不是本稿已验算结果。
- 若actual状态/law不变，才针对本次真实selected48row计算第5节容量。全部八context的19个video payload共8×19×48=7296个selected样本；目标需8×48=384个语义RGB样本。读取须来自完整已核archive/目标，必要时另立ROOT独占byte-only解析合同，不能在本稿偷偷decode或把全payload SSE当所选row的SSE。
- 如果capacity严格不足，则“同一48row、固定状态/路由”这个受限模式被排除；下一方法需要改变被排除的具体限制，而不是盲目多跑相同LP。
- 如果capacity足够而实际没有整数收益，关注共享view的冲突、当前同一ray、参数写入与量化门距离；只满足矩形外松弛不构成扩大菜单的依据。
- 如果P非零，先利用两个video-first节点的局部TV界与实际M/P分解区分媒体变化和路由重分配；不能把全部坏结果归因Hamilton。
- 只有参数级证据不足以解释实际head/feedback差异时，才需要考虑未来已计费forward内保存缺失的preactivation词。当前冻结R4不追加捕获、不重放旧作业；任何将来接口改动需单独合同。

本稿的新增信息是有限因果范围、精确legacy整数收益门、受限支持容量条件及可从既有文件计算的误差分解。它没有证明R4会成功，也没有把局部子空间的任何负结果外推到原96共同可行性问题。
