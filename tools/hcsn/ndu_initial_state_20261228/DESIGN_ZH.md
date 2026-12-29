# 现有 InitialStatePortfolio 到动态递归 NDU 的最小训练接缝

状态：SOURCE_ONLY。本文、429e的四个核心文件及本后继两个runner文件均未导入、编译或执行；没有新模型初始化、forward、backward、H、参考入口或普通 Git ref。原 HCSN V2 actual 的独立原件核对另见 1c54293c1f5b738458e490b527ecad30213f88b4，不把该资格转授给本候选。

## 1. 实际已有路径与这次改变

固定 main 6bb85878eed3cacb0e1f11a18efcae0d610e734e：
- model.py 原 blob 440f9e61fc361c7fbbea7e62c03d90b62a0df59d，7481 B。
- data.py 原 blob aca895bde7dfe73c50124f7e05cb931233e4ba60，3519 B。
- train.py 原 blob 4e0e216719e832eddb10813b5034d3fa2abc1d1f，8734 B。
完整 SHA256 与原文在本包 INPUT_PINS.json 和 inputs/。
原 affine_coefficients 的完整 model.py 与已实际资格 HCSN V2 的依赖逐字相同；config.py 同包保留。

InitialStatePortfolio 已经有四个 trainable encoder、mode embedding、initializer、四个联合 prestate rate 网络、四个 feature readout 和五动作 actor。一次原 enumerate 是 encode 1 次、log_policy 5 次、refine 20 次、decode 21 次，保留同一树上的共享前缀。PATHS 顺序为 root、四个一动作前缀、16 个有序二动作前缀。没有“还缺 initializer/actor/full BP”的结论。

原 costs 调用这次 enumerate，返回 21 条路径的 MSE+step_cost*depth、完整 stopped-path log probability 和未加费用的 MSE。原 train.py 对该结果执行 Adam、梯度裁剪和 checkpoint 选择，真实包含 actor law 与状态/终值的参数依赖。该训练没有在本任务中重跑。

原 root_loss 的目标为
L_0 = mean_b sum_path pi(path|b) C_b,path；
L_eta = log(mean_b sum_path pi(path|b) exp(eta C_b,path))/eta，eta>0。
这是真实的 joint-context/path entropic 目标；不是每个公开决策节点的 nested Riccati 目标。原代码不改，本候选另立目标身份。

## 2. 第一实现范围

本候选直接调用原 model.costs 一次，不重写任何神经算子。唯一 actor forward hook 保留实际五个 Linear 输出及其 state_features 输入；另用只读 pre/post hooks 计数全部14个 Linear 模块的实际调用。随后从这些实际 actor logits 计算五个 conditional log_softmax，并用原顺序重建21个 path log probabilities，要求与原返回 tensor bitwise equal。新增 log_softmax 属于明确的目标构造，不是另一次神经 forward。

四个新增文件：
- __init__.py：无入口。
- control.py：冻结 profile、两种递归目标、真实 unused 参数掩码。
- attempt.py：单次 costs owner、原返回先保存、hook 清理、source/parameter/input/RNG/version 绑定、一次 backward 与首错/部分梯度保留。
- oracle_math.py：无 model 访问的独立标量解析 seeds；未来只能用于另一个具名 fresh forward。

第一 profile 只支持 width=12、dimension 1..4、1..4 个 context、CPU float64 eval；固定非参数 step_cost、kappa、temperature；每次 refine 是原确定性参数化状态转换，条件转移 P=1。支持、菜单和有序历史固定。没有把 actor π、分类 posterior 或 feature similarity 叫作环境 P。所有新增源码的 exact before 是 absent；原 model/data/train 和原同 forward 源均不改。

## 3. 公共状态与评估域

公开根 key 仅由 observed modality 与该模态原始 feature words 决定；隐藏模态 targets、row index、group ID 不进入 key。当前小 profile 拒绝重复公开根。重复公开根若隐藏目标不同，下一版本必须按该公共 key 建立共同 conditional terminal law，不能逐隐藏 row 各自 max。

