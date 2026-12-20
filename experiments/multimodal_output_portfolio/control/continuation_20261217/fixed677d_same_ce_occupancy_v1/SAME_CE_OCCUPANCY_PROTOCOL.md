# 固定677d解码器：同一CE的公共历史占用流松弛

本稿冻结数学问题和saved-data→LP映射。没有运行优化器、exp/log、模型、codec、actor、H或CI，没有新权重或接受门。实际完成的计算只有原字身份、完整公共历史、已保存有理quality/count、矩阵和既有baseline可行性的核验。

## 1. 固定域与证据

生成器、encoder/adapter、flows、四个heads、codec、text-initial-memory路由、创新机会核、H2、费用和八个训练context全部固定。唯一被放松的是公共历史上的五动作分配。原神经子类仅允许编辑共享policy_w/policy_b的115个F32参数，其余827,008参数词固定。

- 当前checkpoint SHA：677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8；functional identity：c836a1be573d0fca8623ee02feaba025ad17cb27e0d7ecae7c19ef24e26cfca1。
- 原32底线仍来自95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2 / 6d982f3218a6da6edd5dc5d185b3fd4f2d3aa05f74a6b5d64e25d139dca6c664，不重设为677d均值。
- data commit fe66932432d7967e2e50e3b19487f3f2a215a502；failed59 XZ blob1191f64743433f3c27a01f26b62807007ca1ab3a内train_candidate/tree_00..07.json及完整bundles。
- 模型281650ab9c84f747bf87d44b771c5837e12ae51b；路由ae8ae423f7811f6b896e9da2039fe07a426b9b0f；codec1e6ede5207f0a41ab642e5d551460e025e1b5f97；interval e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40。
- RUN2c6a10f668aa9651c99b8be9667a0b1a09df686c中的quality_floors，与recovery quality_measures blob781de3db4ea14e23226ce5e933656cdaec16e2c9的fixed_floors全值同。
- 当前strict input8b2609eb5a586fafda07e3a815b60faf3ea3606c（48,597 B），原interval ea858d5db9ee87d40e69c72cdadef427bd39c784（1,400 B）。

并行F32实验若COMMIT另一head2_b，就产生另一生成器问题。本LP不随其结果换checkpoint；旧decoder上界不能减新decoder的CE报告gap。新生成器需另冻结同目录或另证模型误差。

## 2. SAME CE的线性exp-cost

context为c=0,…,7，各先验1/8，每个有73规范叶。固定整数r(c,l)=reward_q32_raw，Q=2^32；给定context的叶概率为p(c,l)。目标严格是

\[
J_Q(p)=-\log C(p),\qquad C(p)=\frac18\sum_{c,l}p_{cl}\exp(-r_{cl}/Q). \tag{1}
\]

这与原strict_batch的eta=1、continuation=0、八context混合法则相同；不是exp(-mean reward)，也不是八个CE的平均。冻结共同中心

\[
a=\min_{c,l}r_{cl}/Q=1331226023/2147483648,\quad e_{cl}=e^{-(r_{cl}/Q-a)},\quad Z(p)=\tfrac18\sum_{c,l}p_{cl}e_{cl}. \tag{2}
\]

于是J_Q=a-log Z。最大化CE等价于最小化线性exp-cost；指数系数是固定叶的数字。quality、fee和FAIL已在保存payoff里，不能再沿流重复收费。

源码费用在深度0/1/2为5/32、15/64、19/64。根已四模态complete，STOP合法，但仍有5/32费用。tree_00的根counts=[3,2,2,3,6]；八根中P08_25为[3,2,3,2,6]，其余七根为前者，所有根的STOP概率均6/16=384/1024。这些与实际字段/codec费用式已逐项核同。

## 3. 先处理完整公共历史别名

真实路由键为

\[
H_{c0}=(words_{F32}(h_{c0}),words_{F32}(mask)),\qquad H_{cas}=H_{c0}\Vert(a,raw_{cas}). \tag{3}
\]

创新s∈{−1,+1}、video_id、target和private seed不在键里。摘要只作身份核对，别名依据完整原字。当前mask是四个F32的1。

本次从完整bundles重建608原始payload切片及72个键，与节点/分支摘要核同：八根原字互异；共有64个完整公共历史组。每context的text首动作±是一对别名，其余无别名；同别名的完整saved-node字段、后续固定payload/Q32 reward相同。按context列块只是为公开根索引，不给actor增加hidden ID。

一般同公开history只蕴含同policy，不能直接令原始occupancy相等。完整动作历史、固定生成器/机会核、策略随机源给定公开history与hidden/chance独立时，共同策略乘子从Bayes比率约去。令νξ为根先验×机会概率的固定路径权重，等价的线性约束是νζ·u(ξ,b)=νξ·u(ζ,b)。也可先合并为公共history并用policy-independent posterior构造核。

