# 原 HCSN raw32 plant 的共享参数盒模量

状态：SOURCE_ONLY。本轮完整重读 Q2 原包 e93c9e47198e243b92c363be180b6f2868a9a128 的九依赖和48张量registry；没有读取私有权重数值、运行Torch/模型/风险/H、参数搜索或普通ref修改。Root后续报告Q2原任务已成功并正在collect；该新actual不是本稿已经独立验收的输入。本文全部实际范数仍待原字填入。

## M0. 新增接点及冻结对象

既有共享checkpoint主稿P4已有：
E_T=g_T，E_t=max(g_t,ε_t+κ_t E_{t+1})，κ_t=γ_t/m_t。
本稿只补真实模型的可计算g/ε，不重报外层定理、不把逐节点换参数当部署。P3净盒勘误继续有效。

关键原源：model.py 13012 B/3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3；config.py 4854 B/82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e；context_input_bank.py 30949 B/cbbcbe9afaa1965f316deaa1e800e142b28f24e6392323e637d0a4c0e065ab17。完整九源身份随包。

raw32直接调用stem._forward_blocks，逐次消费bank中的下32坐标。image需25次，speech为ceil(L/32)且最多128次。旧input_projection和ContextHead不调用，但完整值、身份和核验费用保留。两个block的boundary/ready均从1/2开始；decode_terminal只允许完整覆盖后一次调用，随后关闭。新类没有旧ContextStream的reset API。

这是input-conditioned frozen-rate Erlang specialization：同层rates依本次输入，不依同层旧boundary。不能把它当作Brownian first-passage、随机硬reset或另一一般神经元。

θ须跨ticks、模态、输入和所比较分支固定。不同θ须分别有完整合法实例与registry/generation。原restore硬绑定一个checkpoint，非单点盒是后继数学家族，不是获准在原episode内改权重后继续。

## M1. 从48原字填入范数

θ0为原完整checkpoint。每个张量k声明非负有理半径r_k，逐元素满足|θ_k−θ0_k|≤r_k。原binary64字精确提升，不能从打印小数回造。对线性层定义
M_W=max_i Σ_j(|W0_ij|+r_W)，R_W=n_in r_W；
M_b=max_i|b0_i|+r_b，R_b=r_b。
若||x0||∞≤B，||x−x0||∞≤e，则
||Wx+b−W0x0−b0||∞≤M_W e+R_W B+R_b。                (1)

这是完整行绝对和上界，不是采样最大差。最小接口要求48键、shape/dtype/device/rawSHA全接；每模态24张量：第一block八张量、第二block drive/time四张量、decoder四张量直接影响终值；input_projection/ContextHead四张量不调用；第二block gate/out四张量仍执行和做hidden finite检查，但不进入state-only decoder。后八张量的终值敏感度为零不意味着免除身份、费用或合法域检查。

原48张量共447888个binary64字、3583104 B。接口仅消费Root已经保存的原字映射，不解析PT、不构造模型、不读target。实际M/R在原字到达前保持未填。


## M2. 全域激活常数

d=32，R(x)=x/sqrt(||x||²₂/d+eps)，固定原eps=lift(1e-6)≥2^-20。Jacobian的2范数≤1/sqrt(eps)，所以
||R(x)||∞≤sqrt32<6，
||R(x)−R(y)||∞≤6144||x−y||∞。                     (2)
全域含零输入，不依赖样本最小分母。sigmoid、tanh、clamp的Lipschitz常数分别为1/4、1、1。

channels输入为固定CHANNEL_BIAS−drive_pre。取call/put/hit相对drive的全域界
L_c=4，L_p=3/2，L_h=3/4。                        (3)
hit两支在0处连续，导数绝对值≤3/4；put导数−9y exp(−3y)的最大绝对值3/e≤3/2。
call令y=max(x,0)、z=exp(−y)，常量为A,U,W：
|(1−z)²|'≤1/2，|A(2+z)+U(3+2z+z²)|≤3|A|+6|U|，
后式导数≤|A|+4|U|，|(y exp(−4y)−(1−z))'|≤2。
故导数≤(5/2)|A|+7|U|+2|W|。源Fraction化简为A=469/2474、U=2944/11133、W=640/3711；实际binary64提升仍分别落在[0,1/4]、[0,1/3]、[0,1/5]，故≤403/120<4。概率clamp不增大常数。本轮未执行_constants或通道函数。

