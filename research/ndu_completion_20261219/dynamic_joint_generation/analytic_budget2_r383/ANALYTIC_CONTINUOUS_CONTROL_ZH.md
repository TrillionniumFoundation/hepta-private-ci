# 受限 gate×allocation 族的解析连续控制基准

状态：SOURCE_ONLY。明确构造的单节点数学基准；0算例程序、模型、Torch、风险核、isqrt、H逆、训练、native或provider执行。不重放joint/G002，原normal-plan仍UNKNOWN且不再H轮询。

## 1. 固定目标

budget2；w∈[1/4,3/4]，四rates a0,b0,a1,b1∈[1/8,7/8]，x∈[0,1]。latent h给定后，两个成功位是独立Bernoulli(a_h x)、Bernoulli(b_h(1-x))；latent权重(w,1-w)。budget2不删除11，Z=1。完整mask顺序00/10/01/11，保留零质量原子。

固定净payoff Y=(-1,-3/4,-3/4,-1/4)，已含本构造声明的同事件费用。不再叠加composite_costs的MAC tariff，也不将这些数字称为真实生成器质量或真实硬件费用。本节点无新增exposure u，U为单点。

Q(g,x)=H_s^{-1}(F_beta,delta=1(P_g,x;Y)-1/64)。
本结论只优化该gate×x继续族；STOP未给。若同合同允许FixedMask11，它属于更大的可行域，会严格支配本随机族，详见最后一节。

原源均全文读取：
composite_training.py，10670 B /136e7790623644ff0c12000c5f61e4b007172d13096d882ad9c29c51b37027b9；
composite_refinement.py，10348 B /f85071d42807b532c251b788cc22be0bac098c1a858c2ce69c3ce6fdac7760b7；
composite_costs.py，4332 B /a5e6bd85b13e32e1f488d2f59ddcf2e8c91d02516e87cd1f471dcb0626cefa24。
三件来自PUBLIC blob 4b0b8e23593b0e251dbfad56daf0d99ca08a5ebd。
training_implicit_ndu.py：e24be0aae02ec02382e52550e06acbc50ba30943，6473 B /b74950b89cdd5c33861a2c9a80058d53cc1acd85b141270022c54376c145aa7f。

## 2. 原机器系数的精确提升

原PROFILE=Profile(1.0,0.02,0.005,0.1,4.0,0.02)，tick=-1.0/64。本目标保留binary64原字：
delta=1；
rho=5764607523034235/288230376151711744；
lambda=5764607523034235/1152921504606846976；
beta=3602879701896397/36028797018963968；
bound=4，rate_bound=rho，r=-1/64。
不得以1/10、1/50、1/200替代对应原字。

原_h先按Python浮点形成1.0+delta*rho和delta*lambda，因此source-coefficient实数目标为
H_s(z)=A z+B logcosh(z)，
A=2296835809958953/2251799813685248，
B=5764607523034235/1152921504606846976。
A比“1+精确提升rho”大5/288230376151711744；B在delta=1时等于lambda原字。不得改用parameter-lift目标。严格实数logcosh也不是宣称Torch sinh/log1p的机器实现逐位相同。

在[-4,0]上，
m=A-B=1170215327175949701/1152921504606846976>1，
m<=H_s'(z)<=A<33/32。
共同payoff盒[-1,-1/4]的signed-density保序给F∈[-1,-1/4]，故R=F-1/64∈[-65/64,-17/64]。又H_s(-4)<=-4m<-4，H_s(0)=0，全部真RHS的唯一根均在[-4,0]，无需信任机器residual。

## 3. 共同耦合证明任意rates被上端支配

令latent h保持原(w,1-w)，共享独立U_image,U_speech∼Uniform[0,1]。原mask为I=1[U_image<=a_h x]、J=1[U_speech<=b_h(1-x)]；比较mask使用同一h/U，把四rates全换成a=7/8。比较mask逐坐标不小于原mask。

