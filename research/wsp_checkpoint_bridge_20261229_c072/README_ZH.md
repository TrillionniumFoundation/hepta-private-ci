# HeptaTrader 实际权重、Weight-Space Programming 与 HIA 验证

日期：2026-12-29，America/New_York。实际 checkpoint、旧研究、本文新增实验及 Runtime 组件的身份分别保存，不把不同模型的结果合并成一个收益结论。

## 核心发现

当前最有价值的结果是明确了一条可以停止浪费算力的路径：**在固定编码输入和原历史 parent 预算下，PRICE 头层编辑的实数界排除了 31 个错误分类的翻转；随后把 scorer.1 的四个允许行一起纳入，联合实数界仍排除了全部 31 行。** 这不是仅凭优化器失败作出的判断。固定 h3 的头层间隔/可改动上界最小为 44.06；两层联合的细化界最小为 36.32。它们对应明确的有效算子模型，未覆盖冻结 encoder 以外的编辑，也不是原生 FP32 全域舍入证明。

后续放宽到W1全部768行、任意秩扰动与head联合修改，weighted v2仍在原预算、固定h1/bias/LN/encoder及ACT计费条件下排除31/31，最小间隔/上界比1.863912、最小剩余间隔0.075233。原较松全层v1仅排除14/31的结果完整保留。这个更强的实数模型结论将停止重复同域优化的依据推广到整个两层有效算子外包络。

新增[严格向外区间资格](weighted_full_layer_interval/)进一步用Q149精确输入、Q128整数包围和有理GELU界补足F64舍入依据。唯一实际作业79控制通过，31/31整数余量严格为正；最小下端为25600550950590421311432112904607334450/2^128，约0.07523325755089295。原budget按binary64精确值保留，四个child预算门通过。47616个768项点积和47616个GELU包围耗时8.76347秒，peak107069440 B，0 OOM；没有新增训练、候选或模型模块调用。全部通过只推出该原曝光缓存实数外包络中最多1/32正确，仍不覆盖任意native F32执行、不同因子路径或新encoder表示。

92 个原实验臂与 24 个完整父球补充臂也支持该机制解释：直接解与 normalized SGD 的平方代理结果几乎相同，分类均未改善。原始概率的温度/先验对照比微小权重编辑更能改善 CE/Brier，说明概率锐度和类别分布必须单独检查。当前证据尚未证明实际交易收益或 NDU 改善。

本次还完成了冻结后配对记录检查器、保护缓存依赖、完整 parent 球数学推导、两组官方 WSP 方法复现，以及 Runtime 三通道首达质量守恒补丁和真实 HIA 数值核。各项结果与接口边界如下。

后续[ACT统计盒与预算界](act_price_box_bound/)补上固定六个新CPU pooled状态上的解析定位：把前三个PRICE统计量放宽为整个[0,1]³，12个parent/child间隔下界均严格为正；原parent末层0.005实数预算在first64和all256支持上的12项检查也均排除翻转。三源、协议、24项原整数判据及独立结果复核完整保存。该结果扩展的是统计量变化范围，不新增行情、ACT标签或native F32全域证明，也不把ACT判决变化本身当作质量收益。

同时核对新增[条件NDU与critic定义域推导](NDU_CONDITIONAL_CONTROL_INCREMENT_REVIEW_ZH.md)及[共同捕获恢复证据](ndu_portfolio_shared_capture_audit/)。前者给出明确条件下的单调、收缩、模型误差与策略损失界；后者实际30次图像/视频模型前向和一次提交后fresh恢复，不含NDU标量求根、native调用或Laya权重质量门。原有有限工程恢复进展已纳入，完整原生NDU、可信模型评价和生产WSP恢复仍分别保留未闭合状态。

补充的[旧ACT研究审查](PRIOR_ACT_GEOMETRY_REVIEW_ZH.md)确认，同child的72行旧缓存包含40个已曝光ACT标签，旧full256研究已经排除原0.005预算内的指定分类目标。其校准温度与阈值还使40行全部进入ESCALATE_RESEARCH_ONLY；raw argmax为ACT并不等于实际交易许可。本轮六状态统计盒扩展与旧72行标签问题各自保持身份，未为重复证明已排除的预算再运行QP或训练。

[最新四臂全局NDU训练审查](ndu_global_training_audit/README_ZH.md)绑定主分支82655405及原始结果：四臂共24次真实更新、384次backward、72次回溯试探，未被重新运行。NDU臂在验证/测试的共同NDU值略低于同架构均值臂；原架构语音测试误差较初值恶化，所有末态语音误差仍高于静音/训练均值基线。训练目标改善和模型质量限制同时保留。

新的[固定表示NDU凸编辑推导](NDU_CONVEX_WEIGHT_EDITOR_DERIVATION_ZH.md)给出仿射继续值的精确SOCP形式，以及合法值域内仿射读出/二次误差分支的精确提升；同时推导有效权重域上的KKT充分条件与可核验差距界。它经过[独立数学审查](ndu_convex_math_review/INDEPENDENT_MATH_REVIEW_ZH.md)，但新solver、模型、候选执行均为0。参数相关Belief/Reset、一般非线性decoder、双LoRA因素与离散策略联合优化没有因此变成凸问题。

补充[精确盒域单调性定理](NDU_SHARP_BOX_MONOTONICITY_ZH.md)及[独立数学审查](NDU_SHARP_BOX_INDEPENDENT_REVIEW_ZH.md)：固定正概率、非负β、正δ和独立盒[-M,0]上，保序充要条件为β²(1−p_min)²M²≤1+p_min(1−p_min)M²/δ。它替代较粗的βM≤1，且允许等号；均匀128原子、精确β=1/10、δ=1的最大盒宽为1280/√3429。逐参数通过不能自动保留参数相关概率律的联合凹性；实际值域与浮点参数上界仍须绑定。

对应[HIA有理参数门](ndu_box_monotonicity_native/README_ZH.md)已完成唯一一次真实资格：13,728字节ELF，9,380次五u64 ABI全部与精确参考一致，返回1/0/2分别6,022/3,343/15，另32次host拒绝未进入原生调用。实际wall2.220747319秒、RSS25,068KiB，未提供cgroup OOM计数。完整18,760条原事件无损gzip、原Core/object/ELF及两轮独审保留；[根代理复核](NDU_BOX_NATIVE_ROOT_REVIEW_ZH.md)说明原归档与公开布局。新模型/solver/候选均0，真实模型域和正式MCP未由此认证。

[原预算同倍放大的必要阈值](PRICE_COMMON_BUDGET_SCALE_DERIVATION_ZH.md)与[独立窄审](PRICE_COMMON_BUDGET_SCALE_REVIEW_ZH.md)仅使用已公开的严格区间整数。固定ACT费用a、原全局平方限额T、E=T−a>0时，要纠正任一原错行，层与全局预算共同倍数s必须满足s²≥1+(E/T)(rho_min−1)。它是必要条件，不能把旧margin/bound比直接称作预算倍数；未改变配置或生成新候选。

[受控全新进程恢复](controlled_fresh_process_recovery/README_ZH.md)已取得唯一durable exit0终态：真实patch后确认原Rust正常EOF，原Python实际退出76；新的Python/Rust重读磁盘记录并真实restore，全部9,988字节恢复为原child。patch/restore各1次，HIA/model均0，quality_status=null，峰值69,246,976字节、wall2.24945秒。该已确认交接窗口与旧质量触发v2实验相互独立；未知RPC、断电和生产active-pointer恢复仍未验证。原记录、两类发布问题、独立结果审查及[根代理复核](CONTROLLED_FRESH_RECOVERY_ROOT_REVIEW_ZH.md)完整保留。

