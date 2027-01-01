# R381 实数 logcosh-H 的有界、可拒绝区间接口

状态：SOURCE_ONLY。本文及新模块未作 AST/import/执行；未运行新 H、风险、sqrt/isqrt、模型、provider 或旧资格菜单。旧 variance20 的实际是父代理另行完成的有限资格，不是本文新接口的实际。

## H0. 这次增加什么，沿用什么

新模块 r381_general_h_bridge.py 给显式有限根域上的
H(u)=a u+b logcosh(u), a>|b|
提供严格点包围和整个 RHS 区间的逆包围。它补充正半轴、负 b、一般声明有理系数以及宽 RHS 的接口；不修改已执行的 affine-H finite-history 原型。

超越函数原语来自以下原字，不复制或改写其已发表证明：

1. strict_h.py，blob da0c7c5c9488d27120fac8bf7d05471ca9c89efd，11467 B，SHA256 ccedf731f9b60505d5938231c158d269dd93218197cc7a09096c875ae5a98add。
2. dyadic_interval.py，blob fa8030f29bbe551d74c92cfac28b42a519d48af9，4622 B，SHA256 bd8c4364d8d93e30180b8a9a65cc5d9f9daf4efc3d191b250851b10cbdffb706。
3. strict_negative_h.py，blob e6624caedeab0fc20da592309c26a91267c96808，12798 B，SHA256 4e305e4149bf4178a049c3fae482330cabe7ebf80607168d90ce150f4998921e。
4. 其宽度与负半轴证明 blob 730d2d4324514abb1ea10c3a42c6413facc9e832，8747 B，SHA256 2a16bf2a4c2e36c0b9597e8f844155a91e5a1e5c000b398aa6e0b4ebba2e5040，尤其第3、4节。

前三源完整包为 e8e203395e421ccbb11fee3a6130c6a4e4e1983b，64094 B / 1eaea841f0dcc3621d8e6af12164c57aaa6bf63613d41d9c10b5dbab5d967c31。依赖完整原文在该包，新包只附精确指针。旧 h()/inverse 的域门不变；新模块不调用这些公开入口，不借继承来绕过其 guard。它用正常构造的 NegativeHEngine 取得 log_two、exp_negative_extended、_log_one_plus 和 Grid；该构造用原 SOURCE profile 验证原语载体，实际待评价 a,b 始终另存 HSpec。日志分别标出载体 target 与 evaluated_target。

## H1. 原目标、两个提升和机器计算

实际 R381 training_implicit_ndu.py 原文为 blob e24be0aae02ec02382e52550e06acbc50ba30943，6473 B / b74950b89cdd5c33861a2c9a80058d53cc1acd85b141270022c54376c145aa7f。其风险目标仍为

F_{beta,delta,p}(Y)=mu-beta*delta*(sqrt(1+Var_p(Y)/delta)-1)。

_h 的机器表达式是
(1.0+profile.delta*profile.rho)*u
+profile.delta*profile.lam*log1p(2*sinh(u/2)^2)。
forward 在 [-profile.bound,0] 作80次浮点二分并检查机器 residual<=2e-12。Profile 的 delta>=.001 等原准入没有被本文修改。

新接口要求显式 target：

- SOURCE_COEFFICIENT_REAL_LIFT：a 是机器复合系数 word 3ff051eb851eb852 的精确有理提升；b 是 word 3f747ae147ae147b 的提升。
- PROFILE_PARAMETER_REAL_LIFT：先分别提升 delta=3ff0000000000000、rho=3f947ae147ae147b、lambda=3f747ae147ae147b，再在实数中取 a=1+delta*rho、b=delta*lambda。
- DECLARED_RATIONAL_A_B：调用者明确给出的另一个有理系数问题，不声称是前两目标。

前两 a 不相同。beta 的机器 word 3fb999999999999a 也不被替换成精确十进制1/10。H 模块本身不计算 F、rate、score、费用或概率。

