# 完整参数局部逆实验：执行模式与数值剩余项的独立审阅

本审阅只读取冻结源码和真实 FULL_PARAMETER_INVERSE_RESULT.json。结果 SHA256 为 ad2d6ba62ba031f6e453c173a59c5c66a91a7ee8adf5100bcb343652cbfb831d。没有远端调用，没有修改或重跑旧科学实验，没有读取旧 final 数据。下面的新诊断尚未执行，Torch API 路径也尚未在本地获得资格。

依据：[原始实际结果](sandbox:/workspace/scratch/53fa14228509/audit/FULL_PARAMETER_INVERSE_RESULT.json)、[冻结前向与Jacobian实现](sandbox:/workspace/scratch/53fa14228509/repo/research/pft_boundary_solver_20261214/continuation_20261219/full_parameter_inverse/full_parameter_probe.py)、[冻结状态恢复实现](sandbox:/workspace/scratch/53fa14228509/repo/research/pft_boundary_solver_20261214/continuation_20261219/full_parameter_inverse/parameter_identity.py)。本次逐字段摘要保存在同目录SOURCE_AUDIT.json。

## 1. 已确认的事实与尚未确认的原因

父两维观测由 full_parameter_probe.collect_observation 的 with_grad=True 分支计算：所有 canonical named parameters 的 requires_grad 被开启，使用 torch.enable_grad。随后 full_jacobian 对两个输出各做一次 reverse-mode AD。

六个候选由同一函数的 with_grad=False 分支计算。该分支实际上使用 torch.inference_mode，而不是 torch.no_grad；identity.restore 已将参数 requires_grad 恢复为父状态的False。

两种路径的模型、F32参数、两条输入、2×128 batch、eval模式、eager attention、use_cache=False、logits_to_keep=1、F64 log_softmax及标签选择一致。差别是自动微分上下文和参数梯度标志。源码没有显式选择不同的前向公式；仅凭这一差异不能断言 Torch 实际更换了CPU kernel、降低精度或存在bug。

当前只记录了这两条 adaptation 输入的一次grad父观测，没有相同输入在inference路径上的零更新对照。父 protection 前向使用另外16条数据，loader parity 使用另外2×8合成输入且比较canonical与backbone/head，均不能代替缺失的零步对照。原结果没有记录CPU内核配置和完整的矩阵精度设置，因此不能从输出dtype倒推具体内部累加策略。

## 2. 真实数值说明了什么

| inverse ε | 实际目标残差范数 | 除以请求范数 | 已计入的一阶安装影响 ‖J̃e‖ | 剩余项范数 | ‖e‖／‖δideal‖ |
|---:|---:|---:|---:|---:|---:|
| 0.001 | 8.7517249e−5 | 0.0618840 | 1.1624914e−5 | 9.9044440e−5 | 0.159386 |
| 0.01 | 4.1808063e−4 | 0.0295628 | 9.9637722e−7 | 4.1892497e−4 | 0.0243424 |
| 0.05 | 5.9658287e−4 | 0.00843696 | 1.7142154e−6 | 5.9763823e−4 | 0.00755895 |

剩余项除以有效参数步长平方分别约为1.00023e7、4.28412e5、2.44582e4。它们不能被当作统一Hessian常数。最小ε的F32安装误差在参数范数中约占15.9%；虽然其已计算的一阶输出影响更小，三个实际有效动作也并非严格共线的连续缩放。

比值不恒定本身不是bug证据。Taylor定理给上界，不要求有限步长的归一化剩余项相等；连续Hessian的渐近方向结论还要求固定方向、准确导数及足够小的连续步长。这里还有F32存储、数值AD、执行模式和前向计算误差。

旧源码已将该量称为 measured remainder，README明确包括非线性及前向／AD数值误差，且 uniform_hessian_or_jacobian_error_bound_claim=false。**原目标残差相对其注册的数值目标仍计算正确；缺失对照限制的是原因归属，不使已保存数值自动失效。**

## 3. 需要分开的恒等式

记父参数为θ₀，真实安装的有效增量为u=δ+e。用
\(G(\theta)=\widehat F_{\rm grad}(\theta)\)、
\(I(\theta)=\widehat F_{\rm inference}(\theta)\)
表示两条实际数值路径，以J̃表示原F32 reverse-AD梯度提升到F64后的矩阵。定义

\[
b_0=I(\theta_0)-G(\theta_0),\qquad
b(u)=I(\theta_0+u)-G(\theta_0+u).
\]

旧记录的剩余项为

\[
R_{\rm cross}(u)=I(\theta_0+u)-G(\theta_0)-\widetilde Ju.
\]

