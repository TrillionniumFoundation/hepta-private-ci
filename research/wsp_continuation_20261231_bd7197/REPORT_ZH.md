# Hepta Neuron / HeptaTrader Weight-Space Programming — R41

日期：2027-01-01（America/New_York）。研究与实际实验继续进行；生产采用和真实下单均为0。

**固定12维字段的F32修复已经通过704次原始NumPy消费者调用：TRAIN正确数从346/384升到348/384，354条受保护动作全部保持；原联合分布的两组主分析都维持22/32、动作完全不变。** 这把“训练代理目标显著下降、端到端增益有限”的问题定位得更具体：浮点落盘问题已修复，但主分析上的决策没有随二次目标继续改善。两个IID Gaussian次级设计各修复2条，来自同一镜像seed pair，不能算成两次独立成功。

本修订还保存了同预算Schur/BP第二轮实际失败：BP完成56/128步，完整质量排名仍未成立。379条约束的HIA Core已在原20秒/256MiB门内完成生成并保全原字节；其SDK执行燃料问题正在优化。原Colab作业的完整身份已恢复，但云端停止状态仍未确认。上修订完整保留于[历史R40报告](history/R40_REPORT_ZH.md)。

## 1. 三臂实验：代理目标改善不必转成动作改善

固定原384条TRAIN、12个可编辑系数、旧48个物理字、原zero-q parent预算4及λ=1/256。三臂共执行3次QP、3次独立KKT检查、93次迭代、2,796,135次有理数运算；全部参数确定后再作1,536次条件TRAIN读出，没有新增样本。

| 臂 | 连续J | 最终F32 J | TRAIN正确/384 | 相对原动作改变数 |
|---|---:|---:|---:|---:|
| 原字段 | 0.44690262132828973 | 同左 | 346 | 0 |
| ORIGINAL379 | 0.3463773271978937 | 0.37267369680333684 | 348 | 2 |
| WRONG22_RELAX357 | 0.3423525383150099 | 0.37080938183510925 | 346 | 0 |
| CORRECT22_RELAX357 | 0.3463773271978937 | 0.37267369680333684 | 348 | 2 |

小数仅用于阅读，原件保存精确有理数。三臂在原354个受保护样本上均保持332个正确；区别发生在其余30个样本：原字段14个正确，原379和控制臂16个，放开错误保护臂仍14个。放宽约束后的字段不是原379约束契约下的合格候选，不能据其较低J直接采用。

控制臂删去的约束乘子全部为0，原连续唯一最优点仍满足放松问题的KKT，因此两臂得到相同最优点与相同F32 payload。错误保护臂删去的约束中有一个原乘子为正；实际重新求解得到更低J。正乘子本身不保证严格下降，实际结果才支持这里的下降结论。

实验外部exit0、完整输出持久化、worker已回收；worker CPU25.404812秒，最终归档fsync后墙钟43.290963451秒。82份原文件、19,137,858字节已全部按原哈希核对并存入Library。旧v2虽曾exit0，但原RESULT在读取质量前丢失；本次为另计成本的新复现，不能称为旧结果恢复。

证据：[完整实验源](guard_relax22_rog_source_v3/)、[实际结果及外部记录](guard_relax22_rog_actual_v3/)、[全部原件保管](guard_relax22_complete_custody_v1/)。


## 2. 直接编辑与BP：完整对照仍由128步实际完成判定

固定12维、原379条约束、相同监督平方残差与物理加权正则。DIRECT执行一次精确QP；BP通过实际标量binary64反向图计算梯度，再作精确欧氏投影。解析梯度仅作独立诊断。

Schur实现使用S=AAᵀ、Sλ=Ag、p=−g+Aᵀλ，在工作集不变时复用精确LDL因子；每个方向独立核验Ap=0和p+g−Aᵀλ=0，每次投影仍检查全部379条约束及12项驻点。所有有理数字节token均逐引用完整读回，完整原始记录可重构。严格正凸投影唯一，因此两种实现均完成且通过原检查的共同前缀具有相同投影轨迹；这不保证更快。