Y(I,J)=-1+(I+J)/4+IJ/4，单bit增量至少1/4。沿原/比较payoff的线段Z_s仍在[-1,-1/4]，原F方向导数密度
d_s=1-beta*(Z_s-EZ_s)/sqrt(1+Var Z_s)
>=d0=1-3beta/4
=133306548970166681/144115188075855872>0。
d_s是相对p的密度，归一权重为q=p*d_s。

对非负payoff差Delta，积分得F(high)-F(original)>=d0 EDelta>=0，保留latent引入的相关结构，没有把两个边际独立化。共同tick与递增H保留支配。

定义D(g,x)=x[w(a-a0)+(1-w)(a-a1)]+(1-x)[w(a-b0)+(1-w)(a-b1)]。
耦合给EDelta>=D/4，再用H_s'<=A：
Q(high,x)-Q(g,x)>=d0 D(g,x)/(4A)。
若0<x<1且任一rate未到上端，w和1-w均>=1/4使D>0，支配严格。端点未分配模态的rate可无影响，不能声称在那里每个rate都严格改进。

## 4. 全高rate族的唯一最优allocation

四rates均为a=7/8后，两个latent的条件law相同，故w无关。令t=x(1-x)∈[0,1/4]，
q00=1-a+a²t，q10=ax-a²t，q01=a(1-x)-a²t，q11=a²t。

净payoff的两个矩为
mu(t)=-1+a/4+a²t/4=-25/32+49t/256，
M2(t)=1-7a/16-a²t/16=79/128-49t/1024，
v(t)=7/1024+1029t/4096-2401t²/65536。
mu'=a²/4，v'=-a²(1/16+mu/2)。设psi=sqrt(1+v)，
dF/dt=a²[1/4+beta(1/32+mu/4)/psi]
>=c_t=a²(1/4-7beta/32)>0，
因为mu>=-1、psi>=1且beta<1/8。该保守下界与根节点原提议一致。

t的唯一最大值在x=1/2，因此Q(high,x)唯一最大allocation为1/2。结合上一节的严格rates支配，完整最大控制集合恰为：
x=1/2，a0=b0=a1=b1=7/8，w任意取[1/4,3/4]。
唯一的是allocation与四个rates；w是平坦方向，不应把整个gate也称唯一。

还得到对任意g,x的全域定量证书：
Q*−Q(g,x)>= (c_t/A)(x-1/2)^2 + d0 D(g,x)/(4A)。
这同时保持allocation偏离和rate不足的误差；没有只核有限几个角点。

## 5. 精确STAR与EDGE期待

|量|STAR，x=1/2|EDGE，x=0或1|
|---|---|---|
|raw|81,63,63,49，各除256|x=0为(1,0,7,0)/8；x=1为(1,7,0,0)/8|
|mu|-751/1024|-25/32|
|M2|2479/4096|79/128|
|variance|70623/1048576|7/1024|
|sqrt(1+variance)|sqrt(1119199)/1024|sqrt(1031)/32|
|mu+r|-767/1024|-51/64|

所以R_STAR=-767/1024+beta-beta*sqrt(1119199)/1024；
R_EDGE=-51/64+beta-beta*sqrt(1031)/32。
两端点相同是一条真实对称恒等式，未来只构一份EDGE风险带，不把共享结果算成两次独立科学调用。

由beta<1/8得c_t>2793/16384，A<33/32，
Q_STAR-Q_EDGE>931/22528>1/25。
最后这个宽裕的严格分离，可作为未来四个H点逆输出的固定期待，不需新增第五个H逆。

这些是手工推导的精确期待，不是已运行结果。没有对既有joint/G002重新前向、重新选择数据或补造梯度。

## 6. 未来四个inverse RHS的有限合同

