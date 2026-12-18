# PFT、Hepta Neuron与去中心化权重求解：接续审计

日期：2026-12-17，America/New_York。研究基线149e8ca264a664e76b8cd2aa5092b647c8b4162a；沿原research/pft-psd-moment-sum-20261214-2b6f分支继续，以expected_sha快进更新。

## 最新模型执行状态

原ROG fit已恢复18/18完成并成功退出，原selection通过独立18候选审计；D九项收敛、六项校准合格，B九项均未通过收敛门。原选择为D_rho1e-06_beta16和B=parent。完整日志与回执见[原fit恢复更新](fresh_model/ORIGINAL_FIT_RECOVERY_20261218.zh-CN.md)。Newton补充已在原冻结ROG环境通过16项兼容资格，九组真实训练缓存求解9/9收敛；独立NumPy原件复算9/9通过，最大原CE相对梯度2.9344476396e-8。完整训练子进程7.655842秒、独立审计0.708315秒单列；尚未计新校准和最终推理，不能据此宣称完整训练加速。见[实际训练与审计](fresh_model/newton_supplement/training_v2/README.zh-CN.md)。下文保留前一阶段失联观察的上下文，当前终态以本更新及原件为准；最终测试仍未执行。

## 判断与实际进展

输入与目标输出可以定义带先验、保护约束和成本的参数选择问题，但通常不能唯一识别全部权重或未知FBSDE边界函数。固定表示、受限编辑空间和已知线性动力学中存在直接可解的条件子问题；不同Cell的更新还需共同坐标、版本和残差。

本轮新增精确LDL构造器、有限高度证明、确定性CRT核验器、typed moment入口及ridge/PSD-sum桥接，解决旧小整数变换族不能覆盖全部合法Gram的问题。原G、RHS、prior、lambda和ridge核心保持。推导见[INVERSE_FIELD_DERIVATION.zh-CN.md](INVERSE_FIELD_DERIVATION.zh-CN.md)。

ROG原独立算术核心8/8通过之外，现已完成固定源码的Mac原生整体验证：372个crate测试、10个显式example测试，以及原11个和新13个输入全部通过。测试后的唯一div_ceil等价改动经过单独审阅；原helper的source-review-required原件保留。详见[完整原生验证](native_qualification/full_native_gate/README.md)。

## 仓库范围和实际前沿

已取得37个可访问仓库默认头，见[audit/repository_heads.json](audit/repository_heads.json)，并跨仓检索parameter field、FBSDE和Hepta Neuron，追踪相关研究分支。这是全仓清单与重点源码审阅，没有把清单覆盖称为所有文件、历史分支和证明全部重做。

| 对象 | 固定来源 | 与本题有关的状态 |
|---|---|---|
| hepta-private-ci主线 | 8e49e8b6d8ce994d898e19e336b2aa9c6884374c | 规范区分utility、噪声敏感度、参数导数；文档closure不等于学习收益 |
| PFT原生研究 | 5390d01b0c923d4013cc1472cc56680242a974d5→149e8ca264a664e76b8cd2aa5092b647c8b4162a | 原有ridge、reachability、来源挑战、PSD-sum，本轮从此接续 |
| PFT当前修订 | eb75772c05bad353a55996588692651ffc946d01 | 取得34,140行JMLR.tex，定向读状态/FBSDE定义及当前实验 |
| NDU | 3955acdd326cfa75e630aeb9c04ebf96bf9b6591 | 直接编辑、生产目标桥有条件实验，完整训练与成本仍开放 |
| hepta-runtime | 9c0ebc58cbd79907a56b9d5c2d1d84141f707a11 | 增广QR后备保持原目标，仍有资源及数值条件 |
| Hepta | 8d2c2a8cbc6f92454ccab160e86574404c23b9a6 | HIA可承载明确的计算和执行语义，不增加端点信息 |
| HeptaTorch、Chain | 固定源及中途更新另列 | 构建/回放/加载与数值、任务收益、实际采用分别验收 |
| heptatrader | ffec655e69c610e0c4af41c00e3565e84edeb940 | 256维Neuron及聚合研究保留独立基线和失败结果 |

HIA、runtime、Torch及Chain的源码、更新和边界见[CROSS_REPO_HIA_AUDIT.zh-CN.md](CROSS_REPO_HIA_AUDIT.zh-CN.md)。

之后又从限流前保存的比较结果补记四仓最新观测：Hepta e38e998b（相对固定基线ahead2）、hepta-runtime 85d2d734（ahead1）、HeptaTorch a49454de（ahead122）及未变的Chain 59bd6ae。HeptaTorch新增确有训练源组合、FMA梯度舍入、Owner生命周期、original64/FMA16/retained96资格和int64低秩路由内容，不能概括成只有文档。122条提交元数据已返回，但changed-files数组触及300条上限，未把元数据覆盖写成全部变更源码已逐行复审。各候选及不同测试群体也没有合并成默认全通过。[缓存新头审阅](audit/CROSS_REPO_CACHED_HEAD_REFRESH.zh-CN.md)保存精确SHA和证据层级。

