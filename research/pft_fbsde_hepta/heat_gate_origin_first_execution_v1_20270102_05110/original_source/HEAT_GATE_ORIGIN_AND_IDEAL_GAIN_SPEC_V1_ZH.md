# Heat gate 原输入来源核验与理想 Gaussian 增益接线 V1

本版保留327行v0的数学结论；v0 SHA256为178ae66b41d0fedc180bbe6166bbd2afbd1bfa38403f3fcea50e41888ac70076。
仅澄清声明TV上界的逻辑，并记录源码已完成、科学执行仍为0。

## 0. 状态、目标与不可混淆的来源

本稿为独立数学推导与有限实现规格；没有科学导入、测试、拟合或新质量结果。
它补充已冻结 common-dyadic 独立 reader 的外部来源缺口。
现有 reader 只证明给定 dyadic gate 表的 reference 目标；
本稿从实际原始 x、t、centers、masses、ell、sigma、T 重算严格指数包络，
给出“这些实际 dyadic gates 距离声明的理想 heat gates 多少”的已核验数学界。

这里的原始输入是所绑定 Dataset 中的精确有理状态 x。
encoder_sha256 绑定所声明编码器身份，但不证明该编码器真实运行或原文到 x 的执行。
摘要绑定也不证明经验样本真实、标注正确、生产者真实执行或经济权利。
新增 verifier 不读取 self-reported TV 作为可信误差，不授予 native 或 PoN credit。

已全文读取的前置文稿：

- PFT_HEAT_CIRCUIT_STABLE_RATIONAL_EVALUATION_ZH.md：
  SHA256 f910377e3dab89ae5e174e895657ea65638620f29652d31bb5118d5d5412af52。
- PFT_HEAT_CIRCUIT_COMMON_DYADIC_ARITHMETIC_ZH.md：
  SHA256 f69401d67c6c2298f9e085e03508b51beec1b8ae48c66b7a5c1eadd4811504fb。
- 独立 reference reader source freeze：
  018aded87d8707848bcb4a8b5b295d4404e3429c737b2356b118d2b865608f13。

以下重新给出本接口所依赖的证明，避免仅凭文稿标题升级来源状态。

## 1. 精确模型与逐字节输入

共有 S 个外层 component、G 个共同状态块；块 scopes 分割全部 d 个坐标。
每个(s,g)有有限中心 c_sgk、严格正有理质量 alpha_sgk，逐行和为1。
外层质量 a_s>0、sum a_s=1。物理参数 ell>0、sigma>0、T>=0，
查询 t∈[0,T]，宽度

w(t)=ell²+sigma²(T-t)>0。

当前 model 中 ell 是长度，不是方差；此处必须平方。
对应 heat 因子和 component 为

h_sg(t,x_g)=sum_k alpha_sgk (ell²/w)^(|scope_g|/2)
                         exp(-||x_g-c_sgk||²/(2w)),
h_s(t,x)=product_g h_sg(t,x_g),
h(t,x)=sum_s a_s h_s(t,x)。

同块的前因子对所有 s、k 相同；
所有 component 的块维度总和同为 d，因此前因子在局部和外层归一化中均抵消。
本 verifier 可完全以有理距离与 exp(-a) 计算 gates，不需要平方根或浮点 pi 常数。
不同 scopes、宽度或热算子的模型不在此合同内。

输入为 task_bytes、parent_bytes、dataset_bytes、gate_bytes、
独立 reader_plan_bytes；candidate/count bytes 在收益接线时另传。
共享 strict decoder 核验实际完整 bytes、basis、完整 Dataset、权重、标签、
time、grid、readout floor 和 parent；gate codec 再核验完整 ordered query rows。
零权重行仍属于完整 gate 来源核验范围。
所有原始权重为 a_i/Qw，Wnum=sum a_i>0；全零总权重沿用 parser 明确拒绝。

reader plan 与 producer 自报 precision_plan 是两个不同对象。
独立 reader plan 的实际 bytes 及 SHA 必须进入报告；
不得把 producer 的 plan digest 误标为其数值内容已核验。
原 gate wire 的声明必须保留，不能静默重写其 TV 或来源字段。

## 2. 保留两层尺度的稳定重构

对给定 x,t，精确有理地计算

A_sgk=||x_g-c_sgk||²/(2w),
b_sg=min_k A_sgk,
d_sgk=A_sgk-b_sg>=0,
q_sg=sum_k alpha_sgk exp(-d_sgk)。

局部 gate 为 p_sgk=alpha_sgk exp(-d_sgk)/q_sg。
再置 B_s=sum_g b_sg、B*=min_s B_s、E_s=exp(-(B_s-B*))，
则外层

