# 保存机器锚点驱动的严格 H 逆与有限 DAG 接口

状态：SOURCE_ONLY。本文和 seeded_h.py 没有执行、导入、AST 或数值资格。
原 v1 42 项、Root v2 60 项和 g002 三逆实际均保留；本后继不重放或修改其冻结源码。

## S0 原目标和完整来源

仅使用已冻结 strict_h.py v2 的两个明示实提升：
H(x)=A x+B logcosh(x)，x∈[-4,0]。
A、B 必须由 HProfile.fixed 的目标身份生成，不能运行时回填。
PROFILE_PARAMETER_REAL_LIFT 是 1+lift(delta)lift(rho)、lift(delta)lift(lambda)；
SOURCE_COEFFICIENT_REAL_LIFT 是原实际源码计算出的 binary64 A、B 的精确有理提升。
两者不是机器浮点 H 程序的区间语义，也不能相互替代。

固定系数原字解码为
B=5764607523034235/1152921504606846976；
A_parameter=293994983674745979/288230376151711744；
A_source=2296835809958953/2251799813685248。
相应 m_parameter=1170215327175949681/1152921504606846976，
m_source=1170215327175949701/1152921504606846976。
所以 1<m=A−B，M=A<2，0<B<1/128，m/M 的分子分母均不超过 61 bit。
因为 tanh(x)∈[-1,0]，本负域上的斜率界是 m≤H′(x)≤M；
不要把 M=A 扩展到正半轴。

strict_h.py v2：blob da0c7c5c9488d27120fac8bf7d05471ca9c89efd，
11467 B / SHA256 ccedf731f9b60505d5938231c158d269dd93218197cc7a09096c875ae5a98add。
dyadic_interval.py：blob fa8030f29bbe551d74c92cfac28b42a519d48af9，
4622 B / bd8c4364d8d93e30180b8a9a65cc5d9f9daf4efc3d191b250851b10cbdffb706。
本新 seeded_h.py 初版完整原件：
blob 3993a4fb1296b2fc4736a4803df90f8a3bfc274e，
6959 B / 550a73087d64190bdabc638fd4d2104aaceefae058dec3c65302ce50f18d83ed。
创建及全文回读相等只证明源码身份，不是数值执行。

父节点/DAG包 d72bbeec972ed53f5de5866b1face0dbe227d486 继续适用，
并采纳 D8 勘误 ba1bd6678ad9732f3d33f64820aee2b95e1fa38c：
随机化论证限共同 H/时钟的 continue，STOP 单列；动作 rate 要共同或仿射平均。

## S1 不依赖机器残差的锚点不等式

令 c∈[-4,0] 为任意精确数。它可以来自保存的 binary64 字，无需接近根。
新严格原语给 H(c)∈[a,b]。欲包围全部 H^{-1}(y)，y∈[r,s]。
设 d_L=r−b、d_U=s−a，定义

L(d)=d/m（d<0），L(d)=d/M（d≥0）；
U(d)=d/M（d<0），U(d)=d/m（d≥0）。

则所有根位于 [c+L(d_L),c+U(d_U)]。
对位移 Δ<0，H(c+Δ)−H(c)∈[MΔ,mΔ]；
对 Δ≥0，该差在 [mΔ,MΔ]。
分别反解两组不等式，再用 L、U 的单调性即可。
包括残差全负、全正、跨零和等号，不要求 c 位于根带内。

随后与已有严格括区及 [-4,0] 相交，执行 dyadic 向外舍入。
代码先向外舍入再与旧 dyadic 括区相交，仍保留全部真根。
空交集是显式一致性失败，不能硬夹成边界根。
中心、残差、未舍入区间和前后括区均保存在 steps 中。

## S2 根存在的域门

H 严增，H(0)=0，H(-4)≤-4m。
所以 r≥-4m、s≤0 是一个无 H 调用的保守充分域门。
若 r<-4m，允许一次严格 H(-4)∈[a_-,b_-]，
要求 r≥b_- 且 s≤0，与原严格 v2 的有向域门一致。
失败只说明本程序未证明根在声明域内，不说明真实根一定出域。
H(-4) 的机器点估计不能替代 b_-。

域证明和锚点估计分开。锚点须是有限 binary64 且精确提升在 [-4,0]。
-0、+0 都提升为数学零；不作机器符号零行为相同的主张。

## S3 中点收敛和有限调用上限

当前括区 I=[l,u] 宽 W，包含 H^{-1}([r,s])。
取 c=(l+u)/2，ε=b−a，w=s−r。
每个残差端点绝对值≤M W/2+ε，因为对应真根位于 I，
而 H(c) 与包络端点之间相差≤ε。

S1 未舍入区间宽度≤
(w+ε)/m+max(|d_L|,|d_U|)(1/m−1/M)
≤[B/(2m)]W+w/m+2ε/m。
向外舍入每端增加不足一个 2^-p 单位；交旧区间不增宽。因此

W_new≤ρW+w/m+2ε/m+2·2^-p，ρ=B/(2m)<1/256.    (S3)

该推导覆盖同号与跨零残差，不是假设机器迭代收敛。
原 H 原语保证 ε≤128·2^-p。q∈[16,128]、p=q+24，
输入带宽 w≤m·2^-q/4 时，additive≤2^-q/4+258·2^-(q+24)。
其无限几何和小于 0.252·2^-q。

