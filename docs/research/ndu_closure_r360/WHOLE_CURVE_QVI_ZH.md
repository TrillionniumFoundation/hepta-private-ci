# 从原生 400-state / 166-parameter 图到整个参数曲线的确定二阶界

状态：证明与 SOURCE_ONLY 独立入口；没有执行新 bounds、模型、jet、训练或采样。
对象是 pinned native Model::forward 的完整图，而非缺失的 Python forward_full。
原 native 源：Git blob 2494aed61430e9b3b712dd669d8b1e8de253cc67，
SHA256 dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28。
外层 retained-policy 定理见 POLICY_RETENTION_S23_ZH.md（原件 blob 3be1a5bfbecdf85657e08dd7c3ea4ec31fd1b559）。

## Q1. 两种导数合同，禁止从一点推广

固定 T∈[1,16384]，曲线参数 s∈I，全部 166 个 p_j(s) 和全部 T×5 个 x_n,j(s) 为 C2。
对整个 I 给定非负上界 P_j=(P0,P1,P2)、X_n,j=(X0,X1,X2)，分别界住
|p|、|p'|、|p''| 和对应输入量。所有下列量都取同一整个 I 上的 supremum 上界。

也可把一阶改为 ||Dθ·||、二阶改为双线性 operator norm，
其中 law 向量使用 ||Dθm||_{2→1}、||D²θm||_{2,2→1}。
相同乘积和组合不等式成立，但输入证书必须覆盖完整 θ 域和所有单位方向。
一次 directional 2jet 不能供给这些 operator 输入；一条曲线的二阶含曲线加速度。

固定 native 菜单的曲线明确为 p(s)=p0+s p1+s²p2/2，x 同式，I=[−ρ,ρ]，ρ=1/16。
精确、有理、无需 forward 的全段界是
\[
P0=|p0|+\rho|p1|+\rho^2|p2|/2,\quad
P1=|p1|+\rho|p2|,\quad P2=|p2|.
\tag{Q1}
\]
这与只取 p'(0)、p''(0) 不同。真实 neural encoder 曲线若不是这个二次多项式，
必须另给完整余项或全域 jets，不能借固定方向菜单替代。

## Q2. 实数图、frozen-field lift 与浮点实现分层

入口支持两个显式模式，互不冒充：

- INTENDED_RATIONAL_NATIVE_REAL_SPEC：源码物理小数按预期精确有理数解释，
  exp／sigmoid／softplus 按真实实函数解释；primitive 常数用本稿的解析界。
- PINNED_FIELD_REAL_LIFT_NUMERIC_GAP_OPEN：Root 正常收取并外部 pin 原 native 的
  k、call_scale、call[40]、psi[40]、waiting[8]、delta、missing，以及物理常量、SPAN、DT。
  每个 f64 字节作为精确 dyadic 常数，构造明确的实数 lift；非线性和后续算术按实数解释。
  程序核 snapshot identity、模型头物理常量和下面的有理不等式，不凭空证明 snapshot 来源。

实际 f64 程序不是经典可微映射；libm、普通算术、常量求值和 state validation 的误差
必须另给数值合同。原 intended 常量、采集的 rounded fields 与 ideal PDE 不能自动互换。
尤其源码 missing=−expm1(−R TAU) 和 delta=exp(−R TAU) 分别舍入，
不能在 frozen-field 模式偷偷设 missing=1−delta。
真实模式只有外部正常 field snapshot 及其来源证据到齐后才可运行；缺失时明确阻塞，
不得静默改用 intended 模式。当前该 snapshot／浮点误差仍未闭合。

## Q3. 完整 reachable region 与 B3

记 S=SPAN>0，λ=RELAXATION>0，d=DT>0，c=dλ∈(0,1)，bL=LOW，bU=bL+S。
sigmoid 使 target∈[bL,bU]，而
\[
b^+=(1-c)b+c\,target
\tag{Q2}
\]
保持该闭区间，|v|=λ|target−b|≤λS。
需核 reset−bU>2 spacing、reset−bL<38 spacing，保证固定 40-vector 的完整四槽支持，
并核整个 v 区间上的左右 rate 与全部 stay 正；实现逐项用有理数核这些条件。
这不依赖某条 sampled／visited 轨迹。