pi_s=a_s E_s product_g q_sg / sum_r a_r E_r product_g q_rg。

证明：局部原指数和等于 exp(-b_sg)q_sg；
component 乘积的尺度为 exp(-B_s)。
只消去所有 component 共同的 exp(-B*)，就得到上式。
忽略 E_s 会改变外层分布，即使每行局部 gate 完全正确。

定义已知正有理锚点

l_sg=sum_(k:d_sgk=0) alpha_sgk,
l=min_sg l_sg,
D=sum_(s:B_s=B*) a_s product_g l_sg。

至少一个局部中心取得最小值，至少一个 component 取得 B*，故 l,D>0。
局部分母 q_sg>=l_sg，外层分母>=D。
所有并列与零参数都按原有理输入精确比较，不依赖浮点 tolerance。

## 3. 有界 rational exp 内核

固定整数 p∈[1,128]，zeta=2^(-p)，n=6p<=768。
给精确有理 A>=0，执行以下封闭分支：

- A=0：返回[1,1]。
- A>=p：返回[0,2^(-p)]。
- 0<A<p：精确构造 S=sum_(j=0)^(n-1) A^j/j!，
  t_n=A^n/n!，返回[1/(S+2t_n),1/S]。

第一分支保留正分母所需锚点。
第二分支由 e>2 给 exp(-A)<=exp(-p)<2^(-p)，没有宣称真实指数为零。
第三分支中，尾项相邻比至多 A/(n+1)<1/2，
故 0<=exp(A)-S<=2t_n。
又 n!>=(n/e)^n、e<3、n>=6A，所以 2t_n<=2^(1-n)<=2^(-p)。
逆数区间宽度为 2t_n/[S(S+2t_n)]<=2t_n，因为 S>=1。
因此三个分支均严格包含理想 exp(-A)，宽度不超过 zeta，且位于[0,1]。

这不是固定192-bit Gaussian函数的无声替换；
它是本命名空间中单独冻结、独立记账的 rational Taylor/truncation 实现。
原始 A 很大时仍需真实构造和比较 A 的有理数，距离处理不是免费。
有限项数不意味着无界 Fraction 可以免费增长：每次分子/分母运算先检查字长预算。

实现还须显式核验各返回端点的非负性、顺序及宽度<=zeta。
负参数、bool/float、超计划 p、超输入字长或超工作预算必须拒绝。
不得遇到预算限制后改用 libm 或未收费的近似指数。

## 4. 从指数包络到实际保存 gates 的可信 TV

取每个已核验指数区间的精确中点。
将它们代入第2节，以精确有理归一化得到 bar_p、bar_pi。
因为零参数返回[1,1]，中点分母仍分别不小于 l_sg、D。
所有中点位于[0,1]，所有概率行非负并精确和为1。

令 z 为本查询全部局部及外层指数区间宽度的最大值。
可以使用实际 z<=zeta，而不必总用最松 zeta。
归一化不等式给

TV(p_sg,bar_p_sg)<=z/l。
TV(pi,bar_pi)<=(G+1)z/D。

证明：若 u,v非负、sum u,sum v>=a>0，
则 TV(u/sum u,v/sum v)<=||u-v||1/a。
局部质量行和为1，未归一化误差至多z。
外层每个乘积有G+1个[0,1]因子；
乘积望远镜误差至多(G+1)z，再对a_s求和即得。

令 C=(G+1)/D+G/l，则真实 latent distribution mu 与 bar_mu 的 TV<=Cz。
这里 mu(s,k1,...,kG)=pi_s product_g p_sgkg，无需展开整个 Cartesian latent。

从原 gate bytes 取得实际 dyadic tilde_pi、tilde_p。
直接计算有理数

tau_pi=TV(bar_pi,tilde_pi),
tau_sg=TV(bar_p_sg,tilde_p_sg),
rho=tau_pi+sum_s tilde_pi_s sum_g tau_sg,
eta=min(1,Cz+rho)。

所有 tau 都是实际保存分子与独立重构概率的 L1/2，不相信 producer 量化算法。
即使 producer 未用 largest remainder，只要最终误差足够也能按该目标验收；
这验证最终数值误差，不证明其历史执行轨迹。

证明：分解两套 mixture，
TV(bar_pi product bar_p,tilde_pi product tilde_p)
<=TV(bar_pi,tilde_pi)+sum_s tilde_pi_s TV(product bar_p_sg,product tilde_p_sg)
<=rho。
最后用三角不等式并以1截断，就得 TV(mu,tilde_mu)<=eta。

只用 marginals 判断一般 joint 分布是不够的；
此处成立的必要条件是两套 latent 分布确为相同 mixture/product 结构。
声明式TV不参与任何上述计算；新算出的上界若大于声明，
只表示本界未支持更小的声明，不能单凭两个上界的差异判定声明为假。
报告保留该区别，不篡改原声明。

