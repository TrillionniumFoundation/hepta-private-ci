# HCSN 真实非线性闭环：有限 40 步数值证书

## 结论和限定

本证书覆盖原有 3 个训练 parent（65201、65203、65209）各自 train_x[:4] 的完整原始 FP32 forward：12 条序列、480 个网络步、3840 个 cell 步；每个网络有 8 个 cell，每个 cell 有 26 个活动状态和 2 个 reset age 状态。它闭合的是**这批实际轨迹相对于明确 exact-real 离散模型的有限时域数值误差**，并把真实状态反馈纳入传播。参考模型没有把记录的 drive 固定成外部控制输入。

主证书及独立复核均实际 exit 0。全部 cell、全部时刻的半 L1 状态误差上界最大值为 1.1283273844258312e-5；12 个最终读出绝对误差上界最大值为 0.0012584308122987225。使用全局 tanh 1-Lipschitz 界而不利用实际饱和位置时，相应值为 1.724382731691973e-5 与 0.001758477258785115。

这些数是保守误差**上界**，不是测得的真实偏差、模型质量、准确率或泛化提升；本批数据全部为已存在训练序列，不是新 fresh 集。主验证 22.0239425 秒、独立复核 112.374273125 秒是证明检查成本，不是训练时间优势。没有训练、参数搜索、读取目标数组或新增外部样本。

Profile 为 hepta.hcsn.closedloop-real-f32anchors.finite40.v1。参考模型使用已存储 FP32 参数、输入、特征表、force/reset 表、物理常量及 dt 的精确实数值，使用实数 tanh 与 B(z)=z/(exp(z)-1)、B(0)=1；它不是原训练时未舍入的 FP64 参数模型，也不是连续 PDE 的离散化收敛定理。主证书不依赖 NumPy tanh/expm1 正确舍入的假设。

## 来源、执行与身份

- 原 Python 算术源：TrillionniumFoundation/hepta-private-ci @ 951e6f06b6b5a0595a3714df7767426f8e71c546，qualification/hcsn_continuation_20261205/dynamic_network/deployment_precision/backend.py。
- backend.py SHA256：fe8013f7d6a6d70f3c087ebd869d79fbbf533dd852ce287f5d9f1183853ab696。
- 固定 TABLES.json SHA256：536c3e2b41e06e343e5eb0afd28a5dda042bee7aa08afc9686e230d076fb1c79。
- 原生 population port 受验源 commit：aec74d46050227e60b9cbfc11abf8af452cc9784；codex-rs tree f1a5d29c2a0acb0e228fac4e8c5cd24ed13fe662。
- 原 Python frame SHA256：34277247af37732fdcf637e6671d46c9be00e0692918cdfdc579176d46353230。
- 原生实际 trace SHA256：ae97efda5ef180e907ea7d376d7b15331f8bdba3ebb5e12c1fce1f5e54d34b0c。
- 原生局部 Fraction bounds SHA256：821484357cb3b85882fea8a0d5d5d410f555d7ee443c17c4519082de8fc3c0c4。
- 本轮 capture anchors SHA256：747740bda2a0640c96d708fabb901215c79ec00091ed7eb9d6982d4a18c27fc5。
- 冻结 CLOSEDLOOP_PROTOCOL.json SHA256：95d932d0f684718705ca74d831f4536d61edf01e9044ce5c638ec2da09eecf04。
- 主结果 SHA256：cb1f0daf7297af38ac2d239f4a427a110fee9a1b1015f1cb1e2d68c22460c0d9。
- 全部网络传播 tape SHA256：9a8fec6c71ee03575045780754164fe015b7605167812c2d2ecba0fcdd5176eb（8,166,451 bytes）。