logcosh 的两种实数恒等式相同，不表示机器 log1p/sinh 路线与新严格区间路线逐位相同。原80步结果、机器 softmax/moments/RHS 与真实未舍入 MSE 仍各有独立桥接义务。

## H2. 数学域、外部类型与明确拒绝

令 m=a-|b|>0、M=a+|b|。H'(u)=a+b tanh(u) 属于 [m,M]，且 H(0)=0。因此 H 在全实数上严格递增、满射，并有

m(v-u)<=H(v)-H(u)<=M(v-u)  (u<=v)。

这是数学全域结论。新数值入口只接受：

- a,b 为 exact Fraction，分子/分母各不超过256 bit，|a|,|b|<=2^16，a>|b|；
- L<U 为 exact Fraction，各不超过512 bit，且 -2^20<=L<U<=2^20；
- 点 x 或 RHS 两端 r<=s 为 exact Fraction，各不超过512 bit；
- 逆的 q 为真正 int（排除 bool），16<=q<=128；点评价的 p 为48..160；
- 原 target 的 a,b 必须逐个等于 HProfile.fixed(target) 的精确数值。

位数指约分 Fraction 的 numerator/denominator bit_length。调用者已创建的巨大对象、输入反序列化、任意异步异常和物理持久化不由该算术模块包办。内部 Fraction/整数仍有原语的实际拒绝门，不以截断冒充包围。

a>|b| 并不意味着当前固定精度与工作上限必可完成。接近退化的 m 会触发 precision 或 work-plan 拒绝。域认证失败也只表示“未认证”，不必然意味着真实根在域外。

## H3. 点 H 的严格有理包围

对任意 u，
logcosh(u)=|u|+log(1+exp(-2|u|))-log2。

2|u|<=2^21，符合已冻结 exp_negative_extended 的量域。若 amount>=p+8，原语返回 [0,向上2^{-(p+8)}]；不能把非零指数当作精确0。否则最多五次额外缩放/平方接原 [0,8] exp 核。log1p 在指数区间两端分别计算，再由单调性合并。最后与已知 0<=logcosh(u)<=|u| 相交。

这里“与已知界相交”是严格 dyadic 向外操作，不是把不一致结果硬夹成成功。空交集由原 Grid 拒绝。b<0 时 scale_by 按符号交换端点。

令 epsilon=2^-p。H0所引原证明给出：

- 扩展指数区间宽<=7678 epsilon；
- 单点 log1p 宽<=21 epsilon；
- 两端 log1p 合并宽<=7720 epsilon；
- 正项 log2 和加尾宽<=(p+1)epsilon。

因此 logcosh 重组宽<=(7722+p)epsilon<=7882epsilon，保守用8192epsilon。
精确有理 a*u 的 dyadic 包围宽<=epsilon；乘 b 增加至多2epsilon舍入宽。因此 H 点宽不超过
(3+8192|b|)epsilon。
源码用 K=4+8192|b| 留一格余量，并实际检查 width<=K epsilon。

另由 H(0)=0 和全局斜率可知 H(u) 属于
[min(m*u,M*u), max(m*u,M*u)]。
源码再次向外相交，只能收紧有效区间。u=0 直接返回精确0，不取 log/exp。

## H4. 宽 RHS 的输出语义

逆入口返回所有 H^{-1}(y), y∈[r,s] 的共同包围 [l,h]，并保证

h-l <= (s-r)/m + 2^-q.                         (1)

右边第一项是输入不确定性经逆的上界；第二项才是本次算法允许的额外宽度。宽 RHS 不被错误地标成 q-bit 窄根，也不被仅因其宽度而拒绝。返回 result 明列 rhs_width_over_m、additive_tolerance、width_goal 与实际 width。

r=s=0 且0在域内时返回[0,0]；b=0时直接返回[r/a,s/a]并精确检查域。这两分支0次点 H/原语，不受不必要的超越精度计划阻挡，但仍检查类型、q、系数和域。

一般分支先求严格 H(L),H(U)，要求

upper(H(L))<=r，s<=lower(H(U)).                (2)

