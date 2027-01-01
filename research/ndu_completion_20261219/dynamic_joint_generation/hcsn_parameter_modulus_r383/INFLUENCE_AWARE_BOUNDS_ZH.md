# 从全48张量粗盒到影响路径明确的 HCSN 参数误差界

状态：SOURCE_ONLY；没有运行候选、AST/import、Torch/模型、风险、H、sqrt/isqrt、provider 或修改普通 Git ref。本稿给出真实已读架构上的有条件界、可直接调用的 Fraction 接口和有限待验规格；不声称新参数已通过原 checkpoint 准入。

## I0. 原结果与本次增量

原参数模量全文 f297708fe6b4c6f77e29068927a7c259d2302871、原接口11141 B/SHA256 f5bc884b9b2be10c32286c76e6e16eb903f47d252fa79e218afb3f220ae31e40，已经给了全48张量各自半径、共享 history 耦合及外层误差传播。原全域 RMS Lipschitz=6144 和 literal-near 的双份 J 桥均为有效保守界，不能把它们改名为本稿新成果。

Root 的唯一 portable V2 实际报告：191173/191173检查、四次完整48原字范数、16来源前后同；均匀全张量半径2^-24、2^-32时图像/语音输出界饱和，2^-40仍有两个长流饱和，仅短语音 T2 有较小界。本稿保留负结果，不通过进一步缩小同一均匀半径掩盖问题；此处引用 Root 已报告结果，没有在本轮重新读取私有word或重跑该接口。

增量分三层：
1. 主干与decoder.0完全相同时，允许真实最后四个张量 decoder.2.weight/bias 变化。误差沿实际影响路径直接到输出，主干 near 分支逐项相消，不加2J。
2. 对32维 RMS给更紧的全域行范数4096和有严格前件的局部界；精确保存word只是一个真实数锚点，不自动等于理想网络中心。
3. 对 near 分支残差的两端差给成对界；同rates/time时按ready差缩放J，双方far为0，无法排除跨阈值时仍保留2J。此项是后续全层递推的局部接口，不冒称已经重算全48层精细模量。

原模型固定：model.py13012/3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3，image_models/speech_models的真实decoder均为
Linear(128,64) → tanh → Linear(64,n) → sigmoid或tanh。
n=784或4096；潜变量先做2*latent−1，再进入decoder.0。原完整48张量公开绑定12031/dee88b52266072b23d4261387383f7e690428543dba227214b515f2b0727d778，原私有word共447888个。公开绑定核验不代替私有原字的完整验收。

## I1. 共享主干的末层仿射参数盒

比较两个完整实数模型 θ0、θ。共同输入memory、合法长度、执行history/clock、每个raw32调用、初始四快态及主干所有系数相同；decoder.0.weight/bias也相同。所有其他44张量严格不变，只允许两模态最后weight/bias四张量变化。θ跨节点、ticks和全部输入固定，不能在不同节点选择不同θ。

共同隐藏向量 h=tanh(W0(2latent−1)+b0) 满足每坐标|h_j|<=1。不需要重新证明 latent 的小误差；在当前比较中 latent 本来相同。主干实际字面实数程序所有near/far选择和近零多项式残差也相同。因此不应经由“θ0→理想流→θ”的两条松界再加2J。

对模态k第i行声明
Σ_j |ΔW_ij| <= r_ki，|Δb_i| <= s_ki。
这是行l1预算，不是每元素半径；如每元素预算为u，则64列行预算为64u。于是
|Δpre_i| <= r_ki+s_ki。
图像 sigmoid 的全域导数<=1/4，语音 tanh<=1，故
e_image,i = min(1,(r_image,i+s_image,i)/4)，
e_speech,i = min(2,r_speech,i+s_speech,i)。                 (I1)
可同时覆盖 784*65+4096*65=317200 个真实末层参数坐标。允许这些半径不同、部分为0；不是只考一个人造标量。

只改末bias是(I1)的直接子例；即使bias半径1/16，图像每坐标误差<=1/64，语音<=1/16，且完全不随25/128个input ticks增长。这是结构限制带来的保证，不能反推任意全层更新也有相同界。

(I1)同时适用于理想精确流模型和按原阈值/多项式分支解释的字面实数模型，因为两个比较对象共享整个主干。它不是 Torch 任意执行环境的浮点输出误差保证；两个浮点完整程序若要升级为机器输出比较，还需固定确定性执行、相同输入/参数字、共同前缀执行语义及末层算术误差桥。现有硬restore只接原checkpoint，新参数家族尚未实际准入。

