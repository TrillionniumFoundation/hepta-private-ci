# Hepta Weight-Space Programming：实际权重、共享修复与 HIA 闭环

本版：V68。用户日历基准为 **2026-12-20，America/New_York**；设备与归档中的 12 月 21 日时间按来源保留。本文集中列出当前结论与支撑证据；较早逐轮记录保存在[不可变 V61 全文][old]及原始实验目录中。实际观察、数学推论、作者报告和待执行方案分别标明。

## 一、目前最有用的结论

**直接修改权重能够修复某些真实行为缺陷，但“解析算子正确、局部修复成功”并不自动带来根收益，更不自动带来净 NDU 提升。** 已有三类具体证据：

1. 固定 BP4 的 Q147 直接编辑与真实 Adam 训练都修复了同一个 READ→WAIT 决策，161 个设计世界的两条 law 各为 1 根改善、160 根不变、0 根退化。随后独立生成的 128 个世界上，直接编辑根增量全部为零，训练为 1 改善、126 不变、1 退化。[D161]；[D128]
2. 新增一个 ReLU 残差确实改变了四个目标状态，并保护其余 593 个保存状态；但原世界根到编辑集的首次命中概率严格为零，根价值增量也严格为零。这个扩容例改善条件状态，却为每次执行增加计算。[old]
3. 本轮将完整 177 世界、76,984 状态的双父联合可达闭包定位为 **1,569 状态**。219 处 R3 恢复目标中，只有 **6 处**位于根可达闭包，且对应六个原退化世界。已证明只在这六处恢复 R3、其余保持 E6 的抽象策略，在两条固定 law 下均严格提高这六个世界相对 E6 的根价值，其余 171 世界根值保持。首次共同 Q147 求解已执行，但唯一存储候选未通过完整约束。[R177]；[SIX]；[MATH]；[Q147ACT]

这把剩余工作缩小为一个具体问题：在原表示、参数域与浮点语义下，能否用同一份权重实现六个目标动作，同时保住其余 1,563 个闭包动作。按状态给出的策略表尚不等于安装到模型的权重修复。

V65 已实际求出一份共享 Q147 候选，但 F32 存储后 8 条新动作比较失败，原 46,686 项后验中另有 517 条失败；候选已拒绝。最新表格方法的三臂留下了完整模型和测试输出，直接程序构造的准确率为 77.58%，两条 Adam200 对照为 72.28% 和 70.40%，同时保留原执行收尾资格失败。固定 BP 目标的闭式候选也已精确检查：22,545 个保护行中 1,130 个违反，证明只沿目标特征方向缩放不能满足本次目标和保护。[Q147ACT]；[POSTACT]；[RANKACT]

共同 **18,251 行、148 变量**的 robust LP 已以 status 2、855 次迭代结束，没有返回候选。随后三层精确诊断完整扫描了含盒的 18,545 行，在原约束 O、精确 reserve 层 E、向上 F64 层 D 中均没有常量或相反法向冲突；它排除了这些一行／二行障碍，整体可行性仍未决。当前没有原 F32 接受域的精确不可行证明。[JOINT]；[OPPOSED]

新增两个与实际权重绑定的结构结果：Pocket4 第一层父、当前 LoRA 的 B 列空间无非零交集，固定当前 B 无法表达整个父更新；正常 Colab 实验则证明 River 的 32×19 训练矩阵满列秩，保持全部预激活的权重代表只能是原 D。另从原训练标签证明，固定负方向的单 ReLU 编辑最多达到 31/32，既有 D 已达这个上界。这些结果明确指出哪些重复优化无法继续推进目标；它们不等于全面否定更宽的权重编辑。[P4ALTER]；[ROWACT]；[MONOTONE]

HIA 的 **319 状态、957 条读出行**、40 例原生功能验证均已通过；本轮进一步完成真实 **9,093 条 cut 与 95 个聚合族**，包括 30,305 组局部区间和完整输出字节。固定来源下的真实范围组合已得到实际验证，完整模型候选、全局 NDU 和生产采用仍需独立结果。[H319]；[H40]；[HREAL]

V68 又用独立整数实现核对这 9,093 个保存 cut 的 M/T/C/N/D 五槽及完整输出，全部相同。主分支已固定更新到 58f88e：新资料未发现固定 X85 重复类中的最优动作或价值冲突；同一 Pocket4 父子在保存 552 行上未改变 PRICE 选项；原有限权重预算的可达性上界也已扩大核验。下一项 River 对照在任何新 H2 计算前固定为同一 ridge 目标的精确解与 Adam200，原不同目标的 QP/CE 草案保持未执行。[HMTC]；[MAIN68]

## 二、Pocket4：当前 checkpoint 与真实运行状态

### 2.1 最新只读观察

V67 再次只读取得 control、evaluation 和完整 adapter，**不是原子快照**。控制文件的来源时间是设备记录的 2026-12-21 16:54:48.981 America/New_York，保留来源时钟，不将其改写成用户日历时间。读取结果仍为 114 completed、2 failed、0 running、0 admitted，设备处于 **HOLD_NEW_TRAINING_FORWARD_WINDOW**。这次检查时没有正在运行的训练或预测 worker。[P4]

当前候选 ID 为 8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a。完整 adapter.safetensors 为 9,988 B，SHA256 为 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0，与前次 V60 相同。

| F32 张量 | shape | 因子坐标数 |
| --- | --- | ---: |
| act_head.2.A | 1×64 | 64 |
| act_head.2.B | 2×1 | 2 |
| scorer.1.A | 2×768 | 1,536 |
| scorer.1.B | 4×2 | 8 |
| scorer.3.A | 1×768 | 768 |
| scorer.3.B | 1×1 | 1 |
| 合计 | 六张量 | **2,379** |

这是实际 LoRA adapter，与离线 Fit53 的 Q147、HCSNQ001 的 166 参数属于不同模型。主分支另一项已读的几何分析把它映射到 3,968 个有效矩阵支持坐标；因子缩放自由度使因子范数不能替代有效 BA 修改量。其中 scorer.3 的相对矩阵 L2 修改约 0.00468838，已占声明 0.005 层预算约 93.768%。这些是固定来源中的条件性几何结果，尚非完整 GPU 前向或收益验证。[P4G]

### 2.2 训练次数、独立样本与前向收益

实际配置为每个 job 从指定父模型开始，job 间重置优化器；episode 内连续保留优化器状态。价格阶段最多 32 条唯一记录、4 epochs、64 次优化步，固定取末次预算点。辅助 ACT 阶段为独立 AdamW，最多 20 对、40 条唯一记录、80 次优化步，encoder 与 price 参数不更新。重复 presentation 不增加独立样本，114 completed 也不代表 114 次累积模型升级。[P4]

当前候选仍注册为 **NO_FORWARD_TRIAL**，future_observations=0，trial_allocated=false。V67 的内存压力 blocker 已不再出现：可用内存为 13,506,158,592 B，full-memory PSI avg10/avg60 均为 0，资源 blocker 列表为空；剩余 blocker 为 TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT。状态读取没有重新核源数据，且明确不赋予 worker 启动权限。评估累计 observed=1,005、censored=3,431、REJECTED=71，active_prediction_workers=0；这些累计统计不能充当当前无 forward 候选的收益。automatic_trading=false、broker_orders_sent=0、promotion_performed=false。没有修改服务、准入、模型或交易入口。[P4]

离线解析修复可以减少权重搜索成本，但不能生成尚未出现的市场观察，也不能用训练损失代替部署后的收益。

### 2.3 ALTER 适配的实际输入与父锚点

固定 HeptaTrader 源 ffec655e 与保存参数共同确认：scorer.1 是完整 768→768 层的输出行 0–3 适配，实际输入是 LayerNorm(m)；scorer.3 是 768→1，其输入是前一层 GELU 输出；act_head.2 是完整 256→2 层的输入列 0–63 适配，输出含义为 ACT／ESCALATE。六张量 shape 不能替代完整层的输入／输出语义。[P4ALTER]

V65 所读持久 parent-action-cache 只有两维父 ACT logits；当时源码缓存分别位于 LayerNorm 前及完整 772 维 ACT 输入处，不是目标层实际输入矩。V68 新主分支资料另外提供同一父子 checkpoint 的历史原 capture，包含 LayerNorm 后 scorer1_input 和 pooled，覆盖 PRICE32、ACT40 与已曝光480行。这补充了来源入口；原 GPU capture、失败的新尾部重建、真正旧/新保护分布仍须逐层绑定，不能直接假定已经有完整二阶矩。修改 scorer.1 会改变 scorer.3 和 ACT 的输入；detach 只断梯度，不断函数值依赖。[P4ALTER]；[MAIN68]

