# 有限可观察历史上的 variance-F 与声明实数 logcosh-H 接合

SOURCE_ONLY；新增接口、证明和固定规格，未执行。旧 variance_history 五模块及其20项实际、已封 general-H 核和fixed16菜单全部保留原字。本稿增量是独立非线性准入、RHS位宽桥和有符号setup差界，不把已知F单调性重新命名为新的数学发现。

## C0. 精确目标、原实现与适用量词

条件风险目标保持
F_p(Y)=mu-beta*delta*(sqrt(1+v/delta)-1)，mu=sum p_iY_i，v=sum p_i(Y_i-mu)^2；
beta>=0、delta>0。非STOP后援为
Q_a(W)=H^{-1}(F_{p_a}(gamma_i W(h_i)-c_i)+delta*r_a)，
H(u)=a*u+b*logcosh(u)，a>|b|。
STOP直接给g，不再经过H或附加一个时钟。终态与STOP的质量/费用单位由输入合同声明。

HSpec的SOURCE_COEFFICIENT_REAL_LIFT与PROFILE_PARAMETER_REAL_LIFT严格保留不同a；DECLARED_RATIONAL_A_B是第三个明确目标。新接口不会将任意beta/delta、任意观察表和真实生成程序自动称作原R381完整operator。匹配原H系数只匹配H这一部分。原80步binary64逆、实际waveform MSE、参数/encoder/law桥仍未建立，输出相应flags为false。

每个“真实模型”m在一次证明中固定：它在全部可达和潜在可达的可观察历史上，给定与输入bands相符的条件p、gamma、费用、rate、终值和STOP值；这些量在基准策略与新策略的同一动作比较中相同。跨历史或跨字段可以相关。代码用各个box的外松上界，不宣称所有极值能由同一个模型同时实现，也不宣称rectangular鲁棒控制的等值。任何真实模型若满足全部合同，后续结论逐个对该模型成立。

有限历史树使用完整(action, observation)前缀、一父关系、预算/花费与有限horizon；没有以粗encoder cell取代全历史。隐藏世界状态仍需由真实条件联合law吸收。只有模态边际、机器标签、目录名或一个epoch字符串不能证明这些桥。参数、cost clock、utility与信息结构在整次分析和部署接受期内冻结；更新后原结果不自动继承。

## C1. 共同完整payoff盒

每个continue动作，先将所有child.domain、gamma区间和同事件cost区间作有理乘减，得到完整事件payoff区间。要求每一项都位于同一声明盒[A,B]，D=B-A且beta*D<=1。该盒覆盖基准、改进策略，以及两者的逐事件线性插值；不能只在已选point或已观察路径检查。

固定p时，记psi=sqrt(1+v/delta)>=1。方向dY的导数为
dF=sum_i p_i [1-beta*(Y_i-mu)/psi] dY_i。
因此每项密度q_i>=1-beta*D>=0，且sum p_i q_i=1。F在该完整盒上保序、平移等变，并位于min Y与max Y之间。等号beta D=1允许密度下界为0，不给严格增益传播系数。

这也给定量关系：若Y^+>=Y且整段在同盒，
F(Y^+)-F(Y)>=(1-beta D)sum_i p_i(Y_i^+-Y_i)。
这不是沿概率law的线性恒等式，也不是affine p*gamma性能差公式。

## C2. H根域、斜率和全动作准入

H'(u)=a+b*tanh(u)，全实数a-|b|<=H'<=a+|b|且下界正。对明确根域I=[l,u]可不额外求exp而收紧：
- b>=0、u<=0：m=a-b，M=a；
- b>=0、l>=0：m=a，M=a+b；
- b<0、u<=0：m=a，M=a-b；
- b<0、l>=0：m=a+b，M=a；
- 其余：m=a-|b|，M=a+|b|。
这些统一覆盖连接两个根的整段，不能用某个点的局部斜率代替。

每个含continue的历史必须有严格根域node.domain且包含在HSpec全域。给定一个动作的完整payoff区间，C1给coarse exact RHS：
r_lo=min_i Y_i.lo+delta*rate.lo，
r_hi=max_i Y_i.hi+delta*rate.hi。
先按C3向外压到统一dyadic网格，再使用已封严格H点包围证明
H(node.lo).upper <= compressed_lo <= compressed_hi <= H(node.hi).lower。
所有动作均须通过，不能仅认证基准/最终选中动作。失败表示“本有限域未认证”，不等于真实根必在域外。该门与终值/STOP域门按反向归纳给全部固定策略的不变域；所有策略值及比较插值的事件payoff均落C1盒内。

