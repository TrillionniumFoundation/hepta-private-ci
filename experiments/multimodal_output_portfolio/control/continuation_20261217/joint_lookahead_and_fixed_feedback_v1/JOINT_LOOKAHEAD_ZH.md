# 有限联合 lookahead：绕过单块 HOLD 的最小合同

状态：前瞻数学与现有源码接口静读；没有新模型、候选、AST、H、求解或ref操作。
符号沿[A]：θ为生成器827008个F32词，φ为共享策略115词；本页不改旧P、G或CE∧strict-B的历史结果。
本页提出独立版本joint-lookahead候选形成器；任何正常运行、资源及源码仍须另冻，actual=null。

## 0. 已有结果与这次真正新增的接口

[J]§2/4/6已覆盖联合核变化的root比较，[E]§4–7已有完整joint候选及有限家族的同时覆盖、接受与回滚合同。
[L]只给固定生成核的局部策略替换；[A]给最新incumbent的交替接受链及完整D16联合阻塞反例。
所以不重造一般“联合改善定理”。在这四份已全文读稿中，尚未接入当前M/W/P的是：
对每个generator候选实际重建一行生成树，再在该行内提出共享policy候选，最后把完整参数对整体验收。
下面只补这一有限嵌套池、筛选顺序、误差/成本记账及最小数据接口；不作全仓不存在等价文件的声明。

## 1. 冻结一个共同根任务

冻结D：完整accepted checkpoint与版本、共同外部初态分布/预算/可见信息、bank、scorer、费用单位与支付时点、
η、H、STOP/forced FAIL、合法性/完成规则、创新联合law、数值profile、环境及参数布局。
当前可计算对象限η=1、八train根等权、H=2、真实F32 actor→legal count/16、原字节/原评分和depth fee的有限CE：
\[
 {\cal J}_D(\theta,\phi)=-\log Z_D(\theta,\phi),\qquad
 Z_D=E_D^{\theta,\phi}\exp(-R). \tag{1}
\]
先混合八根partition再取log，不是八个conditional CE的平均。FAIL质量/费用按原tree合同，不删除失败或零count路径。
定义固定规范测度μ下的四品质M_m(θ)，及实际候选law下的C_m(θ,φ)=E^{θ,φ}q_m，沿[A]式(1)。
当前μ为8×73规范路径等权；policy参数不进入逐规范分支的生成/评分，所以同θ下M与φ无关。
这一独立性是当前源码性质，不是一般有反馈生成器的公理。

初态、预算和费用相同是评价任务合同，不要求两θ产生同latent或同字节。
新θ的h/媒体/菜单/收益必须新生成；仅同shape、摘要或权重接近不能复用旧critic或旧核。
若新模式改变外部scorer、η、根权重、费用口径或完成定义，应另标任务，不能把数值相减称原任务改善。

## 2. 一个最小的可落地候选形成器

一个search episode冻结x0=(θ0,φ0)，在整个搜索期间不更新实际accepted版本。
预先声明有限generator数J≥1及每行policy槽数K_j；候选形成只用train，eval不参与形成、筛选或参数选择。
先提出θ_j，再定义候选对x_jk=(θ_j,φ_jk)，k=0,…,K_j，且φ_j0=φ0。
M可以用已审generator_only soft＋repair形成θ_j；其他generator形成器须另冻，不能临时多加一次优化。
每行policy候选必须真实修改同一φ0的115词，θ_j所有区外原字不变，并满足原finite/[-4,4]盒。
policy候选不是逐节点任意count表；同一组共享词在全部72个actor输入上实际执行。

最小结构可取J=1、K_1=920：一次G候选后，沿[I]的115坐标×四步长×两符号，加identity φ0。
步长仍为{1/64,1/16,1/4,1}，每项从同一φ0出发；域外F32词记录为invalid，不clamp出另一个候选。
这是新joint候选计划，不是已经运行的Q1 G或旧920扫描；920不保证足够，J=1也不保证非空合格集。