令 h=spacing。cardinal B3 四权重在局部 t∈[0,1] 的绝对一阶和
为 1+2t−2t²≤3/2，绝对二阶和为
(1−t)+|3t−2|+|1−3t|+t≤4。因此
\[
\|B_b\|_1\le 3/(2h)=C_B^{(1)},\qquad
\|B_{bb}\|_1\le 4/h^2=C_B^{(2)}.
\tag{Q3}
\]
按全局 40 坐标拼接，knot 两侧值、一阶、二阶一致；floor 索引不意味着完整向量不 C2。
实数完整权重和恒为 1，归一不改变它。浮点归一误差不属于这一恒等式。
intended h=1/20 时得到 30、1600。

## Q4. 完整 49-state transition 的列界

每 cell 的 m=(active40,age8,escape) 非负且 ||m||1=1，m+=P(v,b+)m。
将 v 与 b+ 当作独立 primitive 入口。内部 active 列的 v 偏导只有两个相反项，
幅度 d/(2h)；边缘 stay 项补齐同样两个项，kill／escape／FIFO 对该独立 v 的偏导为 0。
age0 列为 B(b+)，其余 age 为 FIFO，escape 为 identity。因此
\[
\|P\|_1=1,\quad \|P_v\|_1=d/h=C_v,\quad P_{vv}=P_{vb}=0,
\quad \|P_b\|_1\le C_B^{(1)},\quad \|P_{bb}\|_1\le C_B^{(2)}.
\tag{Q4}
\]
intended C_v=1/4。b+ 随 v 的总导数必须在 B_b(b+) db+ 中保留，不能因独立偏导为零而删掉。
boundary 更新、old-state observations 和 new-boundary deposit 的顺序与原 native 一致。

## Q5. Call/Risk 的全域 coefficient certificate

任一 observation 可写 O=m·o(b)，escape 系数为 0。
若整个 boundary 区间有 max_i|o_i^(r)(b)|≤C_r，r=0,1,2，则
\[
O_0\le C_0,\quad O_1\le C_0M_1+C_1B_1,\quad
O_2\le C_0M_2+2C_1B_1M_1+C_1B_2+C_2B_1^2.
\tag{Q5}
\]
这里 Bk、Mk 是同一区域的 boundary／law 导数界，交叉项来自 m'·o_b b'。

intended constants 下 k=4(√5−2)∈[15/16,1]，call_scale≥4−2/k≥28/15。
active call 系数在 [0,1]；intervention I 和 reset value Sreset 的绝对值≤4/5，
故 waiting call 系数绝对值≤6/7。Sreset'=2 hit、Sreset''=2k hit、I'=2。
于是可取 Call 的 (C0,C1,C2)=(1,15/14,15/14)。

令 δ=exp(−1/20)，M=1−δ，hit=exp(−k(reset−b))∈[0,1]，
ψ=hit(2−hit)，D=1−δψ，A=M/D。exp(x)≥1+x 给 M≥1/21、δ/D≤20。
|ψ_b|≤1/2、|ψ_bb|≤2，A≤1、|A_b|≤10、|A_bb|≤240。
(Aψ)_b=Mψ_b/D²，(Aψ)_bb=Mψ_bb/D²+2Mδψ_b²/D³，
故 waiting risk 的一／二阶界为 21/2、252。可取 Risk 的 (1,21/2,252)。

frozen-field 模式不使用 M=1−δ。对实际固定 M>0、0≤δ<1、k>0，
取 Dmin=1−δ、ψ1=k/2、ψ2=2k²，直接使用
A0=M/Dmin、A1=Mδψ1/Dmin²、
A2=Mδψ2/Dmin²+2Mδ²ψ1²/Dmin³；
age 系数用 Mψ1/Dmin² 和 Mψ2/Dmin²+2Mδψ1²/Dmin³。
乘以实际 psi／waiting 的绝对上界即可。Call 系数用实际 scale、call 向量和
I、Sreset 的区间界。kernel_certificate.py 完整列出这些有理计算。

## Q6. 初始化、gain、drive：全部交叉项

