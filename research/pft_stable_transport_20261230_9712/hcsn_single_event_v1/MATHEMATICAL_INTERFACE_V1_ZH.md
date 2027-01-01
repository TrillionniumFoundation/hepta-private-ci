# HCSN 确定性单事件 jump / gradient 核：数学与实际字段接口 V1

## 1. 本次增量和已知边界

本次交付两个小型纯标准库模块及一份有限字面控制脚本。源码已写出，但尚未 import、执行、编译、运行控制或调用模型。没有修改原 PhaseNetwork / PhaseAdjoint，没有新增完整积分器、事件搜索器或生产 wrapper。

对象是一个已知光滑确定性系统的单个孤立横截事件，严格位于一个固定外部输入段内部。事件附近的模式顺序和事件数量固定；没有竞争 guard、grazing、Zeno 或与固定观察时刻重合的事件。所有事件量来自同一名义状态、时间、静态参数和固定输入。新模块只做这些已给定一阶数据的代数运算。

这不是 Brownian 首达导数，不是原金融 default 边界，也不把新增的神经 guard 宣称为原模型已有机制。原源码的金融 domain 门仍需满足；新增 reset 后的状态也必须重新核对该域。

核心返回值是“对输入事件 jet 的精确代数结果”。即使输入来自 binary64 的数值 flow，Fraction 精确提升也只固定这些输入的值，不证明它们等于真实 ODE / root 的精确值。输出显式保留 actual_root_isolation_verified=false、flow_and_reset_provenance_verified=false、ode_or_root_numerical_error_certified=false。

## 2. 固定来源与符号

实际字段来自固定提交 76066dd654595b9daaf4cea419ba67f3859df248：

| 来源 | 精确 blob | 本次使用范围 |
|---|---|---|
| tools/hcsn/phase_network_20261230/model.py | 7870a48e1525e1d027e0a41255260d50dc369c70 | _flow 返回 flow、fy、fp、fu、margins；4 状态与 16 原参数列 |
| tools/hcsn/phase_adjoint_20261230_r2/model.py | b6e6e0f3c331dfbb1d2cda8204e488d06bcd16d5 | 正号 lambda、固定观察 jump、反向 ODE 和参数积分 |
| tools/hcsn/phase_network_20261230/feature_chart.py | fbc1e19bf9290da412dc60681a552dcdc593173a | 每层选 0,1,2,3,4,5,7；固定 coupon 插入 |

三份源码此前全文只读审阅，未执行。完整 SHA / 字节数另见 SOURCE_BINDINGS_V1.json。现行接口审计树为 116bca95f44562a7319bb18c5a9ea3c11ec5355d；本核不继承任何旧模型运行或资格的通过状态。

连续 reset 数学来源为 STATE_TRIGGERED_RESET_SALTATION_ADJOINT_V1_ZH.md，blob 2b88c52b53eee88074fd75e4ad172a81c8ac571c。静态参数补充已逐字读取：发布提交 5eb0e3aa04fe4f31016dee5ffe851f1334102bc3，blob 98acf528915b828a455665cdf5c9109ee6f4c10e，6642 B / SHA256 69a14b1e78d12a3fc32baa2db324725ce552f309c9ea58eb3409f81a63941917。

使用 H=pᵀf−L、p(T)=−Ψ_q；原 PhaseAdjoint 的实际正号伴随是 lambda=−p。本核统一使用 lambda。连续段满足 dot(lambda)=−f_qᵀlambda−L_q；原 Phase 的 running cost 为零，已有固定观察损失在其既定时刻加正号状态梯度，保持原来的逻辑。

## 3. 单事件精确公式和推导

允许矩形 reset：pre-state 维数 n，post-state 维数 m，参数维数 p。所有向量按列向量理解。给定

g(t,q−,theta)=0，q+=R(t,q−,theta)，
n_g=g_q，gamma=g_t+n_gᵀ f−≠0，
A=R_q，v=f+−A f−−R_t，
b=L−−L++ell_t+ell_qᵀ f−。

固定参考时刻的状态扰动 z− 与参数扰动 delta(theta) 给