它满足准确的代数分解

\[
R_{\rm cross}=b_0+R_I,\qquad
R_I=I(\theta_0+u)-I(\theta_0)-\widetilde Ju,
\]
\[
R_G=G(\theta_0+u)-G(\theta_0)-\widetilde Ju,\qquad
R_I-R_G=b(u)-b_0.
\]

所以补一次同输入的inference父观测就能测b₀；同一实际候选上再做两种模式可测b(u)−b₀。不同b₀的可能性尚未由旧记录证实，不能靠拟合现有三个候选的残差来“估计并扣除”它。

若选择一个理想实数运算的光滑映射F，并写
\(G=F+\eta_G\)、\(I=F+\eta_I\)、\(\widetilde J=DF(\theta_0)+E_J\)，则

\[
R_{\rm cross}(u)
=R_F(u)-E_Ju+\eta_I(\theta_0+u)-\eta_G(\theta_0),
\quad \|R_F(u)\|\le L\|u\|^2/2.
\]

只有R_F受这条Taylor界约束。模式／前向偏差可能包含非零常数项，导数误差含一阶项；除以‖u‖²后可能在小步长处放大。未经认证的单点JVP或差分也不能凭空给出全球L或‖E_J‖上界。

这些分解不会改写旧实验的目标 \(G(\theta_0)+r\)。以I(θ₀)作为诊断基线，只用于分开原因；它是另一个基线，不能事后替换旧注册目标或选择更好看的残差。

## 4. 最小的新诊断设计

PROTOCOL.json固定同父模型、同原始输入身份、同两条标签和同三组ε，不增加训练、保持或新留出评价。diagnose_modes.py是供新source-admitted CPU harness复用的草案，不包含远端或独立启动器。

1. 核原结果SHA、原科学freeze、父参数/buffers整体SHA、原PARENT_OBSERVATIONS.npz SHA以及全部76块J的数组身份。只从该NPZ materialize两条观测的contexts/labels/log-probs；文件摘要读取整个容器，其中还包含已曝光的保护数组。
2. 按固定grad/inference顺序，在零更新父模型上各重复两次；最后各再做一次。第一条作为预先约定的基线，全部重复值和漂移都报告，不平均挑选。每次核参数/buffers字节未变。
3. 原inverse三个ε的完整F64系数及原J块保持不变；每个正负动作都从相同父模型独立做F64相加、F32存储。正动作必须与旧结果的完整安装状态SHA一致。每个实际点运行两种模式，报告b(u)、R_G、R_I、原cross剩余项及正候选新旧inference差异。
4. 做一次独立torch.func.jvp／functional_call。方向为原J构造的Jᵀsolve(K,[1,1])再一次转F32，所有参数都作为primal/tangent；比较存储J对同一个F32 tangent的F64收缩。记录tangent量化及JVP primal相对普通grad父前向的差异。API不支持时只记录失败，不换算法；在父状态已核恢复后仍完成既定差分。
5. 对±步的实际有效动作u₊、u₋，比较
\[
\frac{F_m(\theta_0+u_+)-F_m(\theta_0+u_-)}{2\epsilon}
\quad\text{和}\quad
\frac{\widetilde J(u_+-u_-)}{2\epsilon}.
\]
偶数差分还须减去\(\widetilde J(u_++u_-)\)，因为F32安装后的正负动作不必互为相反数；否则会把安装不对称的一阶效应混入曲率代理。
6. 只读取并记录Torch配置、MKLDNN可用精度字段、线程与determinism，不改变后端、dtype或精度开关。发现模式差异也不直接归因某个kernel；需要进一步定位时再单独注册no_grad／固定参数标志／算子跟踪对照。

预算为18次普通完整模型前向、36个prompt和4,608次输入token访问，另一次forward-AD JVP函数调用；原loader的两次probe、源码／输入准入、旧225,083,392-byte J的读取及校验另记。不会重新构造两行reverse-AD Jacobian。全部步骤finally恢复参数、buffers和元数据；不自动重试。

## 5. 当前交付边界

已新增代数分解和量化不对称差分的本地NumPy检查。它们不测试真实Torch2.13的functional_call/JVP支持，不证明真实两模式已经有差异。草案必须由独立新harness完成源码和API资格后才可调度；原已运行11文件、原协议和原结果不变。

需要在总报告保留的表述是：本次真实完整参数实验给出了正确记录的局部动作和数值目标残差；剩余项混合非线性、安装后实际方向、导数与执行误差。当前尚未将这些来源分离，因此不据其比例宣称真实大模型的Taylor曲率、统一误差界或模式不变性。