(2)是保守充分域门。所有根由此在[L,U]。门失败留存两端实际点记录，不把“存在真实根”的抽象定理替代数值域证明。非零根恰在所声明边界时可能因外包舍入而未获认证；调用者应给有依据的更宽域，不能删门。

## H5. 符号分段斜率逆与有限步终止

设当前确含全部根的括区为[l,h]，取精确有理中点 c=(l+h)/2；H(c)∈[v,w]。
置 dL=r-w、dU=s-v。严格根提案为

P_low = c+dL/(m if dL<0 else M),
P_high= c+dU/(M if dU<0 else m).               (3)

证明：正残差 d 的位移在[d/M,d/m]；负残差 d 的位移在[d/m,d/M]。两个分段端点函数均连续且递增，故对残差包围可分别代入 dL,dU。不能对同号残差一律除 m。

(3)向外舍入到2^-p网格，再与旧 exact Fraction 括区相交。若 w<r，再取下端至少 c；若 v>s，再取上端至多 c。这两分离分支的宽度至多旧宽的一半。中点保留为 exact Fraction，而非先外扩域边界到 dyadic，故不会在声明域之外评价 H。

若两区间相交，则 dL<=0<=dU，由(3)得到

new_width <= (s-r)/m + K*epsilon/m+2epsilon.   (4)

计划取最小 p∈[48,160] 满足
(K/m+2)*2^-p <= 2^{-(q+2)}。                 (5)

所以相交分支一次即达到(1)，并留额外余量。连续分离分支每步半宽。设
N=q+ceil(log2(max(1,U-L)))+1<=150，
则即使全走分离分支，N次后宽<=2^{-q-1}，也满足(1)。不需要“碰巧命中机器中点”，不要求 H^{-1} 凹。

任何空交、超宽、计划不够、内部预算失败均抛明确错误并保存前缀。它们不被降格成宽但成功的结果。

## H6. 工作、位数与前缀边界

原 Grid 的1,000,000 touch和16384整数位上限不变；Fraction进入原语仍须<=4096bit。计划为静态充分上界，不是实际 CPU 秒数或进程内存保证。

记 d=p+(p mod2)、c=floor((p+9)/2)。逐原字计数：

- log2 首次和、尾、两份端点记录不超过5p+16 touches；
- exp 两个Horner加最多九次平方不超过26d+120；
- 每次 log1p 不超过15c+21；
- 新点在两次log1p之外还用35次touch以内：log2/exp/两个log端点记录4、合并box1、logcosh重组point/add/sub/clip共14、logcosh端点1、a*x与b*logcosh的point/scale/add共8、斜率clip6、最终端点1。
- 故首次log2另计后，单点上界为26d+120+2*(15c+21)+35=26d+30c+197；源码取T_H=26d+30c+256，余59次。原Grid的point=2、add/sub=3、mul_div=4、scale_by=3、clip=6、endpoints=1，均按实际touch计。
- 每次逆最多2+N点。总计划
  B=(5p+16)+(2+N)T_H+64+32N
  必须<=1,000,000，且finally核实际计数不超过计划。
- q=128、原两 R381 target、最大声明域时p=136、N=150、B=910264。
- a=1+2^-16,b=1,q=128、最大域时p=160，但B=1059952，明确拒绝；
  a=1+2^-17,b=1则所需p=161，精度门先拒绝。

位数上界不是凭旧外部2048bit定理套用。设输入域端点分母 dL,dU。每个括区端点来自原边界、dyadic提案或精确中点，故第t步分母整除
2^{p+t} dL dU。
p<=160,t<=150，保守分母<1335bit，域内分子<1356bit。
m,M分子<=513bit、分母<=512bit。H端点的 dyadic整数因 |H|<=2^37加向外格而<=p+38bit。
由分数加减
bits(n1*d2±n2*d1)<=max(bits(n1)+bits(d2),bits(n2)+bits(d1))+1
逐次得：残差分子<=711、分母<=673；除m/M后分子<=1223、分母<=1186；加中点后均<2600bit，取整前乘2^p仍<2800bit。a*x、m*x也<2100bit；宽度目标与计划分数<1800bit。用宽松3072bit统摄这些内部有理式，因此4096门有真实余量。原语自身系数、幂、dyadic乘积更小。