原生 port 的完整来源审查、439/439 Nextest、Thomas 每一舍入点验证、质量反例与 root 独立审查保留在相邻 native_population_trace_20261207 交付。此处不把 Python 捕获冒充原生执行：原生内核实际生产 before/solved/after 及中间舍入 tape，并已与原 Python 3840 条源轨迹逐位比对。该原生 port 只实现固定 rate 的 population 步；本轮闭环证书读取原模型真实 rate 与状态来源，证明完整反馈参考的数值误差，并没有声称原生 port 已实现整个参数/特征/tanh 网络。

本轮额外执行原 forward 6 次，3 个 parent 各做 plain 和 observed。observer 只复制已计算的 rate、solve、state、drive；最终 features、prediction、final_state 的 IEEE bits 全部相等。新 frame 文件 SHA 必须与上轮已保留的 3840 条原轨迹相同，否则拒绝。capture 直接从已校验 SHA 的 parent NPZ 和 data NPZ 取 selected 参数及 train_x[:4]；未访问 target 数组。构造器用固定表适配器替代旧表生成，forward/rate32/step32/solve32 原始算术方法未修改。NumPy 2.0.2、SciPy 1.13.1、Python 3.9.6/Mac arm64 的环境身份明确记录，未冒用旧 Linux NumPy/SciPy 版本。

## 1. 精确定义：full state、rate 和真实反馈

令单个 cell 状态为 x=(p,a0,a1)，其中 p∈R^26；r≥0 为 reset 分布且 1^T r=1。h 为 FP32 0x3ccccccd 的精确值，h>0。

对控制 u∈[-30,30]，记

Pe_k(u)=(ref-force_k)·dx/d − (dx/top)u，
s=d/dx²，d_k(u)=s B(Pe_k(u))，
u_k(u)=s B(-Pe_k(u))，k<25；u_25(u)=0。

这里用 u_k 表示向上一格的 rate，用 u 表示 cell 控制，二者不同。所有物理常量 d、dx、top 都为正的存储 FP32 值。B(-z)=B(z)+z，因此源码计算 s(B(Pe)+Pe) 与 sB(-Pe) 在精确实数参考中相同。

设 Q(u) 为活动网格的列生成矩阵：对角为 -(u_k+d_k)，相邻列有 up/down；底部 down_0 流向吸收事件，顶部 up_25=0。K(u)=I-hQ(u)，R(u)=K(u)^-1。

完整步定义为

v=R(u)p，
p'=v+r a0，a0'=a1，a1'=h d_0(u)v_0。        (1)

输入固定为记录的 FP32 x_input(t)。原 recurrence 的 3 个特征组成表 F∈R^(28×3)，每个 cell j 的特征为 y_j=F^T x_j。对接收 cell i：

raw_i(x,t)=b_i+W_in,i x_input(t)+Σ_j Σ_a W_rec,i,j,a y_j,a，
u_i(x,t)=30 tanh(raw_i(x,t)/30)。               (2)

reference 每步在**自己的 x(t)** 上重新计算 (2)，不是使用实际轨迹记录的 drive，也不是在初始状态冻结 rate。

## 2. 全局不变域与固定控制的半 L1 非扩张性

把底部事件加入一个吸收状态，构造 27×27 生成矩阵

Qbar(u) = [[Q(u), 0], [d_0(u)e_0^T, 0]]。

所有非对角元素非负，列和为零。对有限非负 rate，exp(t Qbar) 非负且列随机；例如可由 uniformization 的非负幂级数直接证明。因此

Rbar(u)=(I-hQbar(u))^-1
        =∫_0^∞ exp(-s) exp(shQbar(u)) ds

存在、非负且列随机。它的左上块为 R(u)，左下块为 h d_0 e_0^T R(u)。故

1^T R(u)+h d_0 e_0^T R(u)=1^T。                (3)

由 (1)、(3)、r≥0 且 sum r=1，完整 28×28 步矩阵 T(u) 也是非负列随机矩阵。于是

x≥0、1^Tx=1 ⇒ T(u)x≥0、1^TT(u)x=1，
||T(u)z||_1≤||z||_1，所有 signed z 均成立。     (4)