只准备，不执行。固定radical精度P=128。对STAR取(N,d)=(1119199,1024)，EDGE取(1031,32)，预定各做一次整数平方根
K=floor_sqrt(N*2^(2P))，
并独立核K²<=N*2^(2P)<(K+1)²。
这给psi∈[K/(d2^P),(K+1)/(d2^P)]。
保留原beta和mu+r，形成
R_lo=mu+r-beta*((K+1)/(d2^P)-1)，
R_hi=mu+r-beta*(K/(d2^P)-1)。

冻结顺序只有STAR_LO、STAR_HI、EDGE_LO、EDGE_HI四个有理RHS；每个都是一次严格H_s点逆。相同A/B、源profile、clock和[-4,0]域；点逆目标宽2^-82，最终STAR/EDGE外带各要求宽<=2^-80。

若四次分别返回[L_slo,U_slo]、[L_shi,U_shi]、[L_elo,U_elo]、[L_ehi,U_ehi]，真值外带分别取[L_slo,U_shi]、[L_elo,U_ehi]。风险RHS宽分别为beta*2^-138和beta*2^-133，分别小于2^-141和2^-136。逆斜率m>1，故组合外带宽<2*2^-82+2^-136<2^-80。

最大未来radical整数为277bits（STAR），EDGE为267bits；K上界分别139和134bits。外送有理RHS分子/分母可统一以194bits为保守上限，远低于既有2048bit外部有理门。这只是有限算术规模，不是运行时间/物理CPU实测。

固定期待：
- 两组raw归一、完整四mask、所有矩与本表精确相同；
- 两个平方夹逼，四个RHS都在[-2,0]，R_lo<=R_hi；
- 严格点逆全部使用source-coefficient H；每个点带保根且宽<=2^-82；
- STAR/EDGE组合带宽<=2^-80，STAR.lower>EDGE.upper+1/25。
最后一项由真差>931/22528，两个组合带合计误差<=2^-79及931/22528-1/25=747/563200推出。

四逆输入是risk严格带的端点，不是四个新的模型动作。H核内部实际计算/失败前缀仍须由原已审实现记录；不得把四调用计数当作其内部工作量。未来入口必须绑定已验严格H源码与实际接口、原源前后pin和完整输出。本证明包不派owner、不改原核、不用浮点residual替代严格区间；具体执行资格留给根节点审完接口后。

## 7. 更大动作集中的FixedMask11及训练含义

本构造若按原合同允许同成本FixedMask11，其单原子F=-1/4，R_det=-17/64。任意受限随机gate族均有q00>=1-7/8=1/8>0；因此mu<max Y=-1/4，且F<=mu<-1/4。共同tick/H给Q(g,x)<H_s^{-1}(-17/64)。所有四个确定mask中11也最高，因此同一完整固定payoff节点的最佳继续值就是这个确定动作值；不需要新增H调用才能证明支配关系。

尤其Q_det-Q_STAR>=(495/1024)/A>0，因为-1/4-mu_STAR=495/1024且风险惩罚非负。该解析对比不进入本次四端点的执行菜单。STOP尚未给出；若将来给合法STOP值g_stop，则完整节点值还应与g_stop取max，不能先把它假定为劣势。

门控训练可以用本基准检查：rate不足应有正确上升方向，全高rates下w成为平坦方向，x最优在内部。它不能把“胜过x端点或少数弱基线”写成胜过完整动作集，也不能把解析teacher误记为共享NN训练收益。真实动态选择应在每个状态比较所有合法确定/随机动作与STOP，并保留真实费用和目标访问边界。

这个确定11优势来自当前固定payoff基准。真实decoder/评价/目标有外生联合不确定性时，确定动作仍可能有非零风险；同情景exposure u或影响动力学/成本的资源分配仍可非平凡。本反例不否定整个NDU多模态架构，只限定该受控随机化子族可宣称的收益。

## 保留范围

以上都只是构造单节点、原系数实数目标的证明与未来有限资格规范。没有真实自然joint数据、完整encoder状态充分性、共享策略可实现性或未消费heldout改善结论；没有新模型调用、科学重放、provider关闭或H恢复操作。