对固定父／子 adapter 的唯一整数诊断处理 4,692 个 F32 字、5 个 minor、112 次整数乘。scorer.1 的父 B、当前 B 各秩 2，拼接秩 4；父 A 也秩 2。故两个输出列空间交集为零，整个父更新无法由固定当前 B 的 A 修改表达。父子 CPU 共 0.089819601 秒，0 模型前向、0 统计、0 权重写入。有限 guard 的硬保护仍取决于实际输入：在同行、同底座、同输入合同下，必要充分条件是 A_parent K=0；当前没有 K 的观测。父子底座一致性依赖既有 metadata／descriptor／三块 tensor 记录，本次没有重读 live 完整底座。[P4ALTER]；[PARENT]

真实父锚点的推导已给出。设 Dc=BcAc，Dp 为对齐后的父响应，PB 为当前 Bc 的列空间投影，固定 μ>0，M=Cn+sCg+μI。以预先选定的有效矩阵 R 作 ridge 锚点时，唯一有效更新为 PB(DcCn+sDpCg+μR)M⁻¹。保护真实父不等于向零更新收缩；选列场景还必须保留 DpCgPᵀ 交叉项。联合 rank-4 基可去除本例输出列空间障碍，却增加容量，且不能消除输入方向上的目标冲突。[PARENT]

正确 tap 捕获、布局与离线映射草案已经发布，但保持 UNBOUND／未执行。三模块双 role 的完整 second＋mean＋count 是 18,965,552 B；ACT-only 是 66,576 B。统计来源、采集 forward、下游输入变化和存储后质量都还必须实测。当前没有实际 Pocket4 ALTER 候选或其 NDU 收益。[P4ALTER]

### 2.4 已保存父子输出与最终答案语义

新主分支的 552 行尾部事件绑定相同 child 94a8…、parent 52adec…：train32 均 1 个正确，ACT40 均 20 个正确，历史480 均 28 个正确；全部 PRICE 选项相同，子 CE 略降。该事件仍为 FAILED：完成 1,104 次尾部后 CPU 边界失败，另有 264/552 的 act2_input 超原 NOOP 门。保存输出分析不能追认原运行资格，选样也不能代表线上总体。[MAIN68]

固定 V3 PRICE 校准在 train32 为 9/32、历史480为193/480，与训练先验的正确数相同，512行全部选择class3。ACT 的监督是冻结 parent 的 raw 答案正确性，不能混作最终校准答案或交易许可。原32行raw没有class3预测、只有1个正确，而校准正确9行都是真值class3，两个正确集合不交。因此恰有10/32个正确性标签变化：9个错变对、1个对变错。这是本线程对保存汇总的集合推论，0新前向/标签读取，不是ACT40新结果。[MAIN68]


## 三、最新 Weight-Space Programming：方法与复现

### 3.1 WeightCode：可重用程序生成权重

已完整审阅 arXiv:2611.25476v2 正文与附录，并核对作者代码固定提交 297c24db4b63c09a78d3552ac5f90865eaf95c9a 的关键路径。原链接现指向 Gen-Verse/Weight-Intelligence；代码提交早于论文 v2，不能自动视作全部 v2 实验的同版本实现。[WC]；[WCA]

核心对象为程序 \(p(W,I)\)：读取网络与经验，重新定位单元或构造变换，返回原张量名、原 shape 的差量，最终存为 F32；安装后仍由原网络运行。程序跨网络重建重新消费目标网络和数据，不等于复制源差量，也仍有实例化、前向和验收费用。

执行代码限制既有键与 shape，固定架构有实际支撑。论文 LEARN 的 20% 实际变化条目门与一般技能默认 5% 分属不同设置。retention 使用 **fixed−broken 的净正确数**，不能改述为“最多破坏相同数量的样本”，也不能替代 Hepta 的逐状态价值门。转移入口保留 within_limits=false 的诊断子模型，有指标或 status=ok 不等于通过编辑限制。[WCA]

### 3.2 官方 SCAN 重建与九臂消融已完成

前序实际运行了作者固定版本的 SCAN 重建程序。checkpoint canonical SHA256 为 6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0，与官方一致。网络 803,975 参数，实际改变 257 个，约 0.032%。这是作者发布程序的重建；历史编辑代理为 Claude，没有声称是一场新 GPT 会话自主发现。[old]

| 固定臂 | 新任务正确 / 2,568 | 原任务正确 / 1,000 |
| --- | ---: | ---: |
| 原模型 | 0 | 996 |
| 完整编辑 | **2,563** | **996** |
| 仅输入 embedding | 0 | 996 |
| 仅输出 weight+bias | 683 | 996 |
| 输入＋输出 weight，去 bias | 0 | 996 |
| 完整修改取反 | 0 | 996 |
| 同支持、同范数随机 seed 0 | 0 | 996 |
| 同支持、同范数随机 seed 1 | 9 | 996 |
| 同支持、同范数随机 seed 2 | 634 | 971 |

完整程序关联 jump 与已有 walk/look/run 表示，并调整输出 bias；部分权重分量不能重现完整收益。五个剩余失败命令保留，未据此追改。程序执行 220.6127 秒，10 次静态 forward、15,195 序列；九臂评估 265.803 秒，72 次 forward、32,112 序列。没有目标梯度训练不等于没有样本或前向成本。[old]

### 3.3 更近期结果要求保留强训练基线

| 一手来源 | 对当前方法的意义 | 本项目状态 |
| --- | --- | --- |
| WeightCode，11 月 26 日 v2 | 固定架构内可重用权重程序；联合组件消融重要 | SCAN 已重建；固定代码独审新增发布 |
| WSP Toolkit，12 月 14 日 | shape/finite 通过与预算、质量通过是不同接口 | 真实 BP4/Q147 的 inspect/check-patch 已运行，识别 98 处修改 |
| Post-Cutoff Tabular Data，12 月 16 日 | 知识先验与结构贡献需分离；随机切分不等于时序预测 | 固定作者提交，复现结果单列 |
| [Tool-use sensitivity][TOOLS]，12 月 16 日 | 代理工具与任务选择影响成功率 | 原文审阅 |
| [HAR 对照][HAR]，12 月 17 日 | 作者四数据集上的训练优于所测 WSP，不能只选成功例 | 原文审阅 |
| [ASPIRE]，12 月 18 日 | 固定结构补偿提供解析启发，但不是同一种 LLM 权重代理 | 原文审阅 |

Post-Cutoff 论文使用 32 条训练样本、5 个随机分层切分，9 个真实任务加一个负对照；作者报告 named WSP 平均 0.783、blind 0.736。命名优势未校正 p=0.008，Holm 后为 0.086；没有证明优于所列全部强基线。其若干明日任务使用对应日已观测协变量，不能直接当严格实时预测。复现必须区分发布程序重建、旧 checkpoint 原字重放与重新调用 LLM 设计。[POST]

GPT 的实用角色是读取源码、张量布局、激活及反事实，提出可执行权重程序。当前证据不支持仅凭任意大数组就普遍读懂语义电路。Hepta 的解析状态、首达/重置结构、合法动作和价值目标，可以先把问题缩小到可达状态与共同权重条件，再由实际运行裁决。

### 3.4 Post-Cutoff 的实际三臂：质量结果与执行失败分别保留

已经按作者固定提交 e715f507 的 river_tomorrow、named、seed0 重建程序生成模型，并完成两条真实 Adam200 对照。三臂共同使用 2,204 条原数据、32 条训练和 2,172 条测试、10→18→8→2 ReLU 的 368 参数结构；固定取第 200 步，不用测试集选择中间末点。[POSTACT]

| 实际末点 | 测试正确数 / 2,172 | accuracy | balanced accuracy |
| --- | ---: | ---: | ---: |
| A：作者已发布程序生成 | 1,685 | 0.775782689 | 0.650581302 |
| B：A 初始化＋Adam200 | 1,570 | 0.722836096 | 0.597853153 |
| C：相同结构随机初始化＋Adam200 | 1,529 | 0.703959484 | 0.523623824 |

B、C 的训练准确率均到 1.0，测试表现下降。该固定任务说明训练拟合改善不等于测试质量改善；它没有证明直接构造普遍胜过充分调参训练。A 是重建公开权重程序，没有新 GPT/LLM 调用，也没有作者未发布的原 NPZ 可供逐字历史重放。末点指标与作者表相符，但保存曲线中的 B 有 42 项、C 有 16 项 loss 值不同，不能声称历史训练逐字重现。原随机切分和当前已曝光测试也不能充当新的时间外检验。[POSTACT]