| 实际版本 | DIRECT | BP投影/128 | BP反向传播 | BP CPU/墙钟秒 | 完整质量比较 |
|---|---|---:|---:|---:|---|
| 原冷启动 | 完成 | 35 | 36 | 见原件 | 未成立 |
| Schur/token | 完成 | 60 | 61 | 28.412691 / 240.384313 | 未成立 |
| record-flush R1 | 完成 | 56 | 56 | 25.553855 / 240.172914 | 未成立 |

最新实际任务1a2d5cb15dd-2493-1106有权威exit0、完整持久日志和worker回收，但科学结果明确为INCOMPLETE_NOT_COMPARABLE：DIRECT CPU6.239629秒、墙钟48.766317秒；BP因ARM_ACCEPTANCE_DEADLINE返回INCOMPLETE_IDENTITY。原379约束、128步、每臂240秒及20MiB证据预算都保持。

本轮性能记录显示整个观察窗口内journal fsync 918次、累计111.094149秒，token fsync 380次、累计84.164709秒。上层阶段有嵌套，不能与这些底层时长相加；剩余墙钟也不能全部归为I/O。短窗口CPU/墙钟采样端点不完全重合，下一版同时保存采样包络。正在把逐记录持久化改成有提交边界的批次：每次数学计算、编码、读回和原记录保留，明确区分已暂存与已持久化前沿，并只在原预算内接受最终结果。

最新RESULT原件17,895字节、SHA256 873f1d7485dbd24b86a989d57faa95479c3a1b5fb830a7035b6e9730cf2602e4。七份核心原件与外部记录已存Library；154份完整运行文件仍在ROG，完整大包Library接收尚未完成。此前失败、超时和临时盘丢失均保留原状态，未用部分BP与DIRECT最终结果排名。

证据：[最新实际原件](schur_record_flush_actual_r1/)、[原record-flush源码](same12_record_flush_source_v1/)、[Schur源码与证明](same12_schur_tokens_source_v1/)、[独立审查](same12_schur_tokens_review_independent_v1/)。

## 3. F32直接编辑完成及严格次优差上界

固定集合包含2个原字段、128个端点邻角点和32个预声明τ。162/162全部完成，共61,398次原行检查；18个可行候选按原TRAIN目标精确比较。最终独立复核379条余量、96个物理字、完整物理目标与原parent预算。

| 字段 | 原TRAIN二次目标J | 原379约束 |
|---|---:|---|
| current | 0.4469026213282898 | 通过 |
| 原τ=1/2落盘字段 | 0.37267369680333695 | 通过 |
| 新候选148 | 0.34637733169356194 | 通过 |
| 已核连续最优值L | 0.34637732719789405 | 连续域通过 |

小数只作显示。新候选来自固定k=20、τ=1−2⁻²⁰；384字节SHA256为7bf6f2e60462b968fec60f287e8fa0006353f5cf2fa8647264ea6d676afc588b。旧48字与current逐位相同；相对original parent的完整加权L1约1.4330654563，小于原预算4。parent旧块可以不同，原old_cost保留。

128个邻角点全部不可行，32个射线候选中16个可行，另2个原字段可行。固定τ的可行性不是简单单调关系，不能用逐坐标舍入或单调二分取代原约束核验。

令D为原12维/379连续域，G为固定旧48字的可表示F32可行族。原完整凸KKT核验给出L=min_D J，新a_f∈G⊆D，所以

0 ≤ J(a_f)−min_G J ≤ J(a_f)−L < 9/2,000,000,000。

最后不等式通过保存有理数精确相减与比较核验；实际差约4.4956678481×10⁻⁹。这是固定族内的全域次优差上界，不依赖枚举整个F32格点；未声称a_f恰为精确F32最优点。它覆盖训练代理目标，不能替代实际消费者、未见样本或完整NDU。

owner CPU4.348201614秒，归档fsync后墙钟4.515993225秒，328条journal完整保存。新增solver/gradient/model/consumer调用均为0；原Q/f/常数内含TRAIN监督信息，直接编辑总成本不能省略原目标构造与QP。