每次至多152个点记录和150个步记录；点/步在计算前加入caller-owned journal，entered与returned分开。点失败保留已经得到的log2/exp/log1p前缀；逆步骤保留before和当前索引。顶层finally无条件取工作计数和log2证据，最终保留错误不能覆盖科学首错；它可以阻止一次本来成功的返回。无文件I/O、无子进程、无持久化承诺；物理owner和有限输出分片属于后续明确合同。预算拒绝前的原始用户对象也不得被无界JSON重编码。

## H7. 接回 variance-F / H 单调传播的精确位置

冻结 variance20 原型目前仍只支持 H(v)=s*v。本模块不改其五runtime或已运行菜单；未来适配至少需要：

1. 全部baseline/candidate/interpolated净payoff盒有同一个D，beta>=0,delta>0,beta*D<=1。概率、费用、折扣、终值与信息结构属于同一真实模型。
2. 先给 F+delta*rate 的严格 RHS 带，再用同一 HSpec 取逆。若精确 RHS 分数超过512bit，应由另行声明的向外有理压缩生成新输入带并计入误差；不能截断后假装原输入。
3. 每个状态全部相关 backup（及共同setup）须有根域认证。不能只认证选中动作而用它覆盖未知动作。
4. 在已认证的整条连接上，H'的下界m控制值误差：逆误差<=RHS误差/m。
5. 对非负 continuation 增量d_i与同一冻结实际p,gamma，
   T(W+d)-T(W) >= [(1-beta D)/M] sum_i p_i gamma_i d_i。
   这里用上斜率M，不是m；beta D=1时仅有非负性，不能造严格改进。
6. 原affine核的除s和p*gamma直接递推不能逐字搬来。先重做 nonlinear backup带、baseline值带和严格局部margin，再用上述保守系数。
7. STOP仍直接取终值。共同setup属于另一个明确单原子零rate H逆；它不是免费，也不是每个动作多套一层 H。若部署多了费用E，则只在净RHS增量G-E非负且共同域有效时，才可用(G-E)/M作该setup后的gain下界。负增量不能套同方向的上斜率式。
8. 根域、H coefficient target、utility单位、data/parameter generation、历史/预算和selector账单必须同一。区间重叠时保留“不足以接受”；不因某次实数proxy下界为正就宣称原机器生成器已改进。

## H8. 与机器结果的最小合法桥

给定独立冻结的机器输出word z，并另有严格原目标 RHS 带[Rlo,Rhi]及本接口 H(z)带[Hlo,Hhi]，可以用同一 m/M 的符号残差公式给出真根包围或误差界。z只作被检点，不成为真值；其是否落入真根窄带应如实报告。

若只有旧trace的summary RHS而未观察kernel内部RHS，或softmax词未归一的语义没有确定，就只能声明相应新命名的real target，不能回填原内部状态。机器residual<=2e-12本身不提供严格实数残差。真实波形MSE、模型输出误差、softmax/费率舍入、原80步分支均不由本H接口自动闭合。

## H9. 独立有限参考规格

配套16项固定规格仅为后续一次资格设计，尚无实际。独立参考在[-4,4]用正项cosh Taylor加明确尾界、单独有向有理取整，再以2的整数幂约化和正项atanh求log；不得导入候选Grid/HEngine、读取候选结果反推参考或调用候选比较器。对大域的E08，仅参考其真根所在[-1,0]，极端domain端点另用全局斜率证明包含，不把巨大的cosh值放进普通浮点库。

规格将检查点包围、逆包围交集/独立细带包含、(1)的精确有理宽度、原target差异、所有日志前缀与0旧公开H/0sqrt等范围。有限资格不代替H2–H6的全域证明；十六例更不是新模型成绩。