固定dt∈[dt_min,1]，且
|Δdt|≤|Δtime_pre|/4。                            (4)
这个内部神经流dt不自动等于NDU经济tick、风险尺度或硬件时长。

## M3. 精确流的有限tick递推

先定义源系数对应的理想精确积分，不把源的近零Taylor分支当精确流。记c/p/h为三个clamped通道，k=3/4，λ=1/2+h。每个坐标满足
a'=1/2−λa；
b'=k[−b+(3c+9p)/16+h a/4]。                    (5)
源db、da、g、rb、ra正是该三角系统精确积分的系数形式，区别见M5。
当初态在[0,1]²且c,p,h∈[0,1]，ready与boundary始终留在[0,1]；ready的平衡值1/(2λ)∈[1/3,1]，boundary forcing也在[0,1]。

设两实例同tick的旧state差界为e_a、e_b，drive/time preactivation差界为d,t。由变分积分、dt≤1和(3)(4)，
e_a^+≤e_a+(3/4)d+(1/4)t，
e_b^+≤e_b+(3/16)e_a+(45/32)d+(3/16)t。           (6)
其中drive系数来自
k[(3L_c+9L_p)/16+(1/4+1/8)L_h]=45/32。
时间变化项用|a'|≤1、|b'|≤3/4。精确流比较的两边都在盒内时，可将每个e_a/e_b再截到1。

按每模态、每tick和层顺序计算。原token相同，所以每tick第0层输入差x_0=0。层l先由(1)(2)得到
d_l=M_drive·6144x_l+6R_drive+R_bdrive，
t_l=M_time ·6144x_l+6R_time +R_btime，
v_l=M_gate ·6144x_l+6R_gate +R_bgate。
用(6)更新本层四state之一对；再把当前输出差传向下一层：
x_{l+1}≤x_l+s{M_out[6e_b^++(15/16)v_l]+(15/4)R_out+R_bout}， (7)
固定s=effective_residual_scale≤1，可直接取上界1。
因为boundary=6(b−3/8)∈[−9/4,15/4]、gate∈[0,1]，其mix差≤6e_b^++(15/16)v_l。

第1层的输出不回流下一个tick；下一个tick重新从同一份下一个raw32开始。因此递推不会偷偷加入源中不存在的同层boundary→rate反馈。所有N≤128的合法输入域都受此界，不只是Q2三个fixture。


## M4. Decoder和负MSE终值

两decoder只消费两层(b,a)拼接的128维latent，先作z=2latent−1。理想state盒给||z||∞≤1。设e_s为四state误差最大值，两线性层记D0、D2：
e_hidden≤min(2,2M_D0 e_s+R_D0+R_bD0)；
e_image≤min(1,[M_D2 e_hidden+R_D2+R_bD2]/4)；
e_speech≤min(2,M_D2 e_hidden+R_D2+R_bD2)。            (8)
这些界包括decoder参数变化。

同target、同有效mask，image target∈[0,1]、speech target∈[−1,1]时，平方差因式分解给
|ΔMSE_image|≤min(1,2e_image)；
|ΔMSE_speech|≤min(4,4e_speech)。                     (9)
Q2没有target/MSE调用。此处指实数提升的MSE；实际浮点reduction误差另列。teacher/严格终值核需合法target，部署actor不得访问未见target。

固定偏好G=−c0−w_I MSE_I−w_S MSE_S−C_stop，w≥0，则
g≤w_I min(1,2e_I)+w_S min(4,4e_S)+ΔC_stop。          (10)
若后继明确采用旧c0=1/4,w_I=1/2,w_S=1/4配方，质量盒为[−7/4,−1/4]，可取g≤min(3/2,e_I+e_S)+ΔC_stop；这不是Q2已经实现的评分目标或旧两tick成绩。