第一次用任意保存字作中心后，交 [-4,0] 的宽仍≤4。
再做 n=ceil((q+4)/8)+1 个中点步骤，
4·256^-n≤2^-(q+10)，与 additive 几何和相加严格小于 2^-q。
所以最多 2+ceil((q+4)/8) 个 anchor/midpoint H，
最坏再加 S2 的一个域端点 H。q128 时分别最多 19 和 1。
程序按实际宽度早停，不能预填实际次数。
r=s=0 可由 H(0)=0 直接返回精确零，0 H 调用。

## S4 位宽、操作预算与停机范围

rhs 两端分别是 Fraction，分子绝对值、分母≤2048 bit。
不能恢复为旧 v1 的 4096-bit 外部门；旧反例仍有效。
锚点是有限 binary64 原字，其分母≤1075 bit，
由 |c|≤4 得分子≤1077 bit，而不是任意 2048-bit Fraction。

p≤152，H 包络端点是整数/2^p，且 |H|<8。
分母 bit_length 是 p+1；端点分子保守≤p+4。
用 bits(a/b±c/d)≤max(bits(a)+bits(d),bits(c)+bits(b))+1：
一个 rhs−H_endpoint 的分子≤p+2053≤2205，
分母≤p+2049≤2201。除以固定 m 或 M（各分子分母≤61 bit）
后分子≤2266、分母≤2262。
加锚点后的分子≤max(2266+1075,1077+2262)+1=3342，
分母≤2262+1075=3337；统一使用3345-bit粗界。
因此真实进入 Grid.rational 的新 Fraction 保持≤4096 bit。
Grid.point 再乘 2^p 后≤3497 bit，低于16384-bit整数门。
后续中点分母≤153 bit，界更小。原 H 内部位宽沿用已审 v2 推导。

两个外部 rhs 相减仅做带宽比较时，Fraction 可达4097 bit；
该临时差并不作为新的 H/Grid 外部 Fraction。
交叉比较整数也远低于16384 bit。本稿没有声称 Python 所有瞬时
Fraction 都≤4096；4096是实际 Grid.rational 受检接口门。

逐源码计数：Grid.point/clip/mul_div 分别至多2/6/4次 touch。
两个 exp Horner、至多三个正 atanh、多项式外四次平方及外层舍入
使单次非零 H 的粗界≤64p+512 touches。
20个最坏 H 与循环操作少于210000 touches，低于新 engine 的1000000门。
每个 inverse 创建新 engine；不能注入已经消耗预算的对象。
这只是有限源码工作界，不是 CPU/内存/墙时实测，更不能保证宿主不中断。

## S5 失败与验收

没有隐藏的旧逆 fallback，没有 float、libm、Torch 或数值库计算。
没有新增 NDU 风险 sqrt，没有改变 H/NDU/费用参数。
拒绝包括非法 word、非有限/域外锚点、非法目标、位宽、q超界、
反序/正/过宽rhs、未证明下域、空交集和资源耗尽。
started/completed 锚点调用分别保留，finally保留实际 engine 计数。
硬杀/内存耗尽后的持久化属于外部 owner 责任。

验收要绑定本源码和 strict_h/Grid 原字节，核每步严格 H 包络的前件、
残差分段、向外舍入、嵌套、最终宽度及实际有限计数。
旧机器值是否入带只能是比较结果，不是验收谓词。
相同 H 的不同参数 lift 不能因差异很小而混用。

## S6 接入完整递归 DAG 的合同

目标首先明确为：固定条件输入、固定合法策略、保存 kernel backup
probability 字精确归一化后得到的有限 law，及保存 terminal scalar 字。
这不是旧128任务混合法，不是未舍入生成器真概率，也不自动等于真实波形 MSE。
不同目标之间的桥必须另给误差，不能通过改名字闭合。

每个 child 真值在[L_i,U_i]中时，同事件 cost/rate/gamma 必须来自同一源。
不能把旧 machine joint_payoffs 当作重新递归后的真实 continuation。
在原 F 的完整 payoff 盒 beta·span≤1 时：
F_p(lower_vector)≤F_p(true_vector)≤F_p(upper_vector)。
分别严格包围两个端点风险，再接 H。
若 rhs 带宽超过单次逆门，要分别反演下端点和上端点后合并；
不许删除带宽门而继续引用S3的 q位保证。
最后根带含 propagated rhs width/m 和两端数值余量，
不是“每层q位”自动意味着最终根带≤2^-q。

STOP 直接用终值；原源码 mandatory setup 继续独立接一层。
当前 R381 的 rate=-1/64，概率只分配于00/10/01/11 continue masks。
00耗tick，不等于STOP。共同continue混合的值不超过最佳确定continue；
再与直接STOP比较，不能先给STOP套H作同一simplex原子。
保存的 gate law 是可控随机路由，不是无配对数据识别出的自然copula。
固定联合law下同时持有多个输出的连续暴露 α 仍可有严格内点最优。

本后继减少的是严格逆的有限工作上界。没有新增encoder充分性、
全神经参数最优、未知物理费用或 waveform 舍入界。
当前全joint DAG真实原件未到齐时必须保持WAIT_INPUT，
不能以合成表填补真实实验。原g002三次实际仍只对应已冻结的单节点目标。

## S7 源码资格状态

seeded_h.py：161行，SOURCE_ONLY，尚未AST/import/执行。
本文所有有限步骤与位宽上限是源码推导，尚未作新的scalar资格。
父 strict H v1/v2 与 g002实际由Root运行；不复记为本后继执行。
后续若要评估省下多少工作，只能对同一输入、同一target、
同一输出宽度统计真实新旧调用数；本稿没有填入速度或成功率。