## 1. 实际驻留模型与研究模型

读取实际 pocket4 后，需要区分三个对象：

| 对象 | 结构与任务 | 与当前问题的关系 |
| --- | --- | --- |
| pocket4 驻留 Laya | 约 3.219 亿基座标量，编码器冻结；768 维共享 PRICE 读出与小型 ACT 适配器 | 本次真实 checkpoint 消融的对象 |
| 仓库 E6 研究 Actor | 4,324 个网络参数加 8 个物理参数；85 维输入；有限任务和风险代理 | 已有六模块、Bellman、保护及原生正逆写研究，不等于 Laya 市场结果 |
| HCSN 解析单元及有限 NDU 桥 | 有限 renewal 过程、解析系数、U/Z/反馈求解及五参数分配研究 | 已有可执行有限桥接；当前 Laya resident forward 尚未因此变成 HCSN–NDU 网络 |

实际 Laya adapter 共 2,379 个 F32 存储词：scorer.1 的 A 为 2×768、B 为 4×2；scorer.3 的 A 为 1×768、B 为 1×1；ACT 的 A 为 1×64、B 为 2×1。对应有效可编辑坐标为 3,968。七个 PRICE 候选共享同一条 768 维读出，不是七个独立分类头。

PRICE 训练目标是未来 300 秒 midprice 的七分类交叉熵。ACT 表示 ACT/ESCALATE，其数值输入包含 PRICE 的最大概率、概率间距和熵。因此 PRICE 最后读出改变后，旧 ACT 输入缓存失效；`.detach()` 只改变导数传播。

现场采样时梯度 worker 为 0，训练/评价守护进程存活，累计完成作业为 114。已有记录显示每个作业从固定 parent 开始并重置优化器，连续继承限于作业内四个 epoch；不能把完成作业计数解释为一条持续累积的训练轨迹。完整现场身份与限制见 [Checkpoint 报告](checkpoint_ablation/CHECKPOINT_REPORT_ZH.md)。

[23:32只读观察](final_pocket4_status/)窗口为纽约时间2026-12-29 23:32:10–23:32:16。调度器仍为RUNNING0、ADMITTED0、COMPLETED114、FAILED2，报告因可用内存不足8GiB与内存压力处于HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE；评价worker为0、promotion为false。当前child完整SHA及manifest均与本轮固定对象相同。两份状态非原子读取，旧NO_FORWARD_TRIAL不是此次新质量拒绝。

随后[再次只读刷新](pocket4_status_refresh_20261230/)至纽约12月30日00:57:22–01:00:14，训练/评价计数与两件checkpoint身份仍相同。当前collector段233条FAILURE、0条QUOTE，尾部5条均连接失败；readiness报告最新源报价仍为11月3日23:59:12.990、24个输入均不可用。保留两次分页版本冲突，另一个128MiB/30秒标准库进程通过单descriptor取得一致状态；它不是科学实验，也没有请求行情或操作服务。两个不同时间快照保持独立。

历史 parent adapter SHA-256：`52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73`。

实际 child adapter SHA-256：`94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`。

基座文件约 643.8 MB；原116臂诊断在 pocket4 读取固定工件、有限激活与头层，不为每个候选重跑完整编码器。后续单独声明的完整CPU矩阵在AI MAX执行6次encoder，见下节，其输入和调用数独立保存。原基座、adapter、特征及候选 manifest 的完整摘要在 [实际运行回执](checkpoint_ablation/RESULT.public.json) 中。

独立补充的 [身份绑定审计](checkpoint_ablation/BINDING_AUDIT.public.json) 完成 458 项检查：父子 scorer.1/scorer.3 的 A/B 与捕获字节一致，固定层范数通过，32 个标签与原始训练集重建及 forward receipts 一致。它没有重新执行 tokenizer 或完整候选网络，也没有把身份一致扩展为标签语义或新收益证明。第一次审计脚本遇到 manifest 字段 KeyError 的原失败版本与回执保留。

随后独立冻结的 [tokenizer 与选项复演](tokenizer_binding/) 实际运行原 tokenizer 构造路径及固定源码的纯序列函数。32/32 当前固定输入的 row/price_input/标签一致，七个选项、指令与状态没有截断；标记均为 `[49,60,76,91,106,121,137]`，序列长度381–846。原 `dataset.encode_rows` 整体函数和张量整理没有执行，历史 GPU token/marker 张量也未被持久化，因此没有历史 token 逐字节一致性结论。当前序列未发现所检查的顺序、标记或截断错误，但不能据此定位第0类偏置的唯一成因。

tokenizer v1 在逐行检查前因依赖间接导入 Torch 而触发审计程序的范围门，原失败源/协议/回执保留。v2 只放行该依赖导入，保持原样本、科学检查、无模型执行及1GiB资源边界，真实完成wall6.41875秒。cgroup峰值恰为1GiB，`memory.events max=1481`、OOM为0；这表明达到硬上限，不能解释成资源充足或可运行完整encoder。

项目研究基线读取自 `036e737ce7c5ba3c811ff5eaef6444c1569acd3a`。此前 [六模块状态](../wsp_continuation_20261226_29b5/SIX_MODULE_STATUS_20261227_ZH.md) 和 [谱系依赖审计](../wsp_continuation_20261226_29b5/laya_lineage_dependency/FINDINGS_ZH.md) 已经指出部分相关边界，本次将其落实到实际候选对照与新准入程序。最新 [HCSN 总报告](../hcsn_rollover_theta_20261229/FINAL_REPORT_ZH.md) 已包含有限非线性 NDU 与实际 affine HCSN 桥，不能再概括为完全没有接通。

### 实际因子的精确放大量

[一次原因子诊断](factor_amplification_diagnostic/README_ZH.md)仅重读固定parent/child两个小adapter及原job/manifest，精确处理4,692个F32标量、7,808个BA输出和13,952次乘法。parent/child W1的κF²=||A||F²||B||F²/||BA||F²分别约1.94929699、1.49807940；两个head与child ACT均精确为1，parent ACT adapter缺失。五组BA均非零，未出现非零因子精确相消为零。rank1比值1是恒等式，不能用来证明native数值安全；此BA也不替代child−parent或RNE有效预算。

唯一pocket4作业durable exit0，wall0.00696秒、peak22,773,760 B/512MiB、0OOM，四个原输入前后SHA不变。base/旧32行/模型/训练/候选/重平衡均0。公开原有理数、冻结源/协议、完整耐久执行投影及根/peer窄审均已封包，私有因子和原生命周期不入Git。

## 2. 92 臂真实 checkpoint 对照

数据为实际捕获的 32×7×768 个 F32 隐藏输入。32 行均曾参与训练、校准或编辑选择；按前 16 行拟合、后 16 行重放仍然是已见历史诊断。优化 seed 只改变 minibatch 路径，不增加市场样本数。

设计为 2 个数据面板 × 2 种保护条件 × 23 臂。每格包括直接球约束解、平方目标的 Adam/normalized SGD 各 5 seed、CE 的 Adam/normalized SGD 各 5 seed、同范数随机对照和不编辑。梯度方法每臂固定 512 步，每步最多 8 行。另保留 10 个温度、先验、uniform 和 sign-flip 诊断，它们不属于预算内权重臂。