失败原件保留：v1错误要求parent旧48字等于current，在候选前失败；R2修正该检查，但Root误传输出名，在候选前失败；R3以新身份完成。完整R2/R3已保存，环境重连清空临时盘后按原SHA恢复。

第一次差值后分析exit0，但其7,514字节结果在持久保存前丢失；原外层回执幸存。新身份从同一保存输入再次核验，通过相同严格界；新7,524字节结果、全部输入及丢失说明已保存，不冒称旧原字节恢复。

证据：[R3源码](same12_f32_finite162_source_r3/)、[独审](same12_f32_finite162_review_r3/)、[实际结果](same12_f32_finite162_actual_r3/)、[上界证明与核验器](same12_f32_gap_source_v1/)、[恢复后分析](same12_f32_gap_recovery_r2/)。


## 4. Selected704：原始NumPy消费者已实际完成

新字段在执行前已冻结为384字节、SHA256 7bf6f2e60462b968fec60f287e8fa0006353f5cf2fa8647264ea6d676afc588b。原始C.score按保存特征与F32字段转binary64后计算两个通道点积之差；没有更换encoder、滤波器或模型状态。3,503件运行文件、239,864,568字节完成身份复核，原metadata的qualified=false保留，新的执行准入另行记录，未冒称完整OS或所有延迟加载内核已覆盖。

实际任务1a2d5d51260-2493-11c0退出0，输出完整持久化，最终owner收尾墙钟25.295851707秒。704/704次C.score进入和返回均有记录；复用2,112个保存基线评分，基线重算0次。全部新预测先封存，之后才解码384条TRAIN及64条既有EXPOSED标签。354条实际保护检查通过，无动作违反。

| 固定数据/设计 | current正确 | selected正确 | 相对current动作变化 | 解释 |
|---|---:|---:|---:|---|
| TRAIN384 | 346/384 | 348/384 | 2 | 2修复、0退化 |
| 其中未保护30条 | 14/30 | 16/30 | 2 | 受保护354条仍332正确 |
| high_hazard ORIGINAL_JOINT主分析 | 22/32 | 22/32 | 0 | parent与mixed各24/32 |
| IID ORIGINAL_JOINT主分析 | 22/32 | 22/32 | 0 | parent20/32、mixed22/32 |
| high_hazard四个次级设计 | 各26/32 | 各26/32 | 0 | 未获新动作收益 |
| IID ORIGINAL_INDEPENDENT / GAUSSIAN_MARGINAL_ONLY | 各22/32 | 各22/32 | 0 | 未获新动作收益 |
| IID GAUSSIAN_INDEPENDENT / GAUSSIAN_JOINT_PUSHFORWARD | 各20/32 | 各22/32 | 各2 | 同一镜像pair12，不能独立重复计数 |

每个EXPOSED家族是16个独立seed pair、32条依赖flow；全部设计共享原样本，新增盲样本0。TRAIN上的mixed control同为348正确，但与selected有2修复、2退化。原始margin不等于概率，没有据此计算Brier/NLL、置信区间或显著性。金融payoff、真实费用、ACT/ESCALATE与全轨迹NDU没有在本消费者中评估。

推断：固定族的二次目标已距最优小于4.5×10⁻⁹，继续把相同代理目标求得更精确难以解释主分析动作完全不变。下一项诊断是固定379域内的决策区域可行性、共享参数限制及目标与完整净收益的对应。若实际后端遵守354条动作保护，固定TRAIN至少有22个错误无法在该契约内修复，因此正确数上界为332+30=362；这是条件上界，尚未证明可达到，也不适用于未来样本或NDU。

RESULT完整77,528字节、SHA256 1e55eb2d56782e0060ac176c12719406a8c2d0c383820f8d25c0a52b0a8805b5。独立字节collector实际exit0，79份原件进入6个分片，逐文件重组哈希通过，原件未改，新增科学调用0；完整Library接收单独记录。原1,408评分任务的90条TRAIN失败前缀仍独立保留，未拼接进这次新结果。