## 5. 与实际 reference NLL 收益统一收费

令每个 readout 二元行满足 B_sgku>=delta_g>0，
delta=min_g delta_g，s*=product_g delta_g。
每个有效 token 至少有一个二进制 alias，
故任意允许 B、任意归一 gates 下的 token 概率均不小于 s*。

两套 latent gates 通过同一 readout和alias随机核，TV不增加。
因此对每个样本i、任意同basis候选B，

|R_ideal,B(y_i|x_i)-R_ref,B(y_i|x_i)|<=eta_i，
|log R_ideal,B-log R_ref,B|<=eta_i/s*。

记 mean eta_bar=sum_i a_i eta_i/Wnum。
如果独立 reference field reader 对实际candidate bytes给出
reference mean gain∈[Glo,Ghi]，则理想 Gaussian mean gain严格位于

[Glo-2 eta_bar/s*, Ghi+2 eta_bar/s*]。

证明：分别给父和候选的两个log误差收费，再按同一原始权重求和。
两套状态必须使用同一物理basis、同一原gate wire和同一读出floor。
不能把候选的 gate_source换掉以后沿用此公式。

可选更紧费用：若已知两状态的reference token概率r0_i,r1_i，
则把第i项费用换成
eta_i/max(s*,r0_i-eta_i)+eta_i/max(s*,r1_i-eta_i)。
因为真实和reference概率的共同下界至少为上述对应max，故仍有效。
初版实现可只用统一2 eta_bar/s*，无需为紧化改变冻结reference源码。

只有理想收益下界>0且全部实际保存/来源/预算门成立时，才能接受理想更新。
下界<=0可能是精度不足，必须保留父状态并报告inconclusive；
即使reference已接受，也不得因此升级理想目标。
上界<0可另说明该候选的理想目标已被证明变差。
等于0只可说明非增，不等于本profile的严格进展门。

## 6. Counts 和 fresh gap 的接线

在同一实际父B下，完整 latent/code joint 的TV<=eta_i。
条件事件y_i的概率>=s*。
使用归一化差的三角不等式，条件后验L1差<=4 eta_i/s*；
任意因子边缘化不增加L1。

因此理想与精确dyadic-reference raw counts的总误差满足

E_gate <= 4G sum_i (a_i/Qw) eta_i / s*，
E_gate/W <= 4G eta_bar/s*。

若已冻结count reader另外证明实际保存counts与reference counts的误差<=E_ref，
则保存counts相对理想counts的总误差<=E_ref+E_gate。
必须使用同一原始权重、标签、当前parent、完整样本覆盖和共同网格。

现有独立reader的fresh gap已经包围“精确reference counts”的gap，
并非由producer自报counts直接计算的点值。
故将其区间[gamma_lo,gamma_hi]接到理想目标时只额外收费

q_gate=E_gate/(W delta)=4G eta_bar/(s* delta)。

理想gap区间为[max(0,gamma_lo-q_gate),gamma_hi+q_gate]。
若改用producer量化counts的gap，则必须支付(E_ref+E_gate)/(W delta)；
两种来源不可混淆，也不应给现有fresh区间重复收费E_ref。

证明：gradient坐标为-C/(WB)，故gradient的L1差<=E_gate/(W delta)。
固定floor域中每个坐标距离不超过1，
线性oracle的最大值对gradient的变化不超过该L1差。
一般多因子条件NLL非凸，因此这是原floor域的一阶gap，并非全局最优误差。

这个界与共同dyadic训练稿中的proxy、保存、有限停止费用兼容。
但本版不自动认证生产者已满足该稿全部精度选择或更新次优性条件。
只核验来源、当前gap或实际收益，不把这些较窄结论改名为完整训练定理已经执行。

## 7. 固定有限 profile、拒绝与可计算性

reader_plan采用严格闭合JSON字段：
schema="hepta.heat-gate-origin-reader-plan.v1"，
exp_bits为1..128整数，
max_joint_tv为正有理数且<=1。
plan实际bytes受任务document cap限制，max_joint_tv受input_bits限制。
2^(-exp_bits)须不大于task.exponential_width，否则计划精度不足。

max_joint_tv是预先声明的来源精度门，不是可信测量。
只有独立算出的每行eta<=max_joint_tv时，来源精度门通过；
否则仍返回有效的已计算上界，但状态为inconclusive_precision。
不能继续直接沿用先验给出的更小误差。

共享profile至多256样本、32状态维度、8component、16因子、512总局部中心。
每样本至多J+S次exp调用；每次最多768个Taylor阶次。
无自适应无限重试、无Cartesian latent展开、无按数值A大小循环。
每个基础有理操作先对输入及预测乘积/加法字长准入，
再收费和计算；最多65,536临时bits与20,000,000声明工作单位，
并受实际task更严格的gate字长和工作上限约束。