同格的模型、特征、标签、初始化、参数支持及约束相同。直接法优化 centered-logit 平方误差；CE 训练单独比较。实验没有匹配求解时间，也没有把这几种预设优化器称为最强全模型训练基线。

全 32 行、无保护格的结果如下。CE 与 Brier 越低越好，均为未经生产 calibration 的 raw softmax 分数：

| 方法 | CE | Brier | 命中 | 求候选时间 |
| --- | ---: | ---: | ---: | ---: |
| 当前 child，不编辑 | 2.350429449 | 0.982979086 | 1/32 | — |
| 直接球约束平方解 | 2.349602328 | 0.982726988 | 1/32 | 55.48 ms |
| normalized SGD，平方，5 seed 均值 | 2.349602370 | 0.982727022 | 1/32 | 26.36 ms |
| Adam，平方，5 seed 均值 | 2.350220141 | 0.982915994 | 1/32 | 33.21 ms |
| normalized SGD，CE，5 seed 均值 | 2.349602276 | 0.982726852 | 1/32 | 31.45 ms |
| Adam，CE，5 seed 均值 | 2.350213659 | 0.982914003 | 1/32 | 33.27 ms |

四格中 normalized SGD 与直接解的平方目标写回值最大差仅约 6.66×10⁻⁸。直接法在上述一格更慢、另外三格更快，当前数据不能支持统一的速度优势。总实验 wall 5.8501 秒、CPU 5.4397 秒，GPU 调用和候选完整模型前向均为 0。基线 NumPy F32 与捕获的 native logits 最大差 4.77×10⁻⁷，32/32 argmax 一致，但没有宣称 logits 逐字相等。

保护格保留最早 4 个拟合输入的 centered logits，数值秩为 24。768 维中仍有很大的可用子空间，但直接法 CE 改善从约 8.27×10⁻⁴ 降至 1.37×10⁻⁶：可用维数多，不代表有用修正方向还在。所有 protected 候选的最大 centered-logit 漂移约 3.75×10⁻⁷，是有限精度近似保留。

这四个保护行也都属于当前预测错误的行。因此它们构成保留与修正冲突的控制实验，不能被当成四份已经证明正确的背景能力。真正的能力保持评价仍需要独立定义的正确背景任务。

概率诊断中，温度 2/10 的 CE 分别约 2.094706/1.966934，Brier 约 0.901994/0.863206，命中仍为 1/32。平滑 TRAIN 先验 CE 约 1.667926、Brier 约 0.793593、命中 9/32。它使用了已见标签，且不是同参数预算候选；其意义是识别应检查的校准/分布因素，不能作为新市场提升。uniform 的确定性 argmax 取索引 0，而该组标签恰无 class 0，因此其命中数不能当作均匀随机分类的期望命中率。

全部候选结果、失败限制和不利对照均保留，见 [原始结果](checkpoint_ablation/RESULT.public.json)、[协议](checkpoint_ablation/PROTOCOL.public.json)、[汇总](checkpoint_ablation/SUMMARY.public.json) 和 [独立审查](CHECKPOINT_COMPARISON_REVIEW.md)。私有激活与 checkpoint 没有复制到公开仓库。

## 3. 可达性与完整 parent 球

预算的真实含义是每层相对历史 parent 的 0.005、全局相对 0.0025。当前 child 已用约 93.77% 的 PRICE 头层半径；全局约束尚较宽松。本轮原 92 臂使用 child 周围的保守内接球，没有把 parent 重新定义为 child 来扩大预算。

对当前预测类别 j、真实类别 y、固定候选特征差 d=h_j−h_y，若

\[
d^T w_{parent}>R\|d\|_2,
\]

则整个历史 parent 球中的任何共享读出仍使 j 胜过 y。31 个错误行全部满足该排除条件，最小比值为 44.0613007。这只约束固定 h3、共享线性头及实数模型；改变 scorer.1、encoder、输入或允许的编辑族后必须重算，原生舍入的全域界也未由此建立。

为了完整解决优化域差异，新增 [完整父球推导](FULL_PARENT_BALL_DERIVATION_ZH.md)。令 e=w_child−w_parent、P 为允许编辑子空间的正交投影，完整约束可精确写为

\[
\delta=-Pe+u,\quad Pu=u,\quad
\|u\|\le\sqrt{R^2-\|(I-P)e\|^2}.
\]

目标右端也必须平移；同 child 初始化是 u₀=Pe。文稿给出 SVD/KKT 解、欧式投影、不可行与退化边界，并把未收缩连续参考、预先声明的数值余量和实际 F32 候选分开。完整父球中的分类排除界继续有效。

### 完整可行域的 24 臂补充结果

补充实验固定全部 32 条已见记录，保护开/关各 12 臂：直接解 1、平方目标 normalized SGD 5 seed、CE normalized SGD 5 seed、不编辑 1。所有梯度臂从实际 child 开始，使用同一仿射球投影。未收缩连续参考单列；实际候选统一使用预先声明的 10⁻⁶ 相对半径余量，并重新检查真实写回后的原父球。保护门预先设为 centered-logit 最大绝对漂移 2×10⁻⁶。

| 完整父球中的方法，无保护格 | raw CE | Brier | 命中 | 求候选时间 |
| --- | ---: | ---: | ---: | ---: |
| 不编辑 | 2.350429449 | 0.982979086 | 1/32 | — |
| 带统一数值余量的直接解 | 2.339325530 | 0.979593985 | 1/32 | 46.16 ms |
| normalized SGD，平方，5 seed 均值 | 2.339326023 | 0.979594479 | 1/32 | 28.92 ms |
| normalized SGD，CE，5 seed 均值 | 2.339324614 | 0.979591771 | 1/32 | 31.88 ms |

24/24 通过实际范数、有限值及适用的保护门，0 拒绝；保护格最大漂移约 3.75×10⁻⁷。总 wall 4.94 秒、CPU 4.69 秒，GPU 和候选完整编码器前向均为 0。直接法未收缩连续参考 MSE=0.5886812893，统一余量下的 F64 提案为 0.5886813091，实际 F32 写回为 0.5886813108，三者分别保存。

原内接球确实低估了完整父球可获得的概率分数改善；扩大求解域后，平方梯度仍几乎追平直接解，命中仍然不变。真实头层研究现有 92+24=116 个预算内实验臂，不是 116 份独立数据。完整 [协议](checkpoint_ablation/full_parent_ball/PROTOCOL.public.json)、[结果](checkpoint_ablation/full_parent_ball/RESULT.public.json) 和 [汇总](checkpoint_ablation/full_parent_ball/SUMMARY.public.json) 保留在单独目录，原 92 臂未被覆盖。

### 表示层与读出层联合的可达性扩展

既有 capture 还包含 32×7×768 的 scorer.1 输入及完整 scorer 权重。新增实验重新计算 scorer.1→GELU→scorer.3 的全部 PRICE 下游；child/parent 的 h3 最大绝对差均为 4.0054×10⁻⁵，logit 最大差分别为 1.9073×10⁻⁶ 和 2.3842×10⁻⁶，双方 32/32 argmax 与原捕获一致，均通过运行前冻结的误差门。GELU 使用 F64 `erf` 后转 F32；这不是原生位级复现。

设 `S` 为四个允许修改的隐藏行，`R1,R3` 是原父模型预算给出的两层半径上界。GELU 全局 Lipschitz 常数取 1.13，对竞争类 j 和真类 y，可用