证据：[原消费者源码](selected704_source_v1/)、[实际结果与运行身份](selected704_actual_v1/)、[完整远端字节归档清单](selected704_actual_v1/custody/CUSTODY_SUMMARY.private.json)、[原失败前缀](numpy1408_failed_prefix_v1/)。

## 5. Pocket4：72条ACT原件齐备，实际后端界尚未绑定

旧scorer3 r5对相同固定B、768个A参数、32条TRAIN及40条ACT保护的结果为：

| 字段 | Brier | hits/32 | ACT |
|---|---:|---:|---:|
| 原字段 | 0.7949825836913207 | 9 | 0 |
| 直接ridge | 0.7949743680855335 | 9 | 0 |
| BP64 | 0.7949813768438904 | 9 | 0 |

三者目标和算力未匹配，因此只是实际传播诊断，不能替代严格基线比较。

本轮72条所需原ACT与pooled输入全部恢复；实际有限读取解码198,612个F32值、256个尾部系数，外部exit0。所选理想概率输入域给出M≈0.73098296045；保存72行中最小条件机器误差余量约1608.417538。完整原始包已入Library，旧“72条原件缺失”的blocker在该固定样本集上关闭。

机器误差桥现在把实际ACT嵌套 base(h)+B(Ah)、PRICE温度除法、softmax误差分别列入。条件证明给出一组充分误差门，但实际Pocket的GEMM/oneDNN/GELU/舍入路径尚未完成身份与全域误差绑定，所以 actual_ACT_exclusion 仍为null。不能拿72条捕获样本推出全部未来状态或整个权重预算的实际不可达结论。

新只读设备观察已经完成并完整保存。前后controller相同：HOLD_NEW_TRAINING_FORWARD_WINDOW；RUNNING=0、COMPLETED=114、FAILED=2、ADMITTED=0。阻塞包括可用内存低于8GiB、内存PSI压力、训练/forward时间窗不足。mature_rows与new_mature_rows缺字段，保留null未知；automatic_trading和canonical_agentd_owner_connected均false。

当前注册子候选8fe51f…的9988字节adapter SHA94a8a227…880ee0与声明一致，action_head_trained=true；配置父候选76d6b1…为9572字节，另核身份。注册不等于正在服务。feed报告进程RUNNING，但快照有7次SOCKET_CONNECT_FAILED、QUOTE=0。有限进程扫描达到512上限，不能推出全机没有Torch。此次没有解码tensor或改变训练、服务、订单。详见[本次设备观察](pocket_current_backend_metadata_v1/)。

证据：[72条源](act_captured72_source_v1/)、[实际界与保管](act_captured72_actual_v1/)、[机器误差桥](act_machine_error_source_v1/)、[独立审查](act_machine_error_review_v1/)。


## 6. 从状态、Reset与双通道连接到全局NDU

已按固定仓内提交554cf8e…读取marked-event费用闭合及implicit NDU两个研究入口。该范围包含联合后继/费用律、有限动作和隐式梯度工作，不能称为对最新整个main的全仓深审。

本轮完成全轨迹目标与有限DAG的独立证明审查。对
J(G)=E G−βΔ(√(1+Var(G)/Δ)−1)，同一概率空间中的两个完整净收益满足

|J(G₁)−J(G₀)| ≤ √(1+β²Δ) · ||G₁−G₀||₂。

这利用均值方向与中心化方向在L2中的正交性。有限联合DAG中，边上的收益/费用误差b与后继误差E形成
E_z²=Σ_e π_e (b_e+E_child)²。
若完全相同路径上的完整净收益相同，首次失配概率为p、净收益总范围为R，则又有 ||G₁−G₀||₂≤R√p。

这些界要求完整的共同状态、联合后继/奖励/费用/时间/首达/reset/停止律，以及相应的耦合。仅观察72条动作相同不满足条件。全轨迹目标和逐节点嵌套NDU也不是自动相同的目标。