完整净payoff需另加所有费用。上述质量内扣C∈[Cmin,Cmax]后，盒为[−7/4−Cmax,−1/4−Cmin]，宽3/2+Cmax−Cmin。继续值γW−C的盒应从完整W/费用重算，不能拿terminal盒代替。


## M5. 源近零分支的严格桥

model.py:59–68在|z|=|(λ−k)dt|<lift(1e-4)时，以
I_poly=dt exp(−kdt)[1−z/2+z²/6−z³/24]
代替I=dt exp(−kdt)∫₀¹ exp(−uz)du。
取q=2^-13（原阈值<q），积分Taylor余项给
|I_poly−I|≤exp(q)q⁴/120≤q⁴/60。
g=k h I/4；boundary缺陷合并为Δg(a−equilibrium)，而a、equilibrium∈[0,1]。故每步
|defect_b|≤J=q⁴/320=2^-52/320，defect_a=0。          (11)

相对同一drive序列的精确流，字面实数源的ready仍在[0,1]；boundary只能保守保证[−nJ,1+nJ]。不能把近似源静默当作严格[0,1]不变。
比较完整网络的字面实数源与理想源时，把参数半径置零，在(6)每个boundary行加J，并保留(7)(8)的跨层传播；这个桥不将boundary误差截到1。ready仍可截到1。参考理想state在盒内，变分分解与参考mix界仍适用。

记盒上输出桥为η_B，理想参数比较为e_ideal，则任一θ∈B相对θ0的字面实数源输出差
≤min(output_diameter,e_ideal+2η_B)。
这分别计参数变化与原实现近似，没有调用或重跑原模型。

阈值两侧三次式和精确积分非恒等，不能直接宣称这份字面实数源有随半径趋零的全域无floor连续模量。若整个相关域有同支和正margin，可另给分支内界；本稿不假定它。若所有影响终值的参数真正相同，则两次同源确定计算当然相同，桥误差不能写成其必然差。


## M6. 机器语义和合法域

本稿三个层次分别是：固定源码常量提升后的理想精确流；保留近零分支的字面实数源；实际Torch binary64执行。前两者的桥是(11)。实际GEMM/FMA、RMS reduction/rsqrt、exp/expm1、sigmoid/tanh和MSE reduction的误差，不能由CPU float64标记推成0或正确舍入。

若另有全相关域的严格机器输出误差η_FP(θ)，实际参数差可取
min(output_diameter,e_ideal+2η_B+η_FP(θ)+η_FP(θ0))。 (12)
η_FP未知时不能报该小界已闭合；成功decode的原范围guard仍给无条件粗界image≤1、speech≤2，故(9)(10)仍给完整质量直径界。这个粗界通常不随盒缩小。实际binary64参数域有限；它与连续理想参数族的“任意精度覆盖”结论必须分开。

共同合法域还要保证所有θ的配置、shape、requires_grad和每episode固定状态身份匹配自身完整registry；无中途mutation，输入/长度固定，read_budget≥required_reads，capture/read/terminal顺序合法。同一原generation并不能接受改变后的参数。

real模型可给隐藏量包络辅助排除明显溢出风险：
ready∈[0,1]，字面源boundary∈[−NJ,1+NJ]；
mix绝对值≤15/4+6NJ；
B_0=1，B_{l+1}≤B_l+s[M_out(15/4+6NJ)+M_bout]。
norm输入平方、线性乘积和部分绝对和都可由这些M/B进一步界住。它们是可计算前件，不是已绑定实际浮点库的自动roundoff证明。

OOM、硬超时、外部修改及失败prefix不属于理想成功kernel；若目标要包含它们，须加真实失败状态/费用，不能删掉失败分支后称同合法动作域。本稿保留原首次错误和UNKNOWN提交语义，未改任何guard。

