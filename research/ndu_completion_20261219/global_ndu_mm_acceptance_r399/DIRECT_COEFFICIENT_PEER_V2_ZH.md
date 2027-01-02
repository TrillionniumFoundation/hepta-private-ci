# 同一五u64核的直接系数嵌入：自适应辅助参数V2独立数学审阅

状态：纯数学与源码独审，SOURCE_ONLY；未导入、AST解析或执行新binder、资格菜单、模型或HIA。历史仿射稿 df09a397c4543c315c86301c2d057ba77e5a2385 完整保留。新源码 fixed_hia_mm_embedding.py 为 Git 19d731733f8a7e5327afbd21051ee301a81a0b41，11888 B / SHA256 1710b948f336fe4129c775aeac41f18a8dd81c8ae42d1764658d4c3b61458c1e，已全文读取。

## 1. 原目标及必须保持的对象

固定原全局终值目标
J(Y)=mu-b delta(sqrt(1+v/delta)-1)，
其中b>=0、delta>0、mu=E[Y]、v=Var(Y)，两侧终值均在同一[L,U]。
固定同一辅助参数rho=(eta,lambda)，lambda>0。令
f_rho(y)=y-b(y-eta)^2/(2lambda)，
G_rho(Y)=E[f_rho(Y)]+b delta-b delta(lambda+1/lambda)/2。
比较两侧时rho常数抵消。记原二阶矩q_i=E[Y_i^2]、c=1+b eta/lambda，则
Delta G=c(mu_1-mu_0)-b(q_1-q_0)/(2lambda)。        (1)

当前有限参考入口还继承原beta/delta/eta/lambda、atom、费用、来源、位宽及操作数门。数学lambda>0不自动扩展原源码lambda in [1,64]等范围。
两个law必须属于同一目标、单位、输入/样本轴、费用放置及版本合同。代码读取声明，不认证它就是现实执行law。
以下编码参数由同一b,eta,lambda,L,U产生，不能两侧分别取不同C或k后直接相减。

## 2. 直接编码及负号处理

定义
k=16c/15，C=max(kL,kU)，
M_i=C-k mu_i，Q_i=(4b/lambda)q_i。                 (2)

mu_i in [L,U]给min(kL,kU)<=k mu_i<=C，不论k符号如何都有
0<=M_i<=M_max=C-min(kL,kU)=|k|(U-L)。
因q_i>=0且b>=0，还有
0<=Q_i<=Q_max=(4b/lambda)max(L^2,U^2)。              (3)

C可以为负，不违反无符号输入合同：它只在有理中间计算出现，送往u64的是M、Q及扣减。例如b=0,L=-2,U=-1,mu=-3/2，得到c=1,k=16/15,C=-16/15,M=8/15>0。

精确展开：
[15(M_0-M_1)+2(Q_0-Q_1)]/16
=c(mu_1-mu_0)+b(q_0-q_1)/(2lambda)
=Delta G。                                         (4)

M、Q是编码坐标，不要求是同一随机变量的两个矩，更不要求来自某个新负终值Z。原五u64核只实现整数谓词。host证明(4)且绑定原law即可复用。
不能把这两个坐标送给要求共同Z或PSD/variance语义的其它接口，也不能声称目标变成J(Z)。

## 3. 边界、共同支持和V1的区别

b=0时c=1、Q=0，映射没有除以b；c=0时k=C=M=0，纯Q差仍成立。c<0时必须取max(kL,kU)，不能固定取kU。
例b=lambda=1,eta=-2,box[-3,-1]：c=-1,k=-16/15,C=16/5；错误取kU会给合法mu=L一个负M。
旧仿射量h=lambda/b+eta-U在V2完全不用，h<=0不构成新拒绝条件。b<0或lambda<=0不在本证明内。