对每个θ_j：
1. 用真实builder构造并评分全部八train树，保完整76输出/73叶/9节点及费用、合法菜单、公共history。
2. 在同一行的h/字节/评分上重做每个φ_jk的F32 probabilities、legal counts和完整8192分母law。
3. 分别核B、可选floor、有效区间及版本；只保合格对的最大lower候选，所有尝试原件与成本仍记录。
4. 全池完成后选一个完整参数对；用它fresh重建train树并核对cached law/品质，才作一次整体接受。
选择后才做新的baseline/retained eval；eval不触发换候选、加generator、改步长或改κ。

关键：θ_j在φ0下的CE下降，不是剪枝条件。它只是临时候选，不先提交成一次退步。
**可证明的B剪枝：** 同一完整canonical索引、固定μ及逐路径生成/评分独立于φ时，
若某个精确M_m(θ_j)−M_m(θ0)≤0，则所有φ_jk均违反原strict B；可以带完整原因跳过整行。
若只是未证明正差或未知M误差，应标unknown，不称已证明整行无解；若上界已≤0则可作相同不可能性判断。
weighted floor不同：它依赖新law，不能先选无约束最优φ，再把其不合格解释成整行无解；应逐pair先筛floor再排名。
原B不允许通过降低某模态阈值、改μ或只挑已访问分支来修复负项。

## 3. 同行缓存的正确性与边界

当前M.initial/head/advance不读取policy_w/b；T.build_tree完整枚举所有action/innovation分支。
因此固定θ_j、输入、共同chance规则和环境时，逐canonical分支的h、原bytes、评分、费用、完成与合法集不依赖φ。
φ只重分配该完整树的概率；[I].replay/leaf_counts可复用本行媒体，同时真实执行F32 actor。
same-history约束仍须核：同一候选内相同可观察history必须得到同h/menu/p/counts，不以隐藏σ或target选policy。
不同候选版本各建独立shared_public表；不能沿上一个φ的记录误拒新φ，也不能删除本候选内的alias一致性门。

CachedIntervals必须按本行完整θ/源/树/评分/费用/η/支持身份隔离。
当前legal动作每项count≥1、非法0，故固定本行合法菜单时正概率叶support固定；先核此事实再复用exp端点。
reward_q32列表、center、support或费用一变就重建cache；不能仅因相同584维或counts相同而跨θ命中。
F32 p原词仍保存；同counts只允许复用同一行的完整law区间，不宣称概率原词相同。
原strict_batch/enclose至少对每行φ0与行内留存候选重算核同，最终选中组合再fresh全树验证。
这些是待实现的数据接口；独立程序[I]现有hard-coded855输入门不能直接拿来接任意新θ。

## 4. 接受、联合改善与有限池范围

令B_j表示同一μ/cohort/index下全路径完成且四个M_m(θ_j)−M_m(θ0)>0。
如声明floor，另定义F_jk：同一预冻结measure/scope下C_m(x_jk)≥κ_m；未声明时为not_requested而非伪造通过。
令S为全部有效、完成、B_j且F_jk成立的候选对。未知数值/域/成本不能当作零或合格。
给每个i∈S及baseline0有效有限区间ℓ_i≤𝒥_D(x_i)≤u_i，记宽度w_i=u_i−ℓ_i。
按精确有理lower最大选择hat i；并列使用预声明(j,k)顺序。
S空则HOLD；否则只在ℓ_hat>u_0时整体接受，未过则保持x0。所有条件只对完整组合和共同root成立。

**命题1（联合候选充分条件）。** 若上述同域/有效界条件成立，则接受时
\[
 {\cal J}_D(x_{\hat i})-{\cal J}_D(x_0)\ge \ell_{\hat i}-u_0>0,\quad
 M_m(\theta_{\hat i})>M_m(\theta_0), \tag{2}
\]
并满足声明的每个floor。θ_j,φ0不需要先提高CE，也不需要先被接受。
**证明。** 区间端点比较给第一式；后两项来自同一最终pair的准入谓词。没有逐节点拼接或凸性步骤。
若存在一个完成合格pair满足ℓ_i>u_0，精确max-lower选择一定会接受某个合格pair。
若该pair的真实增益>w_i+w_0，也足以使ℓ_i>u_0；小于该界时未接受不能解释为真实无改善。证毕。