此时终端系数为E[exp(-R_Q)|H]，不是exp(-E[R_Q|H])；32floor行为E[1{C=c}(q_m−κ_cm)|H]。同history必须有相同可用动作/终止及公开信息。压缩状态代替完整历史、丢失动作或相关私有随机源都不能直接套用。

当前每个text±别名有同首动作和各1/2机会权重，reach本来相同，所以下文五个u直接相等正是这个一般比例约束的特例。不同根没有跨context别名；这只是在固定677d数据上核实的事实。

## 4. 每根45变量的原始映射

每个context有根变量u(c,0,a)和八个首分支节点的u(c,a,s,b)。它们是**给定context、联合到达并选动作的概率**，不含根先验1/8，也不是条件动作概率。顺序固定：root；然后(a,s)=(0,−1),(0,+1),…,(3,+1)；每节点动作0,1,2,3,4。

\[
\sum_{a=0}^4u_{c0a}=1,\qquad\sum_{b=0}^4u_{casb}=\tfrac12u_{c0a}\quad(a<4,s=\pm1). \tag{4}
\]

integer_policy给每个合法动作至少一个count，总16。因此同域连续松弛保留

\[
u_{c0a}\ge1/16,\qquad u_{casb}\ge u_{c0a}/32. \tag{5}
\]

当前每个九节点都五动作合法。不能默许纯STOP、零概率模态动作或删规范叶。若另删(5)，它是更宽的另一个上界，不是本冻结域。text±别名还要求每个c,b满足

\[
u_{c,0,-1,b}=u_{c,0,+1,b}. \tag{6}
\]

原始矩阵有360变量；72 flow+40 alias等式；360 min-mass+32 quality不等式。非负性另显式保留，虽(4)(5)已蕴含。没有新的hidden状态特征。

| 原保存路径 | 条件叶概率 | 最后机会系数 |
|---|---:|---:|
| STOP | u(c,0,4) | 1 |
| a,s,STOP | u(c,a,s,4) | 1 |
| a,s,b,t | u(c,a,s,b)/2 | 1/2 |

全部1+8+64=73叶保留。旧D16 witness是u(c,0,a)=k_a/16、u(c,a,s,b)=k_a·ℓ_b/512，对应leaf counts为64k4、2k_aℓ4、k_aℓ_b，分母1024。每根条件概率总1，全局旧混合分母8192；该分母只属旧witness，不强加给连续变量。

## 5. 同一实际law的32条件quality floor

q(c,l,m)∈[0,1]取叶引用payload保存的真实有理quality，不是Q32 reward或canonical-uniform均值。每c,m要求

\[
\sum_l p_{cl}(u)q_{clm}\ge\kappa_{cm}. \tag{7}
\]

对应sparse行：root STOP列为该叶q；首节点STOP列为该first STOP叶q；首节点refine b列为末创新±的两叶q平均；root四个refine列没有单独终端项。首步chance已在reach中，末chance在系数平均中，不能重乘或漏乘。

原κ与recovery原件32行核同。当前witness的24个非audio残差为精确0，八个audio残差严格正，所以已证明baseline可行。text底线全1，且当前固定所有text叶全1；不加epsilon放宽。若改用总体占用量u/8，流rhs和floor RHS也必须同除8，本冻结矩阵采用条件根质量1。

本次仅用保存payload quality，核joint quality=sum(q)/8+min(q)/2、fee、reward及Q32 round的字段一致性，没有重新对targets做codec评分。完整原科学与此前收件证据仍是这些quality的来源。

## 6. 连续、D16与共享115词的区别

记Π_NN为仅编辑115共享词、其余677d生成器和规则固定的神经策略；Π_16为每完整公共history可独立选任意五个正整数counts、总和16的策略；Π_cont为各history每动作概率至少1/16的连续策略。各类均满足同一32floor，则

\[
\Pi_{NN}^{677d}\subseteq\Pi_{16}^{H}\subseteq\Pi_{cont}^{H,1/16}. \tag{8}
\]

原F32/Hamilton/tanh共享actor的输出只是抽象D16类的子集。actor只读h、remaining、mask，不能像任意完整history表那样自由拼接。局部D16菜单凸包恰为π≥1/16、sumπ=1：写π=(1/16)1+(11/16)w，w为概率向量；顶点是(12,1,1,1,1)/16的排列。这个局部凸包结论不声称NN能实现顶点，也不使加floor的LP解自动落在离散可行集合。

反向构造说明LP精确对应上述连续公共history类：由(5)根reach=1、首节点reach≥1/32；定义π=u/reach。它合法、正、归一；别名reach相同，(6)保证同history同π。对两次机会核归纳，即得上表的完整叶law及(7)。变量由流限制在有界区间，约束闭、又含旧witness，所以连续最小cost存在。

八个完整公开根互异，故矩形松弛分成八个独立块。每块45变量、9 flow+5 alias等式、45 min-mass+4quality不等式。可另证别名消元后40变量/8公共节点，但本原始矩阵保留全部73叶和45变量映射，不静默消元。

分离的是cost：