这一结论允许控制由当前全网络状态任意选择；因此 exact-real 闭环 product simplex (Δ^27)^8 对任意有限参数及有限输入全局不变。每一步 rate、resolvent、reset 均有唯一确定值，从相同 reset 初始状态得到唯一有限 40 步参考轨迹。

**不能把 (4) 写成全局严格收缩。** 取 x=(0,1,0)、y=(0,0,1)，则半 L1 距离为 1。无论反馈产生什么 rate，二者的活动质量都为零，所以 Tx=(r,0,0)、Ty=(0,1,0)，下一步距离仍为 1。这个反例对真实闭环也成立，因为此处 rate 无法影响零活动质量。没有全扩展状态统一 ρ<1 的单步半 L1 收缩定理；本证书使用有限时域累积。

实际 FP32 状态并不假定属于质量严格为 1 的 simplex。每个实际 before/after 从 native trace 精确解码并检查：所有分量非负，总质量在 [0,2]。与理想质量 1 的差在下文显式保留。

## 3. B 函数导数与控制到 kernel 的严格灵敏度

对所有实数 z，B(z)>0。利用

B(z)=1 / ∫_0^1 exp(tz)dt

可得 B'(z)<0。由 B(-z)=B(z)+z 微分得

B'(z)+B'(-z)=-1。

因此 -1≤B'(z)≤0（在 0 处取连续延拓 B'(0)=-1/2）。记

β=d/(top·dx)>0。

向上 rate 随控制单调减少、向下 rate 单调增加；对每个内部列，

|∂u_k/∂u|+|∂d_k/∂u|=β。                      (5)

顶部 u_25=0，剩余导数绝对值≤β。因此任意两控制值 u,v 的 rate 变化满足 |Δup_k|+|Δdown_k|≤β|u-v|。生成矩阵该列的半 L1 范数为

g_k=(|Δup_k|+|Δdown_k|+|Δup_k+Δdown_k|)/2
    ≤|Δup_k|+|Δdown_k|≤β|u-v|。               (6)

(6) 在底部包含吸收事件，不能丢掉 down_0 的吸收分量。

Resolvent 恒等式给出

Rbar(v)-Rbar(u)
=Rbar(v)·h(Qbar(v)-Qbar(u))·Rbar(u)。

两侧 resolvent 的 L1 operator norm 为 1。故对非负活动输入 p，质量 m=1^T p，

0.5||[Rbar(v)-Rbar(u)](p,0)||_1≤h β m |u-v|。 (7)

reset/age 列与控制无关，所以 (7) 同样界定完整 T 的控制变化。对理想概率状态 m≤1，可用 hβ|u-v|；对实际状态必须使用其精确活动质量 m，不能擅自换成 1。

本轮 β 的严格区间和 hβ 上界以 Q256 整数保存；显示值分别约 0.061538465801604526、0.0015384616679649781。

## 4. 相对于完整 nonlinear law 的局部舍入误差 η

对每个实际 cell 步，记录的 before=(p,a0,a1)、实际 solve 输出 vhat、after=(p+,a0+,a1+) 均为精确的 FP32 值。首先用 reference 式 (2) 在**实际状态 xhat** 上计算 nominal exact-real 控制 u0，再求它的 reference rates。定义

ρ = p-K(u0)vhat，
qp = p+−vhat−r a0，
q0 = a0+−a1，
q1 = a1+−h down_0(u0)vhat_0。                 (8)

由 joint active+escape resolvent 的列随机性，ρ 经过求逆及 escape 的合并贡献 L1 不超过 ||ρ||_1；因此

η_direct = (||ρ||_1+||qp||_1+|q0|+|q1|)/2

满足

0.5||actual_after−T(u0)actual_before||_1≤η_direct。 (9)

这既包含 Thomas 舍入，也包含 escape 乘法、reset 加法和 age 复制。实际质量变化必须满足

Δmass = −Σρ+Σqp+q0+q1。                        (10)

