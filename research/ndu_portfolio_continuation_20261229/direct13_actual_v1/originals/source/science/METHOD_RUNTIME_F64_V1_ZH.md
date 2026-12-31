# 直接 NDU 残差训练数值核 V1：独立资格前源码

状态：SOURCE_DRAFT_REQUIRES_INDEPENDENT_REVIEW_AND_QUALIFICATION。三个实现文件已写出；尚未导入、实例化输入、计算目标、梯度、候选或训练。旧自然 CE 实验及旧 M9 源保持原字节。

数学依据是 DIRECT_NDU_TRAINING_V2_ZH.md（5ebf0b0e3d55c1c0d34cad93d1b50cad44ee8b96），独立审阅 d6632815c20a84d8c935cc779b2fa44b42b727e2。这里将其 forward / reverse / constrained update 接成可调用参考核。它使用 NumPy float64，不提供向外根、梯度误差界或严格数值全局 gap。

## 1. 明确的数据和费用对象

每次 Problem 固定一个已经付费的完整模型 bundle 集、外部条件 law、模态效用 eta、全部同情景配对叶及收费节点。模型数 1..4，模态数 1..4，各模态上下文 1..8、标签 2..256、特征宽 1..33；最多 257 DAG 节点、512 边、单 chance 最多 256 子节点。

features 的轴为 [model, context, feature]；baseline_mass 为 [model, context, label]。输入均为有限 float64 数组，质量逐项在 [0,1] 且每行总量正；特征逐项绝对值不超过 1e6。prepare 复制数组、将特征除以 max(1,范数)，将基线质量归一化后作 (15/16)b+1/(16K) 平滑，并存 logB，冻结只读标记。它不是旧 CE 头的 raw bigram offset；不能修改旧自然实验后把这条新路径混到同一行结果。

条件概率、eta、fees、epsilon、root_edit_rate 是最多 32bit 的确切 Fraction。准入检查完整条件行精确和为 1，eta 非负和不超过 1。运算时显式转换 float64；因此实际浮点 law 的舍入和归一化误差尚未被向外覆盖，不能把它称为精确实数求解器。

每个基础内部费用在 [0,1/64]，叶费用必须 0。根必须是显式 chance 收费节点。root_edit_rate 在 [0,1/2]，头球半径 r=1/4，故理想实数根总费满足
c_root + mu ||Theta||²/2 <= 1/64 + (1/2)(1/16)/2 = 1/32。
这项编辑费是事前冻结的建模费用，不能冒称真实训练耗时或能耗。所有模型均属已付费集合，epsilon>0，代码不枚举另外付费支持面，也不为未采用的试算退费。

所有节点（含零质量边）必须从根可达。输入签名绑定完整节点/费用/轴/变换后数组身份及 profile，用于防止把另一个任务的 anchor 接进本次计算；签名不是来源真实性或校准证明。

## 2. 三个训练模式与可成立的结论

- single_head：严格要求一个模型 bundle。每个模态都有自己的有界 residual log-softmax 头；直接优化真实冻结 NDU。理想实数问题对全部头参数凹，mu>0 时具已证明的强凹性。当前 float64 gap 只作诊断。
- joint_minorizer：多个模型的概率按共同 w 混合，同时更新头和权重。每个外层点冻结 posterior responsibilities，使用相切凹叶和同一 NDU 递推；可行候选必须保持 surrogate 叶在 [-9,0]。这不是联合原目标全局凹性。
- fixed_mixture_minorizer：w 固定、多个模型头更新，仍使用相切下界。固定混合权重后，真实概率混合的 log 分数一般也不对头凹，所以该模式不能冒用 single_head 的全局结论。

三者均是已取得特征上的头编辑，不更新 HCSN stem 或 encoder。手写 reverse pass 仍然计算头参数梯度；不能称为完全无梯度训练或全模型权重编辑已闭合。

## 3. 目标与同点反向传播

前向计算完整 softmax 行及所有联合叶，再按拓扑序计算 NDU。
h(u)=(1+rho)u+lambda log cosh(u)，rho=0.02、lambda=0.005、beta=0.1 按各自 binary64 字解释。
单位时间步为 1。每个非零 RHS 用固定 64 次 float64 二分，记录最大实际残差 |h(u)-RHS|，不把该残差当向外根包络。

对 chance 节点，保存同点系数
a_vj = p_vj [1-beta(U_j-mu_v)/sqrt(1+Var_v)] / h'(U_v)。
反向传播逐父路径累加到同一子节点，处理共享 DAG；不得覆盖共享子节点已累计的 adjoint。
真实叶的头梯度使用当前 posterior r_i=w_i q_i/Q；相切叶使用冻结 r_i。
权重梯度是 eta*r_i/w_i，头梯度是 eta*r_i*(e_y-q_i)phi_i^T。
根编辑费再贡献 -mu Theta/h'(U_root)。

current_anchor 始终由实际当前头和权重的概率生成，不从 surrogate 叶值构造。它只属于离线训练辅助量，不能作为未知结果出现前的额外信息。