## I2. 保留原MSE偏好与有效前缀

设预测和同一冻结target都属于直径d的相同区间，预测差<=e<=d。则
| (y−t)^2−(y0−t)^2 | <= e(2d−e)。                      (I2)
证明：令两个绝对误差为0<=b<=a<=d，且a−b<=e；最大平方差为d²−(d−e)²。符号相反的残差也满足|a−b|<=|y−y0|。这比简单2de略紧，且大半径时不超过d²。

图像d=1，对全部784坐标平均；语音d=2，只对原有效长度 L 的前L个坐标平均，L∈{1,…,4096}。后缀预测变化仍应保留输出界，但不进入原masked MSE；不能把其输出误差冒称0。定义
g_I = (1/784) Σ_i e_Ii(2−e_Ii)，
g_S = (1/L) Σ_{i<L} e_Si(4−e_Si)。
原共同terminal偏好G=−1/4−MSE_image/2−MSE_speech/4，所以
|Gθ−Gθ0| <= g = g_I/2+g_S/4。                          (I3)
所有target范围、固定有效mask和偏好系数都是前件，接口不读取target或计算MSE。

这只给扰动误差，不给新参数训练目标的全局凹性。反例：单bias b、输出σ(b)、target0，负MSE G(b)=−σ(b)^2；在σ(b)=3/4处G''=9/128>0。因此即使主干固定，不能把输出凸组合的凹性转嫁给神经权重训练。

原F保持 Fδ(Y)=EY−βδ(sqrt(1+Var(Y)/δ)−1)，H保持原显式target。共同单调盒、固定law/费用/history且H'≥m时，terminal的g按既有递推传播；STOP直接g，不应无条件除m。若θ改变actor、概率、实际state-dependent成本或解码反馈后的动作，必须另核这些路径；本接口没有为它们填ε=0。固定canonical history树且θ只改变末端readout时，内部law/cost的参数误差可以为0，但该对应仍是外部已证明义务。
## I3. RMS32 的行范数与局部结构界

令d=32，eps为原binary64 1e-6的精确提升，
σ(x)=sqrt(eps+||x||²₂/d)，R(x)=x/σ(x)，
z=x/(sqrt(d)*σ(x))。
必须使用这个z；直接把x/σ叫z会漏d。||z||₂<=1，并且
DR(x)=σ(x)^(-1)(I−z zᵀ)。
第i行绝对和为1−z_i²+|z_i|Σ_{j≠i}|z_j|。
设t=|z_i|，Cauchy给上界1−t²+sqrt31*t*sqrt(1−t²)，其最大值为(1+sqrt32)/2<4。故
||DR(x)||∞ <= 4/σ(x)。                                 (I4)
由于eps>=2^-20，全域4096有效；旧6144没有错误，但4096单独不足以修复全部深层粗界饱和。

设真实数锚点xbar的RMS>=l，且两输入及整条连接线在闭盒||x−xbar||∞<=e。RMS对∞范数是1-Lipschitz，因此
σ²(x)>=eps+max(l−e,0)²=:vmin。
若有理L>0满足L²*vmin>=16，则L是此盒内R的Lipschitz上界。另若B>=0满足
B²*vmin>=(||xbar||∞+e)²，
则整盒||R(x)||∞<=B。可与全域4096、6分别取小。                 (I5)
源码只用平方比较，未执行sqrt。若anchor是32个精确1、e=1/2，可直接给L=8、B=3；这说明局部结构能比全域6144有效得多，不是实际层状态测得的结论。

原保存binary64字可精确提升为xbar，但不能据此把理想real-lift网络中心设成这些机器字。若已证明真实中心误差<=b，而θ盒扰动<=d，则至少用e>=b+d，或另有同强度的轨迹包含证书。原始输入字若被定义为精确实数输入，本身可作精确中心；后续layer状态要另证。若仅有一条观测轨迹、经验最小RMS或若干采样，不能用于全参数盒。

要将(I5)真正代回旧全tick递推，需先声明每个tick/layer的公共输入盒，独立证明所有比较轨迹都落入该盒，再用盒内L/B归纳得到输出误差，并核结果不超过声明盒余量。这是可验证的自洽管道；不能只把6144替换为某个实测较小数。当前rms32_word_box接口只验证几何不等式，明确network_tube_inclusion_established=False。本稿没有重跑模型或构造未经证明的理想中心。

## I4. near 分支残差的成对比较