PFT最新稿位于revision/pft-jmlr-adaptive-20261214-3d9c，默认分支主要是目录。稿件定义X=(U,M,C)，成本V与utility Y=-V分开。[JMLR源](https://github.com/TrillionniumFoundation/hepta-papers/blob/eb75772c05bad353a55996588692651ffc946d01/papers/LLM_theory/source/JMLR.tex)。主线[ALGORITHM_STATUS.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/docs/learning/ALGORITHM_STATUS.md)明确closed只指文档要求，能力由实际证据决定。


## 既有结果保留，本次新增单独归属

原PFT报告已有affine坐标运输、正确prior/metric、ridge残差界、控制Gramian、Doob边界势、低树宽终端结构、两物理节点统计与重哈希伪造反例，不重新计算为本次创新。[原报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5390d01b0c923d4013cc1472cc56680242a974d5/research/pft_boundary_solver_20261214/REPORT.zh-CN.md)。

既有真实模型结果继续保留：

- R1 Pythia-70M曾执行6,577个prefix、119,512个token的新forward。三个条件参数场的训练题均64/64，fresh paraphrase均0/64；训练拟合不是泛化。
- 既有Q24 single的fresh结果9/64，改变61/128个negative-first top-1；同batch的64/64 cohort使用额外信息，不能充当等信息成功对照。
- 已有两节点ridge相对集中结果误差约4.558e-13，说明统计合并的数值一致性；完整控制过程约1853.852秒，不能由小矩阵耗时推出端到端更快。
- 原R18完整成本比较未提供稳定优势。baseline/new小于1意味着新方案更慢，不能反着解释。
- 当前PFT稿已有Pythia-14M、70M及GPT-2全backbone实验。32步native扩展在64条tape胜35条，低于40条预设门槛；四个分离文本的记忆选择比较中，选择成本均超过fit收益。这些是原研究结果，不是本轮重跑。
- NDU的336个配对完整成本比较没有稳定速度优势；32个机制案例中的8/8拟合结果仍需面对更快的普通强基线，不能把机制成立直接写成完整训练成立。

## 端点直接选择参数场：新的可解模型

已经给出三类条件性正向结果，并提供实现与实际验证。这里的参数场由明确的动力学和能量目标选择；PMP伴随变量、PFT效用Y及噪声敏感度Z各自保留定义。

对连续齐次块 h'=A(t)h，最小化 J=1/2∫||A(t)||²_F dt。非零端点x,y、维数至少2时，令 L=log(||y||/||x||)、α为端点方向夹角，则最小能量为 (L²+α²)/(2T)。沿最短球面弧转动单位方向u(t)，取半径r(t)=||x||exp(Lt/T)，以及 A(t)=[(L/T)u(t)+(α/T)v(t)]u(t)ᵀ，即得到一个rank-one最优权重场。其完整基本解也已推出，可检查这个控制对其他初态的作用。零/非零转换、标量符号和反向端点的特殊情形单独处理。

对 h'=a(t)h+b(t) 的单个标量端点，z=asinh(h)使最优问题变成常速直线。令 v=(asinh(y)−asinh(x))/T，则 h=sinh(z0+vt)，a=v tanh(z0+vt)，b=v sech(z0+vt)，能量为 (asinh(y)−asinh(x))²/(2T)。

共享标量端点要求所有yi=Mxi+c，M>0；两个不同xi即可固定M,c，其余端点必须相容。全部状态共享同一个a,b时，其最小能量为 D²/(2T)，其中 D=2asinh(sqrt((M−1)²+c²)/(2sqrt(M)))。它一般不同于分别求解单个端点再拼接。对可信同坐标行，5个精确矩加样本数可以直接解出共享M,c并检验零残差；6项原测试包含128行、4分片、24顺序与有理参数网格。

进一步，对共享矩阵控制 H'=AH、H(0)=X、H(T)=Y，存在有限L²时间变化控制，当且仅当 kerX=kerY，且当rankX达到状态维数时唯一端点映射的行列式为正。低秩时可在未约束补空间调整取向。充分统计量 S=XXᵀ、B=YXᵀ、e=||Y||²_F 可精确合并：ε=e−tr(BS†Bᵀ)必须为零，rankB=rankS，满秩时det(BS†)>0。只传S/B而省掉e会丢失端点相容性信息；局部可达也可能合并后不可达。

[完整端点与共享控制证明](endpoint_control/SHARED_ENDPOINT_CONTROL_PROOF.zh-CN.md)、[最小能量独立审阅](endpoint_control/ENDPOINT_MINIMUM_ENERGY_REVIEW.zh-CN.md)与[共享矩阵可达性实现](endpoint_control/shared_homogeneous/SHARED_MOMENT_REFERENCE.zh-CN.md)给出全部条件、证明和反例。精确Fraction实现实际12项全过，含6,561组2×2端点穷举和72种四维分片合并；每个接受映射都对原始行验证。一般多端点矩阵的全局最小能量仍没有闭式解，现有极分解构造是可行上界，未宣称一般最优。

V1浮点实现已发现强收缩相消、极端时长中间溢出与正有理系数下溢误分类；反例原样保存。V2采用正项log-sinh比、精确二进制浮点对应Fraction的控制偏移、指数分离乘除和显式数值范围错误。Mac Python3.14.3/NumPy2.4.2实际通过39项测试（原23+新16），7份源码前后摘要不变；保留64eps角度近共线约定，尚不承诺所有实数输入的准确求值。[V2完整修复与实际回执](endpoint_control/numeric_v2/NUMERICAL_REPAIR_V2.md)保留原控制的动力学、PMP、能量扰动和独立RK4检查。此处尚无新的LLM训练质量结果。

## 共享矩阵全局最优场与局部直接求解

对上述共享矩阵问题，已补出最优控制的存在性及 Euler–Poincaré 方程 \(A'=AA^\top-A^\top A\)。令 \(N=TA(0)\)，其基本解为

\[
F(t)=\exp[(t/T)(N-N^\top)]\exp[(t/T)N^\top].
\]

取 U 为 col(X) 的正交基，最优初始矩阵满足 \(N=\Gamma U^\top\)，秩不超过 rank(X)。全部全局最优控制对应端点方程 \(\Phi(\Gamma U^\top)U=YX^\dagger U\) 的最小 Frobenius 范数根，能量为 \(\|\Gamma\|_F^2/(2T)\)。一般射击方程的任意根不能直接称作全局最优。SPD 和二维缩放旋转给出额外显式解；“所有正行列式实正规矩阵均有实对数”的过强说法由 diag(-1,-2) 反例排除。

更进一步，在 \(\|BS^\dagger-SS^\dagger\|_F^2\le49/102400\) 的明确充分条件下，固定点迭代唯一收敛，并由全局极小存在性和能量界证明其解也是唯一全局极小。所有迭代只需 span(U,V) 中至多2r维的子空间；r本身仍可很大。相应数值实现已实际通过根12项、独立8项测试；独立检查直接积分 A/F/能量耦合ODE并验证守恒量，未只复算相同公式。

新增精确有理数后验核验器处理保存下来的矩阵 N。它从完整S/B/e构造精确投影，八阶矩阵多项式与严格指数余项给出端点残差，再经收缩界推导整个连续参数场、流、能量及原始行的误差界。根8项和独立7项实际通过，独立 log/exp 对照使用有理数级数。示例参数误差上界约7.87e-17至9.46e-17；该值只属于已检查输入。实现当前维数范围≤8，不包含浮点执行、定点量化误差或任意位宽的资源保证。

[测地线证明](endpoint_control/SHARED_MATRIX_GEODESIC_PROOF.zh-CN.md)、[局部收缩与全局最优性](endpoint_control/LOCAL_SHARED_CONTROL_CONTRACTION.zh-CN.md)、[数值资格](endpoint_control/shared_homogeneous/LOCAL_SOLVER_NUMERICAL_QUALIFICATION.zh-CN.md)及[精确后验核验](endpoint_control/shared_homogeneous/rational_bound/README.zh-CN.md)包含完整证据。两次初始失败分别是数值默认停止阈值过宽和平方根测试断言错误，均保留原件、修复与实际重跑。它们没有改写任意 Transformer 的可识别性条件。

## 随机终端边界的可达性与代价

固定非退化 Brownian 参考下，若要求连续终态恰等于一个确定点，则其参考概率为零；该硬终态不能由有限路径相对熵或相应有限归一化控制能量实现。软终端代价、非零方差目标分布、只指定期望和有正概率的离散 token 事件是不同问题。已分别推导 Gaussian KL 控制、终端均值约束、事件条件化和退化扩散反例，避免将“一个最终答案”误当作任意 FBSDE 的完整终端函数。

[边界证明](STOCHASTIC_ENDPOINT_BOUNDARIES.zh-CN.md)、[例子](STOCHASTIC_ENDPOINT_EXAMPLES.zh-CN.md)、[独立审阅](STOCHASTIC_ENDPOINT_INDEPENDENT_REVIEW.zh-CN.md)及[实际回执](STOCHASTIC_ENDPOINT_CHECK_RECEIPT.json)分开保存。22项解析检查通过；独立数值积分的36,550次函数求值只是这些标量例子的核对，不计作训练样本。初始两种积分器失败也保留。有限概率事件的最小熵成本为负对数事件概率；参考编辑动力学与事件概率仍须已知或实际估计。

## 新一轮真实模型：已执行前向，最终收益尚未取得

新的自然文本协议在 Pythia-14M 官方 checkpoint 上冻结完整词表交叉熵、保护指标、九组超参数、候选选择与最终测试顺序。实际加载14,067,712个参数，CPU FP32/eager，readout形状50304×128；canonical完整模型与backbone加最后head的独立探针误差为零。最终v5 worker的20项资格检查通过，源码和依赖均冻结。

正式fit已实际完成2,944个训练与校准输入的前向计算，即376,832个输入token访问；这与前文归档激活的纯算术重用不同。它得到846个可写类别，共同feature阶段14.7357秒。该时间不是完整训练耗时；单独loader探针的32token也另行计量。

已完整读回的 B_rho1e-01_beta256 和 B_rho1e-01_beta1 均正常返回，但原坐标相对梯度分别为4.2786e-4和1.4389e-6，未通过冻结的1e-7门槛；后者保护集top-1变化2项，还超出原1项上限。它们均保留为不合格候选。优化器返回、训练目标降低、校准NLL改善都不能替代预设门槛，更不能称最终测试成功。

原正式job为1a287af7ccf-774e-464e，保持原request/idempotency身份。后来连续stdout已读回1,534字节，含按顺序完成的9/18个候选：5个B均标记未收敛，4个D均标记收敛，其中D_rho1e-01_beta16标记eligible=true。除前述两份B外，其余目前只有stdout标志，尚未逐份独立核验完整候选。ROG连接中断，原终态和封存选择仍未取得，未重投科学fit；当前文件EOF不等于进程已结束。该部分运行不能提供完整grid成本或最终质量比较。[原身份恢复回执](recovery/ORIGINAL_JOB_RECOVERY_RECEIPT_v2.json)保留全部9条事件与运输错误。

参考Newton-PCG补充求解器先通过12项本地合成检查。独立审阅实际暴露两条初始化异常漏传已消费计数的路径；v2修复后通过14项本地检查和独立2项失败路径重放。最终runner仅又澄清读取旧selection元数据与不读取校准tensor的区别，静态审阅/py_compile不计为自然训练。所有实际快照、v1失败、v2回执及最终freeze分别保存，目标ROG上的16项原Torch兼容资格仍未执行。原18项selection完整读回和独立审计通过后，才能运行训练缓存九项补充。原LBFGS失败和选择不会被覆盖；最终未见测试、完整grid成本及同质量收益仍开放。

见[冻结协议](fresh_model/PROTOCOL.md)、[原源码资格](fresh_model/QUALIFICATION_V5_20_TESTS.json)、[实际前向与失败候选](fresh_model/PARTIAL_FIT_READBACK.json)以及[v1补充求解器审阅](fresh_model/newton_supplement/ROOT_STATIC_REVIEW.zh-CN.md)、[v2根审阅](fresh_model/newton_supplement/ROOT_STATIC_REVIEW_V2.zh-CN.md)及[继续执行入口](fresh_model/newton_supplement/CONTINUE_COMMANDS.zh-CN.md)。

## 从输出分布反推有限参数终端边界

原PFT-21/24已有已知终端势和低宽因子图控制。本轮补的是明确的反向输入接口：已知固定初态、参考核P_t、其终端分布r_T和要求的参数分布μ，在μ≪r_T时构造h_T=μ/r_T，再解h_t=P_t h_{t+1}和P*_t(i,j)=P_t(i,j)h_{t+1}(j)/h_t(i)。路径律满足Q/R=h_T，最小路径KL等于KL(μ∥r_T)。零h行和未访问行单独处理，最优路径律唯一不意味着所有状态上的控制核都唯一。

如果只知道输出约束o(θ)，参考输出质量为p_y=Σ_{o(θ)=y}r_T(θ)，目标输出分布为ν，则熵最小提升是μ(θ)=r_T(θ)ν_{o(θ)}/p_{o(θ)}。它保留每个答案内部的参考条件分布。实际硬答案例子仍有两个参数状态，质量为2/5、3/5；输出被确定不等于参数被确定。

有限终端核经过独立11项实际检查，输出提升另有3项独立完整路径检查；后来新增observable API首次15项通过，逐项比较64条路径、目标输出分布和精确有理对数KL项。模块及依赖按真实执行字节冻结。实现显式物化完整有限表且使用Fraction，未设状态数、horizon或位长的生产资源保证；没有模型调用或新的物理多节点执行。固定初态与混合初始分布的双边缘问题不能混用，一次终端倾斜改变混合初态的反例保留。[完整接口、证明及回执](finite_terminal_inverse/README.zh-CN.md)。

同时给出精确求值的范围归约：d个独立公平二值Cell和已知CNF输出，在紧凑描述下其答案概率包含#SAT计数。加入一个公平selector Cell并使用始终在[1/2,1]内的正likelihood，首步最优控制概率q0=2^(d+1)/(3·2^d+Nφ)，仍能反推出满足赋值数。输出约定为实际可求值的二进制有理数，未求和的符号公式不算计算。该归约针对统一精确算法的多项式总工作，没有证明P≠NP，没有给当前Pythia实例或常数精度近似宣布下界。[范围说明](finite_terminal_inverse/EXACT_BOUNDARY_COMPUTATIONAL_SCOPE.zh-CN.md)与[独立审阅](finite_terminal_inverse/EXACT_BOUNDARY_SCOPE_INDEPENDENT_REVIEW.zh-CN.md)明确说明了来源和限制。

## 可分布求解的结构条件

独立审阅把新输出接口接回原PFT-24：若整条参考Cell路径独立、初态固定，且目标参数分布μ有已知低宽因子表示，则μ/r_T只比μ多出局部unary因子，不增加该表示的消元宽度。对答案约束则必须把readout、所有观测、输出分布和辅助变量一起纳入图，重新核验bag域大小；低arity或独立reference都不自动保证小宽度。

给定实际消元计划，算术工作为O(Σ_i(q_i+1)D(B_i))，均匀域可写成O((m+n)s^(w+1))；双向separator消息为2Σ_i D(N_i)个有理数。小宽度不保证小树高或短墙钟时间，还必须支付参考核构造、因子编译、位成本、计划、物理网络和验证。一般CTMC指数也不是天然精确有理输入。

先正确抽样联合终点，再分配给各Cell运行条件参考桥，可以得到目标路径律；分别独立抽样局部marginal再相乘通常不正确。两个公平bit条件于相等的宽度1反例已经足够说明这个区别。同步product reference经全局h倾斜后下一状态也通常相关，不能直接套用单Cell跳变局部速率作为独立并行更新。完整推导、严格抽样及揭示终点信息成本见[独立结构条件审阅](finite_terminal_inverse/DECENTRALIZED_BOUNDARY_CONDITIONS_REVIEW.zh-CN.md)。本段没有新增实验计数，也没有将既有低宽推断重复当作新成果。

## 新增PSD结果

原有限profile为增广维度d≤65、整数Gram元素绝对值≤2^70。

1. 精确Schur/LDL接受当且仅当G为PSD。零pivot存在非零cross项时返回严格负二次型，预算不足返回unresolved。
2. 子式和Hadamard界保证存在整数下三角C、非负对角D，CGCᵀ=D，C幅度≤2^4672、D幅度<2^9418；新5120/10240bit词宽足够。
3. 核验规范整数、正对角、三角形状及原矩，再按实际词高选择固定素数。最大残差<2^10325，345个素数的乘积超过该界，全部模下相等推出整数相等。
4. 原G/RHS/prior/lambda进入原求解器，不用D替代原曲率，不加jitter或偷偷改变目标。

严格反例：Q=2^24，x=2^20+1，真实单行v=(x,Q)。任何把vvᵀ变为弱SDD的可逆整数下三角C，其第二对角都是x的非零倍数，超过旧2^20界。PSD拆分仍在同一rank-one射线，不能绕开。新C=[[1,0],[-Q,x]]给出diag(x²,0)。

这证明有限数学profile准入的完整性，不证明指定数量的有界整数行可实现性、外部来源、任务效用或实际采用。原生回执见[native_qualification/NATIVE_CORE_EVIDENCE.json](native_qualification/NATIVE_CORE_EVIDENCE.json)。

NDU当前状态来源：[CURRENT_PROGRESS_ZH.md](https://github.com/TrillionniumFoundation/NDU/blob/3955acdd326cfa75e630aeb9c04ebf96bf9b6591/research/ndu_weight_rl_20261214/continuation_20261216/CURRENT_PROGRESS_ZH.md)。


## 新增实数行可实现性判据

给定n≥1、常数bias Q>0、Gbb=nQ²，存在n行X/Y同时满足X最后列全Q、XᵀX=G、YᵀX=B，当且仅当G为PSD、rank(G)≤n、ker(G)⊆ker(B)。固定bias可由等范数列之间的Householder正交变换实现；CGCᵀ=D中零D对应的C行构成G零空间，因此检查BCiᵀ=0即可。

新增标准库诊断实际通过14/14测试，含250组显式行、65维边界及不相容见证。它对任意实数行完整，对整数和逐行幅度约束仍不充分：n=2、G=diag(1,2Q²)在实数域可实现，但整数feature零和使平方和为偶数，不可能为1；G=diag(2,2Q²)、B=(1,0)虽有整数feature，整数target仍不可实现。

见[REAL_MOMENT_REALIZABILITY.zh-CN.md](real_moment_realizability/REAL_MOMENT_REALIZABILITY.zh-CN.md)及同目录实际回执。后继诊断不修改冻结Rust，不把实数可实现性称为完整Q24样本真实性或已部署原生门。


## 新增有界整数构造与端点信息界

对于样本数 n=1 或 n=2，固定正整数 bias、逐坐标对称整数幅度界下，已给出联合 Gram/RHS 可实现性的充要条件和直接构造。n=2 令 s=Gfb/Q、u=Bb/Q、A=2Gff−ssᵀ、R=2Bf−usᵀ。非零 A 必须为整数差分向量的外积 ddᵀ，R 必须为 vdᵀ；整数平方根、整除、全外积、奇偶与幅度检查给出完整判定。A=0 时两行 feature 相同，目标取满足和约束的最平衡整数对。

实际16/16测试通过。一维 M=T=2、Q=2 下，n=1 的3,645个候选矩和n=2的44,217个候选矩与独立真实行枚举均无不一致；另核对二维729组显式行对。更大n明确返回unsupported。一个n=4、三个幅度饱和feature的PSD/弱SDD反例连有界实数行也不存在，保留此范围区别。见[整数构造证明](bounded_integer_rows_n12/BOUNDED_INTEGER_ROWS_N12.zh-CN.md)。

针对原始端点问题，补出固定线性读出下的精确信息界：若Δ0是满足观测的最小先验改动，N为观测feature的正交补投影，剩余平方范数预算为s，那么新输入h的全部可能输出恰好是以(W0+Δ0)h为中心、半径√s||Nh||的欧氏球。中心给出同一信息下的minimax预测，任何其他求解方式都不能消除尚未提供的信息。新增观测的投影变化和所需最小改动也有精确递推公式。

有理数实现实际通过8项测试，含120个精确生成例。使用归档Pythia全部512个hidden坐标加bias，1/4/16个数值端点的精确秩分别为1/4/16，所研究的513参数标量读出仍有512/509/497个未观测方向；实际构造9对保持端点和同一声明预算但在新查询上输出不同的权重。n=4、16再加入下一观测时超出原声明预算，负结果原样保留。此为明确先验情景下的线性信息诊断，没有新forward或模型质量声称。见[端点信息界](endpoint_information/ENDPOINT_INFORMATION_BOUND.zh-CN.md)。

## 归档真实激活：结构诊断与成本

输入是已归档Pythia激活，SHA-256为7d4ea6b231b9a4e231609d6de5c98d31232913ea186f2c5d6d2860f729968b82：[原NPZ](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b6cb63eeefb81cce3a7f1e1be4f62664fca62d3/qualification/pft-single-input-20261213/evidence/r1/fresh_training.npz)。本轮读取数组不计作新模型forward。

固定取前1/4/16/32/64个hidden坐标，hidden/128、gap/32后ties-even量化Q24，添加常数bias。244行按122+122检查可加性；独立复核以Fraction精确舍入，并从原整数行另算合同矩。

| 特征宽度 | 增广维度/精确秩 | C最大位数 | D最大位数 | 完整结构构造单次时间（秒） |
|---:|---:|---:|---:|---:|
| 1 | 2 | 52 | 146 | 0.000903 |
| 4 | 5 | 183 | 409 | 0.002641 |
| 16 | 17 | 693 | 1428 | 0.045741 |
| 32 | 33 | 1363 | 2769 | 0.409939 |
| 64 | 65 | 2680 | 5400 | 5.421341 |

五个原矩均非SDD，生成C都超旧界且在新界内；这不证明五个满秩矩阵不存在别的小C。只有上一节特定rank-one反例证明了那个强结论。时间是参考构造器单次观察，不是训练或稳定性能排名。

128/32缩放定义本轮二次目标；若声称与未缩放空间相同数值lambda的各向同性ridge等价，必须运输prior/metric。本轮入口对照使用相同量化行。

首次因共享盘满而截断width64 JSON。重算后，前四完整文件逐字节相同，旧width64恰为完整文件前缀。这是确定性重算，不增加独立样本。旧字段maximum_observed_exact_bits实际记录化简词位宽，不是所有内部临时乘积的硬内存界。

原witness路线的计量包含i64 rows、i128 G/RHS、规范C/D limbs、共同ID和JSON字节。它的大证明成本仍然保留。后续已实现一个独立charpoly profile：接收端从原G计算完整特征多项式并作有界CRT重建，不发送C/D。其数学、原生验证与配对成本见下节；它没有追溯改变旧协议的失败结果。共享环境离线后重建的诊断标记为新回执，不冒用先前输入manifest摘要。

固定244行下，width32的矩加证明数值体积为原行的1.472398倍，width64为4.732393倍。width64仅C/D规范表示便占531,806字节，完整shard JSON为1,612,064字节，相对rows JSON的161,582字节约9.98倍。当前大证明协议没有在这些宽度上实现通信节省。报告中的样本临界数仅固定本次证明大小估算，换数据量必须重算。完整[通信计量](native_qualification/fixtures/COST_REVIEW.zh-CN.md)与11个原生输入一起归档。

## 不发送C/D的确定性PSD入口及实际成本

新profile从原始对称整数G计算 det(tI+G)。对实对称G，该多项式的全部系数非负当且仅当G为PSD。分模Hessenberg递推和完整系数CRT重建均确定性执行；维数d≤65、元素幅度≤2^70下，严格系数界B≤4843，最多162个大于2^30的固定素数及160个u32词足够。详见[证明与源码](proofless_psd/PROOFLESS_PSD.zh-CN.md)。

typed moment、PSD-sum和ridge入口已接通，原G/RHS/prior/λ及ridge核心保持；新profile拒绝任何C/D witness字段，包括null。完整原生验证在原11个和新13个输入上核验同一个二进制、相同候选与独立行oracle。PSD准入完整性不意味着所有合法矩都必然通过后续独立的i128 ridge预算。

在固定244行、width64的本次规范序列化中，旧完整shard JSON为1,612,064字节，新profile为98,534字节；后者包含末尾换行，原估算98,533字节未计换行。原rows JSON为161,582字节。新协议不发送原531,806字节C/D；这些是冻结文件大小，实际网络、重试和验证成本仍需另测。

同一Rust release二进制、相同五个归档Gram、每种算法三次交替核心调用的结果如下。解析、编码与I/O不计入核心时间。

| feature宽度 / Gram维数 | 原C/D核验中位数(秒) | 新charpoly中位数(秒) | 原/新 |
|---:|---:|---:|---:|
| 1 / 2 | 0.000000667 | 0.000011583 | 0.0576 |
| 4 / 5 | 0.000005000 | 0.000050833 | 0.0984 |
| 16 / 17 | 0.000358625 | 0.000565584 | 0.6341 |
| 32 / 33 | 0.004911833 | 0.003358458 | 1.4625 |
| 64 / 65 | 0.080223125 | 0.031567500 | 2.5413 |

前3个小规模新核更慢；大规模核心在本次配对中更快。debug完整example进程width64单次却是旧0.6509755秒、新0.774152833秒，不能从核心比值外推完整入口或训练加速。[实际配对原件与95项独立读回](native_qualification/native_pair/README.zh-CN.md)和[完整原生门](native_qualification/full_native_gate/README.md)分别说明测量范围。

原LDL构造器还新增保持相同C/D输出的Bareiss实现：旧Fraction与新实现的归档65维三次配对中位数为4.292656545与0.890208058秒，约4.82倍；它只减少构造CPU成本，没有减少原证明字节。构造器8项测试及另一proofless Python参考9项测试各自记录；15,625小矩穷举和5个归档Gram不当作训练样本。

## 参数场与Cell/HIA的离散执行连接

已补出[离散误差桥接证明](endpoint_control/CELL_HIA_DISCRETE_BRIDGE_PROOF.zh-CN.md)：齐次rank-one场的冻结指数是 I+Δexprel(aΔ)wuᵀ；共享affine场也有闭式单步。两者均有完整基本解，可直接编译F(t_{j+1})F(t_j)^{-1}，在精确实数意义下消除格点冻结误差。若保留midpoint统一ABI，则已证明operator误差上界 e^{vT}LT²/(4N)，以及光滑条件下 e^{vT}(M₂/24+vL/6)T³/N²。

这些离散界必须再加系数误差、初态量化及逐步执行误差。已核读CellHead源码采用整行i128 MAC后向零除以Q24，因此每个成功输出行执行误差严格小于2^-24；最近值系数生成器的半LSB界不能拿来替代这个kernel界。feature、参数和输出±8，uncertainty非负；action上限16与训练feature上限64也不能混称。两个已证明反例说明端点合法不保证齐次最优轨迹中间不越界，增加N也不保证固定Q24精度更准。

[HIA整数核验备忘](native_qualification/HIA_U64_VERIFIER_DERIVATION.md)还给出用bounded u64替代大整数乘加中间值的模运算路线。该备忘及离散桥都是推导与固定源码语义审阅；独立单步HIA验收已另行推进，完整原生测量artifact正在回收。状态回写循环、多Cell执行图、原小数系数profile与端到端性能仍需单独验收。

## 新HIA单步：实际运行与未完成恢复分开

新整数控制2x+1/4在Q24、X∈[0,3Q]的单步profile上完成了实际hia-direct构建、三项证明及原生执行。没有调用LLVM或外部assembler，仍使用系统linker。基线与候选采用同一个native artifact：两臂各301个合法输入全部与整数oracle一致，3个域外输入各得到预期abort；root从原测量前缀中提取完整native_runs并逐项重算。相同产物的这次资格没有证明优化收益，结果adopted=false。

原小数控制1.5x+1/4仍因int.mul.checked lowering不支持，evaluation返回E_HIA_CLAIM_REQUIRED，未实际执行原304项。不能把后来的整数profile写成该原请求成功，也不能把整数测试外推为Q24乘法舍入已通过。

测量文件连续恢复260,608字节、成本文件163,072字节；完整native_runs在已读前缀内，但两个原artifact仍未取得EOF及声明的完整SHA。后续页保持原job/request身份，当前返回HIA_OPERATION_UNKNOWN，原job目录读回也失败。两臂实际单步通过与全文件恢复未完成同时成立。[单步执行说明](endpoint_control/hia_integer/README.zh-CN.md)、[root逐项核对](endpoint_control/hia_integer/ROOT_NATIVE_READBACK.json)及[原身份恢复](recovery/ORIGINAL_JOB_RECOVERY_RECEIPT_v2.json)保存来源。

## 计算资源与执行

ROG rustc1.100.0实际编译，数学核8/8通过。首次额外-D warnings在独立harness因append_canonical未使用而退出；集成digest会调用它。正常rustc --test使用同一源通过，两个记录均保留。

已优先实查hepta-runtime的云资源：三组Kaggle为HTTP_ERROR，三组Colab为AUTH_KEYRING_LOCKED，没有写成成功申请或训练。旧PFT-25与PFT-18已再次按原provider/request身份inspect：PFT-25仍为RECONCILIATION_REQUIRED、submit unknown及HTTP_ERROR；PFT-18为REMOTE_TERMINAL、provider succeeded，但原source artifact仍未找回。详见[原身份重查原件](recovery/ORIGINAL_CLOUD_REINSPECTION_20261217.json)。

共享环境曾从reconnecting变为offline；源码此前逐段推送，新的重建/验收脚本继续通过GitHub接口保存。后续本地执行恢复，/workspace空间不足，隔离参考实验在/tmp执行并冻结源码。ROG借用旧Git对象遇missing blob后，改为隔离空仓抓固定源；未知启动回执保持原job身份。另探查健康的Mac/pocket4执行条件。

完整Mac原生验证的372+10测试和24个输入已完成，且just fix/just fmt退出0。首次source closure遗漏自动target根、随后include_str fixture缺失，都通过恢复同commit原文件解决；失败原件保留。GitHub研究分支push不会自动触发现有CI；原workflow请求50219079542在本次读回时仍queued，后来charpoly派发HTTP403另行留档，Mac通过不能写成GitHub工作流通过。详见[原始拒绝与恢复记录](native_qualification/CI_REJECTION_AND_SOURCE_CLOSURE_RECOVERY.json)。


## 原任务的剩余义务

| 原义务 | 当前状态 | 需要的闭合证据 |
|---|---|---|
| PFT-26 自动变换/一般有限PSD | 原witness及新charpoly的有限profile数学、源码、完整原生门均已验证 | 有界整数行真实性、来源、任务收益与采用仍是独立义务 |
| PFT-13 新任务模型收益 | 已有新forward；收益仍开放 | 恢复原fit、核对封存选择、完成未见任务与等信息强基线的最终质量/保护指标 |
| PFT-14 同质量去中心化完整成本 | 开放 | 真实物理分片、通信/验算/重试/采用成本，质量匹配后优于基线 |
| PFT-15 owner采用/版本一致性 | 开放 | 实际写入、活跃版本校验、旧版本拒绝和回滚 |
| PFT-18 原cloud缺失artifact | 保持恢复义务 | 找回原source或核实原终态，新run不能代替 |
| PFT-25 Kaggle不确定请求 | 保持恢复义务 | 原provider/nonce状态与回执确定核对 |
| 连续20小时要求 | 不以长作业代替 | 实际持续研究时长；不虚报已满20小时 |

审计时主线8e49与本轮1281比较ahead20/behind296，diff触发300文件返回上限。这里接续的是已有研究线，分支推送不能称为主线合并或生产采用。主线整合应与现有Rust合并工作协调，保持原目标语义与证据。

可实施目标是“给定结构下的可核验直接更新，并验证真实效用和完整成本”。FBSDE、Hepta Neuron、HIA各有作用；现有证据还不支持仅凭prompt/answer一步反解全部大模型权重，或高效去中心化训练全目标完成。

## 本次发布与证据状态

GitHub API一度返回限流403，新增文件先在本地冻结。API恢复后，HIA执行证据已快进推送至b8717b23ee9d905769d594b735c4534f163a8909，有限输出边界接口推至f0ad0eaee18ceb34bc4ab0e392c3f17b1c89bc2d，Newton v2及原失败历史推至76d569aaaf4a4a921b80533a83459ec81aa86838；root对HIA回执和输出接口进行了远端逐字/对象SHA读回。原始freeze、index和恢复回执中的publication_pending字段保留其生成时含义，实际Git commit/ref为发表状态依据。

本研究分支的推送不是主线合并，也没有变更其他HIA/Rust分支。未建立任何定时续作，没有以无人值守长实验代替持续推导；尚不声称已达到用户要求的20小时或原目标所有blocker闭合。
