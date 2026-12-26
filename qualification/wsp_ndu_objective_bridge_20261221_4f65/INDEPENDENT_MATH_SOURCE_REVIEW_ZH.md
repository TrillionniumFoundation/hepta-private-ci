# 当前 NDU 目标绑定：独立数学与源码审查

结论：主要数学命题和当前源码解释成立；需要将 raw DAG 误差式的 K 明确为到独立终端边界前的最多非终端 Bellman 备份层数。以下使用该定义。此澄清避免把未显式画终端边的 STOP 动作误作零层，不要求改动实际 Rust 或已有实验。

本审查绑定当前 main `6007681c4e37a4d99ea03890a670628737e0cb5f` 的八源，以及 17,110 字节原稿 `bc19be5ee2814bcf4f5996f488e1519136193b0196a7609421d8380d37ac272b`。只读核对源码和手工证明；机械步骤仅核 SHA256、Git blob 身份并保存原件。未运行作者函数、Rust、镜像测试、模型、Actor、DP、solver、HIA 或参数候选。

## signed ties-to-even 与离散非扩张

`fixed.rs::mul_q32_ties_even` 用 i128 精确形成两个 i64 raw 值的乘积，对绝对值除以 2^32，余数恰好一半时按商奇偶进位，最后恢复符号并检查 i64。这是有符号 nearest/ties-to-even，负半整数的偶数规则也正确。

`recursive.rs` 将 discount raw 限为 0…2^32。下一值为整数 n 时，continuation 是 RNE(d n/2^32)。此受限乘积不超过约 2^95；discount≤1 使结果仍可表示为 i64。instant 在 i128 中相加，随后按原 i64 区间 clip，最后转回 i64。不能把相加移进 RNE：奇整数平移会改变半整数时的偶数选择。

0≤γ<1 时，相邻 n、n+1 的未舍入值相距小于1。若舍入结果差至少2，两点必须跨越距离至少1的两个半整数阈值，矛盾。单调性使增量只能为0或1。γ=1 是整数恒等映射，γ=0 是常数。因此沿整数步求和得到非扩张；同一 instant 平移和同区间 clip 保持该界，负数也适用。

γ=1/2、raw 输入1和3的反例正确：RNE结果0和2，输出差2，而γ乘输入差只有1。它排除γ-Lipschitz常数，不否定离散非扩张。同一事件/边界/单位/discount 下可以单调传播 terminal 的整数区间，instant 误差按三角界累计；输入置信区间未经校准时，传播不会产生其真实性证明。

## 四项 Q32 net 的 2u 界

`group.rs::candidate_net_value` 在 i128 中精确执行 continuation−current−cost−risk，再拒绝不能表示为 i64 的结果。此步没有额外乘法舍入。在同单位、各实数分别 nearest/ties-even 转换且未截断/溢出的前提下，各误差≤u/2，故组合误差≤2u，u=2^-32。无需假定概率独立；该三角界不控制效用估计或法则误差。

一至两个单位的内部正 net 不保证真实严格改善。手工例：以u为单位，真实四项为(1.5,0.5,0.5,0.5)，真实净值0；ties-even 后为(2,0,0,0)，净值2u。没有为此运行代码。

## raw 非负权重与 horizon

从候选和基线 Bellman 式直接相减得 `ΔV(s)=A0(s,π(s))+Σ_t w(s,π(s),t)ΔV(t)`。所有权重非负、候选可达闭包内优势非负以及终端差值非负，足以逆拓扑证明起点非降；不需要行和为1。两法则须逐条满足，不能用平均非负替代。

令K为到独立终端边界的最多非终端备份数，m、ε、eT均非负，行质量≤m，局部优势≥−ε，终端差值≥−eT。第j层活动路径质量≤m^j。边界叶总质量的归纳界为 `L(0)=1`、`L(K)≤max(1,m L(K−1))≤max(1,m^K)`。故原式 `ΔV≥−ε Σ_{j=0}^{K−1}m^j−max(1,m^K)eT` 成立。合流DAG可按路径展开，不需要无共享节点。

必须区分备份层数与显式非零后继边数：一个以即时STOP收益、空后继列表表示终止的决策状态仍有局部优势，必须计入K。若把它当零显式边而设K=0，却仍把局部−ε保留在A0中，会漏算当前一步。补明备份层定义，或显式给出终端边界步即可。

m<1 的早终止叶质量可以为1，所以不能无条件用m^K。所有路径恰有K步时才可收紧。K=0时局部和为空，m^0=1；m=0时后继误差不传播，当前非终端仍有一项ε。非负根权重汇总须保留原α或乘其一范数。

若同一参考Q0的所有合法动作评分误差≤e，greedy动作a满足 `Q0(a)≥Q0(π0)−2e=V0−2e`，可取ε=2e。这个校准前提不能从解析算子或原生点积正确推出。

## 当前 information_action 与决策层次

`information_backup_v1` 以原Q32 raw乘积得到Q64分子，certain fee在加权和外、outcome fee在对应分支内；它返回实际质量，不作归一化。它与RNE标量递推的缩放不同，不能直接共用未经转换的误差界。

`gross_common_keep_choice_v1` 检查1…8个非零、唯一的law digest及各法则keep=baseline。全部proposed≥baseline才返回Proposed（包括全等），否则Keep。这是调用者提交的单状态值的算术检查，不会自动验证同一候选策略、完整状态覆盖或共享头可实现。

`information_pre_spend_v1` 先核owner epoch，同intent已有任何事件即UnknownAlreadyCharged。它核同context/profile、单一Maximize轴、费用身份及预留上限，计算最坏法则 `proposed−baseline−fee`；严格正才ConditionalPlan。fee≥0时正净值已经蕴含全部毛增益正，所以gross调用用于law/KEEP身份核验而无需再次依据其枚举决定净值，原文解释成立。

`InformationCostJournalV1` 的事件由owner+intent+phase定义，拒绝同phase重复，保留超支；Unknown/Pending时总观测费用为None。它是内存状态机，稳定intent的现实含义、先持久化再dispatch及未知状态隔离由实际owner完成。它不能自行认证改写intent或新建journal后的“同一物理实验”；原稿正确将认证和稳定intent列为外部义务。

`group.rs` 在合法非abstain中按net、再按candidate_id字典序选取，且要求剩余物理预算>0、net>0并严格超过abstain_net。唯一abstain须合法，并不默认其效用为零。返回DENY_ALL。六动作HIA的数字first-legal argmax、任务STOP、保持baseline、候选级pre-spend是不同语义，原稿保留了这些差别。

当前lib.rs确实导出information_action、graph和affine shadow。graph的256节点/1024边/深度64、chance行和1e-10浮点容差、控制节点最大化与chance期望符合原稿；affine是有限切片零噪声标量shooting特例。它们不证明一般随机NDU、候选自身法则或真实未来收益。规格要求的候选未来LCB>baseline UCB及支持/保留等联合门，与当前pure API的数值返回分开也是正确的。

## 回执与范围

元数据检查唯一key结果在 `execution_v1/RESULT.json`，4,434字节，SHA256 `c2743d30d2600fdef0ef6bd61f2caa1a48a24bea051b93da0640345a3602ead8`。8个SHA256及Git blob身份、原数学稿SHA通过；测得metadata CPU 0.001446065秒，人工阅读和证明时间未测。没有运行任何镜像测试或作者接口。补明K后无数学阻塞；作者应版本化保留旧稿与修订，实际原生/收益接入仍需各自冻结协议和执行原件。