全部三份 NPZ 的六个数组与对应 368 个 F64 原字一致，62 个归档成员和 61 个保留文件、5,339,727 B 已逐字复核。实际记录包含 400 次 backward/Adam、496 次 Torch forward 共 118,592 行，以及 6 次 NumPy forward 共 13,032 行。原进程仍为 exit 2：三次 `/usr/lib/python312.zip` 读取审计拒绝与 `unindexed_output` 收尾失败均保留，失败瞬间的额外文件集合没有被记录。事后完整保存字节核验不能追认原执行通过。[POSTACT]

child wait4 与父层归档后 CPU 增量合计 13.152104184 秒；逐臂 CPU 未保存。两段事件墙钟包含初始化、训练、保存和测试，不能据此宣称训练加速。此前依赖安装的成本另存，不能省略成零。[POSTACT]


### 3.5 新补充的 ALTER：先学习、再编辑保护旧能力

12 月 10 日的 ALTER 使用已训练 LoRA 及新／guard 输入二阶矩，以闭式岭映射修改 A、保留 B。论文明确说明算子已在任务说明中给出，固定强度规则与 Agent 表现相近；这支持把代数编辑用作训练后的保留步骤。论文的机器人结果是作者实验，尚未在 Pocket4 复现。[ALTER]

其对 Hepta 的具体启发是先核清激活统计、模块输入和保护对象。当前 Pocket4 有实际 LoRA 原件，适配该方法还需要能绑定到同一模型与数据合同的输入统计，以及实际 NDU 验收；仅有 A/B 张量不足以确定这次任务的保留目标。

## 四、七个模块：已定位的问题与可编辑边界

| 模块 | 实际来源与发现 | 当前修复边界 |
| --- | --- | --- |
| 状态表示 | Fit53 为 85→48 body，附偏置得 H49；完整输入/记忆/mask 的别名和共享线性约束均需检查 | 改 head 不能加入缺失信息；没有别名冲突也不保证共同 Q147 可行 |
| First-Passage | HCSN 保存通量、active/escape 和边界检查；没有定位到该解析算子的实现错误 | 若问题来自首达核、物理状态或边界，必须改对应过程，读出编辑不能改变已固定的首达律 |
| Reset | age/FIFO、释放质量与新边界位于 law_step；AGE=8、RESET=0.2 等是代码语义 | 改 reset 语义后须重建状态和 hidden；它们并非可任意调整的神经权重 |
| Call/Put | Fit53 的终止分数是 \(1-2p\)、\(2p-1\)，\(p=\sigma(\operatorname{clip}(z))\)，STOP=0 | 两终止通道不能独立任意改；实数 sigmoid/tanh 等价不保证原浮点执行等价 |
| Belief | B49 控制 logit 与终止分数，固定 H 可编译为 logit 区间条件 | 固定 READ 已严格高于 WAIT 时，仅改 B 不能让 WAIT 获胜；联合 B/Q 可能改变 learned law，需重新验证 |
| Continuation Q | 单状态 READ→WAIT 已由真实存储 Q147 实现；本轮找到六个根可达动作修复目标 | 需共同参数、原域、F32 存储与真实执行均成立，不能拼接逐状态权重 |
| NDU 价值控制 | 已见设计集修复、新环境零根增量和非根退化；无暴露的局部修复不贡献根收益 | 验收必须含原根分布、风险、旧能力与计算/容量费用，不能用平均预测误差替代 |

上述模块定位来自实际源码和保存输出；当前没有证据把所有端到端损失归因于 First-Passage/Reset 权重错误。HCSNQ001 的 166 参数中，76 个影响动态 body，90 个是 8→10 带 bias 读出；只改后 90 个不能改变输入流和固定边界规则。[old]

### 4.1 已有一个“继续改 head 无法得到大收益”的定量结果

在 HCSN 的固定 48 行、8 维流式读出上，event 与 risk 特征高度接近。保存数据给出的条件数下界超过 **1.426×10⁸**；标准化两列后仍超过 **2.223×10⁶**，不能只归因于尺度差异。单坐标逐行无损域均为零；进一步证明 event/risk 两参数整个实数平面的逐行无损域也只有零。[old]

八维联合方向能够严格改善全部 48 行，但在原 \(L_\infty\) 半径 1 与逐行误差不增约束内，**任意八维 head 编辑的 MSE 改善上界只有 \(3.8708433526691255\times10^{-8}\)**，约为原 MSE 的 0.0001452913%。上界由实际保存的非负乘子、精确有理残差构造，不依赖浮点 LP 宣称精确最优。[old]

已有候选实际改善约 \(1.27837\times10^{-8}\)。还发现并修复一个存储边界问题：旧半径实际为 \(1+2^{-54}\)，向父值移动一次 nextafter 后变成 \(1-2^{-54}\)，全部 48 行改善保持。该实验没有新 body 前向或新 holdout，也不是生产 NDU 提升。[old]

因此，对这一固定表示和保护域，重复换优化器或反复训练同一个 head 无法产生大幅 MSE 改善。要取得更大改善，需要在明确的新合同下改变表示、保护范围或问题本身，不能偷偷放大预算后沿用原结论。

### 4.2 另一个实际结构障碍：全零 ReLU 单元的梯度锁定

River 模型第二隐藏层的单元 7，其 18 个输入权重、一个偏置和两个输出权重共 21 个保存词均为正零。对该单元写成输出增量 `v·ReLU(w·h+b)`：在 w、b、v 同为零，且当前反向传播对零点 ReLU 取零导数时，输入和输出两侧的任务梯度都为零。从零优化器状态出发，当前普通 Adam 更新不能自行激活这个单元。这个结论针对明确的零初始化和更新规则，不排除噪声、不同零点规则或其他结构变更。[ZERO]

由此完成了一次独立直接编辑：只改上述 21 个坐标，另 347 个保存词逐字不变；从原 32 条训练行的首个误分类目标构造一次 20 变量 LP，唯一舍入 19 个 incoming/bias 词到 F32，再精确提升到模型 F64 存储。核心源码已审并发布，实际训练门与精确 LP 存储残差独立报告。[ZEROV2]；[ZEROACT]

实际目标为训练 index21、原 row235，训练正确数由 30/32 增至 31/32，原正确行全部保留。完整执行 exit0、原件和运行环境前后核验通过；只有一次 LP、29 iterations、一次 RN32、一个实际 checkpoint、4 次完整 forward 共 4,408 行，0 backward、0 optimizer step、0 LLM 调用。存储后 LP 行5的保护余量略负，实际训练分类门仍通过，不能把该 margin 失败隐去。[ZEROACT]

候选冻结后，在同一 runtime 对原 A 与候选分别完整测试 2,172 行。A 的所有测试 logits 也恰与旧 ROG 保存结果逐字相同。候选获得 12 条改善、21 条退化，正确数 1,685→1,676，accuracy 0.775782689→0.771639042，balanced accuracy 0.650581302→0.636043312。该候选激活了梯度锁定单元并完成指定训练修复，但没有通过整体质量升级；它作为隔离研究候选保留。下一步需处理保护覆盖及最小 L∞ 解的无约束方向，不能只修一个训练错误就采用。[ZEROACT]

### 4.3 训练等价代表、表示尺度与实际语义排除

对固定训练特征 Z=[H,1] 与原单元输入 u_D，行空间投影 u_E=P_row(Z)u_D 是满足 Zu_E=Zu_D 的唯一最小 L2 代表，范数减少量恰为被移除的零空间分量平方。这个结论保持训练预激活，未见点的变化取决于它在训练零空间上的分量；它本身不保证测试质量改善。[ROWSPACE]

该实验已经经正常 HeptaRuntime plan／execute／collect 在 Colab 实际完成，资源按同一身份释放。精确整数消元得到 rank(Z)=19，按预定分支正常早停：0 新候选、0 RN32、0 前向、0 梯度步。4,332 次 Bareiss 更新、8,664 次整数乘，实际最大位长 1,997；整数阶段 CPU 0.04531855 秒，云源程序 CPU 2.484081408 秒、wall 4.383690302 秒，后两项含来源检查等，不能相加或当作全部云流程耗时。真实 Python 3.13.18／NumPy 2.4.6 的来源与终态已核。[ROWACT]

因此本例没有可删去的训练零空间分量，任何正定度量下保持全部这些预激活的代表仍是 D；预定的 E 与五臂新测试均未发生。只保护最终分类、允许有界误差或改变表示仍是更宽问题。另一项原标签核对发现原错误恰为 index21 的 class0 与 index24 的 class1；固定负方向单 ReLU 不能修复后者，故该族实数训练上界是 31/32，D 已达界。已推导仅动作保护的不等式与严格凸最小范数问题，尚未执行新的读出候选。[MONOTONE]