Q_max是完整支持的保守界，不声称所有M/Q组合可同时实现；真实矩仍由原finite atom witness归约，两个合法摘要不能代替joint admission。
纸面例：上述负c参数、旧Y=-2、新Y=-1时Delta G=1/2；编码M_0=16/15,M_1=32/15,Q_0=16,Q_1=4，式(4)为-1+3/2=1/2。本例未执行。
本单步MM恒等式不需要b(U-L)<=1；该条件属于另外的单调传播或组合凹性论证。

## 4. 原目标gap和真实误差合同

原精确gap：
A_i=J_i-G_i=b/(2lambda)[(eta-mu_i)^2+delta(lambda-r_i)^2]>=0，
r_i=sqrt(1+v_i/delta)。

若旧mu精确且原平方witness给r_0 in [rlo,rhi]，可取
Abar_0=b/(2lambda)[(eta-mu_0)^2+
 delta max((lambda-rlo)^2,(lambda-rhi)^2)]。         (5)
这是原目标gap，不在编码坐标上另建gap，不需新sqrt调用。
若mu本身为区间，也须对均值偏移平方取两端点最大值。

原源码约束辅助lambda in [1,64]，允许真实root上界超过64。lambda_star>64时正确非零(5)仍支持单步比较，只会阻碍要求lambda误差O(alpha)的渐近接触；不新增root<=64拒绝规则。

若Ghat_i是近似，必须有|Ghat_i-G_i|<=e_i，并且Abar_0确实覆盖真实A_0。仅有G误差不能证明真实旧gap；declared law算术通过不能升级成真实encoder/law/账本准入。
q_extra>=0是原单位中的另行扣减，tau>=0为阈值，则
J_1-J_0-q_extra-tau
>=Ghat_1-Ghat_0-Abar_0-e_0-e_1-q_extra-tau。         (6)

若q_extra代表确定的额外终值费用，现金平移J(Y-q)=J(Y)-q解释该扣减。随机额外费的期望不能一般替代风险变化；应将费用纳入各atom净终值或另证J损失上界。一个声明的Fraction不等于实际已结算账单。

## 5. 同一五u64谓词和量化损失

S是精确正整数，B=Abar_0+e_0+e_1+q_extra+tau。
按原核顺序：
m_0=floor(S M_0)，q_0=floor(S Q_0)，
m_1=ceil(S M_1)，q_1=ceil(S Q_1)，d=ceil(16S B)。
定义L_int=15m_0+2q_0，R_int=15m_1+2q_1+d，K=L_int-R_int。
全部u64 checked-add成功且K>0时，
J_1-J_0-q_extra-tau>=K/(16S)>0。                   (7)

五个有向舍入余数均在[0,1)，精确相减给
0<=16S(Delta Ghat-B)-K
=15(r_m0+r_m1)+2(r_q0+r_q1)+r_d<35。
所以
0<=Delta Ghat-B-K/(16S)<35/(16S)。                 (8)
35是通用安全界，本稿不声称每个受约束law族都能逼近它。b=0或c=0等特殊情形有误差项为零，无需修改核。

代理净下界Delta Ghat-B>=35/(16S)足以推出K>0。真实改善可能被旧gap、评价误差或舍入遮住；false、tie、overflow、拒绝均不是退步证明。
原UNKNOWN费用或误差继续KEEP_UNRESOLVED，不能填零或无来源的“大数”。

## 6. native完整支持范围

B64=2^64-1，m_max=ceil(S M_max)，q_max=ceil(S Q_max)。
本版充分门为各词u64且
15m_max+2q_max+d<=B64。                            (9)

计算15x的原checked-add链为2x,4x,8x,12x,14x,15x；2q=q+q。非负中间量受最终侧分数支配，故(9)界住每个实际加法。
单词合法不等于总和合法；overflow只能拒绝或trap，不能作为true。
(9)是对整个共同支持的保守准入；M_max/Q_max不必同时可达，不影响充分性。

由ceil不小于原值，
S[15M_max+2Q_max+16B]<=B64。                        (10)
方括号严格正时S有有限上界。删除h/s限制没有删除有限字长的统一精度限制，也不自动实现alpha趋零的任意精度poll。特殊实例实际舍入可为零，(10)不声称每个实例有正误差。