任意非负三元 bounds A、B 的乘积为
(A0B0, A1B0+A0B1, A2B0+2A1B1+A0B2)。
softplus 的导数界为 1、1/4，值≤1+|p|，故 gain bounds 为
(1+P0,P1,P2+P1²/4)；这包括 gain 参数与 observation 的二阶交叉。
sigmoid 一阶≤1/4，二阶绝对值≤1/(6√3)<1/10。
源码的 abs／max 稳定表达式在实数中分别恒等于 sigmoid／softplus，整体在 0 光滑；
本证明使用这个函数恒等式，不把各个 abs／max 节点单独当作 C2，也不认可任意 AD 的零点分支选择。
初始化 b0=bL+S sigmoid(p68+c)：
\[
B_{1,0}=SP_1/4,\quad B_{2,0}=S(P_1^2/10+P_2/4),\quad
M_{1,0}=C_B^{(1)}B_{1,0},\quad
M_{2,0}=C_B^{(2)}B_{1,0}^2+C_B^{(1)}B_{2,0}.
\tag{Q6}
\]
age 和累计 event 初始 jets 均为 0，不能把 initial deposit 二阶漏掉。

第 n tick 所有 cell 先读取旧 b。normalized boundary 的 bounds 为
(1,2B1/S,2B2/S)。drive 按原 166 参数布局：
bias20+c；lower cell 的 p5c+j·x_n,j；−gainCall·Call+gainRisk·Risk；
self p44+c·normalized_c；upper cell 的 p52+4(c−4)+j·normalized_lower_j。
对每个乘积使用完整三元规则，再相加得到 D0,D1,D2。
负号在绝对上界中取正，不改变实际 forward；不使用 new lower boundaries。

## Q7. 单步正向递推和 FIFO 首八 tick

