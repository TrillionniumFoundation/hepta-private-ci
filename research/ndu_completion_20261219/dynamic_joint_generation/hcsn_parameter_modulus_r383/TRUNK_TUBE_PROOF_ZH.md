# 可编辑共同主干：原 raw32 HCSN 的稳定三角误差递推

状态：SOURCE_ONLY。本稿不运行模型、Torch、H、provider、原任务或旧模量菜单。保留原四个均匀全48半径0、2^-24、2^-32、2^-40，以及T0图像784/25reads、T1语音4096/128reads、T2语音33/2reads。旧统一界的饱和负结果原样保留。

## T0. 冻结对象与新增范围

原model.py13012 B/SHA2563e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3，原Q2 stream30949/cbbcbe9a…，原Q2资格源e9cd464dad0b6bdecabe044c3a2c89d238ea32f8（41438/a692fe9d…）均固定。原完整48范数接口11141/f5bc884b…不改。

新意是利用真实图中“同层输入决定rates，旧状态只走三角仿射；第二层不反馈第一层”的结构，在同一个共享θ家族上给稳定传播。不是把先前末层四张量的界扩大措辞。

每模态24张量全部可声明相同原均匀半径。影响raw32末端state-only输出的16张量为：第一block的drive/time/gate/out八个，第二block的drive/time四个，decoder两层四个。两模态共32个。另16个包括不调用的input_projection/ContextHead，以及实际执行但不进入state-only decoder的最后block gate/out；它们保持完整参数身份、费用、实际成功/finite guard义务，其末端值敏感度为零不等于免费或任意机器准入。本稿没有把这16个半径偷偷置0。

数学模型是原字面系数的实数提升，θ在全部ticks、输入和对比history上固定。原loader仍只准入原checkpoint；此参数家族不是修改已运行对象的授权。所有图像/语音source、48绑定和配置均在SOURCE_MAP列出。

共同输入/动作history是核心前件：每tick相同raw32 memory token、相同地址和已固定的完整消费长度；初始四快态均1/2。若控制器因θ而改地址、STOP、mask、随机law、clock或费用，需另加相应闭环误差，不能直接套本稿。

## T1. 明确 .05/.95 的提升对象

原duration表达式是dt_min+(dt_max−dt_min)*sigmoid(time_pre)。在所声明binary64 source-coefficient实数提升下：
d0=3602879701896397/2^56，
c=4278419646001971/2^52，
t=d0+c*σ(v)。
其中c是原binary64减法所得span，不是提升后再精确计算1−d0。两者相加
d0+c=1−3/2^56<1，且d0>=1/20。
因此
1/20<=t<=1， |Δt|<=c|Δv|/4。                     (T1)
源码使用c/4，不静默换为十进制.95或更改实际dt。若采用另一个“先提升profile再相减”的数学目标，应另列而不能混用。本稿不改变NDU的delta、elapsed-time定义、read/生成clock或费率；这里t仅为原神经流内部duration。

原residual_scale固定且<=1。误差式可用上界1，不需要把其实际源值替换为1。

## T2. 同rates的真实状态收缩

每通道固定call=c0、put=p0、hit=h∈[0,1]时，原理想积分流满足
a'=1/2−(1/2+h)a，
b'=(3/4)[−b+(3c0+9p0)/16+h a/4]。
[0,1]^2为不变域。两初态在共同rates/时间下的差满足矩阵
A_h=[[-3/4,3h/16],[0,−(1/2+h)]]。
其∞对数范数为
max(−3/4+3h/16,−1/2−h)<=−1/2。
故每通道2维状态映射的∞算子范数<=exp(−t/2)。32通道是块对角组合，同样成立。不同通道duration不同也不破坏统一上界：
exp(−t_i/2)<=1/(1+t_i/2)<=40/41。                 (T2)
这里没有把rates或time不同的两个模型误称同rates。其差另列forcing。

## T3. rates/time参数forcing

沿已证明的原通道全域界，
|Δcall|<=4D， |Δput|<=3D/2， |Δhit|<=3D/4，
D为drive_pre的∞差。同状态的向量场差满足
|Δf_a|<=3D/4，
|Δf_b|<=[(9/64)4+(27/64)(3/2)+(3/16)(3/4)]D
       =(171/128)D。
取K=171/128。变分常数公式及收缩核给相同duration的状态差forcing
<=∫₀ᵗexp(−(t-s)/2)K D ds<=t K D<=K D。           (T3)
若reference b略超[0,1]而a仍[0,1]，该rates差式仍成立，因为−3b/4项在同状态比较中相消。