主证书使用区间检查 (10) 包含实际精确质量差。旧“只检查 Thomas residual”的界未覆盖 (8) 后三项；上轮原生证据中存在 1098 个实际步骤的 solve-only 界低于真实局部 half-L1 误差，本轮不沿用该漏洞。

另一路有效界复用已独立 Fraction 验证的 η_native，它针对记录的 FP32 up/down 的精确 kernel。对记录 rate 与本轮 reference rate 的差，用 (6) 的通用列范数

g=max_k (|Δup_k|+|Δdown_k|+|Δup_k+Δdown_k|)/2，

以及**实际活动质量** mhat_active，得

ν_rate=h g mhat_active，
η_alternative=η_native+ν_rate。                 (11)

取两条有效上界的最小值

η=min(η_direct,η_alternative)                   (12)

仍是有效上界。两条界不相加，也不把最大 ν 与最大 η 跨步骤相加。

这里 ν 包括实际 raw/features/input matmul 的 FP32 舍入、tanh/乘 30、Pe 算术、bernoulli32 多项式或 expm1、rate 除法等全链路影响：我们直接比较记录 rates 与独立求出的 exact-real nominal rates。无需假定 NumPy tanh/expm1 的特定误差 ulp。记录的 drive 与 nominal drive 的差只是额外诊断，不能再重复加入 η。

## 5. 质量修正后的消息反馈界

把原本“feature 然后乘 recurrent weight”在 exact-real 模型中合并为每条有向边的 observable：

c_ij(k)=Σ_a W_rec,i,j,a F(k,a)，k=0..27。

定义 L_ij=max c_ij−min c_ij，M_ij=|(max c_ij+min c_ij)/2|。这种合并保留特征和权重的符号抵消；不是把 Σ_a |W| osc(F_a) 当成最精确的系数。

令 z_j=xhat_j−x_j，e_j=0.5||z_j||_1，δm_j=1^T xhat_j−1。对中心 m_c=(max c+min c)/2，

|c^Tz_j|
≤||(c−m_c1)||∞ ||z_j||_1+|m_c||1^Tz_j|
=osc(c)e_j+|m_c||δm_j|。                      (13)

于是

|raw_i(xhat,t)−raw_i(x,t)|
≤D_i=Σ_j[L_ij e_j+M_ij|δm_j|]。               (14)

质量项不可删除：原生轨迹实际存在非零质量漂移。特别是常数 observable 的 oscillation 为零，但它仍看得见质量误差。

控制 ψ(r)=30tanh(r/30) 的导数为 sech²(r/30)∈[0,1]，因此全局

|Δcontrol_i|≤min(60,D_i)。                     (15)

可进一步使用当前 nominal raw r0 的位置。真实 reference raw 位于 [r0−D_i,r0+D_i]；利用 tanh 单调性，

|Δcontrol_i|≤
max(ψ(r0+D_i)−ψ(r0),ψ(r0)−ψ(r0−D_i))。        (16)

主证书用外包区间对 (16) 的所有端点求值，再与 (15) 取最小值。这个收紧使用实际 tanh 饱和位置，并没有假定反馈固定、Jacobian 常量或统一谱半径小于 1。

## 6. 完整闭环递推与最终读出

在每个时刻引入中间状态 T(u_i(xhat))xhat_i。由 (9)、(4)、(7) 和理想活动质量≤1，

e_i(t+1)
≤η_i(t)+e_i(t)+hβ |u_i(xhat(t))−u_i(x(t))|。   (17)

(14)–(16) 中所有 e_j 都取上一时刻已证上界；因此从 e(0)=0 起归纳得到全 40 步有效界。没有在证书中执行/近似“真实 reference trajectory”来代替这个归纳论证。

因 actual_after 非负、理想 after 质量为 1，还有无条件界

e_i(t+1)≤(actual_mass_i(t+1)+1)/2。             (18)

主证书对 (17) 与 (18) 取最小值；这只用非负性，不把实际状态强行归一化。