本raw32类没有reset；不能借旧reset_fast_preserving_context重复消费而不计新clock/费用。新硬STOP如发生在完整读取前，必须声明独立直接值和状态消费；原decode_terminal此时会拒绝。未来若加入hard firing/reset/argmax，使θ改变事件分支，须完整分区或绑定例外概率及跳跃误差，不能套光滑(6)。


## M7. 同事件耦合与移动原子TV陷阱

固定外生标签ω表示同一合法输入、长度、target、外部噪声及费用事件，law P不随θ改。对两参数点使用同一ω和相同动作历史。模型输出和数值state可以移动，但它们是Y_θ(ω)的值，不必把输出值本身当作不变原子标签。

例如δ_0与δ_r（r>0）的总变差恒为1，尽管对应输出仅差r。对同P上耦合的payoff，直接用sup_ω|Y_θ−Y_0|；不能因为其pushforward atoms移动，就把整条模型误差粗化为TV=1。反过来，状态距离小也不能控制任意有界续值：取S0=0、Sθ=r，W(s)=−1_{s=0}∈[−1,0]，续值差仍为1。两者是不同问题。

原
F(P,Y)=EY−βδ(sqrt(1+Var(Y)/δ)−1)
在完整共同payoff盒宽D、βD≤1下，导数密度
w=1−β(Y−EY)/sqrt(1+Var(Y)/δ)≥0，Ew=1。
沿同P的比较线段积分给|F(P,Y)−F(P,Z)|≤||Y−Z||∞。若离散原子p_i，概率为q_i=p_i w_i，不能把密度w和概率q混名。保留原F，不借单调扩展替换。共同原H在完整根域H'≥m>0，故逆后的差再除m；不调用H求根。

如果外生law或动作概率也随θ改变，本M7不能直接宣称同P且同payoff差小。需独立共同耦合/概率错配界，且费用同事件。未知joint law可允许一个对所有P都成立的路径wise误差上界，但不能因此得出未知真实P的最优value或把两条边缘拼成已知joint。

## M8. 接到共享checkpoint的两种正确方式

A. 共同历史树。状态标签记录同一输入实例、可用的真实观察、动作/消费前缀、cursor、剩余budget/clock和费用。θ是全episode固定外部参数；每个标签映到它自己的fast state。对有限固定输入集及有限读/动作菜单，树有限。映射只对齐数学标签，不能给actor额外未观察信息。

外生ω只用于概率空间上的耦合，绝不能把全部噪声历史自动交给controller。需要两参数点的实际可观察输入/动作滤过存在已声明的非预见、保信息对应；在对应下，允许策略必须对同一观察历史可测，动作/STOP、预算与费用规则一致。更窄的办法是固定同一预定可行策略集合，仅比较其在同一观察过程下的评估；若该集合不支持pasting，就不能宣称逐状态Bellman最优已被该集合实现。

若用完整外生标签做表求最优，但实际actor看不到这些标签，该表仅是扩大信息后的oracle上界。其到部署值的差还含未闭合的信息/actor gap，不能由参数g/ε抹掉。例如隐藏X为等概率±1，观察为θX：θ=0没有信息，任意θ>0即完全揭示X。信号距离可任意小，但正确猜X的最优收益会跳变；任意bounded policy/value不能从信号距离推小误差。

若decoder输出回灌环境输入、后继噪声条件law、合法动作/STOP或费用，θ就不再仅影响terminal；这些响应须进入真实transition和ε。当前raw32固定输入流、只在覆盖完成后terminal decode可先声明受限桥；Q2没有实现控制器的信息权限合同，不能仅凭audit/raw-evidence接口存在就扩大部署可观察域。

若下一canonical历史、合法动作和事件law都与θ无关，且θ只改变最终decoder质量，任何同一W(下一canonical历史)在两点的值完全相同。相同声明tariff与成功kernel计数给一步费用差0，所以ε_t=0；直接终值/合法STOP的g_t由(10)(12)给出。不是把任意W(hidden)强行当成相同函数。跨模态交错可按各自已消费前缀递推；同θ仍固定。