## 7. 位宽、操作预算和源码接合

保持exact Fraction的256bit结果门、8192 checked操作门及原finite atom/费用上限。C为负不是拒绝理由；M、Q、support和deduction进入整数舍入时才要求非负。
float、bool冒充整数、不同版本/结构、负extra按原类型合同拒绝。

令H(x)=max(bitlen|num(x)|,bitlen den(x))，有
H(x*y),H(x/y)<=H(x)+H(y)，
H(x+/-y)<=H(x)+H(y)+1。
输入<=256bit不保证后续成功。结果门是算后拒绝，瞬时交叉积可到512bit，加法分子可到513bit。

对当前V2计算顺序，设已验证的原矩、参数、box、roots、errors/extra/tau高度<=B0，S高度<=H_S：
H(c)<=3B0+2，H(k)<=3B0+11；
H(M),H(M_max)<=8B0+23；
H(Q)<=3B0+3，H(Q_max)<=4B0+3。
原MM顺序的Abar可用11B0+7，总扣减B可用15B0+11，16SB可用15B0+H_S+16。
原core gain扣extra/tau可用24B0+19；通过u64门的|K|<=B64，故H(K/(16S))<=H_S+69。
最后精确quantization_loss可用24B0+H_S+89。
B0<=5,H_S<=41使最后界<=250，其余更小。这是保守充分子域，仍需原law归约、根、参数、u64门；不把原合同缩成5bit，也不保证任意256bit输入通过。

V2全成功外层计数：coefficients13，support scaled2，两role各3坐标+2scaled共10，deduction total5、denominator1、scaled deduction1，最后lower/join共5，合计37。
每侧原law最多64*(8+7)+2=962，原MM core48，故总上界1924+48+37=2009<8192。derived_operations cap128也足够。
这是静态checked-op上界，不是执行结果、总CPU或JSON/hash成本上界。

已逐行核V2：
- 原adapter由函数直接调用，不接伪造raw receipt；unknown提前保留原hold。
- 原root、actual-anchor gap、误差与完整comparison身份不动，四原依赖字节不变。
- coefficients逐值保存；offset可以负；M/Q支持与原矩一致。
- role dict在计算前挂载；linear_mean、M先于Q保存；current_role保留未完成role。
- 每个成功Work.op返回都进入derived_operations；失败op由原Work保留操作数与bit状态。
- 七舍入是两support加四坐标加deduction；整数round先append再核u64。
- 原净下界与rounded_lower的exact差严格落[0,35/(16S))；接受不能加强原core的接受。
- 最终preimage绑定原comparison、原gap/errors、extra/tau、box/S、全部系数/坐标、Core SHA及words。
- 所有physical admission、native_calls、activation flags保持false/0。

上述范围内未见确定阻断。现有位宽拒绝仍是合法域拒绝，不能改成降精度以通过。

## 8. 一个进入candidate role后的真实位宽拒绝路径

以下是纸面推导的固定合法前置，不是本审阅实际执行：
p=2^127+1，t=2^127+3；
同一单atom轴、count1，旧确定终值0，新确定终值-p/t，费用0；
b=delta=lambda=1，eta=0，box[-2,0]，原root=(1,1)，S=1，extra/errors/tau=0。
两侧的来源及政策文档仍须按原接口完整提供，不能只传本文数字。

gcd(p,t)=1且t奇。新mean=-p/t为128bit，q=p^2/t^2的分子分母均255bit，variance=0。
原core差为
Delta G=-p/t-p^2/(2t^2)=-p(2t+p)/(2t^2)。
分子、分母均256bit，旧gap0；原core的所有本例中间结果不超过256。
这里p(2t+p)=3*2^254+10*2^127+7<2^256，
2t^2=2^255+12*2^127+18<2^256。
原支持、根及输入域均成立。