主证书平行维护 global 和 tanh 两组半 L1 上界，全程检查 0≤tanh≤global≤mass cap。所有乘加均用 Q256 整数向外取整；e≤1e-3 的判断执行 e_q256·1000≤2^256，不用展示用浮点近似值判定。

最终读出系数为 c_out,j(k)=Σ_a W_out,j,a F(k,a)。按 (13)，最终真实 exact-real 输出 y 与实际 FP32 prediction yhat 的误差满足

|yhat−y|≤η_readout+
Σ_j[osc(c_out,j)e_j+|mid(c_out,j)||δm_j|]，     (19)

其中 η_readout 是 actual final state 上，记录的 FP32 prediction 与 exact-real 线性读出的直接差。所有 12 个最终 state bits 必须与补录原 forward 的 final_state 一致；未只验证一个输出截图或中间头。

## 7. 主区间算术为何严格外包

intervals.py 内部表示 [lo/2^256,hi/2^256]。加减精确；乘法穷举四角并 floor/ceil；除法先排除包含零的分母，再对四角有理商 floor/ceil；整数除法同样向外。所有 FP32（包括 subnormal）都可被该 dyadic 网格精确表示，解码拒绝 NaN/Inf。

正 exp 在冻结域 0≤x≤256 内，选 m 使 y=x/2^m≤1/16。对 48 项正 Taylor 部分和 P48(y)，下一项 t49=y^49/49!；余项后续项比≤y/50，因此

P48(y)≤exp(y)≤P48(y)+t49/(1−y/50)。            (20)

每一项及 (20) 使用外包区间，分母严格为正。之后进行 m 次区间平方。lower 不使用未经证明的经验截断值，upper 有明确几何尾项。

tanh 以 (exp(2x)−1)/(exp(2x)+1) 包络，负数用奇对称，区间用单调端点。若 x≥128，由 e>2 得 1−tanh(x)<2 exp(-2x)<2/2^256，因此直接使用 [1−2/2^256,1]；这是解析饱和界，不是截断真实状态。

B 用 exp 包络和恒等式 B(-x)=B(x)+x；当 0<x≤2^-120 时，以 -1≤B'≤0 得 B(x)∈[1−x,1]，避免近零除法。区间 B 由其单调递减端点构造。解析已知 B≥0、正参数 tanh∈[0,1] 可与计算区间取交，不改变实际计算。

每个 nominal rate 区间宽度必须≤2^-96。实际最大宽度为 38637074/2^256≈3.3367628353965713e-70。这个宽度门槛检查是对整个 3840 步逐项执行，不是随机抽样。

最初尚未执行的 intervals.py 曾缺少显式 exp 域与 tanh>=128 路径；在首次运行前修订，并以 intervals.unexecuted-initial.txt 保留旧字节。实际执行的 intervals.py SHA 为 3c611b542e92fc73fcfd6cb9d307bf6aa32107b76f5b56accdb2a828e4d012bf；没有把未执行版本列作受验源码。

## 8. 两条独立实现与实际验证范围

第一层 check_arithmetic.py 用更高阶、精确 Fraction Taylor 参考，在冻结的 13 个数学点上检查 65 项 exp/tanh/Bernoulli 包络，并对正负区间检查 48 个四角算术关系，全部通过。它是实现检查；(20) 及上述单调性给出全 admitted domain 的解析根据，不能把 65 个点称为“所有实数证明”。

第二层 independent_replay.py **不导入** certificate.py 或 intervals.py。它：

1. 从原 source anchors 和原 native trace 独立解码 FP32 为 Fraction；
2. 以有理数重新计算 6048 个反馈/读出 observable 系数及其 centered/mass 系数；
3. 采用 120 位 Decimal 的独立 exp 包络，包含 exact rational 输入到 Decimal 的向下/向上舍入；对正确舍入的 exp 再 next_minus/next_plus，确保包含真实值；
4. 对所有 3840 个 nominal control 和所有 3840 个闭环 ideal-control interval 作包含检查；
5. 对所有 3840 个 whole-local residual 和所有 3840 个 rate ν 使用独立 Fraction 区间重新计算，检查主证书上界确实覆盖；
6. 对 7680 个 global/tanh 状态更新及全部 12 个最终读出检查有理不等式。