B. 数值state接口。如果W直接定义于移动的数值state，必须另给完整域上的Lip常数L_W，或其他已证连续模量。若同事件state距离≤e_S、费用差≤e_C、外部RHS差≤e_b，则
ε_t≤(γ_t L_W e_S+e_C+e_b)/m_t。                 (13)
一般有界W不满足这个条件。θ也改变H或clock时，本式必须另加原H/clock差合同；不能把内部神经dt自动接成经济时长。

两方式均要求共同payoff盒、H逆域、不变值盒、合法策略history/pasting。A中某状态若用未见target优化，只是该固定经验context的oracle upper，非可部署actor。当前Q2没有控制器/评分/原H调用，不能从路径wise模量跳到共享NN actor已能实现全表策略。硬选择与受限共享actor的η仍按原共享参数主稿另列。


## M9. 原F/H、费用与下一训练验收合同

原H为
H(v)=(1+δρ)v+δλ log cosh(v)；
可用m=1+δρ−δ|λ|>0，或完整原根域上另证更紧下界。β、δ、ρ、λ、γ及source-coefficient/machine-coefficient提升目标必须固定。不能改δ缩放、换barF或用内部HCSN的learned dt代替economic clock。STOP若直接给G不经H，不能再除m；已经是Q单位的界也不再重复除。

固定成功动作前缀下，raw32的shape、读取/复制/hash/保存字节与declared MAC计数不依权重值，故同tariff、同invoice分摊时这些声明费用差为0。这不把昂贵的完整参数核验删掉，也不是硬件时间费用相同的实测结论。若收费依实际wall、失败、动态kernel或selector，需独立全域费用界。构造参数范数证书本身也是新规划/读取工作；在线使用须计入setup/规划费用，不能冒充原训练已支付工作。

Root从实际原件填入的最小合同：

| 字段 | 所需原件或前件 |
| --- | --- |
| reference | 原48完整word映射、每tensor shape/dtype/device/SHA、完整checkpoint/generation/config来源 |
| box | 每个48张量明确有理半径；同一θ跨所有历史，不能只提供“本轮更新差”替代全盒 |
| input domain | 原image/PCM规范化范围、固定长度/共同输入law或各固定context，mask/零后缀/顺序不变 |
| clock | raw32读预算和完整coverage；单独声明经济clock及风险尺度，不继承旧两tick |
| norms | 全行绝对和及bias最大绝对值，由原字精确提升计算，非样本/小数摘要 |
| model family | 理想精确流 / 原近零分支实数源 / 实际机器目标明确区分 |
| numerical bridge | 近零Taylor项已给；Torch算子与终值reduction的全域误差另给，缺失则只保粗范围界 |
| control correspondence | 共同历史树和合法信息、动作、cost；或移动state上完整W的连续模量 |
| objective | 固定偏好和同事件target/cost law、完整净payoff盒、βD≤1、原H逆域与m、不变值盒 |
| output | 每prefix state界、terminal输出/MSE/g界；ε来源模式；哪些数字仍未填/未证 |

随附hcsn_parameter_modulus.py是纯标准库可调用接口，读取调用者提供的完整原word bytes，逐项hash/finite/shape接合后计算有理范数及有限递推。它没有PT反序列化、Torch、模型、target、risk、sqrt/exp或H调用，没有__main__执行入口、owner或provider请求。本轮未AST、import或运行此模块。完整参数字和衍生范数仍属私有证据，后续不要把实际私有数值写入普通研究ref。

理想分支中，有限N≤128且中心范数有限，(1)–(8)由有限次非负有理运算、max/min组成，r→0时参数误差一致趋零；这是共享参数定理此前缺少的一个源绑定实例。原近零分支与机器桥保留其显式剩余项，不把实际任意精度收敛宣称已完成。

这个接口可作为训练信赖域/参数cell的验收前件：同一完整新checkpoint的合法lower与旧upper比较时扣除相应g/ε传播误差，且新数据、joint-law、actor可实现gap仍各自有来源。它不是新训练法已获性能改善，更不证明full input read等于decoder重构成功或全历史策略已最优。