进一步推导表明，最小欧氏权重范数依赖表示尺度。若预先固定正定函数度量 S，独立约束基 B 下的唯一代表是 S⁻¹Bᵀ(BS⁻¹Bᵀ)⁻¹Bu_D；把特征、权重和 S 一起作相应坐标变换，目标才保持一致。同一受保护训练行产生的半正定二阶矩在整个训练等价类上的能量恒定，不能独自决定训练支持之外应如何改变。[METRIC]

还排除了一个容易误判的“月份权重缺陷”：原 season 表达式在一般月份上与注释有差别，但实际 2,204 行数据只含 7–11 月，数量依次为 391、465、454、473、421；在该域，表达式与 7–9 月指示值完全相同。这个只读字段检查和五个整数代入耗 CPU 0.011847242 秒，未运行模型。因此当前数据不能支持该语义缺陷归因。[MONTH]

## 五、从局部修复转到六个根可达修复

### 5.1 两父价值包络

对每条固定 law，设两父为 R3、E6，保存差值 \(\Delta=V_{E6}-V_{R3}\)，包络 \(M=\max(V_{R3},V_{E6})\)。两父动作的包络 Bellman 残差可写为

\[
\Gamma_{R3}=P_{R3}\Delta^+-\Delta^+,\qquad
\Gamma_{E6}=\Delta^- -P_{E6}\Delta^-.
\]

这利用保存价值消去重复计算。单 law 每状态至少有一个父动作使残差非负；两 law 要求同一动作同时通过。完整共同闭包上 \(\Gamma_\pi\ge0\) 时，有限 DAG 的反向归纳给 \(V_\pi\ge M\)。这是策略层的充分条件，不是任意模型权重存在性定理。[SIX]；[MATH]

完整 177 世界的原 lazy 结果共有 219 处恢复 R3、3 处冲突。本轮沿两父正概率边构造完整根闭包，逐字比较两 law 标记，而不只比较总数；联合闭包为 1,569 状态，只有以下六处恢复可影响当前根：

| 世界 | ordinal | 状态 | E6 → 恢复动作 |
| --- | ---: | ---: | --- |
| iid17 | 66 | 251 | 1 → 4 |
| iid26 | 75 | 117 | 3 → 5 |
| iid31 | 80 | 20 | 2 → 1 |
| iid41 | 90 | 8 | 1 → 2 |
| iid55 | 104 | 116 | 2 → 1 |
| iid63 | 112 | 30 | 2 → 1 |

每个世界只有一个恢复点，且两 law 下该点都被原 E6 正概率访问。候选只使用两父动作，所以其路径仍留在已完整构造的联合闭包内。[R177]

### 5.2 严格根改善证明

在每个目标世界，设唯一恢复点为 d。其后继部分保持 E6，且完整共同闭包上的 E6 包络门通过，因此后继 \(M=V_{E6}\)。d 处相对 E6 的优势为

\[
A(d)=\Gamma_{R3}(d)+M(d)-V_{E6}(d).
\]

六世界×两 law 的 12 种情形中，11 个保存 \(\Delta(d)<0\)，故第二项严格正；iid41 learned 的 \(\Delta(d)>0\)，但保存的 \(\Gamma_{R3}(d)\) 严格正。于是 \(A(d)>0\)。首次抵达 d 前两策略一致，原 E6 的命中概率 \(p(d)>0\)，得

\[
V_{\pi_*}(root)-V_{E6}(root)=p(d)A(d)>0.
\]

这证明六个目标世界各自两 law 的严格 E6 根改善，并保持两父包络下界；不声称严格超过两父中较高者。目前没有用该式伪造尚未计算的数值增益，也没有把它当作共同 Q147、全状态无退化、新环境或净 NDU 已通过。[SIX]；[MATH]


### 5.3 三个全动作冲突也已实际算完

对 iid35/state124 与 iid53/states42、61，本轮检查了全部合法动作，而不只检查两个父动作：共 26 个精确 \(\Gamma\)，其中 18 个 terminal、8 个归一化转移行、20 条边。三个共同允许集合均为空，原计划保留 255 未解标记。[C3]

保存符号还给出一个更强但范围有限的结论：iid35 的 learned law 中全部合法残差非正，只有动作 2 为零，而 independent 在动作 2 严格负；iid53 两点的 independent 中只有动作 4 为零，而 learned 在该动作严格负。因此同一个随机动作概率向量也不能同时通过这两个 law 的一步非负残差门。这个结论只排除当前包络的一步充分门，不能证明完整价值优化无解。[MATH]

三个冲突均位于当前双父根联合闭包之外，在原两父各自闭包内也不可达。故它们不阻断本轮六点根修复定理；若要求任意初态或以后改变策略可达域，仍必须处理，不能删除原失败。[R177]；[C3]

本次三冲突实际 child CPU 0.7018 秒、parent CPU 1.053994147 秒，合计 1.755794147 秒；0 新 Actor、训练、solver 或价值 DP。完整归档 11,515,623 B，SHA256 dfcdc2e0bd555dc528e2e53edda220869dc15012ff3beb641ff453af6b494805，已保存。[C3]

### 5.4 共同 Q147 编译的具体合同

固定 E6 的 body、B49 和其他输出，三条 continuation 行各 48 权重加偏置，合计 147 个编辑坐标。对保存特征 \(\phi_s=(H_s,1)\)，目标动作 a 与每个合法对手 b 比较。first-legal-argmax 要求：

\[
Q_a>Q_b\quad(b<a),\qquad Q_a\ge Q_b\quad(b>a).
\]

不能给所有并列统一套一个非严格条件。若目标和对手均为固定终止动作，比较是常量；若常量条件失败，任何 Q147 都不能修复该规定动作，无需求解器。本轮唯一实际检查已完成：36 个保存 F64 字、6 次 first-legal、23 次顺序比较及 4 个终止常量比较全部通过，0 新 Actor、solver 或训练。两个终止目标原字分别为 3fd7c43f7c349a78 与 3fd7048e9a0525d8；必要条件通过仍不代表 Q147 可行。child 加 parent CPU 为 0.384462270 秒，完整原件 3,414,492 B，SHA256 7acd906e8557d46ca55240847248aac998400c8eb1533e79c495e45dc4d7ba04。[CONST]

原 R4 中心是 **P196**，不是 R3、563a 或 E6。恢复的原外盒为 P147±half，满足

\[
147\,half^2+\|B_{\mathrm{fixed}}-P_B\|_2^2\le16,
\]

因此该完整盒足以保证原 196 维半径 4。旧 95 个单坐标区间是不同对象，不能取其笛卡尔积冒充共同可行域。保持原外盒时，可为严格比较引入共同裕量 τ，用一次 LP 寻找 max-τ 点；这优化的是规定动作的裕量，不是全局 NDU 或最小修改量。

原 46,686 项合同作为独立完整后验保留。新目标的可行点不自动继承 E6 旧门通过，也不能将新求解器未包含的旧门默认为成功。唯一存储候选须分别经过 F32 舍入、原域、全部动作比较及实际数值执行；任何失败都保留，不能以连续求解器 success 代替。

固定表示与固定 law 下，若 deterministic policy 在一个参数区域内不变，真实价值在该区域也不变。优化 logits 或拟合误差可以不断下降而根值不动，直到跨过有价值的动作边界。因此把“根可达优势”先编译为动作条件，比盲目增加训练步数更贴合当前目标。[old]；[SIX]

### 5.5 第一次共同 Q147 实际求解：为何拒绝、下一方法修什么

唯一 highs-ds 求解返回 status 0、275 iterations，τ=7.442748499641993×10⁻⁵。完整新目标为 5,086 比较：2,506 strict、2,580 weak，其中 1,336 是固定常量。147 个 Q 坐标仅做一次 RN32，原 B49 保持 F64、未做量化；全部非 Q 字段相同。存储后原 P196 的 R4 和向内 F32 外盒都通过，完整 checkpoint 为 162,026 B、SHA256 `99086217f382533758b3bb193ac61a02af25c1b7788ea78d4b925460c80c9845`。[Q147ACT]

拒绝有两个独立原因。第一，新比较中 8 个 weak 行失败，保存松弛约 −5.11×10⁻¹⁰ 至 −9.79×10⁻⁹；其中两行正是 iid31/state20 与 iid55/state116 的目标，其余是 E6 行为保留。求解器对应 residual 都为 +0，但未重算舍入前的精确连续点，所以不能把全部误差单独归因于 RN32。第二，原 46,686 项后验出现 262 个旧比较和 255 个新增比较失败，最小松弛约 −0.368 和 −0.437，明显不能用微小舍入解释。这些旧行为行原本没有放入此次 LP。[Q147ACT]