\[
|\Delta m_{jy}|\le
R_3\|h_{p,j}-h_{p,y}\|+
(\|w_{p,S}\|+R_3)\,1.13R_1(\|x_j\|+\|x_y\|).
\]

两个半径分别形成真实联合可行域的外包络，未声称可同时用满。更细的成对输入界还利用 `|GELU''|≤0.8`，在运行前写入协议。

| 允许变化 | 被实数界排除的错行 | 最小间隔/上界 |
|---|---:|---:|
| 固定当前 h3，仅头层 | 31/31 | 44.0613 |
| 四个 scorer.1 行，头固定 child | 31/31 | 273.9682 |
| 四行与头联合，粗三角界 | 31/31 | 5.5558 |
| 四行与头联合，成对输入细化界 | 31/31 | 36.3171 |

即使粗界也留下至少 0.122427 的实数分类间隔；细化界至少 0.145464。运行 wall 0.304 秒、CPU 0.276 秒，没有 encoder/GPU 调用或参数写入。原协议只在界未排除错误行时启动新的非线性对照，因此没有继续为这组分类修复目标增加训练。

具体结构原因也可定位：当前允许改动的是 W1 的第 0–3 行，对应 parent 读出权重的范数为 0.0059903，而完整读出范数为 0.4164376；前者约占后者的 1.438%，平方范数占比约 0.02069%。这组隐藏坐标与最终打分的耦合较弱。它与原全局预算共同进入上述排除界；挑选其他行是否更有效，需要重新建立相应的保护、预算和真实前向评价。

这里的数学命题针对实际存储有效权重所定义的实数合并算子，数值计算使用 F64；没有提供向外舍入证明或任意 LoRA 因子化下的原生 FP32 全域误差界。它不能证明整个 encoder 或另一参数族无效，也没有新增未见数据。原始 [结果](checkpoint_ablation/representation_reachability/RESULT.public.json) 与 [独立审查](checkpoint_ablation/representation_reachability/INDEPENDENT_REVIEW_ZH.md) 分开保存。

### 按parent读出耦合改选四行的只读界

另在运行前固定选择规则：只按完整历史parent有效head的绝对值取四个最大行，同值按行号，不使用标签、激活或新界的结果。实际得 `[454,467,298,456]`，对应head范数0.1516813。新族在这四行之外完整冻结当前child差分（含旧0..3行），仍扣除旧差分和固定ACT的费用，未重定义parent；变量半径为R1=0.04860812、R3=0.002082188。

三角界排除25/31，六行只表示未被粗界排除；有限扰动配对抵消界进一步排除 **31/31**，最小间隔/上界比8.20052，最小剩余间隔0.135935。该界保留GELU有限扰动与head交叉项，不是仅线性化近似。此新有效算子族的rank限制被放宽、耦合预算被外包络，结论不等于已实现或批准新的RowLoRA profile。

实际wall0.510秒，cgroup峰值105,652,224 B / 512MiB，无OOM；候选/拟合/encoder/ACT/GPU/新观察均为0。更强耦合的四行仍未在原预算内突破该实数模型的排除，说明旧四行耦合弱不是当前失败的唯一解释。详见 [原推导、源码与结果](top4_support_reachability/) 及 [独立审查](top4_support_reachability/INDEPENDENT_REVIEW_ZH.md)。

### 全层放宽与固定选项均值

预先固定允许第一层全部768行变化、继续保留原parent和原预算，ACT固定child并计费。全层v1的R1=0.04898182、R3=0.002082188，三角界与配对界均排除14/31，仍有17行未被该界排除。配对界最小间隔/上界比0.695548、最小剩余间隔−0.348311。它只说明当前充分界不能解决其余17行，尚无可行编辑或可修复证明；不得沿用原四行/top4的31/31结论。详见 [全层v1原始结果与独立审查](full_layer_reachability/)。

单独冻结的 [weighted v2](weighted_full_layer_v2/) 保持全部输入、支持及预算。固定parent head项改为按 `||w⊙(a_j−a_y)||₂` 控制，变量head交叉项仍使用原不加权界；完整上界为 `R1*Cw+R3*||h_j−h_y||+R1*R3*Cu`。实际逐行重现v1的margin与上界，最大差均0；新界不大于旧界并排除31/31，最小比1.863912、最小剩余间隔0.075233。这不是梯度线性化，包含有限扰动交叉项。wall0.303秒、cgroup峰107,085,824 B / 512MiB，无OOM，无候选/拟合/模型前向。结论仍限定固定h1的F64实数模型求值，未证明全部native F32舍入，也不能移用到不同encoder输出。

独立 [固定选项均值与行间变化诊断](option_state_anova/) 对每行七候选先中心化，再按32行分解经验均值与残差。child h3的固定均值能量占68.3662%，logits占67.6762%；均值argmax为类别0，20/32个原预测与它一致。parent及固定child特征换parent head的控制保留相同预测计数。经验均值包含平均状态、文本、位置和交互，没有识别纯文本因果或证明encoder失效。

固定6×768 Helmert对比SVD的六个奇异值全部保留、条件数1745.7400。完全消除当前child h3经验均值对比所需的最小parent-head距离为0.1015233821，达到原head半径的48.7580倍；固定W1/ACT后的global相对距离下界0.00518927，也超过原0.0025门。只计算距离与残差，没有构造或评分投影head；它不是最小分类翻转成本。wall0.0292秒、cgroup峰54,214,656 B，0模型/encoder/ACT前向、拟合或新观察。原始历史数据暴露不变。

### 真实 Torch CPU 算子、预算与恢复复核

随后冻结六个配置：原 parent、child，以及原 24 臂中的直接解和 normalized-SGD 平方目标 seed 0，各自保护开/关。使用部署源码中的实际 `RowLoRALinear` 双分支运算、Torch exact GELU 和 marker mask，在原缓存的 LayerNorm 输出后逐行执行 PRICE 路径，没有重新拟合或按结果选择 seed。

六个配置都通过声明的缓存验证门，四个候选都通过原 parent 的层/全局预算及逆恢复检查。两条基线的 h3 最大误差为 2.670288×10⁻⁵，logit 最大误差为 7.390976×10⁻⁶，各自 32/32 argmax 与原 capture 相同；有保护候选最大中心化 logit 漂移为 3.065382×10⁻⁷。四次恢复都回到原 child adapter 身份和 CPU logits 摘要。

实际 CPU 下，无保护直接解 CE 为 2.339325303、Brier 为 0.979593782；相同支持和预算的 NSGD 平方 seed 0 为 2.339326302、0.979594798。六配置仍均为 **1/32 命中**。这补上了实际 Torch 算子验证，没有使概率微小改善变成分类修复。

实际执行为 320 次缓存后 PRICE 行前向（包含四次恢复），另 192 次 head-only 对照；cgroup 峰值 867,074,048 B，低于 1 GiB，OOM 为 0，未初始化 GPU。它没有重跑 encoder、LayerNorm、ACT、完整模型或新行情。完整结果、声明协议、原源码和独立审查见 [Torch CPU 验证](native_cached_price/NATIVE_CACHED_PRICE_ZH.md)。

### 一次无约束容量诊断：有历史插值方向，但候选拒绝

在同一个固定 h3、相同 one-hot-centered 数值目标和相同 A3/B3 支持上，另冻结一次 SVD 最小 L2 有效改变量诊断。224×768 的中心化设计矩阵保留数值秩为 192，恰好达到 32×(7−1) 的结构上限；不能将 192<224 本身叫作表示缺陷。保留谱条件数为 4.762588×10⁷。