V2系数c=1,k=16/15,C=0,q_factor=4；
support_M=32/15、support_Q=16，两个支持round为3和16。
baseline坐标和整数词完整返回0。
candidate的linear_mean与M=16p/(15t)已经返回；随后Q=4p^2/t^2的分子为2^256+2^130+4，恰257bit，t奇且互素不能约掉因子。
因此在candidate Q的mul结果门抛出“fraction bit bound”。
期望保存：adapter_returned与core_returned、baseline完整坐标/round、current_role=candidate、新mean/raw_second/linear_mean/M、未出现Q、原Work current_operation与maximum_fraction_bits=257。
V2按源码确实先保存这些前缀；需后继唯一实际资格验证，不能将本纸面路径冒充actual。

这是新直接编码的专用例。旧V1使用a^2的late-bit例保留历史，不沿用成V2执行结果。

## 9. 与无BP正生成方向poll接合

设原固定J光滑且梯度为L_grad-Lipschitz；有限unit方向集cosine measure mu_D>0，完整被轮询邻域均可行。每个方向完整得到
L_d<=Delta J_d，0<=Delta J_d-L_d<=kappa alpha^2。
若所有L_d<=tau_poll alpha^2，选与grad夹角最有利的方向并用Taylor下界，得
||grad J(x)|| <=
 (tau_poll+kappa+L_grad/2)alpha/mu_D。               (12)

新编码量化项为<35/(16S)。要继承(12)，必须使35/(16S)<=e_q alpha^2；固定S的常数不能写成O(alpha^2)。
原MM oldgap上界和新gap、两侧完整G区间宽、额外扣减也须分别有二阶界。
若每侧仅有绝对误差e_i，则
0<=(G_1-Ghat_1)+(Ghat_0-G_0)+e_0+e_1<=2(e_0+e_1)；
精度预算须计两倍绝对误差，或直接计完整区间宽。

原b/delta及policy目标law保持固定；辅助eta/lambda可以随步骤可预测更新。直接编码不会再因h<=0丢方向，但位宽、u64、UNKNOWN、不可行或资源失败仍可能造成未完成；这些不是完整失败poll。
lambda<=64的接触限制与式(10)限制的S精度仍在。有限实现只能给其可实现精度结论，不能仅凭同一Core支持动态eta/lambda便宣称无限精度驻点算法完成。

成功以严格tau_poll>0为阈值、真实J有上界时，固定alpha不能无限成功；仅在每次完整失败都缩步、成功保持步长、终止/覆盖等前件下，才推出失败子列alpha趋零和驻点。边界约束须改用相应可行方向结论；一般共享NN类不自动满足全邻域覆盖。
本稿不声称NN全局最优，不把未知执行成本或物理停止证据当作已解决。

## 10. 独立结论及来源边界

V2是原Delta G到同一15/2整数谓词的直接系数重写，删除V1的h>0、b>0与s缩放限制，支持b=0、c=0、c<0、负C。原目标、oldgap、真实误差/费用与law前件不变。
该五词可交给已验证Core；本binder自身没有调用该Core，也未做政策或参数激活。Core历史SHA/run仅是既有来源引用。

四原模块已全文读且全字重核：
joint_moment_state.py 11423 B / 1287a5be501790bb2409adc2c90a96637917ff242bdcc7b8eb0910a7c60141db；
cell_terminal_law.py 9434 B / 5d98a7aaaee7f39e572328a52e1c88f27834954558301d696260b18b208bca07；
cell_global_mm_adapter.py 8069 B / b49b74c7bea7597700e22313c2b446241250ab61c5b5b3fd6a386ff4a6ddd34c；
mm_acceptance.py 16110 B / 58c87f07884e8b49b33de9bbdc63d1f5369751826f6219c4fd5d4aa129d5bc30。

本文独审结论限于这些原字和新11888字节源码。无新候选执行、无AST/import、无数值资格、无HIA/模型/H调用；下一次实际资格应使用独立冻结身份并保留所有拒绝前缀。