改变duration时，reference理想路径在b∈[−ζ,1+ζ]、a∈[0,1]。逐项有|1/2−(1/2+h)a|<=1；S=(3c0+9p0)/16+ha/4∈[0,1]，所以|f_b|<=(3/4)(1+ζ)<=1，只需ζ<=1/3。T4中的ζ=83J/3确满足此条件。因此时间forcing<=|Δt|<=c D_time/4。先比较共同时间的rates，再比较同一流的两个时间即可；没有将不同钟当同一流。

于是同一前态的理想一步参数/输入forcing可取
F=K D_drive+(c/4)D_time。                          (T4)
还可和共同状态直径取小。程序保留每一步的两个D，未从训练梯度或均值误差代替它们。

## T4. literal near、状态盒与不可省略的跨界项

原near多项式P(z)=1−z/2+lift(1/6)z²−z³/24，
z=(h−1/4)t，strict门为|z|<lift(1e-4)。
先前影响路径稿已把lift(1/6)=6004799503160661/2^55的误差计入；在q=2^-13外盒上仍有
|φ−P|<=q⁴/60， |(φ−P)'|<=q³/12，
φ(z)=∫₀¹exp(−uz)du。
literal b的单步修正是
E=−(3/16)h t exp(−3t/4)(φ−P)(a−1/(1+2h))，
|E|<=J=q⁴/320=1/(320*2^52)。                      (T5)
ready分量没有这个修正。

由db<=exp(−3t/4)<=80/83，取
ζ=(83/3)J。
理想b映射对前态b的系数恰为db，所以
[−ζ,1+ζ]×[0,1]
也是literal映射的不变盒：db*ζ+J<=ζ。两literal状态差的最大直径是1+2ζ。其同rates状态矩阵相对理想矩阵只在ready→b系数有绝对差<=J，故
κ=40/41+J<1                                               (T6)
是统一收缩上界。程序没有把literal程序当精确ODE。

参数变化引起的near修正另算，比较时先把两前态设为同一个reference前态：
- 已证双方far：0；
- 同hit/time：0；
- 已证双方near：使用原成对余项式，置Δa=0；
- 无法认证阈值关系：2J。
该项记ν_t。因同前态下Δa=0，不能把已在κ里的state差再次加成参数forcing。

因此literal一步参数误差可取
E_t <= κ E_(t−1)+K D_drive+(c/4)D_time+ν_t，          (T7)
再和1+2ζ取小。默认新接口保留未知跨界2J，零radius身份另作精确0。

跨界常数不是仅由分析粗糙造成。选t*=1/2、h*=1/4+2τ，τ=lift(1e-4)，a0=1/2。则z*=τ，a0不等于1/(1+2h*)。near从左极限用P，far在门边用φ，φ(τ)−P(τ)>0，故b有非零小跳差。h*∈(0,5/8)，可由原hit(y)=(5/8+y/2)exp(−2y)的严格下降正分支取到；t*=1/2也由有限time_pre取到。故这是允许实数参数家族中的真实source分支反例，不是实际checkpoint已观测跨界。不存在不加margin前件的全域“误差随参数半径线性趋0”定理。原uniform四半径不变；不能以缩半径或漏J伪造闭合。


## T5. 全48范数如何进入两个block，只耦合一次

沿用原已验完整norms：M_W=max_iΣ_j|W0_ij|+n_in*r，R_W=n_in*r，R_b=r；所有48张量用同一个原radius。定义
Lin(W,e,B)=M_W e+R_W B+R_b。                           (T8)
实际upper_norm=center_norm+radius_norm；没有少乘列数。

第0层两模型读取同一raw32 token，input与normalization之差精确0：
D_d0=Lin(drive0,0,6)，D_t0=Lin(time0,0,6)，D_g0=Lin(gate0,0,6)。
用(T7)更新E0_t。这里不借保存FP state作exact理想输入。

原mix=6(b−3/8)*sigmoid(gate_pre)。literal reference边界绝对值<=Bmix=15/4+6ζ，故
E_mix,t<=6E0_t+Bmix*min(1,D_g0/4)，
E_x1,t<=Lin(out0,E_mix,t,Bmix)。                      (T9)
固定residual_scale<=1已用于上界，raw输入差为0。还可用mix全域直径6+12ζ截界；这不是修改输出clamp。

第1层input是第0层当次hidden，不是上一tick第1层输出。取共同RMS32常数L_t：
E_norm1,t<=min(12,L_t E_x1,t)，
D_d1,t=Lin(drive1,E_norm1,t,6)，
D_t1,t=Lin(time1,E_norm1,t,6)，
再用(T7)更新E1_t。                                    (T10)
GLOBAL取已证明的4096，完全不需要FP中心；LOCAL前件见T7。