因此下一共同问题必须把旧 13,165 个活动行为行与新 5,086 个比较放入同一次求解，并对每一条受存储影响的行加入可证明的 F32 误差余量。设精确行系数为 a，坐标盒内 RN32 误差满足 |δⱼ|≤rⱼ，则 `a·RN32(q) ≥ a·q − Σ|aⱼ|rⱼ`。该界只把精确连续可行性传到存储；数值 solver status 不能证明前提，实际完整精确后验仍是必要步骤。六个目标与原 49 世界及 12,650 个保存特征组没有完全相同的特征行，只排除了直接同特征反向矛盾，不能证明共同可行。[Q147ACT]

V1 在模型绑定前缺列 charset_normalizer 来源，0 LP；随后一次正常依赖诊断固定新增 16 件来源。V2 完成一次 LP、候选和全部后验后，收尾因 `/proc/self/maps` 解析为当前 PID 路径而未登记失败。原 `scientific_completed=false` 保留，185 个归档成员和 143 个 work 文件的事后原字核验通过。V2 child＋父层 CPU 为 9.880975805 秒；V1 另为 1.941828708 秒，依赖诊断本体 1.281483515 秒。没有新 Actor、hidden、DP 或训练，也没有为修复收尾重跑 LP。[Q147ACT]

### 5.6 旧保护与新根目标共同求解：完整负结果

本次共同问题使用原 P196 外盒向内的 F32 端点，固定 B49 的原 F64 字和全部 non-Q 字段。13,165 条旧活动行为行与 5,086 条新比较共同进入 LP；旧 margin 保留，新 strict 行由 τ 承担共同正裕量。147 个坐标舍入界产生 915,173 项精确 reserve 乘积，18,251 个 RHS 再向上包围成 F64，其中 8,541 项实际需要向上修正。[JOINT]

唯一 HiGHS 返回 status 2、855 iterations，x、fun、slack 和 marginals 均为 null。因而本次没有候选、没有候选 RN32，也没有新候选的几何／5,086 新比较／46,686 旧后验。求解前通过的 33,520 个固定标量条件属于既有常量与 B trust，不计作新候选后验通过。

进程、来源和保全合同均完成，scientific_completed=true，错误与拒绝事件为 0；科学结果状态为 NO_FINITE_COMPLETE_SOLE_LP_ENDPOINT。完整保存 LP 数组 21,758,744 B，实际 raw work 30,114,470 B，完整归档 40,794,089 B。父层加 wait4 CPU 为 **18.535465177 秒**，归档后父层 wall 为 18.588814582 秒。原 PID maps 收尾问题已在这次实际执行中闭合。[JOINT]

该求解器状态没有提供精确 Farkas 乘子。后续无 solver 的有限诊断已实际完成：检查原未加 reserve 的 strict/weak 合同 O、精确加 reserve 且 τ=0 的闭投影 E，以及向上 F64 RHS 的闭投影 D，共 18,545 行。17,209 个非零法向全部通过精确 unit∞=1 门，形成 10,354 组；1,336 个常量行 RHS 在三层均严格为负。三层均为 0 常量冲突、0 相反比例法向冲突，结论 NARROW_DIAGNOSTIC_UNRESOLVED。[OPPOSED]

这排除了本次固定行集的一行／二行障碍，不证明共同可行；至少三行的非负组合仍待研究。实际运行 scientific_completed=true、0 error/denial、0 求解器／候选／Actor／DP／训练；父＋wait4 CPU 为 6.554211266 秒。完整原档 40,597,313 B、419 成员保全，原 LP 无解报告未改写。下一项拟用归一化对偶提出小支撑，再用原字精确代数区分 O/E/D；近似 dual 或 solver status 不能单独给出精确结论。[OPPOSED]

## 六、直接编辑与传统训练：已经完成的质量比较

### 6.1 同起点、同 Q147、同设计目标

161 世界对照使用同一 BP4、固定 body/B、1,387 状态保护闭包、3,423 个可编辑比较与同一 F32 参数盒。直接法为解析投影加一次 SLSQP；训练为 2,048 次真实 Adam 更新和 backward，固定取最后一步，不选择中间最佳值。[D161]

| 指标 | 直接编辑 | Adam 2,048 |
| --- | ---: | ---: |
| 原连续 planning gate | false | true |
| 实际 Actor／精确根价值 gate | true | true |
| 每 law 根改善／相同／退化 | 1 / 160 / 0 | 1 / 160 / 0 |
| 改变 F32 词 | 98 | 98 |
| 全 71,433 状态动作变化 | 9，6 世界 | 62，35 世界 |
| 非根及全支持状态价值退化，独立／learned | 13 / 13 | 31 / 28 |
| 存储后半平方 Q 距离 | \(6.00069416\times10^{-8}\) | \(2.05068986\times10^{-5}\) |

共同目标 iid45/state23 的 READ→WAIT 根增益为 0.46264992867598836／0.4753715675506399，精确等于事先冻结的反事实；其余 160 根相同。两个候选都有非根退化，不能写成全状态无害。

原直接浮点端点有三条连续约束微负，最小约 −5.757×10⁻¹⁷，历史 planning=false 保留。后来对同一固定活跃集完成精确有理 KKT 重建，全部 3,423 比较、294 盒约束及原始—对偶差通过，得到连续内问题的唯一最优解；其 RN32 仍是同一份实际模型。这个新构造不追溯改写旧浮点失败，也不证明 F32 网格或全局 NDU 最优。[KKT]

构造阶段 worker 约 54.438 秒与 66.779 秒，均包括检查；完整模型验收各约 51 秒。新增精确求解 33.1685 秒、独立整数复核 0.58076 秒须另计。参数距离更小或某段程序更快，都不能直接当成总成本与泛化质量的胜利。

### 6.2 冻结后新生成的 128 世界

五个端点先冻结并发布，再取新熵生成 64 IID＋64 OOD。实际运行 281,960 次原 Actor、1,280 次精确 DP；该数据现已曝光并加入排除账本，后续不再称新测试。[D128]

| 相对 BP4 | independent 平均根差 | learned 平均根差 | 每 law 改善／相同／退化 |
| --- | ---: | ---: | --- |
| 直接 D | 0 | 0 | 0 / 128 / 0 |
| 训练 T | +0.0014783411 | +0.0014963878 | 1 / 126 / 1 |

训练的 IID 改善在 iid10，OOD56 两 law 均退化 −0.03。D 每 law 仍有 5 个非根状态退化，T 为 49；BP4、D、T 同时继承 17 世界至少一种 law 的原 max(P,R) 根 floor 缺口。该实验说明直接法更局部，但没有证明它在新环境平均收益上优于训练。

### 6.3 其他实际消融如何解释

Credit-g 的已曝光 667 行、固定 5-fold、46 参数结构中，统计 W-only 平均 AUC 0.771113；W 初始化加 1,000 Adam 为 0.755651；随机 seed0 加相同步数为 0.730778。10 个实际训练 fit、10,000 backward 均执行，训练 BCE 全部下降。这支持本合同下统计初始化有用；没有未见数据、最佳调参训练或完整 Agent 成本，因此不能外推为普遍优于 BP。[old]

固定 177 世界的较早三臂中，原生单轮端点相对 R3 的根为 8/166/3，Adam 为 22/77/78（independent）与 24/77/76（learned）；两候选均拒绝。端点目标与构造预算不完全相同，不能把它们作为等预算胜负表。更新的 E6 均值更高仍有六／五个负根和 446／440 个负状态，本轮六点定位正是针对这些实际损失。[old]

### 6.4 最新根导向三臂与同目标闭式反例

主分支 f53bcaba 中另一项完整研究，在固定 E6 的 85 维特征上新增一条 WAIT 残差单元，86 个可变 F64 参数，输出系数固定为 1。选择依据是保存的根占用率乘动作优势，目标为 iid30/state33；保护集含 22,545 行。LP 与两种 BP 残差均已在原 177 世界全部 76,984 状态上评价。[RA3]

| 相对 E6 的每 law 根结果 | 根改善 / 相同 / 退化 | 全状态相对 E6 退化 | 平均根增量 independent / learned |
| --- | --- | ---: | --- |
| 根导向 LP | 4 / 173 / 0 | 0 | +0.005988804 / +0.006210268 |
| BP ReLU 与 BP linear | 1 / 176 / 0 | 0 | +0.002615204 / +0.002673959 |