该限制只构造声明的有限经验模型：每个可区分公开根有固定终端评估数组。它不证明真实条件律确定，不把单个训练样本视为对自然条件期望的充分估计，也不把利用离线 hidden targets 算出的 greedy 表称为已可部署策略。现有 actor 在实际 run 时仍只读 observed features、已构造状态和 steps。

每个停止前缀的净终值严格用原 C=MSE+step_cost*depth，g=-C。所有实际 g 必须在[-4,0]，否则拒绝并保留当前原返回与错误前缀。没有 clamp、重标度、改 assessor 或调费用强行过域。输入的 abs<=1 和模型大小是读取/资源域，不能代替所有终值的实际域检查。数学微分若需要参数邻域内值域成立，必须另外验证，不能由单点检查推出。

原特征 readout 不生成 text/audio/image/video 媒体。Root 的独立 media 薄层未来若提供真实终值，需另绑输出、assessor、费用、公开时序及可微/score 路径；本候选不调用该薄层，不把其尚未接入的质量梯度补成零。

## 4. 两个目标，两个不同的参数依赖

每个 context 的 depth2 节点强制 Stop。其余5节点的菜单为 Stop/text/audio/image/video。Stop 的值直接为当前 g；refine(m) 的值为 Phi_E(V_child)，E=exp(kappa)。控制币被声明为瞬时公开选择，无额外信息、费用或等待；这只是本有限数学 profile，真实计划/推断开销仍需原 owner/clock/account。

固定共享 actor：
J_v = pi_v,stop g_v + sum_m pi_v,m Phi_E(J_child(v,m))。
这是现有 actor 的真实参数类；pi 取原五个 logits。同一个 theta 同时影响初始状态、state dynamics、readout 和 actor。

归一化 Bellman：
S_v = tau [logsumexp(Q_v(S)/tau)-log(5)]。
其 softmax omega 是该目标的导数权重，不是原 actor 的概率。它在完整逐节点策略类上近似 inner-optimal 控制值。pure actor.weight/bias 不进入 S，原参数的 grad 必须为 None；不得补零后称“训练了 actor”。Jπ 才含 sum_a Q_va d pi_va。共享 actor 可能不能实现逐节点 Bellman 最优策略。

当 kappa=0 时，Jπ 的路径展开恰等于原 eta=0 线性 stopped-path 目标的负数。一般 kappa>0 与原 eta>0 目标均不同。人口统计在公开根逐个求值后取 mean，不在未知 context 上事先泄露分支；本 profile 的根 observation 是已公开的。

Phi_E(m)=4 E m/[4+(1-E)m]，
chi=16 E/[4+(1-E)m]^2>0，
d Phi/d kappa=-4 q(1-q)，q=-Phi/4。
本实现使用普通 float64 Tensor 运算和 math.exp，不声称向外区间或正确舍入。

## 5. 同一 theta 的全路径信用

对一般合法固定公共 DAG，给根 adjoint eta_root=1，S 模式有
eta_w += eta_v omega_va chi_va P_vaw；
bar_P_vaw += eta_v omega_va chi_va S_w；
bar_kappa_va += eta_v omega_va [-4 q_va(1-q_va)]；
bar_g_w += eta_w。
最终把这些 cotangents 沿各自真实张量路径累计到同一 theta。

对于归一化 physical logits z，概率项变成
eta_v omega_va chi_va P_vaw (S_w-m_va) dz_vaw。
这里 sum dP=0；不能把 raw probabilities 当相互独立可变坐标。Jπ 把 omega 换 pi，另有 eta_v sum_a Q_va d pi_va。已参数化的 state/encoder 路径由原 autograd 图保留，不再额外加一遍 encoder 梯度。

共享 child 的 incoming adjoint 必须 +=，不能覆盖或除以父节点数。chi 可大于1，因此 adjoint 不是可归一化的访问概率。第一实现保留原有序21前缀树，不把不同 refine 顺序合并；原 rates 依赖联合 prestate，尚无顺序交换/充分状态证明。它验证共享神经参数和共享前缀的累计，不冒充已实现任意 shared-child DAG 接口。