忽略只会减小界的min，并把固定forcing/舍入合并，可写
E0_t<=κE0_(t−1)+f0，
E1_t<=κE1_(t−1)+D E0_t+f1。                          (T11)
D非负且只出现一次层间传播。时间矩阵为
A=[[κ,0],[Dκ,κ]]，
A^n=[[κ^n,0],[D*n*κ^n,κ^n]]。
从而零初始误差时
E0_t<=f0/(1−κ)，
E1_t<=[D*f0/(1−κ)+f1]/(1−κ)。                        (T12)
没有(Dκ)^128或6144^128。D大时结果仍可饱和；本稿不预言原12实例必定改善。

程序每次Lin及reported bound向上舍入，误差至多u=2^-p。可取
f0=K*Dhat_d0+(c/4)*Dhat_t0+2J+u。
(T9)写成E_x1<=6M_out0 E0+B0，B0含固定gate/radius项及M_out0*u+u。
令C=(K M_drive1+(c/4)M_time1)L，则E1<=κE1prev+C E_x1+B1；B1明确包含两个Lin的radius项、M*u、Lin上舍入和state上舍入。于是D=6C M_out0、f1=C B0+B1。源码逐项上舍入，不依赖事后未记账误差。

## T6. Decoder与原偏好的单位

四个快态串联后先做2state−1。reference输入∞范数<=1+2ζ，输入差<=2max(E0,E1)，所以
E_hidden<=min(2,Lin(decoder.0,2max(E0,E1),1+2ζ))，
E_pre<=Lin(decoder.2,E_hidden,1)，
E_image<=min(1,E_pre/4)，E_speech<=min(2,E_pre)。       (T13)
decoder.0与decoder.2同时按原uniform radius变化，没有把主干固定回末层切片。

同一原target/有效mask下，统一输出误差E与区间直径d给MSE差<=E(2d−E)。图像d=1，语音d=2，语音仍只平均原L有效坐标。若接已证明共同image/speech偏好，再按1/2、1/4相加；当前Q2 synthetic fixture不产生新的target或重建质量成绩。

接原Fδ/H和共享参数outer定理仍需共同law、费用、合法策略及单调域；STOP不未经其语义统一除m。神经内部duration收缩不意味着raw32read的经济clock与旧两tick等价。


## T7. 真实FP中心与局部RMS：必须增加什么，不能默认什么

令N(x)=x/sqrt(epsilon+||x||₂²/32)。对所有实数32向量，
||N(x)||∞<=sqrt(32)<6。
其Jacobian写作J=(I−zzᵀ)/σ，σ²=epsilon+||x||₂²/32，z=x/(sqrt(32)σ)，||z||₂<=1。
逐行绝对和的极值不超过(1+sqrt(32))/2<4，因此
||J||∞<=4/σ。
原epsilon提升值为4722366482869645/2^72>=2^-20，故GLOBAL统一取4096；任意两输出差还<=12。这个GLOBAL改善来自完整Jacobian的32维几何，完全没有把保存FP向量当理想中心。

LOCAL才使用真实保存的第1层输入32word。记其精确提升为xbar，并由纯有理平方核一个l>=0，使
l²<=Σ_i xbar_i²/32。
必须另有有效证书
B_t>=||x_(theta0,real,t)−xbar_t||∞。                  (T14)
它不是字节相等、未观察残差或“误差看似很小”。若当前两参数实数轨迹的输入差界为E_t，则连接两输入的整条线段都落在以xbar为中心、∞半径B_t+E_t的凸盒内。反三角不等式给
σ_min²>=epsilon+(l−B_t−E_t)_+²。
提供A>0并精确验证A²σ_min²>=1后，可取
L_t=min(4096,4A)。                                  (T15)
程序验证保存word有限、能量/平方关系和数值代入，但64hex的外部bridge收据只绑定来源，不能证明(T14)。其返回必须保持CONDITIONAL_REAL_LIFT_BOUND、external_bridge_validated=False。缺(T14)时使用GLOBAL，绝不填B_t=0。

更细的32维结构可保留为后续接口：若同一凸盒中|x_i|<=U_i、各坐标差<=e_i，A为同一σ下界倒数，则
e_N,i <= min(L_t*max e,
             A*e_i+(A³/32)U_i Σ_(j≠i) U_j e_j)。     (T16)
这里|J_ii|<=A，|J_ij|<=A³ U_i U_j/32。当前核心实现标量(T15)，没有宣称已实现(T16)或已取得局部加速。

一种无需重新调用Torch的充分FP桥合同是对已保存RAW/META构造独立、向外的单步残差证书：
1. 在原checkpoint提升、保存的前state/input提升上严格包围原literal affine map，和保存的后四state逐项比较，得到state residual。
2. 在保存的当次layer0后state/input提升上严格包围真实gate/out，和保存的layer1input比较，得到output residual。
3. 如需把实数terminal界用于保存FP输出，再严格包围真实2state−1 decoder，给decoder residual。
所有指数、sigmoid/tanh、RMS、矩阵和的实数区间均须有完整向外证明；near门若不能分离，取真实两分支值的并包络。常数字面提升必须与本稿一致。