delta(tau)=−[n_gᵀz−+g_thetaᵀdelta(theta)]/gamma，

z+=S z−+B_theta delta(theta)，

S=A+v n_gᵀ/gamma，
B_theta=R_theta+v g_thetaᵀ/gamma。

证明：先全微分 guard 得第一式；reset 在移动事件时刻给 A z−+(A f−+R_t)delta(tau)+R_theta delta(theta)，再减去 post flow 的参考时间差 f+delta(tau)，即得后二式。仅用 R_q 会丢失事件时间项。

两段积分端点与 junction 费用的一阶变分是 ell_qᵀz−+b delta(tau)+ell_thetaᵀdelta(theta)。post 剩余费用状态梯度为 lambda+。代入上式：

lambda−=Sᵀlambda++ell_q−(b/gamma)n_g，

mu=[b−(lambda+)ᵀv]/gamma，

G_event=ell_theta+R_thetaᵀlambda+−mu g_theta。

因此 lambda− 也等于 Aᵀlambda++ell_q−mu n_g。G_event 是固定同一 pre-event 参考状态时的显式参数项；它不能再次乘 pre-state 参数敏感度。pre-state 的影响已经由 lambda− 和连续伴随回传，避免重复计费/重复求导。

事件时间横截恒等式为

H−=H++(lambda+)ᵀR_t+ell_t−mu g_t，
H±=−(lambda±)ᵀf±−L±。

event_pullback 在精确有理数内独立组装两边并要求残差为零。这是内部代数一致性门，不是对事件位置、导数来源或模型正确性的独立认证。

### 静态参数完整梯度

在固定终点时间与固定局部事件拓扑下：

grad_theta J =
q0_thetaᵀlambda(t0)+Psi_theta
+ sum_segments integral (L_theta+f_thetaᵀlambda) dt
+ G_event。

continuous_parameter_density 只返回被积函数。total_static_gradient 只把调用方已经积分的各段贡献、一个事件贡献、显式终端项及初值项相加；它不做积分或事件追踪。

若使用已有 Phase 多个固定观察损失，原 adjoint 仍在相应固定时刻加入其状态梯度。原损失没有额外显式 theta 项；若未来另加有显式参数依赖的固定时刻损失，调用方还须把那些直接偏导单独纳入总目标账本，不能借本核的 terminal_theta 名称藏掉它们。输入依赖 theta 的 policy 也必须先吸收到已知闭环场或完整保留对应变分。

## 4. API 与输入字段

event_pullback(jet, trace=None) 要求 builtin dict 且精确字段 roster，无默认丢项：

| 字段组 | 维度或含义 |
|---|---|
| segment_left, time, segment_right | 严格 segment_left < time < segment_right |
| guard_value | 必须精确为 0；不将状态投影到 guard |
| f_minus, f_plus, lambda_plus | n、m、m |
| guard_q, guard_t | n、标量 |
| reset_q, reset_t | m×n、m |
| running_minus, running_plus | 两侧同一事件处标量 |
| junction_q, junction_t | n、标量 |
| guard_theta, reset_theta, junction_theta | p、m×p、p |

无 running / junction 费用也须显式提供相应零值。返回 S、lambda−、mu、G_event、B_theta、delta(tau) 的两个系数及内部时间恒等式残差。generic core 支持 n≠m；具体 Phase helper 只支持原 4 状态。

另外两个 generic API：

- continuous_parameter_density(f_theta, lambda_state, running_theta, trace=None)。
- total_static_gradient(segment_integrals, event_gradient, terminal_theta, initial_jacobian, lambda_initial, trace=None)。

数值仅接受 builtin int、finite builtin float、fractions.Fraction；bool、非有限值、隐式 NumPy scalar 均拒绝。数组容器仅 list / tuple。调用方可以在已经获准的模型执行中，将原 NumPy 返回值用 tolist() 显式转换；本模块不触发该模型执行。json_ready 将有理数写成规范十进制分子/正分母二字符串，不转回浮点。

## 5. 对原 Phase 的最小、显式新几何

phase_event_geometry.py 不 import 原模型。它提供两件实际可接线的事情。