**命题2（仅对完成有限池的选择误差）。** 设S非空，允许lower选择误差δ≥0，
即hat i∈S且ℓ_hat≥max_{i∈S}ℓ_i−δ；当前精确Fraction选择取δ=0。令w_max=max_{i∈S}w_i。
接受时，与S内真实最优的差≤w_max+δ；HOLD时，与S∪{0}内最优的差≤w_max+w_0+δ。
**证明。** 令i*最大化真实值。接受时J_i*≤ℓ_i*+w_i*≤ℓ_hat+δ+w_i*≤J_hat+δ+w_i*。
HOLD时ℓ_hat≤u_0，故J_i*−J_0≤u_0−J_0+w_i*+δ。与baseline比较取非负部分即可。证毕。
有额外预声明真实增益阈值a≥0时，用ℓ_hat>u_0+a；HOLD的上界另加a。
该结果不是全D16、全部共享NN或连续生成器类的regret界；若S只含已能证明floor的候选，也不覆盖被未知界排除的真实可行候选。
默认完整枚举未结束就unknown/HOLD；若另采用已完成前缀接受，必须事前声明，以上池范围只能是那个前缀。

当前原core包Q32净值：令e_q=2^-33，取ℓ_i=L32_i−e_q、u_i=U32_i+e_q。
式(2)正好要求L32_hat−U32_0>2^-32，原CE门没有被降低；strict B亦原样保留。
若另有真实数值/模型/critic/状态映射误差e_i，须有依据再扩区间；缺失界不能默认为0。
本任务直接评价同一有限生成模型，不用critic近似替代真实新law；它仍不覆盖生产common profile或自然总体。


## 5. 非空解析例：完整两动作D16而非局部两点policy集

直接复用[A]已审反例，H=1、两个动作均完成、四模态q相同、每动作费用c=ln(2)/2。
Θ={θ0,θ1}，两动作(A,B)质量分别为θ0:(c,0)、θ1:(0,2c)；μ=(1/2,1/2)，故四个M从c/2严格升至c。
令s=√2、p=count_A/16∈{1/16,…,15/16}，同η=1、R=q−c：
\[
 Z_0(p)=p+(1-p)s,\qquad Z_1(p)=ps+(1-p)/s. \tag{3}
\]
θ0条件最优是p0=15/16；固定p0改θ1有
16[Z_1(p0)−Z_0(p0)]=(s−1)(14−1/s)>0，因而G门拒绝，P已遍历整个D16也不能改善。
但嵌套池若含θ1和p1=1/16，则
16[Z_0(p0)−Z_1(p1)]=15(1−1/s)>0，最终联合pair同时严格提高CE与四个固定μ品质。
充分精度的有效区间会分开这两个非零差；没有接受中间退步。

还可事前声明四个实际law floor κ_m=1/8：由1/2<ln2<1，c∈(1/4,1/2)，
baseline C=15c/16>1/8，联合C=15c/8>1/8；然而θ1,p0的C=c/8<1/8。
所以中间组合floor失败也不能据此剪掉整行。应先形成完整pair、再查该pair的floor。

这里允许全部15个D16政策，但生成器类仍只有两点。实际有界tanh actor再量化的115词类可能表示不了p0或p1。
本例证明有限lookahead有非空有效情形，不证明当前共享NN、920坐标池或Q1的generator能实现这个见证。

## 6. 品质测度、训练选择与总体边界

声明policy加权floor时，必须先冻结κ、根混合、权重、fail支付及scope，并在最终x_jk的实际新law上精确计算。
不能用M_m、旧θ的law或θ_j,φ0的floor代替C_m(x_jk)。
总体混合floor与逐context floor是不同合同；需要后者时逐context全部约束，不能用平均掩盖不合格context。
κ也可按原baseline的固定函数生成，但必须在候选选择前冻结；旧920没有这道门，不能追溯称其通过。

四个固定μ品质严格增加不等于实际law的E[G]增加；四个E[q_m]不降也不足以控制联合非线性收益。
例如旧q恒为(1/2,1/2,1/2,1/2)，新q在(1,1,0,0)与(0,0,1,1)等权；
四个均值相同，但E[min_m q_m]从1/2变0。具体G仍以真实scorer为准。
若另要求E[G]或某联合品质不降，须增设事前冻结的同新law验收项；不能用原B偷偷替代它。
已收到的policy855 eval CE提高而E[G]略降是保存数据的记账现象，不是本页的新实验或选择κ的依据。