实际共 211008 个独立 Decimal exp 包络，全部通过。Python decimal 模块 1.70、libmpdec 2.5.0、Python 3.9.6 的实际版本已写入结果。依赖的正确舍入/相邻数 API 契约为 Python 官方文档：

https://docs.python.org/3.9/library/decimal.html#decimal.Decimal.exp
https://docs.python.org/3.9/library/decimal.html#decimal.Decimal.next_minus
https://docs.python.org/3.9/library/decimal.html#decimal.Decimal.next_plus

文档明确 exp 按 ROUND_HALF_EVEN 正确舍入；next_minus/next_plus 给相邻可表示值。此实现不依赖 NumPy/libm。主证书本身仍以整数 Taylor 算术为依据，不需要接受 Decimal 作为唯一证明源。

独立检查是对这批全量 trace 的复核，不是抽样后泛化。它也不是 Lean/Coq/SMT 中的整个实现形式化验证，更不是编译器、Python VM、OS、CPU 或硬件故障模型证明；这些属于明确的可信计算基。

## 9. 实际结果、成本与尚未闭合的范围

| 量 | 全部已覆盖轨迹的最大严格上界（展示值） |
|---|---:|
| 全 nonlinear 局部 η | 6.443565305680696e-8 |
| rate ν | 1.6120087851563763e-7 |
| FP32 drive 对 nominal real drive 的差 | 2.988565843879036e-6 |
| 全局 tanh-Lipschitz 状态半 L1 界 | 1.724382731691973e-5 |
| 带饱和端点的状态半 L1 界 | 1.1283273844258312e-5 |
| 全局 tanh-Lipschitz 最终读出界 | 0.001758477258785115 |
| 带饱和端点的最终读出界 | 0.0012584308122987225 |
| 单独最终 readout 算术缺陷 | 9.59761012850624e-7 |

完整精确整数值和 12 条逐序列输出见 CERTIFICATE_RESULT.json；480 行 NETWORK_STEPS.jsonl 保存每个 cell 的 mass、nominal drive、η、ν、feedback uncertainty 与两组半 L1 radius。

所有 3840 个状态半 L1 bound≤1e-3、12 个读出 bound≤1e-2。两个阈值在运行前冻结，仅作为数值精度描述，不是任务质量 gate。未利用这些结果搜索参数或重训 parent。

实际作业：
- 原 forward anchors：1a24ea99b11-e37d-162d8，exit 0；
- 固定数学点 Fraction 检查：1a24eb505f8-e37d-163de，exit 0，内部 1.758082792 秒、外层 1.791025666 秒；
- 主闭环证书：1a24eb565de-e37d-163e8，exit 0，内部 22.0239425 秒、外层 22.3096705 秒；
- 独立全 trace 复核：1a24eba4e74-e37d-16441，exit 0，内部 112.374273125 秒。

各 command、cwd、环境覆盖项、assertions_enabled、stdout/stderr SHA、source SHA 和完整日志都单独保存。执行没有使用 -O；所有 proof-bearing assert 均有效。证明检查使用整数/Fraction/Decimal，展示 JSON 浮点字段不参与 gate。

已闭合：真实 rate-feedback ν 与原 12 条有限轨迹的闭环数值误差；原真实状态域、吸收事件、reset、质量漂移和最后读出均在内。

尚不推出：未见输入/其他 parent 的同样误差界；无限时域吸引或混合；对连续 PDE 的误差；实际异步网络、丢包、过期和量化消息对未执行轨迹的误差；任意参数编辑后的稳定性；任务效用、模型能力增长、训练成本收益；PoUW 验证与授权。后续通信预算必须在 (14) 中加入显式消息扰动或时延项，并重新说明实际/理想轨迹身份，不能直接复用本次无通信扰动结果当作异步网络通过。