\[
\min Z=\tfrac18\sum_c\min Z_c,\qquad\max J_Q=a-\log(\tfrac18\sum_c\min Z_c). \tag{9}
\]

不能平均各根CE。共享115参数仍耦合八根，不享有这个拼接结论。现有小LP的variables/rows/slack/artificial/bit/pivot/work上限若要复用须逐项审；原始块45变量/63行不等于其展开tableau已经准入。

## 7. 严格exp区间和有理对偶证书

后续只对固定v(c,l)=r(c,l)/Q−a∈[0,2]使用冻结区间core，取得严格正有理区间

\[
e^-_{cl}\le\exp(-v_{cl})\le e^+_{cl}. \tag{10}
\]

相同Q32值可缓存，不同值总数≤584；本稿没有计算这些指数。固定原始Q32、共同center和GRID/degree/rounding源码，不以float exp点值冒充证明。按上表机会系数及全局1/8组合lower端为目标向量c⁻；因为u≥0，c⁻·u≤Z(u)。

矩阵写作

\[
Eu=b,\qquad Fu\ge f,\qquad u\ge0, \tag{11}
\]

E含flow/alias；F含min-mass/quality；rhs包含root的1、root min-mass的1/16和原κ。给任意有理自由y、λ≥0，完整精确检验

\[
E^Ty+F^T\lambda\le c^-,\qquad L=b^Ty+f^T\lambda. \tag{12}
\]

则每个可行u都有Z(u)≥c⁻u≥yᵀEu+λᵀFu≥L。这证明需要的cost下界，不用信任floating solver的success、容差或最优标签。

逐块证书若针对条件cost Z_c，先汇总L=sum(L_c)/8。若目标已含1/8，不得再除8。floating solver只可提出rational primal/dual，独立验证器必须在原矩阵全行核验。负λ、一个失败的reduced-cost行、缺失exp区间或超bit/work不能输出认证上界。有限中断仍可保存已验证的有效弱界，不能冒称全局最优。

## 8. 与同一真实NN下界相接

最小reward叶在任意满足(5)的策略下，全局概率至少1/8192，scaled指数恰1，故Z≥1/8192。令L₊=max(L,1/8192)；它应≤1，且须与已核旧可行witness区间一致。若相矛盾，拒绝证据而非clip成通过。

严格log区间ℓ⁻≤log(L₊)≤ℓ⁺给

\[
J_{NN,Q}^{*,677d}\le J_{rect,Q}^{*,677d}\le U_{rect,Q}^{677d}:=a-\ell^-. \tag{13}
\]

当前真实677d原strict interval的下端是

\[
L_{NN,Q}^{677d}=
\frac{4521365597979977085658536664474062426235345884666042643771}
{6277101735386680763835789423207666416102355444464034512896}.
\]

因此同一固定问题有

\[
0\le J_{NN,Q}^{*,677d}-J_{NN,Q}(\pi_0)
\le U_{rect,Q}^{677d}-L_{NN,Q}^{677d}. \tag{14}
\]

这个下端来自真实原law/interval，不是把LP primal称为NN结果。本稿尚无exp/log系数、对偶证书或实际U_rect，这些均null。有限求解失败不证明无改善/不可行（baseline已可行）；一个较好松弛primal也不证明115词可实现它。

若另外报告未量化目标，原每叶Q32误差≤2⁻³³。对任意同law，若|R−R_Q|≤ε，则e⁻ε·E[e⁻R_Q]≤E[e⁻R]≤eᵋ·E[e⁻R_Q]，取−log得CE误差≤ε。因此未量化actor-only gain的上界是(14)右端再加2⁻³²。不能把量化数直接叫原真目标；原接受门也不因此改写。

## 9. 已落地映射与后续执行顺序

MAPPING.json固定360变量、112等式、392不等式、584叶、旧占用量、每列的exp-leaf符号引用及共同center。E有504个非零，F有1992个非零，目标有584个叶项；没有新指数/优化值。

SAVED_DATA_REVIEW.json保存5,167项原字/Fraction核、完整size/SHA/Git来源、64组公共历史和32floor残差。audit_saved_mapping.py仅独立stdlib saved-data reader，不加载被审源。原strict input 48,597 B全字重建一致。没有读八个dev树、重评分targets、调用codec/actor/model。

预冻结顺序：原件身份与原矩阵重建→baseline primal全行可行→固定严格exp区间→有限优化器提议→独立有理primal/dual原矩阵重验→严格log上界→same-domain gap→保存完整预算与未知。失败前缀不能补成完整证书；本LP协议不采用新NN权重。

新科学PROCESS以及solver的bit/tableau/pivot/CPU/RSS/输出限制尚未派发；ROOT审后另冻结执行契约。连续LP策略/解的分母不继承旧D16的B×1024或全局72/75-bit界。矩阵已核不代替运行环境准入，八根分块也不能暗增每块完整总预算。dev不选择LP参数、底线或候选；并行新生成器结果不改变固定677d域。