这些限制并不保证每个parser可接受输入都能完成：
exact rational中间分母、Taylor系数、质量乘积或归一化可能触发拒绝。
已发生工作必须保留，预算异常不能改成0成本，也不能当成收敛或来源失败的科学反例。
JSON/结构检查、摘要、容器和Python运行成本另记真实wall/CPU/RSS/IO。
工作单位不是bit complexity、原生指令数或production廉价验证承诺。

精度增加只降低理想指数包络误差，不能消除实际保存gate的有限网格误差。
例如真实概率1/3与保存3/8的差恒为1/24；
再精确计算exp也不能让同一个保存表满足小于1/24的TV门。
需要改变表或网格时是新的显式输入/版本，不能静默替换本次原件。

## 8. 可实现接口与数据流

拟新增独立namespace heat_gate_origin_v1，保持全部已冻结reader源不变。
允许披露复用strict types/decoder、gate codec、独立OracleBudget和有理log基础；
不得导入producer的gate/posterior/word/row求解函数。

stable_exp_bounds(A,exp_bits,budget) -> 有理包含区间和真实分支/工作记录。
verify_gate_origin_bytes(task,parent,data,gates,reader_plan,budget=None)
-> 独立逐行eta、原始输入绑定、实际plan身份和来源精度门。
verify_ideal_field_bytes(同上,count_bytes,candidate_bytes=None,budget=None)
-> 重新调用来源核验及已冻结reference reader，
   合并理想收益、计数误差与fresh gap，并决定保留原父或接受实际候选bytes。

不得接收caller自报的verified eta/counts来绕过重算。
数学上gate与B无关，可以缓存；实际缓存复用须有已核验过程和一致
basis/encoder/data/time/grid/gate bytes身份，普通摘要对象本身不是证明。
初版bytes API始终重算，以避免未经认证缓存输入。

来源报告中的“verified”仅指绑定有理数据到理想heat gates的数值误差证明。
external_encoder_execution_verified、external_data_origin_authenticated、
producer_recipe_execution_verified、native_execution仍为false，economic_credit=0。
候选实际磁盘保存/读回由一次性外层记录，内存bytes API不冒称已经做磁盘IO。

## 9. 预先指定的小例与反例

以下是手算规格，不是执行结果：

A. 单component、单中心，查询恰在中心，全部指数参数0。
所有区间精确[1,1]，实际gate为1时eta=0。
readout(1/2,1/2)更新为(3/4,1/4)，label0，理想gain=log(3/2)，
来源费用为0。精确reference增益接线应保持该结论。

B. 单component、两个完全重复中心，alpha=(1/3,2/3)，查询在中心。
bar_p精确等于alpha；实际dyadic保存(3/8,5/8)。
eta=TV=1/24，即使wire自报TV=0也必须重算出该值。
max_joint_tv=1/32必须inconclusive；1/16可通过来源精度门。
若B=(3/4,1/4),(1/4,3/4)，label0，
理想概率5/12、reference概率7/16，差1/48。

C. 两component，各一个中心，a=(1/2,1/2)，G=1，
ell=sigma=T=1、t=1、x=0、centers=0和2。
局部gates都是1；外层真实pi0=1/(1+e^-2)>4/5。
把外层误存(1/2,1/2)得到TV>3/10。
忽略E_s或信任自报TV=0会错误接受；max_joint_tv=1/10必须不通过。

D. exp_bits=8时，A=0返回[1,1]；A=8返回[0,1/256]；
0<A<8最多48项。截尾区间保留未知正指数，没有把它定义成零。
负参数、float/bool、过大plan和不足预算均须拒绝并保存原异常。

E. 改变dataset的x、time或basis而保留旧binding，先在字节身份门拒绝。
若全部binding都显式更新，则是新输入，必须重新计算来源，不复用旧eta。
零权重行仍核验gates；W=0是本接口不接受的单独情形。

## 10. 本阶段交付与下一步

本稿闭合了可实现的数学路线：原始有理输入→严格exp包络→
实际gate误差→理想NLL/当前gap费用，且所有关键误差来自独立计算。
它没有宣称固定profile必然通过任意精度请求，没有新的训练质量或规模结果。

V1已有独立namespace核心源码、六组冻结手写fixture和准备记录；
只作逐字节读回、AST静态解析及持久化，科学导入/调用/测试仍为0。
首次执行必须自成新的单次受账任务，不混入原post-gate已经冻结的首跑；
首次科学执行由根代理安排，不能用准备或语法解析掩盖预跑。