LP 改变 11 个动作，两种 BP 各改变 2 个，后两者最终全部策略与价值相同。但原 R3 floor 仍未通过：LP 为 5／4 个负根和 436／430 个负状态，BP 为 6／5 个负根和 446／440 个负状态。LP 优化硬约束下的 L∞，BP 优化带 L2 的软平方 hinge，二者不是同目标、同停止条件的竞速。原 LP 172 iterations、CPU 4.128856 秒；BP ReLU 为 10,000 Adam 加 10,077 次梯度调用、CPU 1.620312 秒，BP linear 为 10,093 次梯度调用、CPU 1.813797 秒。BP 以 ftol 停止，不能把约 4.6／5.4×10⁻⁹ 梯度宣称达到 10⁻¹² 的 gtol。[RA3]

为判断能否去掉这些梯度步骤，本轮另对同一个 BP 目标做解析求解与实际精确检查。令目标特征为 x，所需边际为 ℓ，保护行为 `hᵢ·u≤bᵢ`，原固定 λ=10⁻⁸。忽略保护罚项时，唯一闭式点是

\[
u_0=\frac{2\ell}{\lambda+2\|x\|^2}x,
\qquad L_0=\frac{\lambda\ell^2}{\lambda+2\|x\|^2}.
\]

实际恢复原 H、b 和目标字节后，完成全部 22,545 个有理点积、1,938,870 个精确系数乘积；1,130 行违反保护、21,415 行严格满足、0 等式。L₀≈1.73165×10⁻¹³ 只是忽略保护的下界，完整原目标在 u₀ 处约为 6.39135×10⁻⁶，远高于保存 BP 末点约 7.24×10⁻¹¹。整个检查本体 CPU 10.630499932 秒，含恢复与精确验证，不能当作直接编辑内核与训练的速度对比。[RANKACT]

保存的第一条反例更进一步排除了所有目标方向缩放。其 b>0、C=hᵀx>0 且 b−hᵀu₀<0，所以

\[
\frac bC<\frac{2\ell}{\lambda+2\|x\|^2}<\frac\ell{\|x\|^2}.
\]

沿 `u=αx` 达到目标要求 α≥ℓ/||x||²，保护却要求 α≤b/C，两者不相容。该推论直接利用保存反例，没有再运行求解器，排除的是整条目标方向射线，不是全部 86 维编辑。[RANKACT]

原全部 bᵢ>0 还使 ReLU 与 linear 的保护 hinge 完全相同；全局最优点必须满足 xᵀu>0，故两种残差在本次软目标上具有同一个唯一全局最优点。这解释了为什么没有必要把二者当作截然不同的函数类继续重复训练；它不证明两条优化轨迹一致，也不把已停的数值 BP 末点认作精确最优。[RANKTHEORY]


## 七、HeptaRuntime 原生 WSP 子系统

### 7.1 已实际具备的组件

已有研究入口包含保存参数的 HIA 读出、整数稳定筛查、F32 patch、原始权重恢复、精确 KKT 验证、有限 DAG 价值门，以及真实 stdio MCP 的编辑／验证／拒绝／回滚链。成功和失败请求的同 key 重放、部分 head 预算用尽后恢复完整父模型，均有前序实际记录；它们绑定特定保存 H/Q 合同，不代表完整 Actor 或生产 incumbent 已接入。[old]

本轮新增 real319 V3：

| 项目 | 实际结果 |
| --- | --- |
| 原生目标 | hia_fixed_q147_rows_v1，复用已验证 ELF |
| 状态／读出行 | 319／957 |
| RN64 乘法／加法 | 45,936／46,893 |
| 完整实际与参考 frame | 各 974,912 B，逐字相同 |
| threshold／suffix | 216／192 |
| 旧 inverse／projection 来源接合 | 18,117／9,093，原字匹配 |
| 新 ELF 加载／目标调用 | 1／1 |
| 新 Actor、DP、训练、旧核重跑 | 0 |

完整 frame SHA256 为 0638adbd63565cdd24050da373c95abb762db3c3c1106624e6bd948c3ceaccd6。输入、guards、只读区、mapping 生命周期及原浮点环境检查通过。[H319]

前两次在原生调用前失败：V1 错把活跃 95 族要求为覆盖全部三行；V2 把全部 threshold 误计为 suffix 的 192，真实为 216。失败和成本保留。V1＋V2＋V3 的 child 与 parent CPU 合计 **5.527524750 秒**；内部计时不重复相加。

该输入的 Q1..3 来自原 563a 顺序读出，只有 Q0/4/5 来自 E6 保存分数；其中 785 个 continuation 词与 E6 不同。故不能把这项组件资格称作整个 E6 模型原生复现。完整原件 14,191,197 B 已保全，代码与结果推送到 runtime 提交 e96704e0de51df0eaaba0cda6de7935071136dc8。[H319]

### 7.2 中点与聚合：功能验证和真实输入组合

中点分子 N 与 rank 区间聚合已推进到实际原生功能验证。V2 复用同一 71,696 B ELF，0 新编译／汇编／emit／verify，完成 24 次 cut 和 16 次 aggregate；23 次成功、17 次预定拒绝均与参考一致。实际和参考完整 frame 各 513,024 B，SHA256 `69258339238ef603b76a5826a1352bf73a5e4646f5863442fd79ac35489028d7`，全 u64 词和浮点环境逐项通过；120 个 mapping 全关闭。[H40]

V1 的导入集合失败保留，V1＋V2 累计 parent＋wait4 CPU 为 3.401802687 秒；V2 自身为 1.310407590 秒。局部 target CPU 记录 0 是计时分辨率限制，不能写成计算免费。全部 230 件输入、33 件公开结果及原始完整归档已保全并推送 runtime d6d04c5277e16ae1167211bf3bfe19a3d3addbe5。[H40]

真实输入组合 V2 已完成：9,093 次新 cut 包含 8,901 条 product 和 192 条 bias；每条完整输出中的 480 B 请求与原 H26 实际输入相同之后，才复用其保存投影输出。95 次新 aggregate 各处理完整 319 状态，30,305 组局部 inner/outer 区间、95 组全局区间和整个工作区逐字一致。27,564 个映射全部关闭，9,188 次完整返回和浮点环境记录通过。[HREAL]

95 个 active family 的全局 inner/outer 区间均非空，52 个原几何空族保持原状态。这仍是各单坐标族的结果，没有选取模型候选。原事件完整保留 M/T/C，但当时未计算其独立参考；V68 的新事件已补齐下述范围。V1 曾把 family 报告 SHA 与 geometry 文件 SHA 错当成同一种身份，V2 分开核对这两项来源并通过实际执行，原数据和 ELF 没有改变。

V2 父加 wait4 CPU 为 4.372928749 秒，V1 失败为 1.848726229 秒，累计 **6.221654978 秒**；事后全字复核及打包另为 1.698218366 秒 CPU。完整原件 63 成员、6,773,258 B 已存 Library，24 件公共源码／结果已推 runtime 56654535 并全文回读。完整原生规划编排、可回滚候选、实际质量及 owner 事务接合仍须继续完成。[HREAL]

单坐标区间聚合与高维共同 Q147 求解也不是一件事。某坐标在其余参数固定时的完整可行区间，可以支持有限编辑原语；不能把许多这样的区间直接拼成独立盒，宣称共同修改仍成立。

V68 唯一执行的独立实现直接将有限 F64 原字解为 I(w)=value(w)·2^1074 的整数，用合并 ±0 的单调 rank 得到前驱，再构造完整中点、分子和分母。它不导入原生成器、limb helper、Fraction 参考或旧 checker。M/T/C/N/D 五个208B槽各9093全匹配，完整544B输出和1040B工作区也全匹配。实际27279次解码全为normal，未新增零/次正规边界覆盖；没有新native、编译、投影、模型或训练。[HMTC]

新事件子CPU0.886544999秒、父CPU0.477590847秒，合计1.364135846秒；含归档至终末前wall1.371796894秒。五页完整参考共14,985,584B，19成员原ZIP15,066,377B。原V1、V2和这次三项父/子CPU合计7.585790824秒，不含全项目与其他收尾成本。源码、协议、全部原件与报告已发布runtime d88c1a2；闭合的是原真实cut中间态独立语义，完整规划与NDU仍未闭合。[HMTC]

### 7.3 Agent 闭环

```mermaid
flowchart TD
  A["固定模型与执行来源"] --> B["定位根可达的行为缺陷"]
  B --> C{"共同权重条件可行？"}
  C -->|否| B
  C -->|是| D["生成隔离参数候选"]
  D --> E{"存储与行为验证通过？"}
  E -->|否| F["保留或恢复父版本"]
  E -->|是| G{"完整 NDU 门通过？"}
  G -->|否| F
  G -->|是| H["发布新模型版本"]
```

图示为目标闭环；当前各组件的实际覆盖范围见上表及剩余 blocker，不能从流程图推定全部已实现。