F64 目标最大误差为 3.1033×10⁻¹⁰。隔离写回 F32 后，在原 capture h3 上的实际 Torch head-only 重放为 32/32，CE 为 1.164115372；但 F32 中心化输出误差为 0.02657645，超过预声明 10⁻³ 数值门。实际头层位移为原预算上限的 **192,056,075 倍**，全局为 **8,160,967 倍**，候选明确 `REJECTED_ORIGINAL_PARENT_BUDGET`，未晋级。

这个代价只属于“拟合指定中心化 logit 数值”的最小有效改变量；它不是所有分类翻转所需的最低代价。32/32 只来自旧 h3 的 head-only 路径，没有为巨幅读出重算 h1→GELU→h3；之前小候选的缓存 PRICE 资格不能移用。结果将历史插值容量、数值稳定性和原预算可达性三个问题分开，不能推导泛化或收益改善。原字节和 CPU baseline 恢复通过，SVD 一次约 0.019 秒、总 wall 约 1.907 秒，没有优化器步骤、GPU、新观察或生产写入。详见 [容量诊断与独立审查](linear_capacity_diagnostic/LINEAR_CAPACITY_ZH.md)。

### 完整原模型的encoder、PRICE与ACT

[固定完整CPU回放](full_forward_cpu_v2/) 已完成：使用原32行中的0/15/31，原顺序及预先固定的循环顺序各一次；所有七个完整option token spans、指令/状态及原输入摘要先行验证。实际6次未修改原child完整forward，复用各自同次上游执行其他五配置，共6encoder、30下游、36PRICE、36ACT。所有候选/样本/seed在执行前固定，未增加拟合或独立观察。

六配置在两个顺序分别均0/3。child原/循环CE为2.943302246/3.272840012，无保护直接解2.919448832/3.240706055，无保护normalized-SGD seed0为2.919447460/3.240709553。原语义预测[0,5,0]变为[2,2,0]，标签[3,3,1]；2/3语义argmax变化，三个位置argmax均变化。这是在具体输入上观察到顺序敏感性，并非纯位置或文本成因的识别。

四个A3编辑在六输入上的24次比较均改变PRICE→ACT四标量输入向量（至少一个分量）；四分量分别发生24、22、22、0次位变化，k/255保持不变。其中8次ACT logits字节改变、最大差0.000244140625；36次ACT选择均为0。两logit差约2566.73–2681.19，FP64 softmax数值均[1,0]。没有同源ACT真值，此处观察的是模型输出饱和与依赖，不能推断最终下单、ACT正确率或NDU改善。

唯一此次包含的原保护锚为index0原顺序；两保护候选漂移3.0654e−7和1.7030e−7，均通过2e−6门。其他非锚或新顺序不属于原保护域。六配置当前CPU原parent预算通过，共享冻结参数摘要不变，原child因子恢复；原顺序六个历史parent/child argmax一致。历史h1/h3/logit最大差分别约9.060e−6/4.578e−5/1.222e−5，未声明GPU逐位重现，旧h1可达性界不直接转移到新上游。

结果SHA `ec60840822dc3e0e762f645cb7ea01419332dd1148bc0cb5b86576511c8678bf`。wall17.1933秒、CPU15.2101秒，cgroup峰值2,734,645,248 B / 8GiB，OOM和max事件均0。132个新激活数组保留在私有任务输出；公开结果与两份独立源码/结果审查不含私有张量。完整交易策略、新市场标签及收益评价仍需另行完成。

## 4. 最新文献与实际复现

截至本次检索，近期 WSP 结果主要是作者博文与预印本。它们支持有结构的局部修复和程序化权重构造，但适用对象、数据访问、优化方式和评价条件不同。