| 模块 | 本轮明确的权重级验证对象 | 剩余实际条件 |
|---|---|---|
| 状态表示与Belief | 可观察信息、联合后验、时间与cursor共同状态 | 当前checkpoint与真实后续状态绑定 |
| First-Passage/Reset | 首达、survival、reset及后继的联合律 | 实际reset实现和费用耦合 |
| Call/Put | 两通道的净payoff及共同动作时刻 | 真实消费与执行成本 |
| Continuation Q | 同条件律下的后继策略和误差递推 | 多时刻闭环与新盲样本 |
| NDU价值控制 | 全轨迹L2界、有限DAG扰动和动作间隙 | 实际共同律及非凸共享参数可实现性 |
| 原生WSP | 参数及owner状态一并修改、验证、失败恢复 | 一般379行大整数与真实消费者闭环 |

共享参数的逐状态独立最优反馈不一定可实现。已给出两状态共享位反例，因此不能把逐节点最优直接宣称为全网络全局最优。参数导数界还要求同一参数管道内完整继承前提，并使用同一块范数及对应对偶范数；R2已补明并通过独审。

证据：[完整R2证明与接口](global_ndu_dag_source_v2/)、[独立数学审查](global_ndu_dag_review_v2/)。当前为证明和接口，不是Pocket全局NDU改进实验。


## 7. 原生HIA验证与原Colab作业恢复

Guard48原实际48个固定案例、96次VM及96次native调用的完整返回对象已保全并独审。32个支持案例、16个不支持案例按约定处理。原native返回字节没有全部保存，因此不能把SDK返回对象和哈希描述成完整原字节；overflow状态3、实际708行和参数owner全状态回滚仍未闭合。

original379检查器保持原gamma99、完整TINY、parent不同于current时的原成本，以及148,864字节输入/231,296字节输出ABI。以2⁻¹²²³为公共尺度、2432位整数进行精确判断；保护中间量严格小于2²³⁰²、父预算中间量严格小于2²³⁸³，所有路径保留溢出拒绝。成功清空scratch，失败丢弃输出。

R2生成实际任务1a2d5d85cdd-2493-1208在原20秒、256MiB、1CPU门下exit0，输出完整持久化。author只执行一次，生成20个函数；449,248字节Core完整7片读取并核对SHA256 671d8b2aa779b0eb3e794e567949a519250e72071a8b6568374c57a5f9bae4c8，与旧失败阶段保存的Core完全相同。GENERATION_RESULT及前后Node原字节身份均保存。原R1超时exit124保持失败，不能用R2成功证明旧超时的唯一原因。

379的SDK、compiler、VM、native实际调用仍为0。Root独立读取固定SDK/runtime/buffer入口并交叉核对原Core的50个块。当前完整354行成功路径仅计一部分必执行操作就有10,250,070步，超过固定SDK的1,000万步门；这是静态下界，不是VM测量。等语义成本优化继续进行；没有提高fuel、删除原379约束或21案例，也不把耗尽预算作为通过。新执行路径将直接保存原生返回字节和stdout，补齐Guard48留下的证据缺口。

原Colab EWMA作业身份已通过实际只读router DB与adapter inspect-key恢复。H观察1a2d5e58b2b-2493-12f6退出0，原key、账户tomas、作业9d599ea5-e960-48d2-8b46-53256978143f、profile、code、payload、private-input manifest、60秒预算、submit_attempts=1及原runner逐值匹配。它仍为unknown；原cancel_requested_at存在，cloud_execution_stopped=false、receipt=null。随后正常原作业status的H任务1a2d5e9b0c5-2493-1341先返回launch_unknown；对同一H身份协调后，权威结果为failed/exit2，完整97字节stdout报告SCIENCE_ROUTE_UNAVAILABLE。没有自动重试、重提科学任务或绕过dispatcher。正在核对实际路由版本和正常修复路径；未把lease_until=0解释成资源已释放。Kaggle旧401仍需核查。