一般H模块内部仍使用其已封全局斜率和精度/工作门。上述符号收紧只用于本后继的比较与增益界，不改general-H源码或把其内部宽度常数偷换为局部m。

## C3. 大RHS的显式位宽桥

所有历史原输入Fraction遵守旧INPUT_BITS=256，工作Arithmetic仍有8192bit和200000次记账门。风险、LP和多次有理加法可能生成超过H外部512bit门的精确RHS；不能转float或以分子/分母截断伪装通过。

固定k=rhs_grid_bits，32<=k<=256。压缩算子为
C_k([r,s])=[floor(2^k r)/2^k, ceil(2^k s)/2^k]。
保留原exact band、压后band、各端向外误差及是否实际应用；每端误差非负且<2^-k。coarse admission总是用同一k压缩，actual RHS只有超过512bit时才压；未超过者精确原样传入。

C_k对区间包含关系保序。actual exact RHS包含于coarse exact RHS；所以无论actual走原样或C_k，都包含于已认证的compressed coarse RHS。H服务还逐次重新核此包含关系。压后分数仍必须<=512bit，否则拒绝；工作位数超帽亦拒绝，不能通过放松旧general-H的门来继续。

真逆落在输出band内。若actual压缩增加宽度e_lo+e_hi，一般H输出宽度保证为
(s-r+e_lo+e_hi)/(a-|b|)+2^-q。
这是继承RHS不确定度加数值宽度，不能将宽RHS报为q位点根。整个原exact RHS仍保留在压缩记录中。所有位宽门为有限运算之后的检查，未声称零临时分配或所有允许输入必能完成。

一个必要的固定测试可由三个互素奇分母构造：
q1=2^202-1，q2=2^202+1，q3=2^200+1；
均为合法<=256bit输入，p_i=1/3，Y_i=-1/q_i。
gcd(q1,q2)=1；其余两对分别由差5、3及q3对这些数的余数证明互素。
mu=-(q2q3+q1q3+q1q2)/(3q1q2q3)已约分，分母606bit。
beta=0、H=2u、k128时压后RHS恰[-2^-128,0]，逆恰[-2^-129,0]，不需要重算或近似这个大分数。

## C4. F的有限外包围与相关性

对概率box p_i in[l_i,u_i]且sum p=1，线性形式的最小/最大由旧精确mass-filling LP求得。事件payoff区间来自gamma*continuation-cost的四端乘积；负continuation不得只用gamma.lo。

先包围mu和m2，再用
v in [max(0,m2.lo-max(mu^2)), min(D^2/4,m2.hi-min(mu^2))]。
这是对每个真实模型安全的外包围。mean/m2的不同端点可能不能同时实现，因此可宽，不能称精确优化F over p。根使用原有整数平方根外包围；F的最终band与[min event.lo,max event.hi]取交，交集安全来自C1，不是随意夹断。之后加delta*rate并进入C3/H桥。

单原子或beta=0路径按原定义不需要风险sqrt，但非线性H仍按其真实声明求逆。对setup的单原子确定标量收费不要求将不同动作的费差重新塞入一条随机law；若实际setup费用本身是随机且与后续值相关，必须另给符合其真实语义的联合后援，不能借本接口的确定标量合同。

## C5. 基准、选择和非线性增益归纳

先对每个历史计算固定基准策略V_F的安全band，并用同一V_F后继band评价全部动作。只有
L(Q_a(V_F))-U(V_F)>0
才替换基准动作；取最大的已证明正margin，按输入动作次序稳定处理相等。否则精确沿用原动作、令local margin=0。这个0依赖同一实际operator和没有遗漏选择费；不免费豁免新增selector工作。

终态共用同一真实终值，G=0。选中STOP的增益下界等于local margin。对选中continue，若child G_i已非负有效，真实gamma>=gamma.lo及C1给
Q_a(V_+)-Q_a(V_F)
>= (1-beta D)/M_h * sum_i p_i gamma_i G_i。
对概率box取精确线性最小，得到
G_h=local_margin_h+(1-beta D)/M_h * min_p sum_i p_i gamma_i.lo G_i。
这里正增益才使用gamma.lo。beta D=1时传播项可能为0，但选择margin仍有效。H逆的下增益系数是1/M，误差上界常用1/m；两者不可交换。