系统保留六个明确步骤：绑定 checkpoint/源码/张量/后端；从根分布和首次分歧定位优势；把目标和保留条件编译成共同权重约束；生成隔离候选；验证存储、行为、根值、风险和费用；通过后生成新版本，失败保持或恢复父版本。

REA 模型检查与权重 patch/restore 工具提供部分工件能力，但张量目录读取不等于理解内部电路。研究 MCP 消费链与生产模型指针切换分属不同事务，HIA 程序 generation 的 adopt/rollback 也不能代替模型 incumbent 切换。


## 八、NDU：能力改善、风险和费用

### 8.1 以仓库原始递归目标为准

已读主分支 NDU_FBSDE_SPEC 的对象不是任意一个“平均回报减费用”的标量 head。原过程包含输出／价值状态 P 与递归效用 U：

\[
dP_t=b_\theta(t,P_t,O_t,\mathrm{COST}_t,R_t,A_t)dt+\sigma_\theta dM_t^P,
\quad dU_t=-f_\phi(t,\ldots,U_t,Z_t)dt+Z_t\,dM_t^U,
\]

并以 `G(P_T,Y_T,J)` 给出终值。相关噪声回归满足 `ZΣ=B`，只有 Σ=Δt·I 时才可直接写 B/Δt。直接权重编辑需要把模型参数、物理状态、hidden、Belief 和成本状态共同放入增广状态，用动作 a 与权重控制 v 共同影响过程；固定 Q 的 LP 只解了其中一个受限控制片段。[NDUSPEC]

在明确采用固定评价 law 和相应标量效用的子任务时，设部署初态分布为 μ、候选策略为 π，可以专门定义

\[
J(\pi)=\mathbb E_\mu[V_\pi]
-\lambda_{\rm risk}\mathcal R_\mu(\pi)
-\lambda_{\rm latency}C_{\rm inference}(\pi)
-\lambda_{\rm storage}C_{\rm storage}(\pi)
-\frac{C_{\rm synthesis}+C_{\rm verification}}{m}.
\]

系数、风险定义和复用次数 m 必须来自实际任务合同；这一特定记账式不替代原 FBSDE，也不代表已经选定系数或完成全局优化。LLM 生成费用、失败候选和验证成本不能填零，也不能与嵌套子计时重复计费；同一成本若已进入递归状态，不再另扣一次。[NDUSPEC]

### 8.2 根收益、尾部风险与每次调用费用

固定 law 下，令编辑集 B 的首次命中概率为 p。两策略在首次进入 B 前可耦合；范围 R 的有界路径指标期望差不超过 Rp，首达/重置事件概率差不超过 p。原 p=0 时，局部价值修复不能改变原根分布。新残差每次调用都运行时，其执行成本不能乘以零而消失。[old]

对重复 reset 系统，非负事件间折现核 K 需满足谱半径小于 1，才有

\[
V_{\pi'}-V_\pi=(I-K_{\pi'})^{-1}A_\pi^{\pi'}.
\]

有限 DAG 自动幂零；循环系统必须另证收敛。Belief 改变 learned law 时，原固定 law 价值证据不能照搬；模型自报概率提升也不能替代独立 law 的真实效果。

本轮六点定理提高了有限、已曝光环境中的根价值可行性；仍需共同参数、旧门、费用和未见环境，才可能构成净 NDU 提升。当前没有全参数、全架构、全环境的全局最优性结论。

仓库的固定有限世界还保存了一个直接反例：在 old33_00_old_00 的 368 个状态中，E6→联合控制 C 把 independent 均值从约 0.23607 提高到 0.47737，失败概率从约 0.35697 降至 0.17631，但固定费用从 0.05 升到 0.17，两者仍为 7 次调用。两种失败概率均超过 5%，最差 5% 损失完全落在失败尾部，因此 CVaR95 从 1.05 增至 1.17。均值改善与尾部风险恶化同时成立。[CVAR]

在该例按 episode 抛硬币混合两策略，任意正的 C 权重仍增加这项 CVaR；不能对两条最终回报直接作线性插值来代替混合分布的尾部计算。有限 DAG 上，若完整增广状态的条件回报分布满足一阶随机占优，才可用反向归纳保护相应单调效用／风险指标；只保护均值的 Bellman 残差不够。[CVAR]；[NDUTHEORY]

根导向三臂还给出费用边界：按保存的平均收益与调用数，LP 对两个 law 的每次调用盈亏平衡增量约为 0.00134673／0.00139651，BP 约为 0.00058957／0.00060280；若要求每个根都不退化，则存在“根收益零、仍增加调用”的世界，统一正额外单价的容许上界就是 0。这些条件性界没有把实际 LLM 成本、部署延迟或价格系数填成已测值。[RA3]；[NDUTHEORY]

### 8.3 STOP 表示限制与主分支的新风险结果

当前固定终点分数为 STOP=0、Q4=1−2p、Q5=2p−1，所以两个提交分数的最大值为 |2p−1|≥0。只编辑 Belief 权重不能让 STOP 获得严格正选择间隔；p=1/2只有平局。共同分量 c=(Q4+Q5)/2 固定0，Belief只改变差分 d=2p−1。风险弃权若要求有间隔，必须允许 c+|d|<0，并同时约束continuation；这是表示条件，不能靠在原结构内多训练补出。[MAIN68]

固定根CVaR的拉格朗日终点项可写为 R−λ(L−η)₊/(1−α)，其中L=−R、η为实数、λ≥0，根部另加λ(r−η)。累计费用须进入支付；全局风险目标不能用任意局部惩罚替代，也不自动等于原递归NDU。主分支16个主合成例与6个预算中止例已独立对照，真实305世界仍未执行。[MAIN68]

固定241世界的联合C相对E6两law平均增益约0.1235/0.1280，两law各70根CVaR95恶化。新64中independent有2负根、300负状态，两law各21根CVaR95恶化；robust_A虽对E6无负根/负状态，仍有32个IID根全零增益，并对R3退化。四个候选都未通过冻结综合门。完整构图与策略表容量应单列，不能冒充同容量权重编辑；已曝光的新64不能再次称未见验证。[MAIN68]

## 九、资源与剩余 blocker

V65 的正常接口检查确认 Colab 可用，Kaggle 返回 HTTP_ERROR／ready=false，后者不等于凭据失效。V67 已进一步完成一次真实 Colab 科学请求：冻结私有源码和输入，经正常计划、一次执行、完整 collect 与 release，状态 COLLECTED。原科学过程为上述精确 rank19 诊断，0 新训练／前向。8 件 artifact 与两份日志全字节核对，三个原分片重组 1,147,247 B 归档；首次并发读取发生的 6 个 SSH 连接关闭错误保留，降到三路只读后收取成功，没有科学重跑。[CLOUD]；[ROWACT]

| 原目标 | 当前状态 | 关闭所需的实质结果 |
| --- | --- | --- |
| Pocket4 权重与训练谱系 | 最新只读状态与原字已核；父子B障碍及同checkpoint历史capture已定位 | 原capture逐层绑定、保护统计、新forward窗口、成熟观察及同候选收益 |
| 最新方法复现 | SCAN九臂、Post-Cutoff三臂、零单元编辑、正常Colab满秩已完成；同目标ridge/Adam方案已定 | 双方向实际末点、保护覆盖、同目标成本与独立未见检验 |
| 六世界根修复 | 抽象严格改善已证明；首次候选拒绝；共同 LP 无末点；无一行／二行精确障碍 | 识别多行结构或过紧子域，取得可行存储候选及实际 Actor／价值结果 |
| 全状态价值保护 | 三处一步包络冲突实际确认，当前根不可达 | 新全域构造或明确可行域，保留原失败 |
| 状态／首达／Reset 编辑 | 语义与部分表示上界建立 | 动态候选及闭环质量，不能用 head 资格替代 |
| HIA 原生规划 | 行、逆像、投影、40例功能、真实9093 cut＋95聚合及独立M/T/C/N/D验证通过 | 完整规划编排、候选来源链与owner事务接合 |
| NDU 全局目标 | 原 FBSDE 合同、根暴露、费用界和实际 CVaR 反例已核 | 共同动态控制、实际成本、未见环境及完整净目标改善 |
| 生产自主采用与回滚 | 研究事务有实际成功和失败恢复 | 独立生产采用合同及实际验收 |

这些条目只在有真实结果时关闭。没有创建每小时续研任务，也没有用空转或单一长实验代替推导。后续按固定输入、唯一候选、完整结果和失败保留推进，不把执行时长或源码审阅当作成功。

## 十、来源与复核入口

本版新增结果分别推送 GitHub，完整原始归档保存在 Library。以下链接对应具体结果，历史逐轮细节仍可从固定版本全文及专项目录追溯。