用h∈[0,1]为hit、t∈[0,1]为内部duration、a∈[0,1]为旧ready，令z=(h−1/4)t，db=exp(−3t/4)，a*=1/(1+2h)。精确积分核
φ(z)=∫₀¹exp(−u z)du。
原near分支多项式P(z)=1−z/2+c6*z²−z³/24，其中c6应按源中的Python常量1/6提升，c6=6004799503160661/2^55；不是静默把它当精确1/6。令ε6=1/6−c6=1/(3*2^55)，R=φ−P。

设q=2^-13，大于原判定阈值lift(1e-4)。对|z|<=q，e^q<=3/2，Taylor积分尾和ε6项给
|R(z)| <= q⁴/80+ε6*q² <= q⁴/60 = Rmax，
|R'(z)| <= q³/20+2ε6*q <= q³/12 = L_R。                 (I6)
例如ε6<=q²/240足以同时成立。这里把字面常数的舍入也计入保守上界；仍未计Tensor运算、exp/expm1等浮点舍入。

literal-real boundary相对理想积分的单步修正为
E(h,t,a)=−(3/16)*h*t*db*R(z)*(a−a*)，near时如此，far时0。
|E|<=3Rmax/16=q⁴/320=:J，与旧单步桥同量纲。

若两端都near，按乘积各因子做端点分拆，使用
|Δdb|<=3Δt/4，|Δa*|<=2Δh，
|Δz|<=(Δh)+3Δt/4，
得到
|E1−E0| <= (3/16)[Rmax(Δa+3Δh+7Δt/4)+L_R(Δh+3Δt/4)]。 (I7)
可再与2J取小。这里仅对标量z两个端点用同区间[-q,q]上的R-Lipschitz；不声称(h,t)的连接线一直处于near区域，该集合不必凸。

若两端都far，修正差0。若h和t完全相同，near/far必相同、整个系数共同，不管盒是否跨阈值都有
|E1−E0|<=J*Δa。                                       (I8)
特别共享整个trunk时Δa=0，桥严格相消。无法认证同支且h/t不同则仍2J，不隐瞒threshold crossing。

源码以矩形h/t盒四角精确给z的范围。全部落在(-threshold,threshold)才BOTH_NEAR；全部>=threshold或<=−threshold才BOTH_FAR；等号按原strict <语义属于far。其余UNRESOLVED，宁松不删域。接口只返回此分支修正项，不返回完整literal-state recurrence或机器误差证书。

## I5. 可执行接口与证据边界

新hcsn_influence_bounds.py仅stdlib加冻结hcsn_parameter_modulus模块；不调用其norm扫描/全tick传播。公开原48registry全键/shape/dtype/device/SHA绑定，但新接口不读取任何私有Tensor原字。若调用者还没有完整private parent验收，不能把metadata通过升级为原checkpoint字节通过。

terminal_affine_box接完整784/4096行l1和bias预算。半径须是分母<=2^128的dyadic、每个分子分母<=256bits，避免4880个互素分母产生无界LCM；行在校验前先记STARTED，完整成功保每行误差/有效mask/平方损失界。固定44张量和共同history是定理前件，输出明确不构成新checkpoint准入。
rms32_word_box接32个完整little-endian binary64锚点字，只解码为Fraction做有限几何；NaN/Inf拒绝。
near_branch_pair_bound接小型exact Fraction盒与三项差界，无exp/sqrt/H。

所有函数需要fresh caller-owned journal，异常保存已完成行/word前缀及首错；这个内存语义不承诺硬杀、OOM、底层不可写时完整持久化。实际调用前还需固定来源、输入、独占物理owner及输出/CPU/内存界；本包不新建owner、不派发。

## I6. 固定待验16项与科学地位

预声明6个tail接口调用（4正常2拒绝）、5个RMS几何调用（3正常2拒绝）、5个branchpair调用（4正常1拒绝）。总16，11正常5拒绝。4次完整tail各4880行，共19520完成行；首行非dyadic拒绝多1个started。RMS每个预定32字，共160字，均为公开合成0/1锚点，不是读取真实private权重/hidden。5个branchpair只核符号有理式。

尾层用1/16 bias与1/8 row-l1，刻意不靠微小2^-40改善。包含短speech有效前缀、非dyadic首行、错误48binding、错误RMS下界、错误L以及非法rate盒。完整精确期望见FIXED_SPEC.json，全部有理wire按最大公因数规范化。当前没有资格结果；任何后续实际计数必须来自唯一执行，不能引用本段静态预算当实测。

这一步支持受限制、可解释的参数更新家族及后续安全接受，不声称一般NN全局优化。更广的full-layer更新仍要完成局部tube、分支序列、浮点中心和动态actor/law/费用证书。