证据：[R2生成源码与控制](native379_r2_source_transport_v1/)、[独立审查](native379_r2_independent_review_v1/)、[R2实际Core及外部回执](native379_r2_actual_v1/)、[静态燃料下界](native379_static_fuel_blocker_v1/)、[原云作业身份与完整观察](cloud_original_identity_actual_v1/)。

## 8. 最新WSP结论与可执行路线

一手来源的适用范围如下：

- [Weight-Space Programming as Compilation](https://arxiv.org/abs/2612.46094)：将结构化程序编译成网络电路；剪除/未用槽位及跨块零连接是可组合修改的具体条件。小范数本身不保证无干扰。
- [A Systematic Study into Weight-Space Programming](https://arxiv.org/abs/2612.48142)：需区分仅看权重、可看行为、反馈搜索和拟合程序；报告设置中的最强拟合程序也不能据此概括为普遍胜过BP。
- [From Diagnosis to Repair](https://arxiv.org/abs/2612.14947)：结构诊断与受约束修复可实际结合，但其拟合、局部优化及评估成本应计入，不能称为完全无需数据或计算。
- [WeightCode](https://arxiv.org/abs/2611.25476)：以可执行权重程序表达修改，功能与保留检查分开；统计、分解或闭式拟合仍是实质计算。
- [REA](https://github.com/morluto/rea)：借鉴观测、工具调度和失败恢复。HeptaRuntime原生实现与其完整能力等价仍需实际验证。

原ALTER闭式组件复现保留为组件结果，不宣称复现了完整agent基准。当前Hepta实验表明，解析数学最适合定义可解释参数域、独立检查和有约束编辑；端到端价值仍必须沿实际消费图与完整费用律验证。


## 9. CI、提交与剩余工作

R40的实际HIA native NDU bridge已通过：[run 53279497834](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53279497834)。完整原日志保存在[CI证据](ci_r40_ndu_bridge_actual/)；18项custody测试、含frame和forecast的原生构建、来源检查、Rust协议、typed transport与工作树清洁门均实际通过。这关闭该固定提交上的这条bridge门，不等于整个CI已全绿。

R41带入仅两处native owner修复：使构建脚本的Gaussian辅助模块进入rustc依赖跟踪，并增加对应来源回归检查；R40已有frame/forecast main构建逻辑保持逐字不变。11个依赖信息fixture已实际通过。原旧基线候选未直接覆盖新main；完整编译CI仍由本次提交后的真实结果判定。详见[最小移植独审](native_owner_ci_r40_port_review_v1/)。

| 剩余blocker | 当前证据与下一项可判定结果 |
|---|---|
| 同目标DIRECT/BP完整质量对照 | DIRECT完成；最新BP56/128。批次持久化修复后仍需同240秒/20MiB完成128步 |
| 原joint主分析收益不足 | selected704实际无动作改善；检查固定域决策可行性和共同轨迹目标 |
| 新盲样本、真实费用与金融NDU | 尚无合格结果；需独立数据与实际完整收益图 |
| 状态、Belief、首达/reset、双通道与Continuation Q | 数学接口与联合律前提已明确；checkpoint到真实执行仍需逐项绑定 |
| Pocket实际后端误差与服务身份 | 72条原件已齐；真实GEMM/激活路径全域误差和实际服务身份未闭合 |
| 一般HIA编辑、验证与owner回滚 | 379生成已完成；固定VM fuel下的等语义成本优化和原字节执行验证进行中 |
| Colab/Kaggle资源 | 原EWMA身份已恢复、终态未知；继续原作业核查及认证恢复 |
| 全CI | 固定R40 NDU bridge通过；R41 native owner修复需实际CI |

Git当前索引保留来源、完整小型原件、失败和未知状态；私有大包同时存ROG及Library。历史4,015文件、94,745,713字节仍在固定历史提交中，未重写历史。ARTIFACT_MANIFEST逐文件给出Git blob、长度和SHA256；CURRENT_EVIDENCE_STATUS逐项区分证明、源审查、实际执行与未闭合条件。研究继续推进，未声明连续20小时已经完成或全部blocker已经关闭。