[old]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25fbc74bac9cf031516336359bb7e9736cfc5378/qualification/wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md
[MAIN68]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d15e4511fa96727dca02c25ae6cc18b04a4e2931/qualification/wsp_research_continuation_20261220_v68_6016/main58f88_review/Main58f88_Research_Integration_and_Weight_Edit_Directions_ZH.md
[HMTC]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/d88c1a2ff3cfe3772d49c4ebe2634851c14064a4/qualification/wsp_hia_cut_mtc_afteronly_20261221_v68_6016/README.md
[D161]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25fbc74bac9cf031516336359bb7e9736cfc5378/qualification/wsp_bp4_exact_recovery_original_audit_20261218_6016/README_ZH.md
[D128]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/802e5881e451611028f5075e64ad4876c2ab9a87/qualification/wsp_bp4_five_endpoint_fresh128_20261218_6016/results
[KKT]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25fbc74bac9cf031516336359bb7e9736cfc5378/qualification/wsp_exact_active_set_q147_20261218_6016/README_ZH.md
[R177]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25fbc74bac9cf031516336359bb7e9736cfc5378/qualification/wsp_research_continuation_20261220_v62_6016/rootreach177_actual/REPORT_ROOTREACH177_ACTUAL_ZH.md
[SIX]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25fbc74bac9cf031516336359bb7e9736cfc5378/qualification/wsp_research_continuation_20261220_v62_6016/six_root_repairs/SIX_STATE_ROOT_CLOSURE_POLICY_THEOREM_V62_ZH.md
[MATH]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45792a755664842b17816e0f74b45e7cf871f530/qualification/wsp_research_continuation_20261220_v62_6016/independent_math_addendum/Hepta_Six_State_And_Three_Conflict_Actual_Sign_Addendum_ZH.md
[WCA]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45792a755664842b17816e0f74b45e7cf871f530/qualification/wsp_research_continuation_20261220_v62_6016/weightcode_pinned_review/Hepta_WeightCode_Paper_And_Pinned_Code_Independent_Review_ZH.md
[WC]: https://arxiv.org/html/2611.25476v2
[POST]: https://arxiv.org/html/2612.26234v1
[HAR]: https://arxiv.org/abs/2612.29121v1
[TOOLS]: https://arxiv.org/abs/2612.27474v1
[ASPIRE]: https://arxiv.org/abs/2612.29914v1
[P4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0a508e1c493884c2e84ad03e6f317bb3a88ce843/qualification/wsp_research_continuation_20261220_v67_6016/representation_diagnostics/Pocket4_Readonly_Refresh_V67_Public_Summary.json
[P4G]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11ce5c38852a9186db80ffa31c2b8f8c23655600/research/wsp_pocket4_effective_geometry_20261221_0b80/README_ZH.md
[C3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25fbc74bac9cf031516336359bb7e9736cfc5378/qualification/wsp_research_continuation_20261220_v62_6016/three_conflict_all_legal_actual/REPORT_ZH.md
[H319]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/e96704e0de51df0eaaba0cda6de7935071136dc8/experiments/weight/hia_fixed_rows_real319_byte_composition_source_20261221_v1/actual_v3/ACTUAL_REPORT_ZH.md
[CLOUD]: https://chatgpt.com/library?file_id=libfile_fde3_f-1058840113488191a99fdbb68abcbef8_8da960a3c0b48191a74898256d846263&account_id=personal
[CONST]: https://chatgpt.com/library?file_id=libfile_fde3_f-09f18173314c81919d93c9bb8434c305_8da960a3c0b48191a74898256d846263&account_id=personal
[POSTACT]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d07ab11c093e93f689898b181f6562ba9d91ae9/qualification/wsp_research_continuation_20261220_v65_6016/postcutoff_three_arm_actual/Hepta_PostCutoff_River_Three_Arm_Actual_And_Qualification_Failure_ZH.md
[Q147ACT]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d8a6f13b957c22c22551d48fd5240d8ef8048145/qualification/wsp_research_continuation_20261220_v63_6016/q147_single_lp_negative_actual/afteronly/REPORT_Q147_SINGLE_LP_NEGATIVE_ZH.md
[ZERO]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5c63403176439f56c49a4ef8b4aef5c3dc5b449/qualification/wsp_research_continuation_20261220_v64_6016/unused_unit_one_edit/Unused_Unit_Gradient_Lock_And_One_Edit_ZH.md
[ZEROV2]: https://github.com/TrillionniumFoundation/hepta-runtime/tree/d18c6d7547a4a3ee8957b799ecee88a29b1c4df6/experiments/weight/unused_unit_single_edit_source_20261221/v2
[ZEROACT]: https://chatgpt.com/library?file_id=libfile_fde3_f-5ef121884c488191bc9fbff052742b97_8da960a3c0b48191a74898256d846263&account_id=personal
[RA3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f53bcaba29b65087c9fcf2f8fc4faba33a0ffd95/research/wsp_root_aware_three_arm_20261221_0b80/root_aware_edit/README.zh.md
[RANKACT]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d07ab11c093e93f689898b181f6562ba9d91ae9/qualification/wsp_research_continuation_20261220_v65_6016/same_objective_rank_one/Rank_One_Same_Objective_Actual_ZH.md
[RANKTHEORY]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d07ab11c093e93f689898b181f6562ba9d91ae9/qualification/wsp_research_continuation_20261220_v65_6016/same_objective_rank_one/Rank_One_Same_Objective_Theory_ZH.md
[H40]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/d6d04c5277e16ae1167211bf3bfe19a3d3addbe5/experiments/weight/hia_midpoint_rank_aggregate_qualification_20261221_v1/retained_elf_v2/ACTUAL_REPORT_ZH.md
[NDUSPEC]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f53bcaba29b65087c9fcf2f8fc4faba33a0ffd95/docs/learning/NDU_FBSDE_SPEC.md
[CVAR]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f53bcaba29b65087c9fcf2f8fc4faba33a0ffd95/research/wsp_risk_control_planning_20261221_0b80/Case_Report_ZH.md
[NDUTHEORY]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d07ab11c093e93f689898b181f6562ba9d91ae9/qualification/wsp_research_continuation_20261220_v63_6016/ndu_and_storage_theory/NDU_Distribution_Action_Gates_And_First_Passage_ZH.md
[JOINT]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5f64fe661b0dc8490dfe785855daa095b97f1c12/qualification/wsp_research_continuation_20261220_v63_6016/q147_joint_robust_lp_negative_actual/afteronly/REPORT_Q147_JOINT_ROBUST_LP_NEGATIVE_ZH.md
[HREAL]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/56654535cd4bac4a1c5ca4f656fe0c3eaaab6202/experiments/weight/hia_real9093_cut95_aggregate_20261221/actual_v2/Hepta_HIA_Real9093_Cut95_Aggregate_Actual_V2_Report_ZH.md
[ROWSPACE]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/27d58661d48647f51869d001218004a905011f75/qualification/wsp_research_continuation_20261220_v66_6016/representation_theory/Training_Rowspace_Weight_Editing_Theory_ZH.md
[MONTH]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/27d58661d48647f51869d001218004a905011f75/qualification/wsp_research_continuation_20261220_v66_6016/representation_theory/WSP_Representation_Claims_And_Month_Domain_ZH.md
[METRIC]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1a8fcc54112bd962736c868de2bef55ff4390476/qualification/wsp_research_continuation_20261220_v66_6016/representation_theory/Representation_Gauge_And_Functional_Metric_ZH.md
[ALTER]: https://arxiv.org/html/2612.16706v1
[OPPOSED]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0a508e1c493884c2e84ad03e6f317bb3a88ce843/qualification/wsp_research_continuation_20261220_v63_6016/q147_exact_opposed_unresolved_actual/afteronly/REPORT_Q147_EXACT_OPPOSED_UNRESOLVED_ZH.md
[ROWACT]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fe5cf254626f4507fd866a69c1ce07dfdd0b4871/qualification/wsp_research_continuation_20261220_v67_6016/rowspace_colab_actual/Hepta_River_Training_Rowspace_Actual_Full_Rank_ZH.md
[P4ALTER]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/7361a9fbcc6160dcd3a9b629869293dc897dac14/qualification/wsp_alter_pocket4_readonly_v65/Hepta_ALTER_Pocket4_Readonly_Source_Adaptation_ZH.md
[PARENT]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/07d535c95fd6d2b0b267a31542778d31b4300031/qualification/wsp_research_continuation_20261220_v67_6016/lora_parent_anchor_theory
[MONOTONE]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0a508e1c493884c2e84ad03e6f317bb3a88ce843/qualification/wsp_research_continuation_20261220_v67_6016/representation_diagnostics/Full_Rank_And_Monotone_Edit_Quality_Limits_ZH.md
