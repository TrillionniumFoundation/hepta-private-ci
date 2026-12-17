# Hepta Weight-Space Programming：真实权重、解析结构与完整策略验证

日期：2026-12-17，America/New_York。本文汇总本次已执行的检查、数学推导、真实 checkpoint 副本实验、原生实现和失败结果。现场状态只代表注明的观测时刻；后续研究应继续沿用本目录中的原始冻结协议与曝光记录。

## 一、结论与实际进展

**直接编辑权重适合 Hepta Neuron，尤其适合可识别的低维参数子空间；目前的证据支持它减少求解与试错成本，尚不支持它已经普遍超越传统训练、提高 pocket4 实盘收益，或自动解决整个模型的能力缺口。**

本次工作已有以下具体结果：

- 核对 pocket4 真实基础模型、parent 和最新 adapter 的字节身份，确认实际图是 Laya PRICE+ACT，并区分服务存活与实际训练。
- 复现最新 WSP 工具库的数学原语、守卫、CLI/MCP 测试，开展 24-seed 受控算子对照。
- 对真实 ACT 激活、因子与有效矩阵推导选择性编辑的可达性边界。
- 审计 fit53 的解析状态转移，识别物理尺度自由度；在真实 checkpoint 副本定位并删除多余费用依赖，完整保留随之产生的价值损害。
- 求出一个在旧完整状态图上保值的 Q 补偿，并在事前冻结后检验它在新世界上的表现；泛化检验失败。
- 完成 16 train、16 validation、32 test 新世界的八臂实验。解析求解与 2,048 步 projected gradient 得到完全相同的策略和价值。
- 从保存的状态图和前向结果定位 READ−WAIT、终端 Belief 和后续传播的不同损失机制。
- 在 HeptaRuntime 新增实际编译、实际执行的 HIA 配对效用统计门；证明当前真实 Q32 NDU 聚合器的单调性。
- 为 HeptaTrader 新增显式 PRICE Brier 单位合同，完成 Python、真实 Rust native 和 Python→release binary 验证。原入口没有被静默重解释，也没有迁移生产默认调用。

当前最有价值的路线，是把 GPT 用作结构诊断与程序规划器，再由真实张量、精确线性代数、完整策略验证和原生 artifact 管理执行。模型声称“理解了电路”不能替代因果干预或行为证据。

## 二、pocket4 上实际运行和保存的模型

### 2.1 训练服务存活，但当时没有梯度训练 worker

08:31–08:42 EST 的只读检查确认 feed、trainer、evaluator 服务存活。两次调度状态都是 COMPLETED=114、FAILED=2、RUNNING=0、ADMITTED=0，没有训练子进程、Torch/HIP 映射；GPU busy 的当次读取为 0。

直接调度状态为 HOLD_NEW_TRAINING_FORWARD_WINDOW，原因 TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT，停在 NEW_TRAINING_FORWARD_WINDOW_PREFLIGHT。这次新训练 admission 在窗口 preflight 阶段返回，未进入该轮训练的数据刷新或 source-check 阶段；独立 source-readiness 服务仍在运行。下一日历资格时刻为 **2026-12-17 17:15 EST**，并不保证届时启动训练。08:35 的资源检查没有内存压力阻塞，08:42 则出现 HOST_FULL_MEMORY_PSI_PRESSURE，不能把某个快照写成永久原因。

当前 lineage 说明每个 episode 从 configured parent 开始，并在 job 间重置 optimizer。因此 114 个完成计数不能直接解释为同一模型连续累计训练 114 轮。本次没有逐一审计全部历史 job 原件。

最新候选的 NO_FORWARD_TRIAL / NO_CONTINUOUS_OPEN_WINDOW_FITS 表示没有合适的前向窗口，不等于其模型质量已经失败。具体范围见 [现场证据](live_checkpoint/)和 [lineage 追加说明](live_checkpoint/TRAINING_LINEAGE_SCOPE_ADDENDUM.md)。

### 2.2 权重身份

| 对象 | 现场测量 | 解释 |
|---|---:|---|
| 基础文件 | 643,835,514 B；170 tensors；321,908,998 个 tensor 标量 | 包含 temperature 的 3 个 persistent buffer 标量 |
| 排除上述已识别 buffer 的基础标量 | 321,908,995 | 由 header 和实际 register_buffer 源码相减；没有实例化模型枚举 named_parameters |
| configured parent adapter | 9,572 B；4 个 F32 tensors；2,313 系数 | 磁盘 parent 不含 ACT 因子 |
| 最新完成 adapter | 9,988 B；6 个 F32 tensors；2,379 系数 | runtime 初始化 ACT A 和零 B 后训练 |
| ACT 有效编辑矩阵 | rank-one 的 2×64 矩阵 | 128 个有效矩阵坐标与 66 个因子系数是不同概念 |