有效逐候选算术区间可以在同train上反复选择，仍严格覆盖这个有限train目标；这不赋予population误差界。
若另已证明对整个被选家族同时成立|J_pop(x_i)−J_D(x_i)|≤ε_i，则
\[
 J_{\rm pop}(x_{\hat i})-J_{\rm pop}(x_0)
 \ge \ell_{\hat i}-u_0-\epsilon_{\hat i}-\epsilon_0. \tag{4}
\]
不能从精确枚举、rank18、或选择后的8个eval值推得ε。
采用[E]统计门时，事前冻结候选，或在train条件下用新的独立评价单元/可证明统一或序贯界；
相关候选可以union bound，但每次查看与跨轮失败概率都须计入同一总额。
本计划只在train选候选，eval只后验报告，不能因eval更好再选择另一个pair。

## 7. 误差、费用与预算怎样累计

算术包络不是每试一个失败候选就把其宽度累加到赢家；同时有效的端点比较只扣所比较的两个端点误差。
若以后接受多轮，以每轮最新incumbent为baseline，真实总改善至少为各轮已证明增益之和。
统计覆盖失败概率则须按实际所有候选、查看与轮数分配，总额不能只记赢家。

实际成本必须包括全部尝试：
\[
 C_{\rm total}=C_{\rm baseline}
 +\sum_j(C_{{\rm propose},j}+C_{{\rm tree},j}
       +\sum_k C_{{\rm actor+interval},jk}+C_{{\rm reference},j})
 +C_{\rm selected\ rebuild}+C_{\rm eval}+C_{\rm IO+cleanup}. \tag{5}
\]
failed/unknown尝试不是0成本。全计划共享绝对deadline、CPU/work及输出界，不能每个j重新拿一份600秒。
超限保原件/完成前缀、未观测成本仍null；默认不提交，不能宣称遍历完或全部不可行。

当前(1)的depth fee没有包含离线搜索CPU；式(5)要独立报告，不能事后把它伪装已在训练J中扣过。
若在线搜索消耗真实剩余预算/时钟，应从搜索后的共同实际状态比较，或把“搜索再行动”作为完整控制从原根比较。
同一已付现金只在相同后状态、同η且同口径的平移情形可消去；这不能证明从搜索前算起值得搜索。
随机新费用C与R相关时，目标为−η^-1 log E exp[−η(R−C)]，一般不等于CE(R)−E C。
延迟导致合法菜单、STOP或状态改变时，也不能只在旧树末值上减一个平均费用。

## 8. 当前Q1的真实B阻断不能由此policy lookahead修复

本轮已正常Git取回并核字节的Q1原decision [Qd]明确：
old与retained为ef11b38c…，proposed为95899eac…；CE strict=false、B=false、committed=false，
全部candidate路径complete，四品质增量第一项精确为−1/1533，另外三项正。
完整verification [Qv]和proposal [Qp]已取回并选择性核对应字段；没有重评分2432媒体或据汇总编造下降路径。

在§2的共同canonical/μ及逐路径独立条件下，
\[
 \forall\phi:\quad
 M_{\rm text}(\theta_{\rm Q1},\phi)-M_{\rm text}(\theta_0)=-1/1533<0. \tag{6}
\]
所以该生成器整行可以直接B-prune；扩大policy-only扫描不能使它通过旧strict B。
要改变这一结论，需要一个新的生成器候选，而不是给同一θ增加policy扫描或更换μ/放宽门。
根24视图margin通过只说明这些固定根输出，不等于全部反馈路径的文本品质。
本页的非空例不声称解决了实际Q1；下一步应从已保存的全树原字找generator候选机制，仍用ef11作接受基线。

## 9. 最小M/W/P接线与审阅数据

| 层 | 复用切点 | 本版本必须新增/保持 |
|---|---|---|
| M | Q1完整checkpoint loader、generator_only与冻结φ对h的链式导数 | 提出θ_j而不提交；记录相对x0的全部生成器变更；不得detach固定φ(h)的h梯度 |
| policy子程序 | [I]共享115词proposal、replay、quantities、CachedIntervals | 接收本行θ_j的新完整树/任务身份；所有坐标以同φ0为中心；旧独立855程序不直接改写 |
| W | 原strict_batch、content_gate、tree_record | 每行新alias/cache域；按B/floor筛pair后max-lower；选中pair fresh全树与所有门重新核同 |
| P | 正常单父/子生命周期和失败保全 | 一个search的J/K/tree/actor/interval/output统一上限；旧Q1/920不充当此新运行证据 |