与C4的候选完整值band独立核G_h<=U(V_+)-L(V_F)。若不一致应拒绝，不将两者夹成伪证据。这个检查不能代替归纳证明，也不因为宽界重叠而声称“确无改善”。

## C6. 共同setup和负差的正确单位

可选setup是明确的共同外层：
Z_F=H^{-1}(V_F-C+delta*r_s)，
Z_+=H^{-1}(V_+-C-E+delta*r_s)。
C和r_s在同一真实模型、同一episode比较中完全相同；E是候选新增确定标量费用，全部区间与setup根域事先冻结。setup两条完整RHS由root.domain/cost/rate的完整盒认证。STOP已发生的费用不退还；对所有fallback仍实际发生的E不能置0。

共同C与r_s先在RHS差抵消：
d=V_+-V_F-E。
于是 d_lo=G_root-E.hi，
d_hi=U(V_+)-L(V_F)-E.lo。
对同一setup根域斜率m_s,M_s，定义单调分段函数
lower(d)=d/M_s (d>=0)，d/m_s (d<0)；
upper(d)=d/m_s (d>=0)，d/M_s (d<0)。
净增益band为[lower(d_lo),upper(d_hi)]。严格正lower才支持该声明费用后的条件改进；strict upper<0才证明该声明费用使候选更差。值区间中的共同费用不确定度仍保留，不因差中可消去便删掉实际账本。

负差除M作lower是错误的。取H(u)=2u+logcosh(u)，负域[-4,0]有m=1、M=2；基准setup RHS0、新RHS-2。因为H(-1)=-2+logcosh(1)>-2，新根严格<-1。若把d/M=-1当lower就失真；正确有符号界是[-2,-1]。该例同时表明不能用H^{-1}(d)代替两个逆值之差。

## C7. 原H=2u父节点反例仍适用

令beta=1/4、delta=1、p=(1/2,1/2)，基准两个后继值均-1/2；仅左后继通过合法STOP改善到-1/4。旧父值-1/4，新父值=-1/16-sqrt(65)/64，真增益(12-sqrt(65))/64。
直接套affine条件均值增益会给1/16，严格高估真增益。共同D=1/4给本算法15/256下界，安全且偏保守。这个人工构造复用于新接口接合，不是新数据或新真实模型成绩。beta提升到4使beta D=1，传播下界0仍合法；超过4应在风险或H运算前拒绝。

## C8. 有限资源、调用范围和失败前缀

新上限32历史、每历史4动作、每动作4事件、horizon4。旧原语与其位宽/算术门不放宽。宽松计数：至多128个continue动作的基准逆、32个选中动作逆、2个setup逆；node域端点评价至多64加setup2，总public H calls<=228<256。一般H每调用仍有自己的1m Grid门，全局另限256m。最宽松H点<=162*152+66=24690。继续风险最多两次isqrt/backup，最多320；setup单原子不做风险sqrt。均为上界，不是预计实际次数或时长承诺。

HAccess保每次公共调用entered/returned、完整nested journal、当前label及工作已知/未知前缀。跨模块计数保持区别：H函数成功返回后若后续记账失败，H returned仍true，整个历史analyze不得COMPLETE。外层analyze一开始挂caller-owned journal，失败保根本异常与已完成历史/backup/gain/压缩行，不重新运行旧affine kernel或旧20例取得“参考”。

五新Python自然均<500行。源码合计远低于1MiB。初次物理资格前仍需冻结解释器/owner/全依赖、独立参考规格、输出容量和完整原流；本稿没有授权任何实际执行。

## C9. 不闭合的部分

1. 这些是输入条件满足时的每模型界，不是对真实未观察joint law、全部NN参数或任意物理控制的全局最优证明。
2. 简单字符串IDs和FULL_OBSERVABLE_HISTORY声明不建立真实encoder/信息/费用桥。
3. 实际原R381的80步float逆与本实数H需独立FP比较；原payoff若来自机器波形MSE也需另接score误差。
4. 多时刻或事件依赖的新selector费用必须事先入同一operator；一笔固定setup E只能覆盖其明确的固定收费模型。
5. 区间/LP舍弃依赖可能使严格改进无法认证；不能把这种结果改名退化最优，也不能放宽域、βD或512bit原门来制造成功。