第一件是一个明确标为新增的神经事件：
q=(z0,a0,z1,a1)，theta=(原十四个 eta 坐标,h,r)，
g=q[0]−h，R=(r,q[1],q[2],q[3])。

因此：
g_q=(1,0,0,0)，g_t=0，
R_q=diag(0,1,1,1)，R_t=0，
g_theta 的第14个零基列为−1，其余0，
R_theta 的第0行、第15列为1，其余0。

phase_reset_geometry 返回这些几何数据、实际输入的 guard residual、state_plus。它不强迫 residual 为0，不进行 root 投影；event_pullback 接受前必须满足 exact-zero 条件。r=h 等导致即时重新触发的配置不会由此代数自动排除，单次孤立事件条件仍须未来调用方建立。threshold 也不是金融资产 default boundary。

第二件是原字段合同的参数列转换：
原 _flow(..., gradient=True) 返回 fp 为4×16；
取 [0,1,2,3,4,5,7,8,9,10,11,12,13,15] 得原十四个 eta 坐标，再追加 h/r 两列直接零偏导。

新旧矩阵恰巧同为4×16，但坐标含义不同。调用方必须绑定原 fp 的来源，不能因 shape 相同把已经转换的矩阵再次送入 helper。这是上层来源合同，本小模块不会调用或认证原模型。

这些零列只说明连续向量场对新增 h/r 没有直接依赖；它们不消除经状态和事件时间传递的敏感度。固定 maturity、coupon reference、gains、epsilon、adaptation 不属于这个 helper 的可编辑坐标。扩展其它参数时必须提供新字段合同，不能仍声称沿用这14列。

将来一次真正模型接口实验只需：在同一固定 input 段内隔离一个符合模型 domain 的事件；取得 pre/post 状态并分别调用原 _flow；按原正号 adjoint 得到 lambda+；填写所有 cost / guard / reset 偏导；调用本核；沿原连续段反向传播并汇总积分。这里只给这条接线，不实现或声称已完成 root 定位、dense 插值误差或后段求解。

尤其若数值 locator 只给近似事件，不能把 guard_value 手填0来取得通过。需另给带来源的边界求值/残差与误差合同。本版本宁可拒绝非零 residual，不假装消除了该后续数值阻断。

## 6. 有界精确代数、计数与失败

各 API 单次限制：

- 1≤n,m≤8，0≤p≤32；汇总段数≤64。
- 输入和每个已归约 Fraction 的分子/分母 bit_length≤8192。
- 显式 add/sub/mul/div 尝试≤20000；逐操作先记 attempted，再记返回和 bit 门接受。
- 调用方提供一个空 builtin dict trace；普通计算失败写 status=failed 和 error_type，异常继续抛出。
- 非空 trace 在入口拒绝，不改写已有 trace。Work 建立前的拒绝、最终字典复制或进程资源故障，不承诺完整进程回执。

在合法维度且没有 bit 拒绝时，逐源码计数：
event_pullback 的显式有理操作为
7mn+12n+8m+5mp+5p+15，
最大2063；具体4态、16参数为607。
continuous_parameter_density 为 p(2n+1)，最大544。
total_static_gradient 为 p(2n+2+s)，s为已积分段数，最大2624。
phase_reset_geometry 为1次减法；phase_parameter_columns 是已验证字段选择，显式有理算术0。
因此20000算术门在正常维数的当前代码路径内不会触发，不把它宣传成已测试的复杂度分支。

这些不是机器指令、CPU时间或 Fraction 内部大整数/GCD 成本。输入转换、类型/形状检查、比较、序列化另有成本。运算发生后才核已归约结果位数，所以瞬时整数可超过8192位；对受限操作数，普通乘法/交叉乘法可产生约16384–16385位中间数。没有声称8192是 Python 进程内所有整数的硬内存界。