基础模型使用 ModernBERT：22 层、宽 768、12 个 attention heads。最新 adapter 创建于 **2026-11-04 17:17:07.075 EST**，仍标记 REQUIRES_INDEPENDENT_FUTURE_EVALUATION。检查到的记录没有证明生产采用；这不代表穷尽了所有外部部署路径。

| 文件 | SHA-256 |
|---|---|
| 基础权重 | 9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204 |
| parent adapter | 52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73 |
| 最新 adapter | 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0 |
| 前一个 adapter | f8f71a43303e13208411ecfe340ee1f5e4b87c4fef33545b6deb5b530c452032 |

最新六个 tensor 的 F32 words 与历史 source_act_snapshot_4.npz 的 source factors 全部一致；parent 四个 tensor 也与历史捕获逐字一致。因此后述四态 ACT 数学分析适用于当前这些权重字节，但其输入仍是历史输入。

最新候选相对 runtime 六因子 parent 改变了 2,251 个系数；相对前一个候选，ACT A 有 19 个系数变化，ACT B 有 0 个系数变化。后者表示 B 没变，不表示当前 B 为零。参数变化数量也不等于模型质量变化。

### 2.3 当前新数据故障的具体原因

独立 readiness 为 HOLD_NEW_FUSION_WINDOW，24 项均不可用、usable=0。最后 authoritative quote 是 **2026-11-03 23:59:12.990 EST**，距读取约 43.36 天。

08:55–09:12 EST 的追加取证定位当前链条：

> 执行恢复缺少已接受命令的关联完成证据 → catch-up 拒绝 → gateway 无法就绪 → tools.sock 缺失 → feed 连接失败 → readiness 保持 HOLD。

当前一个采集段有 187 次失败、0 条报价，错误为 SOCKET_CONNECT_FAILED。实际 journal 共 47,519 行、53,092,563 B；恢复起点后 12 个事件中，恢复函数消费的是接受、发送和 PreSubmitted 三条，没有完整 execution 或规则要求的零成交终态。

将已部署版本的原 C++ catch-up 函数和真实捕获输入放入隔离 replay，得到 IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID，baseline 未改变。该函数的 Git blob 与本次最新仓库相同，所以没有证据说简单升级版本即可解决。

**缺少完成证据不等于订单仍有效、从未成交或可以重发。** 本次没有 broker 查询、交易命令、journal 改写、服务重启或在线模型替换。也没有逐日重放过去 43 天，不能将当前根因说成整个期间的唯一原因。

实际 readiness 消费当前 feed segments，旧 export 目录不是当前故障原因。历史 trainer 的资源 guard 本身不要求 live quote；未来 evaluator 则需要报价新鲜度、source proof 和完整窗口。因此数据故障、训练日历和主机资源须分别判断。来源与原函数 replay 见 [source_readiness_cause](source_readiness_cause/)。

## 三、最新 Weight-Space Programming 成果及采用方式

本次检索截至 2026-12-17。部分工作是刚公开的预印本；下表严格区分作者报告、上游软件复现和本项目实测。