## 4. 投影、回溯与实际采用

联合头先按每个模型消掉各标签行的均值，再投影到半径 r*(1-2^-40) 的球内；这是一点浮点余量。输入 gauge 的 float64残差门为 2e-14，权重和残差门亦为 2e-14。以上不是精确实数可行性证明；输出不得声称已具有效区间梯度/约束误差界。

权重使用 epsilon-simplex 欧氏投影。每次更新最多 12 个预声明回溯步，步长为初值乘 2^-trial。Armijo 系数固定 1e-4；初值必须在 (0,4]。每个外层点只采用一个通过回溯的更新，最多 64 次外层更新。单次调用共用 Work，全部 true/surrogate 评价总计最多 512 次，最长显式未来 deadline 120 秒。实际 qualifier 必须更紧地固定具体调用预算和外层监督。

joint/fixed-mixture 的当前点先读回 surrogate touching 值，容差 2e-12；候选 lower 的叶域与 Armijo 通过后，再单独读回真实原目标。检查 lower<=true 的 float64诊断容差为 2e-12，并严格拒绝任何已观测 true_value 下降；接受前保存真实新旧值和全部候选权重。不能把有限步回溯说成 exact M-step 或已证明达到驻点。

gap_proxy 用同一点梯度对 gauge ball 和（可选）epsilon simplex 的线性支撑函数求上界表达式。它保留 raw 浮点值，outward_roundoff_bound=null、exact_global_gap_proved=false。对于 surrogate，这个表达式至多对应其受限域的线性松上界；不能代替原联合目标的全局 gap。最终返回项明确叫 last_preupdate_gap_proxy，避免把旧点梯度和新点价值拼在一起。

## 5. 原件、停止及资源责任

record(event,payload) 是必须提供的同步原件接口。每次评价先发 evaluation_intent，带完整 theta/weights/anchor/问题身份；随后保存完整返回或原异常及工作计数。拒绝的域外候选、Armijo未过候选、真实值下降候选均保留；采用时再保存实际参数。调用方必须按其固定容量持久化这些数组，不能把 record 接成丢弃器后称留存已完成。

原件接口失败必须中止：其异常标记 retention_failure；若同时有科学异常，保留科学原错误，并把后续记录异常对象附在 ndu_retention_secondary，供外层完整序列化。DomainViolation 和 BudgetStop 的正常控制分支不准吞掉这类留存失败。资格需要专门检查这条路径。

本库没有文件写入、进程树监督、网络、设备或外部模型调用。NumPy/BLAS版本、线程、CPU/内存、source-before/after、具体预算、durable recorder、实际退出和完整归档必须由另一个冻结 qualifier/Runtime 绑定。预算停止可返回已有真实点；没有初始点时预算拒绝传播；deadline和其他异常传播。optimization_return 是正常返回前记录，随后还核 deadline，外层必须以实际退出裁定。

## 6. 后继独立资格

独立资格应先固定并保存全部数据与调用，再执行，参考不得调用本核的 h、inverse 或 reverse 方法。至少要区分：单头闭式梯度、对称零梯度、纯根编辑费、共享DAG的梯度累加、paired law 的风险差、true/surrogate touching和下界、surrogate出域但true合法的拒绝、单头改善、多模型单调采用、预算边界，以及留存失败不被域/预算分支吞掉。

这些仍是待构造、待审阅的有限资格计划；本文不提供已经执行的数字。自然输入对照、未见任务收益、真实联合条件律与费用、完整 HCSN 权重更新、HIA 原生等价实现，以及浮点求值的向外误差尚待后继实证或证明。

## 7. V3 失败评价的有界原始中间结果

每次 evaluate 建立全新的 ndu_partial；work.enter 的失败也进入同一原错误附带路径。probabilities 是已经完整计算出的各模态 q 数组原对象列表；未完成模态不填假值。node_values 仅含全部内部步骤成功的连续节点前缀。stage/current_node 标明中止位置。反向尚未开始时 theta_gradient/weight_gradient 为 null；分配后引用实际部分梯度，并用 gradient_complete=false 区分尚未算完的结果；完整反向和有限性门通过后才设 true。返回前 deadline 失败仍保留已计算原件，但不增加 successful completed。

这些引用受既有 Prepared 尺度上限约束，没有重新调用 evaluate、没有复制重算概率，也不声称保存每个临时浮点变量。异常保留原 traceback、ndu_work 和 ndu_partial；optimize 的 evaluation_failure 把该 partial 原对象交给 record，正常域拒绝仍须先持久化它。调用者应原样保存数组的 binary64 字，不能将 null 改成零或将部分梯度用于采用决策。每个 proposal 的参数仍由原 evaluation_intent 先行保留。

该修订只增加失败诊断交付，不改数值公式、调用次数、budget、接受规则或已冻结的旧自然 CE 实验。V2 及 V3 初稿全部保留；V3 需要独立文本差分审阅和既定有限资格的实际失败路径检验。