冻结task至少含：baseline完整SHA、φ与θ区间身份、源码/layout/环境、训练ID、η/H/菜单/完成/费用profile、μ索引、
J/K、generator机制、policy步长顺序、误差门、floor scope/κ或not_requested、绝对资源与原件出版上限。
每row含：θ原字/父身份、全部fresh公共h和媒体来源、评分/μ、B精确差及pruned/unknown原因、cache key。
每pair含：实际φ词差、F32 p、legal counts、同history核、同根law、weighted Q、区间及参考对照、实际费用与status。
最终含：完整候选表覆盖/未完成尾、选择顺序、旧与新完整SHA、fresh核对、commit/HOLD与精确门；缺失字段不填成功。

一个不复用旧科学运行的完整媒体方案，baseline train8＋每row train8J＋赢家train重建8＋baseline/retained eval16，
最多8(J+4)棵fresh树。J=1为40树，即3040 canonical head/decoder、360 policy、320 advance、40 initial；
另加soft/repair和policy扫描，不能用这些树计数遮住额外调用。
每个非identity policy槽另至多72次actor；每行identity/行内赢家的显式actor对照另最多144次。
generator原soft本身608 head、72 policy、64 advance、8 initial；根repair另24–48 head及8–16 initial，均须照实累加。

若对40树每个76 payload一律用32768字节静态上界，raw就是99,614,720字节；
仅再加两个3,308,492字节checkpoint已经超过96MiB=100,663,296，尚未计JSON/日志/失败原件。
因此旧Q1的32树/115child/120total文件合同不能直接复用为新计划。
可设计fresh赢家媒体与同row原媒体逐字一致后只存一次、另存严格别名与重读证明，但这仅减存储，不减重建计算。
在完整新source/形状上界/所有尝试原件可满足预算前，dispatch仍unknown；本页不增加资源或承诺600秒足够。
若限额不允许J=1,K=920，须事前缩小有限池并公开改变候选覆盖，不能运行后把未试项记作失败。

## 10. 固定来源与范围

[A] alternating最终757193c718b09e277b5571e44a8ad4afdbb133be；完整D16增量peer383591f0193e41f9d8125fb9e71dfcf3916b76db。
[J] JOINT_MODEL_POLICY_IMPROVEMENT 6925356adbc596d4a3f064b65b810f79d42e5338。
[L] LOCAL_POLICY_SWITCH c268834fd0ff8c61260dbb7e1b2330cbf3486b06。
[E] JOINT_CANDIDATE_EVALUATION b6ef45f58b16e50ab40729819ae20f29f4203bec。
[I] policy-only源码1aa2b4939347819ecc38388c1aa908db726eac60；已读replay/leaf_counts/quantities/缓存/扫描实际接口。
[M] Q1模型281650ab9c84f747bf87d44b771c5837e12ae51b；[W] f0d5d3ff0284572b518254b349def4453a40a8ef。
[P] Q1 parent d5e2b22a524939f665ccfe1ec7e9b078cfe78dba由独立资源peer fdc1e04fa329f412783b25a76ed83c5db7e5bc60覆盖，本页不新增全文审阅。
[T] a7a224d1490d709f61f760cd1213bbcb05403793；树/完成/μ与数值定义不变。
[Qd] c6f07788ef51e039d755de9dec15e6ded2bdddd3；[Qv] 152b66a7978743ab96cd58d760151e479d2dd692；[Qp] 23bc33afbf060153bbdf7139b3b846955b1c0ee7。
policy855实际selection766ac9fd7e4d8ebb0f2f99ce34293cececfabb31、evaluationeb246aec098e3dea2f159028dfcc0f48a10c74dc；
完整60件保存数据独审dc59154ee0b0934e010a5d99be39a655bb23ec46，不称本页重做actor/exp/log。
所有新lookahead的model/source/run/checkpoint/结果均未产生；没有新科学执行，也不授权生产owner、部署、重派或全局最优结论。