将来的有限控制可沿 Root 已有有柄进程资源执行器，只需单核、CPU soft10/hard15s、wall20s、AS256MiB、stdout≤256KiB等小上限；最终以 Root 实际准入为准。没有新 wrapper，没有现在派发的请求。固定目录内三源完整 SHA 前后核验、真实 wait4/成本、失败原件留存应由已有执行器提供。控制入口需要在隔离解释器中显式把该固定源目录加入 sys.path；不能直接使用 python -I file.py 并假设脚本目录仍在 import path。

## 7. 一次有限字面控制的计划，当前0执行

check_literal_controls.py 仅调用这两个新模块，计划18组：

| 组 | 独立字面期望 |
|---|---|
| 1 drift jump | S=2，lambda−=10 |
| 2 阈值和常数 reset | G_event=(−10,5)，B_theta=(−2,1) |
| 3 时间依赖 reset | S=−1，lambda−=−1 |
| 4 running/junction 项 | b=8，lambda−=−1 |
| 5 移动 guard | gamma=1/2，lambda−=−6 |
| 6 矩形 reset 与全部费用项 | S=(4,−3)，lambda−=(8,0)，G_event=(10,6) |
| 7 负方向横截 | gamma=−2，S=2，G_event=−3 |
| 8 原4态字段接线 | S=diag(2,1,1,1)，14个旧参数事件项0、新h/r项(−4,2) |
| 9 连续密度 | (37,51) |
| 10 总参数梯度汇总 | (25,40) |
| 11–18 拒绝 | gamma0、off-guard、段端点、reset形状、参数形状、Inf、bool、8193位输入 |

总计划20次新 API 尝试，12次返回、8次预期拒绝；174个显式 check 调用是源码手计，不是实际通过计数。没有旧 suite、原 flow、ODE、模型或 locator 调用。checker 检查成功调用的 attempted/returned/accepted 一致，以及拒绝时 trace 的部分计数方向。按 Root 静态审阅要求，最终版将12个成功API的完整精确返回（含work trace）放入returned_records，将8个预期拒绝trace放入rejection_records；都带组名。stdout硬上限262144B，若序列化超过上限则只输出明确failed的有限摘要并非零退出，不伪称数值记录已保留。整个进程真实CPU/wall/RSS仍由外层独立计量，不从算术操作数推算。

第6组为 interval_verify 独立提供的纯符号例，已用于替换一个原矩形例，没有扩加一套资格：
f−=(1,2),f+=5,A=(2,−1),Rt=3,n=(1,−1),gt=2,
g_theta=(3,−2),Lm=7,Lp=3,ell_q=(4,1),ell_t=−2,
ell_theta=(−2,5),R_theta=(6,−1),lambda+=3。
手算 gamma1、v2、b8、S=(4,−3)、mu2，结果如表。
取 z−=(2,−1)、delta(theta)=(1,2)，delta(tau)=−2、z+=13；
event cost variation=−1，总variation=38，另一侧
lambda−·z−+G_event·delta(theta)=38。均未运行数值验证。

第2组的独立闭式是 q(T)=r+2[T−(h−x)]，后续线性费用权重5，
故对h/r的导数恰为(−10,5)。
第4组在同一固定guard上用 ell(q,t)=7q+4t，前后running2/5，
状态中的7项随事件位置抵消，初值导数为−[(2−5)+4]=−1。
第9组直接列乘相加：[11+1·5+3·7,13+2·5+4·7]=(37,51)。
第10组把两段(1,2)+(3,4)、event(5,6)、terminal(7,8)及
初值项(9,20)相加，得(25,40)。这些闭式不调用待测函数生成期望值。

## 8. 本次闭合范围

本交付把已发布事件定理变成与原 Phase 正号 adjoint、原 fp 列顺序相容的可独立使用代数接口。完整事件梯度保留 running / junction / moving guard / time-dependent reset / 静态参数 / 连续段与初值项；矩形 reset 亦有定义。

尚未闭合的是实际事件存在/隔离、原 field domain、事件数量稳定、真实root误差、ODE/adjoint离散误差、存储误差和真实任务效果。上述边界是输出的一部分。18组控制目前只是待审源码，不能把手算或字节冻结当作已执行资格，也不能据此宣称 HCSN 原模型已有此神经 reset 或已形成高效去中心化训练。