| 来源 | 对本项目最有用的结论 |
| --- | --- |
| [Sparks of WSP，11 月 2 日](https://rikiyat.github.io/blog/weight-space-programming/) | 少量定向编辑可以修复特定模型的循环行为；没有同类缺陷的模型未获得可靠同幅提升 |
| [WeightCode，11 月 26 日 v2](https://arxiv.org/html/2611.25476v2) | 应保存“重新测量并构造修改”的编辑程序，而不只复制数值 delta；主协议排除了标签目标求解器等操作 |
| [WSP Standard Library，12 月 14 日](https://arxiv.org/html/2612.22773v1) | 把检查、线性编辑、保护与验证封装为可调用原语，可以减少工具执行错误 |
| [R³，12 月 22 日 v2](https://arxiv.org/html/2612.35479v2) | 求解器、编辑器、编辑器改进器可分层实验；选择面板和新随机种子的提升差异显著 |
| [Looped WSP，12 月 24 日](https://arxiv.org/html/2612.41432v1) | 已知算法的一步可直接编码为共享 block；适合可规格化的递推 |
| [独立复现，11 月 16 日](https://arxiv.org/abs/2611.21449) | 算法编译、输入布局识别与任意深层电路理解需要区分 |

本次实际运行了固定官方源码的 56 个原语案例。真零空间条件下，独立背景上的最大漂移不超过 3.88×10⁻⁷；满秩背景采用默认 `null_frac=.35` 时，平均背景输出范数漂移约 5.3210。小特征值方向不是严格零空间，verifier 应检查原矩阵上的真实残差。rank-1 SwiGLU 编辑也呈现目标方向作用和干净样本漂移，不能仅凭低秩或小范数认定保留能力。详见 [文献与原语结果](wsp_literature/literature.md)。

另对官方 LoopedWSP 权重进行了实际回放：9 个新生成迷宫全部通过，1–10 盘 Hanoi 全部通过，独立验证 2,036 步合法最优移动。共享 block 清零后迷宫为 1/9（相邻起终点的平凡例）、Hanoi 为 0/10。此处运行作者权重，没有重新调用外部 GPT 生成权重，也不是原论文完整 benchmark 或交易任务。原 checker 的数据类型问题与输出预算修正均留有记录，见 [LoopedWSP 复现](loopedwsp_reproduction/README.md)。

AlphaEdit 的最终更新有代数结构，但 [官方目标构造代码](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py) 使用 Adam 和 `loss.backward()`，完整方法不能标作纯无梯度。本文的带标签解析拟合也不冒称 WeightCode 的主协议复现。

三组公开入口随后在 HeptaRuntime 分配的 Colab CPU 上实际复验并收回：32 个准入控制、56 个原语案例、38 个 LoopedWSP 案例均完成，三段程序退出码均为 0，源码未变。Python 3.13.18 / NumPy 2.4.6 环境中的总 wall 为 25.4057 秒；公开复验未传输实际交易 checkpoint 或行情数据。原请求已达到 COLLECTED，所拥有的运行资源已释放。原始回执与逐值比较在 [云端目录](cloud_cpu/)。

针对真实Laya完整前向，另完成 [云合同与readiness只读预检](laya_cloud_feasibility/FEASIBILITY_ZH.md)：固定公开base和tokenizer的LFS SHA及大小与pocket4相符，无须把它们当成私有大文件上传。现有Colab账户ready，但通用私有CPU600仍受4MiB工作文件限制；特定owned-encoder配方不能替换为Laya。普通Kaggle已有“公开下载＋小private manifest”的合同组合，但本次3/3配置账户均返回HTTP_ERROR，不能据此断言具体鉴权原因。此项未分配云资源、未传输权重/私有样本、未执行encoder；三条固定样本的设计已冻结，完整runner与可用执行环境另行核对。

## 5. 六个模块的修复对象

| 模块 | 当前证据与下一项具体接口 |
| --- | --- |
| 状态表示 | 已给出固定真实头的可达性排除；应比较完整上游状态/候选语义与因果成对输入，不能从读出失败直接断言整个 encoder 不可用 |
| First-Passage/Reset | 同期限首达上侧、首达下侧与存活构成三分区；本次补 Runtime 数值约束。事件时间、reset 坐标及状态传递仍须由真实轨迹检查 |
| Call/Put | 区分 endpoint、first-hit 与可重叠 ever-hit；Laya ACT 不能当买卖双通道。共享参数修改需要联合检查两侧及存活 |
| Belief | 校准分数、后验状态与停止策略是不同对象；温度改善不修复错误观测模型。旧研究的终止/继续翻转反例应保留 |
| Continuation Q | 固定特征闭式拟合可减少求解成本，但小 Bellman/MSE 残差不自动保持 argmax、访问分布或风险；需要真实优势与成本接口 |
| NDU | 最新有限 HCSN–NDU 桥已有实际执行；一般随机递归目标、当前 resident 策略与真实净收益仍需共同接线和评价 |

GPT/Agent 应把函数、依赖、事件和干预作为定位对象。LoRA 因子重参数化、单元置换等对称性说明任意权重坐标没有唯一自然语言语义。解析结构的价值是提供可检查的编辑族和不变量，而不是免除状态、数据与完整行为验证。

## 6. HIA / Runtime 实际增量

Runtime 新增 `FirstPassageMass`：三列必须不同、概率有限且在 [0,1]，并检查 upper-first + lower-first + survival≈1。调用方仍须绑定同一时域与三事件语义；数值内核本身不能认证列名含义。数值容差仅用于总质量，不放宽单个概率域，也不自动截断或归一化。

Rust 正式 guard 对不守恒候选走已有逆工件路径，检查原始全文件摘要与预测。新 helper 纳入 journal 的源码身份；旧版本未完成事务必须按旧身份恢复，不能由新版本请求冒充完成。

真实 HIA 核经直接后端编成 22,288 字节 x86-64 ELF。60,250 个边界/随机案例与实际 Rust 1.95 helper、Python F64 参考全部一致；5 项 Rust helper 测试通过。它使用已有整数实现的 binary64 运算，没有借 C/Rust 数值函数替代 HIA 运算。这个组件结果不等于全输入精化证明，也不等于完整公开 MCP 权重路由已原生化。

当前 Runtime 源码已有 REA 模型快照、worker 干预、ridge/trust-region、有限 Bellman、工件编辑、约束评价与持久恢复；本会话实际暴露的工具是其中一部分。ridge 最大 64 个特征、Neuron 仿射编译器最大宽度 256，而实际 Laya 宽度为 768。这需要完整绑定的降维编辑子空间或更大求解器的资格，不能只改维度常量。

针对原24臂已冻结的无保护直接候选，进一步准备了真实 `model.scorer.3.A` 的768项精确字节替换；部署中的目录暂存和 `h_weight_artifact_patch` 实际返回 Linux 平台前置拒绝。源文件未暂存，原生候选/恢复数量为0，操作后原child及原冻结候选完整SHA均未变。该 [真实平台拒绝包](native_checkpoint_artifact_chain/) 保留原回执，没有将先前Python恢复冒称原生恢复，也没有把未执行的旧字节负控标记通过。符合现有合同的Linux执行入口另行检查。

随后通过只读检查定位到x230已有Linux release及其原隔离stdio配置，并在保持binary/config/workspace/state合同不变的条件下完成 [真实原生工件链](native_linux_checkpoint_artifact_chain/README_ZH.md)。768元素patch生成9,988 B文件，全SHA精确等于原冻结候选；使用真实artifact ID调用restore，全部字节与原child相同。一次预声明旧字节错误准确触发 `tensor element 0 does not match its exact expected bytes`，源与工件目录不变。内部wall约0.9065秒，正常EOF/exit0，后续7次独立完整SHA核对通过。

该成功关闭同checkpoint的Rust原生文件编辑/恢复缺口，原Mac拒绝包保持冻结。实际完整binary源为`2d6af0fc`，其artifact/tensor组件与新`0d1ca654`相同；没有继承新版本CI或FirstPassageMass资格，也没有新增模型质量评估、生产激活或HIA全栈资格。完整 [独立审查](NATIVE_ARTIFACT_CHAIN_INDEPENDENT_REVIEW_ZH.md) 区分了这些范围。

随后在单独冻结的[条件恢复v2](conditional_native_restore_replay_v2/README_ZH.md)中，一次真实native patch产生同一候选，15次HIA调用从旧CPU三行输出得到0/3→0/3和status0，外层程序据此将本次真实patch ID送入native restore，全部9,988字节恢复。43条事件、22项前后身份、实际RPC、原H file_info和15条ABI参数/返回经独立只读核对。该次执行wall0.69575秒、峰值51,920,896 B、0 OOM，正常EOF退出。

[v1原失败](conditional_native_restore_replay/)与[旧parser限额诊断](conditional_parser_limit_audit/)保留不变；[当前继承限额快照](conditional_inherited_limits_snapshot/)是另一个只读作业。v2仅使自身FSIZE soft16/hard64MiB与旧parser合同兼容，原binary/config/policy不变。旧公开执行投影曾移除私有launch_nonce，原SHA与新投影的对应关系在[版本说明](CONDITIONAL_EXECUTION_PROJECTION_HISTORY.json)中保存，未改写科学结果或旧输入绑定。

条件链组合为Python控制、HIA质量数值核和Rust工件操作，复用已知历史TRAIN输出，新增模型/拟合/行情为0。Rust receipt仍为behavior_evaluated=false、production_eligible=false；没有切换active pointer、注册正式MCP PRICE图评价或取得生产crash recovery资格。它补齐受控历史条件接线，不改变真实模型质量与完整原生WSP边界。

进一步的[正式接入审查](native_price_gate_integration_gap/README_ZH.md)将缺口定位到固定图定义、受控输出来源、HIA正式profile以及新语义journal四处。现有线性前向支持4096维；实际A3的768维合格，但其单输出因子不等于完整PRICE。既有多输出ActionValue已有列argmax，也不能与跨候选行分组混同。只读[新进程恢复合同](fresh_process_recovery_contract_readonly/README_ZH.md)确认原生artifact持久ID的源码路径，同时明确v2 harness没有resume入口、RPC回应与效果鉴定不同、文件fsync不单独建立断电持久性。两份审查未运行新增模型、工件或故障实验。

Runtime 工作分支为 [`codex/wsp-first-passage-20261229-c072`](https://github.com/TrillionniumFoundation/hepta-runtime/tree/codex/wsp-first-passage-20261229-c072)。原提交 `e8ca503341bbd4224ba6e02b748084c570d1fad9` 的 GitHub CI 实际执行 all-features nextest：**3,019 运行、3,019 通过、46 跳过**，其中包含全部 5 项 First-Passage helper、13 项 guard 和 11 项 journal 测试。随后原 REA 映射检查发现源码记录过期，完整 job 因而失败，no-default nextest 与后续发布门未执行。此前 sparse 输入缺失和 4 GiB OOM 的尝试记录也保留。

提交 `0d1ca654727a3f1cd9c2ae6bd33239bc0bd22dd3` 使用仓库原生成流程仅刷新 ledger 的两个源码记录和总摘要，共五行变化。原环境、探针、检查器、资格范围都未改变；原 229 项 open / 0 项 qualified 仍保持，严格 parity 门仍返回未闭合。轻量复核 29 项 ledger、9 项 capture 测试以及映射检查通过。该新源的完整 CI [run 52666158966](https://github.com/TrillionniumFoundation/hepta-runtime/actions/runs/52666158966) attempt 2 已独立终态success：all-features 3,019 passed/46 skipped、no-default 2,974 passed/34 skipped，两个配置0 failed，30个steps全部success。原1,501,734 B日志、两种feature下29项guard子集、release实际行为门与原失败回执均保留于[本源完整CI证据](github_ci_0d1_attempt2_terminal_public/README_ZH.md)，[根复核](RUNTIME_CI_TERMINAL_ROOT_REVIEW_ZH.md)核对压缩字节及实际汇总。新main的cloud router已并发变化；PR762的合入检查单独跟踪，0d1成功不自动授予合并树。能力矩阵见固定提交中的 `docs/weight-runtime/WSP_CAPABILITY_AUDIT_20261229.md`。

已使用profile的[数值能力审查](selected_hia_numeric_profile_readonly/README_ZH.md)确认：实际direct-linux-x86_64 v1没有f32/f64乘加或转换，已执行PRICE组件以整数运算处理FP32位型。固定h3的完整RowLoRA仍须base/A/B/scale/bias及明确的软件IEEE或新浮点后端合同。该只读核对没有新编译或模型执行。另保存[有限双通道零乘积反例的数学设计](rowlora_rank2_zero_product_control/MATHEMATICS_ZH.md)：在中间物化F32的指定路径，实数BA=0仍可能得到非零nested输出。旧rank1舍入例已经说明有效预算不保证native零误差，新例仅隔离不同机制，当前没有运行额外框架控制。

### 七候选质量的 HIA 分组 argmax 数值核

新增 [分组 argmax 组件与原始日志](price_argmax_native/README_ZH.md)，直接后端生成30,608 B x86-64 ELF，五个u64入口。它按有限F32位模式计算首个最大值、正确数和严格改善判定；支持2–16个连续有效候选、1–64行，拒绝NaN/Inf、非法阶段、越界计数与非规范padding。

冻结后一次资格执行exit0：2,210个单行用例、48个组比较和阶段/格式控制，共9,489次真实外部ABI调用，独立逐日志重算全部匹配。wall1.88535秒、CPU1.73810秒、RSS26,336KiB，单CPU。实际结果SHA为`d2f20276e53d2ea10a54a17c618d4dd516954a6f66a11ede3940249741ce93fe`，ELF为`33729b7830501b2ca66a438543a2224ef48aa9328d481c47bd8e67ba047673bb`。

原完整CPU的child/direct三行输出只作已知结果重放：15次原生调用返回`0000000703000000`，即0/3→0/3，低8位status为0，正确拒绝。必须检查`status == 1`，不能用整个非零word的真值。新增模型/拟合/行情观察均为0。合法伪历史计数能通过的预声明控制也原样保留，说明状态tag不认证模型、标签或执行来源。本组件没有正式MCP质量路由、可信执行回执、稀疏mask或自动artifact恢复资格。

### HCSN 正收缩余量的第二个 HIA 数值核

新增 [加权列余量 HIA 组件](hcsn_margin_native/PACKAGE_SCOPE_ZH.md)：在 1–4 个细胞、精确可编码正权重和已证明的全域 hazard 边界下，以 `S=32768` 的定点整数比较逐列验证正阈值。源码直接编成 17,824 B x86-64 ELF；10,439 次差分原生调用全部一致，其中 8,239 个有效例另与原 `Fraction` 门一致，该子集不重复累计。两个非对称行/列负控又执行 12 次原生调用，验证转置方向不能混用。

所有列必须绑定同一模型、域、权重、时间单位和阈值；n>4 拒绝，不能拆块后忽略跨块影响。返回 1 才通过，返回 2 表示无效输入，调用方须使用 `status == 1`。恢复率与 hazard 下界向下取整，影响上界和目标阈值向上取整；范围不合法就拒绝，不做饱和处理。该组件仍需真实参数到 hazard 全域界的映射、公共 MCP 路由以及整笔编辑事务接入；它不证明实际 Laya 候选质量、NDU 或交易收益。

新增 [定点预算推导](hcsn_margin_native/QUANTIZATION_BUDGET_ZH.md) 进一步给出固定权重下转换损耗的准确分解及充分余量。权重比会放大 influence 上取整误差，不能只用维数除以尺度估计。复用原 ELF 的两个定向调用返回 `[0,1]`：原有理输入通过目标 1/2，量化后第一列余量降为 1/32768，因此按指定目标正确拒绝。原组件源和旧 10,439 例未重跑或改写。

### 两细胞特化的最终机器字节验证

另将同一 ready 状态列合同写成无循环的两细胞 HIA 特化：6个u64输入、32个operation、5个block。实际13,728 B ELF完成29次边界调用；其中21个输入分别放入原通用核的两列，共42次真实适配器调用，全部一致。独立checker消费实际object和最终ELF，未重新生成字节充当比较。

固定Z3 4.15.4的五项义务中，caller合同非空为SAT；内存边界、SysV保存/对齐、全输入到达终止模型结果、Core与最终ELF的返回/abort/调用者字节差异四项为UNSAT。结果绑定原始SMT、对象与最终ELF摘要。它是在声明的可信Python Core/x86/ELF模型和caller/loader假设内的全输入结论，不是完整硬件ISA或整个HIA语言证明，也不覆盖原四细胞循环核。详见 [两细胞实际执行、模型验证与独立审查](hcsn_two_cell_proof/README_ZH.md)。

两种列余量HIA核都来自旧的有限ready状态、零对角合同。最新有限记忆PDMP允许自身连续记忆影响 `L_ii>0`，其门包含 `G(gamma)`、记忆衰减率和联合状态度量；当前核不接收这些信息，不能直接将通过结果授予该新模型。

### 必须在质量和之外检查什么

新增 [语义与量化控制](semantic_scope/README_ZH.md) 用实际 HIA 内核的 6 次调用验证边界：单个期限质量和正确，仍允许跨期限 CDF 下降、上下通道价值翻转，以及相同首达边际对应不同 Reset 后价值。最后一个例子在相同三事件概率下产生 3/8 与 1/8 的条件剩余期限价值，说明若下游只看边际，缺少命中时间信息；它没有声称实际 Q 必然遗漏这种信息。

另一个两权重参考控制表明，理想编辑严格位于保护零空间时，F32/F16/BF16 存储转换仍可能产生非零输出漂移。该实验使用 Python 数值参考，没有执行 Runtime 或 GPU 全模型。两组控制共同确定 WSP 接口要求：验证最终字节、目标执行器、事件语义、期限一致性、Reset 传递和全局价值；不能把概率和或理想投影残差当作全部验证。

## 7. 局部编辑如何接到全局风险目标

针对有限期 J=E[X]−λCVaR₁₋α(−X)−κE[N]，固定父策略的最优 CVaR 阈值 η₀，可把目标写成终端效用 Uη 的上确界。若候选提高同一 η₀ 下的真实期望效用，则 J 不下降。在共同初始律和环境律、状态充分、期望可积的有限增广 MDP 中，性能差等于候选轨迹上父策略优势之和。

这给出可执行的充分条件：用可信的优势误差界保留非负优势动作，再对真实访问分布和全部成本评价。它不能仅由旧行上的 Q 拟合分数获得。一般非线性递归 NDU 仍需要其 driver 单调性、状态闭合和比较原理。完整证明、真零空间编辑公式、浮点写回与事件边界见 [数学接口](MATHEMATICS_ZH.md)。

### 既有递归比较与配对风险界

补充只读核对了仓库已有有限DAG递归NDU安全编辑证明、含Z Euler的非单调反例及成对风险有限样本界。坐标保序的动作算子、固定目标/转移律/终值及覆盖新到达状态的非负parent优势，足以经逆序归纳保持全局值。该条件不能用旧状态Q的低MSE替代；只对generator的y变量证明单调也不足以覆盖Z依赖。

原协议的三份Python科学源与结果SHA一致。原d41e766的recursive.rs和实现说明在固定e5c00fb字节未变，完整NDU规范的文献/工程迁移小节则有变化，真实diff保留。原192策略对、2268/6804 Q32对及729 Euler对均为参考算术，Rust/HIA执行0，本次重跑0。成对风险界要求独立world、精确条件PMF和预先固定的比较族，不能直接用于当前相关旧行情。详细来源、计数和条件见 [独立源码审计](ndu_existing_theory_source_audit/README_ZH.md)。

### 最新联合 HCSN 结果如何进入编辑预算

本轮进一步审查了并发合入的联合状态收缩与有限网络再生证明，以及 `6761f5787ebd5b86b12fc31ef32dd7326ad73d25` 补发的四状态原始结果。原 1,859 项有理检查与四状态 4,222 项结果的源码摘要均已核对；没有把它们当作本轮重新执行的实验。正恢复率提供有限网络唯一平稳 law，正收缩余量另外提供可计算的扰动和混合界；再生下界可能随规模迅速减小。

在已经验证真实参数到全域风险率误差 `ε(δ)` 的条件下，新增推导把这些误差转换成状态分布与线性期望价值的漂移界，并给出保持正收缩余量的凸充分条件。它们需要与保护子空间及原 parent 球求交；新增约束后，原单球 SVD 解一般不再是整个问题的最优解。实际 Laya 权重到 HCSN 风险率的映射尚未建立，不能直接给其候选套用这些界。详见 [联合动力学桥接审查](HCSN_CONTRACTION_BRIDGE_REVIEW_ZH.md) 与 [原生 WSP 实现合同](WSP_IMPLEMENTATION_CONTRACT_ZH.md)。

### 并发新增的有限记忆与 NDU 结果

进一步只读审查 `cf7e98fb..bba276d9` 的31个提交、216个新增文件；归档和证据提交不计为独立科学实验。有限正指数记忆的完整 `(R,q)` 状态已有带条件的 Wasserstein 收缩、hazard 编辑扰动界和越过小增益门的再生唯一性。原5,040项主资格、130项首次再生资格和19项精确raw换算补件均与各自原源绑定，没有重新执行或把19项称作整组重跑。

归一化 low-pass 的增益为 `G(gamma)=sum w_k*lambda_k/(lambda_k-gamma)`；raw convolution 为 `sum w_k/(lambda_k-gamma)`，二者不能互换。实际151模式库raw静态增益约3.37931×10⁶，证明率极保守；不能据唯一稳态宣称快速混合。未闭合范围应精确表述为任意历史/无限谱、实际网络映射、实用混合时间与任务质量。

新增随机encoder→NDU理论明确为source-only：在给定二元任务和共同profile下把Bayes错误与NDU损失相连；当前checkpoint的TV、互信息或Bayes错误并未因此测出。持久上下文资格实际使用图像/语音各4个旧TRAIN输入，38次NDU forward、3,040次二分、16组有限差分、2次implicit和2次chain backward通过，训练更新为0、质量改善声明为false。另有小型MAC的942次原生调用与5项supplied-ELF义务，范围仅标量 `a*b+c+d`，没有完成整条151buffer原生执行。这些增量缩小理论和接线缺口，不改变本报告实际checkpoint、留出数据及收益尚未验证的结论。完整公式、源码绑定和原结果见 [最新 HCSN/NDU 增量审查](LATEST_HCSN_NDU_INCREMENT_REVIEW_ZH.md)。

## 8. 新数据与冻结后评价

`prospective.py` 逐行绑定模型、目标、输入流、数值profile、完整输入时间窗，以及父子各自的前向开始/结束/预测封存时刻。历史训练暴露、标签后预测、过期行情、改动模型、错误缓存层和 JSON 非有限时间记录均有对应拒绝路径。

32 项本地合成控制通过。独立审查保留原版 44/95、首轮修复 91/95 的结果，以及最终针对剩余问题的 9/9 复验，没有把最后一组改写成完整 95/95。时间和摘要仍需真实采集器提供；检查元数据一致不能认证它们的真实性或产生新市场数据。接口见 [使用说明](PROSPECTIVE_PROTOCOL_ZH.md)。

当前恢复研究评价的第一步是取得同源、可用且足够完整的新事件窗口，冻结父子和全部拟合结束信息，再封存成对预测、等待 300 秒标签成熟。旧 32 行不能通过重新划分变成新留出集。真实市场目标还需扣除费用、滑点、执行及辅助推理成本，并验证完整 PRICE→ACT→策略链。

[现有数据流只读诊断](checkpoint_ablation/FEED_DIAGNOSTIC.public.json) 显示采集器与 feed 都在运行，目录和 period 配置一致，但所读当前段 237 条记录全部为 `SOCKET_CONNECT_FAILED`、有效 QUOTE 为 0。故障位于连接网关阶段，尚未到行情解析。24/24 当前输入探针均不可用，最近有效报价距观测约 56 天；新文件持续写入不代表新行情可用。当前 trainer 资源准入还因可用内存低于 8 GiB 和内存压力拒绝新 worker。以上都是现场快照，不能用交易日历开市状态替代实际报价就绪。

[网关链路回执](checkpoint_ablation/GATEWAY_CHAIN.public.json) 进一步显示：execution 服务因 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID` 退出（状态 6），gateway 随后出现 `TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT`（状态 7），现场缺少 `tools.sock`。这与旧 E5 执行恢复阻碍一致：指定订单曾进入 accepted/place_sent/PreSubmitted，但缺完整成交终态或严格零成交撤单终态。需要与实际订单、账户和成交事实绑定的权威恢复记录；伪造终态或跳过检查不能恢复可验证的研究数据源。本次链路诊断没有发出券商调用、订单、撤单或服务重启。

## 9. 复现入口

```bash
python research/wsp_checkpoint_bridge_20261229_c072/qualify_prospective.py
python research/wsp_checkpoint_bridge_20261229_c072/wsp_literature/reproduce_primitives.py
python research/wsp_checkpoint_bridge_20261229_c072/loopedwsp_reproduction/reproduce.py
```

以上公开入口使用标准库，原语与 LoopedWSP 另需 NumPy；真实 checkpoint 脚本需要 pocket4 上摘要绑定的私有工件，参数为 `--learning-root` 和一个全新的 `--output` 目录。不得以替代数据生成实际 checkpoint 回执。

`cloud_cpu/build_task.py` 构造公开材料的独立 CPU 复验任务，保留完整 source manifest。旧本地执行源码与去掉无用 future-import 后的源码通过 `cloud_cpu/source_transition.json` 区分；新的云端结果必须有自己的实际执行回执。已有本地结果没有因此被重新标记为新源码执行。