第一 profile 的 physical P、public kappa 和 step_cost 对参数固定，对应直接项确实为0。神经 affine_coefficients 内的 dt 是状态转换参数路径，已经反传；它不因名叫 time 就成为物理 κ，也不能作为任意可学习的免费时钟。

## 6. 并列与数值程序边界

Root 有限控制证明（原文件 blob496688f0557553790119c441ee0d71886d2a3778）给 S<=V、greedy(S) 的有限模型界和 active-set 方向递推。该结果的独立逐节点策略类不自动等于原共享 actor 类。

本候选没有 torch.max.backward，也没有声称实现 active-direction JVP。普通 selected-policy 梯度需要相关节点严格策略间隙；并列时需同参数点的真实 dot_g、dot_P、dot_kappa 以及对所有 active actions 的方向递推。旧 reverse-only tape 不提供这些 JVP；functional_call/torch.func 若额外执行 primal，必须单列新 forward。不能用平均并列梯度代替。

原 affine_coefficients/channels 真实代码有 clamp、where、gap.abs()<1e-4 的有限分支和截断多项式。这里报告固定 PyTorch 浮点程序的 AD 约定。独立 oracle 使用相同 body AD，只核全局 NDU 种子的接线；它不证明 body 自身的数学导数或 Q24/RNE 程序梯度。要应用 C1 包络/单步理论，还需相应分支邻域、实际数值误差及候选段条件，不能借用纯理论的 L。

## 7. 更新、来源和资格

参数更新使原 forward binding 失效。旧 owner 仅能导出分离的报告和梯度副本，不能把这些副本重新导入为 tape；它不提供零梯度重试、第二 backward 或 recapture。新参数评估必须 fresh model/owner/forward。所有报表深度 JSON 分离，梯度输出来自 backward 当时保存的 clone。

source_freeze_sha256 在 Python 对象中只是身份绑定；完整文件字节、依赖和 runtime 仍须外部正常 gate 核验，hash 本身不授权执行、不证明 physical law。Python 私有字段遵循可信非并发研究宿主合同，不是抵御任意宿主篡改的安全隔离。

这份候选没有 native EpisodeCounter，也不继承200M原生预算、HCSN V2的9初始化/7F/4B资格或任何自然媒体收益。原V2实际独立核对仅证明已保存原件、10case/184checks和记录的数值一致范围；本候选全部仍UNRUN。未来执行计划和6初始化/6costs/4B尝试见VALIDATION_PLAN.json，不含现有 consumed 入口。


## 8. 两个独立手算的区分例（未执行）

单个公开控制币以1/2选Stop(g=-1)，以1/2选一次E=2等待后Stop(g=-3)。本模型 J=(-1+Phi_2(-3))/2=-31/14；不运输时的线性路径均值为-2。原eta=1路径目标是-log((exp(1)+exp(3))/2)，是另一目标。这个例子只区分计算目标，不是已实施自然动作。

两个已公开context的两动作Q分别为(0,-2)、(-2,0)，各占1/2；若共享actor受限为两个context使用相同pi，则所有pi的真实平均J=-1，而独立逐节点最优平均V=0。normalized S与pure actor参数无关，并不会把该受限actor变成两个相反决策。故S的训练梯度、actor的训练梯度和可部署policy improvement必须分开报告。


## 9. 当前还没有关闭的路径

四个原 encoders 是对固定输入features的 trainable Linear，不是重新训练产生这些features的CLIP/HAR基础encoder；输入副本detach是本profile明确的边界。当前候选实现原InitialState神经图到两种递归目标及其backward的接缝，运行正确性尚未验证，不关闭上游feature encoder VJP、自然媒体codec/assessor VJP、真实随机provider law、参数相关physical clock或native admission/account。Root正在写的media薄层保持独立。

本后继已附单次run_once函数、完整INPUT及fresh oracle调用包装，429e四个核心原字不变。它不接受旧CONSUMED owner作为新forward；全部新入口仍未执行。Root须独立读本后继，再绑定真实runtime/新独占目录、逐源身份和外层H资源帽，才可形成具体可派发请求。