| 工作 | 本项目可采用的部分 | 证据边界 |
|---|---|---|
| [Sparks of Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/) | GPT 读取源码/激活、定位低维编辑、生成可重放程序 | 作者报告 Qwen3.5-0.8B 编辑约 0.016% 权重，MATH 7.9→48.1；本次没有重跑其大模型成绩 |
| [A Standard Library for Weight-Space Programming](https://arxiv.org/abs/2612.22773) 与 [wsp-toolkit](https://github.com/Exorust/wsp-toolkit) | 编辑原语、守卫、CLI/MCP/SDK | 固定源码并复现原语/测试，没有重跑论文全部 222 个 agent runs |
| [WeightLoop](https://arxiv.org/abs/2611.07319) | 诊断、修改、验证循环 | 使用 ridge 与 L-BFGS，不能将整条方法称为完全无梯度 |
| [WeightCode](https://arxiv.org/abs/2611.25476) | 保存可复用权重程序与诊断逻辑 | 采用来源绑定和程序重放思想 |
| [REA 官方项目](https://github.com/morluto/rea) | 模型电路检查、追踪、干预与编辑工作台 | 它不是任意模型“最优权重”的单一求解公式 |
| [DriveSurgeon](https://arxiv.org/abs/2612.16385) | 同时评价失败修补和保留行为 | 未重跑其自动驾驶任务 |
| [Edits Without Abilities](https://arxiv.org/abs/2611.39858) | 区分已有表示的可提取能力与缺失能力 | 用于检查代理指标和能力边界，没有借用作者成绩 |
| [Exploring Weight-Space Programming](https://arxiv.org/abs/2611.09382) | 保留完整 agent 轨迹、失败和 no-edit | 不能只保存成功 delta |

“无梯度训练”需要明确对象。本次解析编辑不做神经网络反向传播；凸 QP 求解器可以使用其解析目标/约束梯度。Adam、projected gradient 的对照也只优化同一个低维子空间，不能代替完整基础模型重训对照。

## 四、哪些权重问题能精确求解，哪些目标不可达

### 4.1 冻结 SwiGLU 子空间中的有限编辑是精确线性的

固定门控 W_g、下投影 W_d 和方向 v，只改上投影 ΔW_u=u vᵀ：

$$
f(x)=W_d[\mathrm{SiLU}(W_gx)\odot W_ux],
\qquad
\Delta f(x)=(v^\top x)W_d\operatorname{diag}(\mathrm{SiLU}(W_gx))u=A(x)u.
$$

这是有限编辑的恒等式，不是小扰动 Taylor 近似。失败残差、背景保持和二次正则给出

$$
\min_u\sum_i\|A_i u-r_i\|^2+
\beta\sum_j\|B_j u\|^2+\lambda\|u\|^2.
$$

可用线性系统求解，球约束可通过谱分解与一维乘子求解。本次有限扰动 replay 的最大误差为 3.1642e-15。最优性仅属于该冻结子空间和二次目标，不推出整个模型或未知任务的最优性。

### 4.2 真实 ACT 的保留约束非常强

四态激活 H 为 4×64、秩 4、条件数约 2,835。固定 A 只改 B 时，margin 变化只有一维；四态投影都非零，保留任何一个其他态 margin 就排除这种非零 margin 编辑。允许 A/B 一起变时，四个捕获状态的 margin 对 A/B 参数的 Jacobian 在 source 处秩为 4，在 parent 的 B=0 初始点秩为 1；这不是整个参数空间或有效矩阵切空间的维数。

进一步放松成任意 2×64 矩阵编辑，保留其他三态的两个完整 logits，在 parent-centered ACT 半径 0.00413920695 下，四个状态各自可增加的 margin 上界为：

| 状态 | 上界 |
|---|---:|
| 0 | 0.03563884 |
| 1 | 0.05065436 |
| 2 | 0.01631156 |
| 3 | 0.01290603 |

所以单态增加 1 的请求在这个更大的可行集合里仍不可达。该结论将存储 F32 数值看作精确实数，并使用有向区间计算；没有覆盖整个未合并 FP32 图的任意重参数化。

温度 T=2753449/1024，5/6 概率门要求 raw margin 约 4,327.64。raw logit 增加 1 不能解释成接近该概率门，也不能证明 ESCALATE 决策错误。详见 [neuron_act_audit](neuron_act_audit/)。

### 4.3 解析结构中的冗余尺度

fit53 包含 4,324 个神经权重及 8 个名义物理参数，图为 85→48→4。CTMC 有 31 个内部状态和 2 个边界不应期状态；边界会经 recovery/reset 回到内部，并非永久吸收态。

三种 drive 的生成元行和残差约 1e-16，重建转移与保存表的误差约 2.5e-14。数值 Jacobian 在本次检查中秩为 7；另外可解析证明一个尺度自由度：

同时缩放边界 b、扩散 σ、gain、drift bias，保持无量纲 reset 比例不变，会保持 σ²/Δx²、μ/Δx、reset/b 等比值。真实 Actor 使用归一化坐标、先验、转移表与公开状态，因此该等价性扩展到实数预测函数。本次四个尺度因子在旧 368 状态上没有动作变化，Q/Belief 差异约 1e-14。

这里没有给出 Jacobian 秩至少为 7 的符号或区间证明。可以确定的是：沿冗余尺度方向改变原始参数，不会自动增加行为能力。编辑应使用可识别的比值坐标，并单独处理浮点 tie。

## 五、六个模块的权重级诊断

pocket4 Laya PRICE+ACT、历史 Current100k、HCSN 源码和 fit53 属于不同图，不应拼成一个生产模型的共同成绩。

| 模块 | 已核验的问题或结果 | 合理的编辑对象 |
|---|---|---|
| 状态表示 | ACT 满秩但病态；Current100k 表示相似；fit53 有多余费用依赖与表示合并 | 区分信息缺失、弱方向、压缩碰撞、无关量泄漏 |
| First-Passage/Reset | fit53 生成元、边界、恢复/reset 和转移表一致 | 保留非负率、概率归一化、边界语义；没有证据先修改正确算子 |
| Call/Put | fit53 两通道由同一 Belief 硬编码为 1−2p 与 2p−1 | 它们没有独立的两套 head；终端选择受 Belief 符号控制 |
| Belief | 会受已支付费用影响；终端错误不能由 Q147 修复 | 校准、信息条件、logit 符号和终端安全动作 |
| Continuation Q | 小预测余量对应很大的真实动作后果 | READ−WAIT 行差、偏置差和父策略继续优势 |
| NDU | 当前 pocket4 消费 PRICE Brier；fit53 是有限任务净奖励 | 先统一目标、时间、单位和完整后果，不能换名称代替适配 |

历史 Current100k 的 54 行还给出一个表示边界：parent MAE=16.786469，预测标准差=.005976，表示中位余弦=.996844、有效秩约13.485。绝对读出范数≤.1时，解析解 MAE=16.345895，充分迭代 SGD 在显示精度上相同；固定表示和约束给出的 RMSE 下界约22.910840、MAE下界约15.813725。这仅是该旧样本和编辑族的界。

## 六、真实 fit53 的结构编辑：成功和失败均保留

### 6.1 删除多余费用连接会伤害控制价值

旧 368 状态中存在 40 个等价类：未来 Markov 控制问题相同，仅过去已支付 charges 不同；其84个其他输入坐标逐字相同。Oracle future-net-utility Q 类内差异约1e-16，神经 Belief 跨度却达 .00190203，合法 Q/动作差跨度达 .00927365。

这是该未来净价值目标的诊断。财富依赖的非线性 NDU 可能需要过去费用对剩余财富的影响，不能直接照搬删除规则。

在 checkpoint 副本把 W1[:,3] 的48个权重清零，L2改变 .49292910，确实把 Belief/Q 的类内费用依赖降为0。但原完整 Actor 在 state68 从 READ 改为 WAIT，两套 law 的该状态价值分别下降 .346044835/.346809938；root 不变。

同列、同范数固定随机对照改变11个动作，25个状态改善、无状态退步，root仍不变。随机对照通过该旧世界的保留检查，不意味着没有价值变化或实现了费用不变性。

state68处于tick5、budget1。原网络预测READ−WAIT仅 .000725254，真实继续价值差约 .346。局部预测误差可以很小，决策损失却很大。

### 6.2 旧动作全保留不可行，旧世界价值保留可行

固定65个步长α=k/64，最大已测安全点是5/64，首个失败点6/64，此后所有已测点失败。5/64仍有非零费用依赖。这不是连续全局安全步长的证明；实数 Lipschitz 另外给出保守 α<.004691。

完全删除费用列后，state68与101的新48维hidden加常数1的49维增广表示、Belief、终端分数和mask逐字相同，但父动作分别为READ和WAIT。共享Q不可能同时满足READ>WAIT与WAIT≥READ。对应线性约束左端相反、右端和严格为正，构成精确不可行性证明。

于是改为保留真实价值，而非机械保留旧动作。对每个状态和每套law，用父策略继续值定义

$$
\mathcal A(s)=\bigcap_\ell
\{a:Q_\ell^{\pi_0}(s,a)\ge V_\ell^{\pi_0}(s)\}.
$$

若完整有限DAG上新策略实际动作都属于这些集合，反向归纳得到新价值不低于父策略。这里必须用父策略 continuation，不能换成最优Oracle Q。

368状态形成122个新表示组，冲突组[68,101]的共同安全动作是READ。将动作排序编译为531个可编辑约束和452个固定约束，最小范数QP两次迭代得到 Q补偿范数 .00285190479。数值stationarity残差约3.14e-19；最终通过真实FP64 Actor与完整状态值验证，而不是用优化器残差声称严格实现可行。

结果：费用依赖全为0，仅state101从WAIT变READ；两law均0个退步、1个改善，改善+.346044835/+.346809938，root仍0。总CPU约1.50秒，QP内核约.0106秒。父原件未变，失败副本与不可行约束也完整保存。

这项结果解决了**旧完整状态集上的结构修复**，不是新世界、一般NDU或实盘提升。

## 七、直接编辑和梯度法：严格比较的实际结果

### 7.1 最新工具库与24-seed算子实验

固定 Exorust/wsp-toolkit@ca2afba7a241038b22952af3921e6131fb4e285f，19个源文件身份核对。复现覆盖7类数学原语、5组guard、14项CLI、9项MCP测试。

24个固定种子1729–1752的SwiGLU实验使用16输入、32隐单元，固定rank-one方向。损失J包括失败残差和背景漂移；未编辑基线.25。各方法验证检查次数相同，总CPU/wall/LLM成本不匹配。Adam优化同一个u子空间。

| 方法 | 测试J均值±SE，低为好 | OOD J | 背景约束失败 |
|---|---:|---:|---:|
| 上游rank-one | .184589±.004463 | .233337 | 0/24 |
| 无背景项 | .185626±.004431 | .233690 | 0/24 |
| 精确二次解 | .160044±.003876 | .222942 | 2/24 |
| Adam256 | .158999±.004111 | .224344 | 3/24 |
| Adam2048 | .167648±.006514 | .225755 | 2/24 |

精确解在24/24种子优于上游近似，配对改善 .024545±.002992 SE。相对Adam256的差为+.001045±.001254 SE，没有质量优越结论。

上游所谓nullspace默认取背景协方差最低35%特征方向，实际是低方差空间。在满秩8维、真正nullity=0的例子仍产生.111702背景Frobenius漂移，不能作为严格零影响投影。

精确内核约.0002146秒、Adam256约.02733秒，未含数据、完整前向、验证和agent开销。来源与结果已在[运行库复现提交](https://github.com/TrillionniumFoundation/hepta-runtime/commit/8d2cb6168d03ab03a3a0fc525342efef29c478e8)保存。

### 7.2 新世界八臂实验

固定协议 SHA d0b4157de4a61f76666688727ba96c1de401ceec5ae01d7addddca5bb58411aa，父checkpoint gzip SHA f08c9cf21a819ab3b666447533caa3cfbc022a3da2da4ea11df07d8268513edd。去末尾换行的canonical JSON SHA为a8ee86a325ff01069177f33b3c7f617d5d2fa7135336779d99a261e43a1a3ea2，不能与解压原件混用。

每个候选修改一个全局共享4×49头，共196坐标、Frobenius半径4。训练和验证各8IID+8OOD，测试16IID+16OOD；每个方法族8次验证机会。先冻结协议和训练/验证熵，再冻结候选，最后抽测试熵。

**OOD沿用原checkpoint任务标签，编辑器train/validation都包含该域；independent law也参与选模。** 因此这是新物理世界检验，不是对编辑器完全未见的域或law的检验。新物理签名排除已知3376历史项及本轮其他分区，未掌握的外部历史不在排除证明内。

真实执行原完整Actor，重算特征、解析状态、hidden、四输出和六动作argmax，再用完整DAG求两law价值。候选于09:29:05.562 EST冻结，测试熵09:29:06.253产生。32测试世界共14885状态，八臂119080次Actor调用、64张law图、512次价值递推。

下表均为independent law根价值变化，每列16世界，±是SE：

| 方法 | IID Δ±SE | OOD Δ±SE | 根退步 | 状态退步 |
|---|---:|---:|---:|---:|
| no-edit | 0 | 0 | 0/32 | 0/14885 |
| exact | +.046764±.036094 | −.003471±.040875 | 7/32 | 564 |
| validation-gated exact | +.046764±.036094 | −.003471±.040875 | 7/32 | 564 |
| projected-gradient2048 | +.046764±.036094 | −.003471±.040875 | 7/32 | 564 |
| upstream-nullspace | +.006899±.006701 | 0 | 0/32 | 115 |
| same-norm-random | +.015322±.015407 | −.007550±.012779 | 2/32 | 139 |
| Q-only | +.047719±.035950 | −.017212±.044631 | 9/32 | 590 |
| Belief-only | +.000783±.000441 | +.000322±.008222 | 3/32 | 314 |

验证门通过，raw与gated是同一权重，八个名称只有七种权重。exact与gradient均选λ=1，目标值.0905881956332451；14885动作和两law全部状态值完全相同，Q差≤4.44e-16、Belief差≤2.22e-16。

**解析求解替代了同子空间的迭代求解，但没有提高相对梯度法的策略质量。** IID平均改善、OOD平均下降、状态退步同时存在。

八个exact候选拟合CPU总计.0164秒，gradient总计.1709秒；不能据此声称全流程十倍加速。全实验本地CPU外层wall68.043秒。成本细分漏序列化已通过future-only补丁修正并用旧fixture验证，原计时与结果未被回填。

优先尝试过Colab，provider assignment在科学提交前消失；Kaggle此前三账户401。没有云端科学提交或抽取世界，实际为同冻结包的本地fallback。provider inventory无runtime，原native ledger仍RECONCILIATION_REQUIRED，未声称release完成。

64个新世界现已全部曝光。后续排除目录应使用3376+64=3440项。结果见[fresh_results](fit53/fresh_results/)，实际环境见[cloud_attempt](fit53/cloud_attempt/)。

### 7.3 第九个事前冻结的结构修复泛化失败

第六节的旧世界修复候选于09:23:58.670 EST冻结，并在新数据生成前推Git。它没有使用本轮train/validation重新拟合；之后只在同一批32测试世界运行一次完整Actor。

| 分层 | 根Δ±SE | 根退步 | 状态退步 | 最坏状态Δ |
|---|---:|---:|---:|---:|
| IID independent | +.000630795±.009348906 | 2/16 | 199 | −.551972120 |
| OOD independent | +.001849476±.004315641 | 1/16 | 212 | −.530072358 |
| 合计independent | +.001240135±.005065928 | 3/32 | 411/14885 | −.551972120 |
| 合计stored | +.000637529±.005400490 | 3/32 | 400/14885 | −.528484336 |

289个状态改动作，29770次Actor调用，约8.645 CPU秒。父模型前向/动作/价值与原八臂逐位匹配。

该候选不通过新世界安全检验。旧世界证明仍成立，但不能推广到未覆盖世界。保留parent不是已经执行生产native rollback。详情见[extension_results](fit53/extension_results/)。

## 八、进一步把损失定位到权重与决策关系

本节只读保存数组，没有新Actor、seed或权重修改。用父策略优势 A₀(s,a)=Q^{π₀}(s,a)−V^{π₀}(s)，验证全部256个world×候选×law的占用恒等式：

$$
V^{\pi_1}(s_0)-V^{\pi_0}(s_0)
=\sum_s d_{\pi_1}(s)A_0(s,\pi_1(s)).
$$

| independent law | 退步总数 | 本地父优势为负 | 动作不变、后续传播 | 改动作、本地非负、后续拖累 |
|---|---:|---:|---:|---:|
| 联合exact | 564 | 346 | 216 | 2 |
| Q-only | 590 | 351 | 238 | 1 |
| Belief-only | 314 | 173 | 141 | 0 |
| 第九修复 | 411 | 254 | 157 | 0 |

第九修复三个根失败的根动作都未变，所以单步/根动作检查会全部漏掉。

### 8.1 根收益优先定位READ−WAIT

联合exact全部负根贡献为每世界−.053759707，WAIT→READ贡献−.039484041，占73.4%。101个此类切换中，40个父继续优势为负，37个最终状态退步，另3个被后续改善抵消。

这40个本地劣动作：父网络余量中位数.00779，READ−WAIT分数位移中位数+.01555，真实父优势中位数−.09724、最坏−.58153。直接对象是

$$
Q_{READ}-Q_{WAIT}=(w_{READ}-w_{WAIT})^\top h+(b_{READ}-b_{WAIT}).
$$

这定位到权重行差与边界，不等于找到唯一负责的隐藏神经元。只按退步状态数量排序会优先看到SUBMIT_0→WAIT，按实际根损失则应先查WAIT→READ。budget3仅224/14885状态，却贡献联合exact的94.75%负根贡献。

### 8.2 终端Belief错误无法由Q147修复

7552个tick6状态中WAIT/READ/REPAIR均非法，合法分数为0、−tanh(z/2)、+tanh(z/2)。固定hidden和Belief后，Q的147个参数对合法动作没有控制权。

| 候选 | 终端翻转 | stored退步 | independent退步 |
|---|---:|---:|---:|
| 联合exact | 128 | 40 | 32 |
| Q-only | 0 | 0 | 0 |
| Belief-only | 128 | 40 | 32 |
| 第九修复 | 70 | 55 | 61 |

第九修复70个终端翻转全是SUBMIT_1→SUBMIT_0。这些终端反例在当前候选根占用为0，证明全状态保留失败，不是本次根损失的来源；根损失发生在更早的动作。

因此下一轮至少要研究Belief49和Q147的联合约束，也要区分raw输入碰撞与hidden压缩碰撞。若相同输入和合法集对应不相交的安全动作集合，当前确定Actor无论怎么改读出都无法同时保值；仅Q不同本身还不足以推出控制不可行。

### 8.3 两个模块的价值改善不能直接相加

分数严格满足 q_QB−q_Q−q_B+q_parent=0，但策略价值交互不为0。independent根交互均值+.005840602±.006018000 SE，32世界5正3负24精确0。110个状态在Q-only和Belief-only下均不改动作，合并才改动作。

非线性发生在argmax及之后的状态占用。独立编辑的局部残差改善不能直接加成全局NDU收益。完整代码和分层见[posthoc_mechanism](fit53/posthoc_mechanism/)。

## 九、NDU目标：单调性、单位修复和适用边界

### 9.1 当前实际消费的是PRICE路径

当前native.py把−Brier_i/n与exp(−max(0,Δanchor_ms)/3600000)送进evaluate_recursive_utility，最后一行Δt=0。旧记录的utility约−.2492727675，不是本轮新评估。

旧episode记录32条PRICE、64次PRICE更新，40条closed ACT、80次ACT更新、wall100.904秒；候选/parent Brier .9829791/.9836790，都是训练内统计。固定PRICE输出、行和时间，只改ACT不会改变这个utility request。

### 9.2 包括Q32舍入的单调性证明

现场source pin为78fdb0cf8537e3a84fc6e0a849707559c80881e8，其recursive.rs/fixed.rs与CI基准相同blob。实际递推为

$$
V_n=T,\qquad
V_k=\operatorname{clip}_{[L,H]}
\left(I_k+\operatorname{RNE}(D_kV_{k+1}/2^{32})\right),
\quad 0\le D_k\le2^{32}.
$$

非负乘法、signed nearest/ties-to-even、平移和clip均保序，因此对continuation非减。舍入平台、零折扣、饱和使它通常只有弱单调。i128容纳允许域内的乘积与加法。另有2310边界顺序对和50000固定种子精确整数/有理数检查；全域结论来自证明，不来自有限随机检查。

若完整有限DAG使用同一目标与对后继各坐标非减的G，且每态实际候选动作满足G(s,a_new,V_parent_successors)≥V_parent(s)，反向归纳可保留全部状态价值。必须固定共同状态、legal set、law、单位、终端与舍入位置。当前scalar API本身没有分支图。若控制状态递归含环，要使用上述有限DAG定理，须在明确有限时域建立无环展开；一般含环问题需另立不动点及比较证明。已经包含在单步解析转移核中的内部CTMC Reset，不要求逐次展开微观跳变。clip(EV)与Eclip(V)不能互换。

对固定PRICE行和时间，逐行Brier不增加足够保证路径效用不降；平均Brier下降不够。两行一小时的反例：

| | 父 | 候选 |
|---|---:|---:|
| Brier | [0,2] | [.75,0] |
| 平均 | 1 | .375 |
| Q32首值 | −1580030169 | −1610612736 |
| 效用 | −.3678794412408024 | −.375 |

候选更早犯错，折扣后效用更差。该反例已通过实际新release binary的Python调用复核，但它是合成实现验证，不是checkpoint新质量成绩。证明见[ndu_monotonicity](ndu_monotonicity/)。

### 9.3 修复PRICE的单位身份，保留历史receipt语义

旧bridge接收负Brier，却使用fixed-discount-huber-units-v1和return-divided-by-100bps生成单位相关摘要。数值单调性不依赖标签名称，但业务目标身份不匹配。

新增price_brier_utility_v1及NativePorts.predictive_utility_v1，显式绑定：

- PRICE多类Brier、行数1–512、允许loss[0,2.00001]。
- 原−loss/n、指数时间折扣、terminal0、bounds[−8,8]及Q32舍入。
- signed-i64毫秒时间、提交顺序、负相邻间隔归零。
- 原始binary64 loss bits、事件顺序、数据/目标/单位及Q32映射。
- Rust重新计算映射并要求与Python逐Q32整数相同，分歧拒绝，不用浮点容差隐藏差异。

新入口是opt-in，旧utility和predictive_utility保持原语义，没有生产默认迁移。实测15个旧函数逐字保持、14个Python测试通过。ROG隔离环境按176个真实源blob补齐闭包，保持139个core.rs与Cargo.lock不变；首次offline缺cache失败保留，官方锁定依赖按checksum补齐后7个native测试通过，并完成release构建。

release ELF为972192 B，SHA d6753ed6419004d378de89f0caf0ed526e1cd2df3f34e4bc97d374e99e2c8383。实际Python→release的两条路径得到上表值；篡改instant_q32的请求exit2并拒绝，无receipt。没有neuron、proposal、broker或生产调用。

源码已推[HeptaTrader 6a447c7b](https://github.com/TrillionniumFoundation/heptatrader/commit/6a447c7b41c984fb6b3dc6c43a4622e793b2ec67)。完整构建与调用证据已进入[HeptaTrader PR #543](https://github.com/TrillionniumFoundation/heptatrader/pull/543)。该版本修复的是目标身份入口，仍需把ACT、信息成本、Continuation Q与终局后果接入共同NDU目标。

## 十、HeptaRuntime已实现什么

运行库原来已具备artifact patch/restore、cohort编辑、ridge/trust-region规划、固定行guard、native journal恢复与HIA Bellman组件。本次新增的是完整episode配对效用门，实际HIA整数内核与研究编排位于[0231e929](https://github.com/TrillionniumFoundation/hepta-runtime/commit/0231e929547583929f8a9d1bf488068773b73d97)。

HIA经Hepta直接机器码后端生成x86-64、GNU ld链接；使用Python汇编器，没有称为自举全HIA。真实.so为13712 B，SHA 6b364aeda8469bb1c5d7f6cc60177af93bd32bf82cb5deffcf6fd234f4213d18。完成18项行为/对抗检查、11007个native/reference比较和pass/noop/harm三组实际ctypes编排。

对第j个先冻结的候选，用独立配对完整episode差D，分配m_j=b+ceil(log₂(j(j+1)))，错误预算和不超过2^−b。取q_i=floor(sD_i)、B=ceil(s(Umax−Umin))、g=ceil(sδ)、S=Σq_i−ng，HIA只在

$$
S>0,\qquad 2S^2>n(2B)^2m_j
$$

时通过。条件独立、完整支持界和真实评价器成立时，Hoeffding给出误接受≤e^−m≤2^−m。失败和超时消耗名额，精确重试不再评估。SHA不能证明评价器诚实或全支持覆盖。

fit53实数任务支持界是IID[−1.525,1]、OOD[−2.05,1]；binary64实现还需向外包络。按28比较总体1/32预算取m=10，即使每个差都最大，该严格门仍需n>20；本次每域n16不足。这是这个保守门的必要条件，不是所有统计方法的普遍样本下界。结果因此保持描述性，不变成质量准入。

当前部署工具目录只暴露部分weight能力。源码存在、隔离运行、MCP可调用、生产采用是不同状态。整个“自主理解—规划—编辑—验证—回滚”全HIA系统尚未闭合。

## 十一、下一步研究与阻塞

| 事项 | 已完成 | 剩余条件 |
|---|---|---|
| 真实checkpoint与训练身份 | 字节、图、历史lineage范围核验 | 新未来数据与完整评估窗口 |
| 解析算子 | CTMC/Reset数值核对、尺度自由度证明 | 更广域实现与浮点边界 |
| 权重可达性 | ACT范数/保留界、旧动作冲突 | 表示层与联合Q/Belief可行域 |
| 结构修复 | 旧世界完整状态保值 | 已冻结新世界检验失败，需新方法 |
| 质量比较 | 同子空间exact/gradient、随机与模块消融 | 完整训练基线及充分资源/未来任务对照 |
| NDU | scalar Q32单调性、PRICE单位显式入口 | ACT/成本/终局统一目标与分支适配 |
| HIA运行库 | 真正机器码统计门 | 既有owner/campaign路径与部署目录完整连接 |
| 云资源 | 尝试、失败链与fallback如实保存 | Kaggle认证、Colab原ledger reconciliation |

联合196维的下一步研究，首先在已暴露设计数据上检查可行性。对固定安全动作，Continuation Q之间比较为线性；与±tanh(z/2)的比较可用全局1/2-Lipschitz上界，终端动作可用指定logit区间上的凹函数下弦。这些给出凸内近似，必须保留实际tie规则；保守约束不可行不等于整个非线性编辑族不可行。求解器状态也不能替代精确分离不等式或真实Actor验证。

新的候选必须先冻结，再使用排除全部3440已知签名的新世界。已曝光32测试世界可用于诊断，但不能继续作为修补后的独立泛化证据。更大规模训练应等目标和可达性问题明确后进行。

## 十二、发布与证据

研究目录位于qualification/wsp_checkpoint_graph_audit_20261217_77ebb；[CI PR #8604](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8604)保持完整增量与负结果。80个新增公开文件已核远端Git blob与字节数，README和后续源文件另逐字回读。原始checkpoint、states/graphs、激活和候选delta保留在私有证据，不在公开文件中。

执行环境两次中断期间，使用此前Library原件、Git固定提交和Mac/ROG持久副本保全。恢复文件按原SHA核对；没有把重新生成的代码说成原字节，也没有把已有实验重复计作新结果。

本次完成的是上述可复核研究与实现增量。本文不把实验运行时间当作持续研究时长，也不声称已经持续完成20小时、获得生产收益或关闭全部科学与部署阻塞。