target 的导数上界 T1=SD1/4、T2=S(D1²/10+D2/4)。
用真实 convex combination 得
B1+=(1−c)B1+cT1、B2+=(1−c)B2+cT2；
V1=λ(T1+B1)、V2=λ(T2+B2)。
令 Q0、Q1 是旧 age0 的值／一阶界。完整 law 二阶规则给出
\[
\begin{aligned}
M_1^+&\le M_1+C_vV_1+Q_0C_B^{(1)}B_1^+,\\
M_2^+&\le M_2+2C_vV_1M_1+C_vV_2
 +2C_B^{(1)}B_1^+Q_1
 +Q_0\{C_B^{(2)}(B_1^+)^2+C_B^{(1)}B_2^+\}.
\end{aligned}
\tag{Q7}
\]
证明使用完整链式公式
\[
(m^+)''=Pm''+2\{(P_v)v'+(P_b)(b^+)'\}m'
+\{(P_v)v''+(P_b)(b^+)''+P_{bb}((b^+)')^2\}m .
\]
括号中的 P_v、P_b 是一阶偏导；这里已使用 P_vv=P_vb=0。
其中 P_b m' 只读取 age0'，所以可用 Q1，不必粗填整个 M1。
P m'' 已含 age0''·B 项；额外再加一次该项会重复计数。

令 κevent=d·2 diffusion/h²（intended 为 5/16）。
age_new[0:7]=age_old[1:8]，age_new[7] 的三元 bounds 是
κevent·(1,M1_old,M2_old)。以全零 age 起步，更新编号 n=0..7 的旧 age0
及其全部 jets 严格为 0；首次可能释放在 n=8，即第九次更新。
实现逐 tick 维护 FIFO bounds，并断言这个零前缀，不以 visited mass 猜测。
累计 event 的 bounds 同时累加上述 event 三元组。
由 Q3–Q7 对 tick 归纳，每一步的上界覆盖同一整个 I；没有一次点 forward／jet 输入。

## Q8. 完整输出、head 和 J 的接合

八个 features 是四个 upper boundary normalized 的更新时间均值，以及四个最终值。
一／二阶 bounds 分别按相同均值和最终投影传播。
logit_o=p156+o+Σ_j p76+10j+o feature_j，必须保留
W''f+2W'f'+Wf''。加上全部 400-state、8 features、10 logits、8 event counts，
可得最终 426-vector 的整体 L1 一／二阶界。
对每个 448-step vector 的 old observations、drive、target、velocity、new state 和 event
也同样加和，得到完整 448T+26 trace 的 L1 bounds。

若 y=F(θ) 的 operator／bilinear 上界为 Y1、Y2，且真实目标 J=ℓ(y,θ) 的整域
||ℓ_y||dual≤A1、||ℓ_yy||≤A2、||ℓ_yθ||≤A12、||ℓ_θθ||≤A22，则
\[
L_J\le A_2Y_1^2+A_1Y_2+2A_{12}Y_1+A_{22}.
\tag{Q8}
\]
相应 L1／L∞ 对偶范数必须匹配。方向曲线下同式界住 j''，不是自动得到 operator Hessian。
可选的 fixed-label softmax cross-entropy 家族满足 ||gradient||∞≤1、
Hessian 各元素绝对值≤1/4，故沿曲线有
|CE''|≤(Σ logit_1)^2/4+Σ logit_2；不使用新标签。
这是显式可选 loss 合同，不声称项目的 global NDU 就是 cross-entropy。

原训练 map p(θ) 和真实 encoder x_n(θ) 的 P1/P2、X1/X2 必须自行认证。
若 anchored offset=c(θ)−φθ(anchor)W(θ)，其二阶含
c''−φ''W−2φ'W'−φW''；在多方向时是两项对称 mixed product。
导出 native166 的独立参数不能代替这些训练 map jets。

## Q9. 从 native law 到 controlled output law 仍缺什么

对真正的有限输出 law p_i(θ) 和 continuation U_i(θ)，应使用
D² E U=Σ[p_iD²U_i+Dp_i⊗DU_i+DU_i⊗Dp_i+U_iD²p_i]。
若 U0/U1/U2 与 P1=Σ||Dp_i||、P2=Σ||D²p_i|| 为整域界，
则 m1≤U1+U0P1、m2≤U2+2U1P1+U0P2；
q1≤2U0U1+U0²P1，
q2≤2U1²+2U0U2+4U0U1P1+U0²P2。
对 v=q−m²，有 v1≤q1+2U0m1，v2≤q2+2m1²+2U0m2。
固定 β≥0、δ>0 的 R=m−δβ(√(1+v/δ)−1) 可用
R2≤m2+βv2/2+βv1²/(4δ)。β、δ 或隐式 driver 若有参数依赖，须再包含其全部 mixed jets。
既有 NDU 反向稳定性／implicit-driver 证书可接这些真实 primitive 界；native Risk 不是 global variance。

400 维 native law 是八个 49-state 边缘 law 加八个 boundary，没有八 cell 联合分布。
相同 Bernoulli(1/2) 边缘可有 Y2=Y1（Var(sum)=1）或 Y2=1−Y1（Var(sum)=0）。
所以一般多输出 portfolio 的 joint risk 仍需 joint law、已证条件独立或足够交叉矩。
外部 normalized 输入没有有界 encoder 合同，不能借 Q24 ±8 替代：
σ(w x) 在适当固定 drive 处对 w 的一阶随 |x|、二阶随 x² 增长，故未知输入域没有统一界。
硬 STOP／first-passage 的路径分支也不由此有限平滑 Markov law 自动覆盖。

## Q10. 独立入口、固定菜单及失败合同

BOUND_FIXED_NATIVE_MENU.py 在 Root 审阅后才运行；这里只交 SOURCE_ONLY。
它验证实际 source manifest、原 MENU／native SHA 及五个 frozen fixture SHA；
沿用六个基点、五个 common curves 和 raw_0 的 166 basis，总计 196 curves、15040 tick propagations。
所有 p0／x0 按既有 f64/f32 字节精确读成有理数，Q1 directions 是既有 dyadic 公式，
不是新训练／oracle label。两种 primitive 模式必须显式选择。

每条曲线保存七个最终有理证书：final L1 的 value／first／second、full-trace L1 的三阶，
以及上述可选 CE 二阶。内部各 cell 的 envelope 节点不作为独立已保存证据；
完整传播算法和全部输入身份可供审阅，不能谎称逐节点 saved-only 重验。
每个 inspected numerator／denominator 限 16384 bits，不得把它称为未观测的所有中间 operand 峰值。
超过预算或域条件失败就输出失败，不填 0 或伪 finite bound。
每完整行≤64 KiB、每物理文件≤2 MiB；196 成功行总上限 12845056 B，
最多七个 row parts 加 summary。未观察正常 profile 的其他约束，不能据此声称资源已就绪。

该入口不 import 原模型，不使用点 jets，不调用 exp/libm/求根/optimizer/provider/ref。
actual counters 只在运行后产生，包含已开始／完成的 curve、tick、cell 传播及失败。
SOURCE_ONLY 现在没有 completed curves、数值 PASS 或可接受的真实参数更新。
仍须闭合 field snapshot／numerical error、真实 encoder／anchor／controlled joint law、
目标 ℓ 或 NDU backup 的全域合同及 retained-policy 的 credit/gap/feasibility。