用(T2)–(T10)的收缩/层间结构，把这些残差当forcing传播，即可归纳出(T14)。还须证明所用anchor及连接路径在相应状态盒内；保存state仅有限并不等于属于[0,1]，必要时扩大状态盒后重证forcing，或拒绝该局部资格。本稿不生产上述残差证书，不继承原machine输出为exact-real值。该桥若将来建立，计为新增有限后处理证明工作，不伪称Q2原运行已经做过。

rate_envelopes的合同同样严格：每层每tick给出的hit/duration盒必须同时包含theta0和整个声明参数盒的真实rates，并绑定共同token/history、来源代和分支语义。源码核盒的数值关系，却不从摘要hash推断包含性。没有证书时ν=2J，不能用保存单个gap的符号替整盒分支结论。

## T8. 可用的纯Fraction实现、失败和范围

hcsn_trunk_tube.py固定core为6f53d8591561afc1c8ca34c9b9e20801392e1979，
16160 B/SHA256 acfd94ec625cf96ab41f4423a87759e19bc36a8d97d0fc1e6bfe3a1fc9e3c570。
它只消费原48binding与已由原完整word接口得到的norms；核48形状/word SHA/共享generation、center+radius、同一原uniform半径。它不声称重新读取或重新验证私有weight bytes。先前portable acceptance与实际48word范数的原件必须由调用方按固定身份接合。

每个非负界都向上舍入到2^-p网格，默认p=128，允许80..192；有界代数计数200000、监视整数16384bits。保存有理数用有号hex分子/正hex分母，不依赖Python十进制4300位上限。reported计数明确不是所有Python操作或norm提取成本。输入不满足合同、算术上限或保全失败时停止；不能缩半径、少读token或丢tensor后继续算作原实例。

caller-owned journal先保norm/step STARTED，完成后再标COMPLETE；失败保first_error及已观察前缀，实际调用者仍须保其物理stdout/stderr/退出码/source前后字节。这个模块不是物理owner；未为它启动任何运行。

零半径通过全48同一radius检查后，按相同数学模型/输入/history的身份返回精确0，不额外叠2J。正半径默认GLOBAL使用全共同域，保留跨branch floor。全部48可同时变化的数学家族并不授予原loader对新checkpoint的机器准入；最后gate/out即使对terminal敏感度0，仍可能影响实际finite guard/费用/合法性。

三种结论必须分开：
- GLOBAL_REAL_LIFT_BOUND：原字面实数模型之间、共同输入/history下的全域参数差。
- CONDITIONAL_REAL_LIFT_BOUND：另假设明确LOCAL/branch证书后成立的界。
- 真实Torch预测/质量/新checkpoint闭环资格：本包未提供，不得用前两类标签代替。

## T9. 原12实例、输出与旧负结果的比较

固定菜单只取原四半径×T0/T1/T2，不重选数据或半径：
T0:image,valid_length784,read_budget25；
T1:speech,4096,128；
T2:speech,33,2。
每项GLOBAL、p128、local_tubes=None、rate_envelopes=None。0半径三个实例为精确身份；其余九个完整递推，事前不填改善数字。预定12次core入口、576个norm行、465个step/全域RMS行、930次state更新、9个末端decoder误差界；没有模型、旧模量、风险或H求值。

调用方从已保存四组norm精确恢复Fraction，并核它们的原48word/generation绑定。旧portable结果只作为独立保存记录读取，保留所有旧饱和值与数值定义。可以在同一literal-real输出目标下比较旧literal_real_source_pair_output_bound与本次output_error；不能把不同的ideal-only字段误当旧相同目标。旧记录不完整时结果标MISSING，而不重算旧菜单或制造原件。

所有新12结果与全部trace需要独立保留；界若仍饱和即报告饱和。任何实际步骤/计数/输出尚未执行，不能把本规格的计划数写成已观察成绩。后续Root完整审阅后才能冻结其唯一运行身份。

## T10. 本增量解决什么，仍缺什么

该源图允许把“每tick主干有新输入forcing”与“旧state稳定收缩”分离，消除把层间放大反复当时间反馈的错误。全48 uniform参数盒使用原四半径；不是只报告decoder切片，也不是假定训练全局凹。

但固定输入/history的参数敏感度仍不足以证明学习策略的全局最优或部署regret。若参数更新改变law/地址/STOP、生成clock、费用或可行动作，应回接原shared-parameter/encoder/NDU理论中的对应一步误差与共同合法域。新loop时钟更不能沿用旧两tick的delta而声称精确分割不变。本稿留出可核的FP残差和local tube合同，未填缺失证书。
