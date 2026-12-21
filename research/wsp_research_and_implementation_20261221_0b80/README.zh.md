# Hepta Weight-Space Programming：实际权重、方法复现、因果定位与原生实现

**状态：持续进行。已完成事件见下文；新六臂确认和在线接口衔接另按冻结协议推进。**

日期：2026-12-21。当前文件在研究事件完成后整理；具体观察时间与算力成本以各事件协议、原始结果和回执为准。报告区分本轮实际运行、以前已保存的结果、条件数学推导和仍未成立的目标。

## 一、必须区分的模型与评价对象

| 对象 | 实际规模与角色 | 本轮证据 |
|---|---|---|
| Pocket4 HeptaTrader / Laya | 321,908,995基础参数，另有3个温度buffer值；实际adapter 2,379个F32因子参数 | 基础文件完整哈希、实际parent/child绑定、有效矩阵与精度界 |
| Hepta E6 joint-policy-v1 | public43+mass33+bank9；85→48→4 tanh，共4,324个学习参数，另有固定物理工件与decoder confusion | 完整固定世界、根价值、逐状态价值、动作、解析语义与原生数值检查 |
| 新WAIT残差门 | 87个F64字、696bytes；扩展程序结构，alpha固定1 | 与同参数族BP对照、177开发世界、64验证世界 |
| 官方WeightCode SCAN | 803,975参数；编辑明确词元对应的输入/输出语义行 | 固定官方代码与模型版本的一次真实程序重放 |

这些对象没有自动的一一映射。SUBMIT/WAIT/READ/REPAIR不是Laya的PRICE/ACT，二元终点符号不是金融Call/Put，研究任务价值不是交易PnL。下面给出的每项改善或失败都保留其父模型、评价law和数据来源。

## 二、Pocket4：实际训练状态和可改权重

在11:48:35–11:50:44美国东部时间的读取中，训练守护服务存在，实际训练worker为0。控制器为HOLD_NEW_TRAINING_FORWARD_WINDOW，累计COMPLETED=114、FAILED=2、RUNNING=0、ADMITTED=0。当前最后候选的训练结束时间是11月4日17:15:00.959 EST，注册为NO_FORWARD_TRIAL、future_observations=0。114个job分别从配置父模型启动，不能解释成114代累积演化。

PRICE最多32条唯一训练行、64次AdamW更新；辅助ACT最多40条唯一行、80次独立AdamW更新。ACT标签表示冻结父答案正确则ACT，否则ESCALATE；不是买卖方向，也不是交易权限。

基础model.safetensors实际完整流式读取643,835,514bytes，SHA256为9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204。当前adapter为9,988bytes，SHA256为94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0；父adapter为52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73。文件分别读取前后稳定，不把它们称为跨文件原子快照。

| 可改层 | 因子形状 | 有效支持坐标 | 实矩阵相对变化 | 条件FP32物化上界 |
|---|---|---:|---:|---:|
| scorer.1 | A:2×768，B:4×2 | 3,072 | 0.000308449516 | 0.000308458238 |
| scorer.3 | A:1×768，B:1×1 | 768 | 0.004688384198 | 0.004688503888 |
| act_head.2 | A:1×64，B:2×1 | 128 | 0.001662791511 | 0.001662822433 |

三层完整矩阵直和的全局相对变化为0.000331335063，上界0.000331344231；满足单层0.005、全局0.0025预算。scorer.3已用约93.8%的单层预算。这里的global分母是三个被编辑的完整矩阵，不是321M全模型；因子范数也不能替代有效矩阵范数。

实数矩阵预算用F16/F32精确二进制值的有理数运算核验。FP32界假设全精度RNE、渐进下溢、无溢出，覆盖声明的矩阵物化顺序；独立保存字节复核重建全部3,968支持元素。实际forward为base(x)+B(Ax)，本结果没有把矩阵物化界升级为两次线性层的前向等价或收益保证。

证据：[实际checkpoint审计](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/953db1f940126553a76dd13c92ee6f793d12d406/research/wsp_pocket4_checkpoint_audit_20261221_0b80)、[有效矩阵及FP32界](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/11ce5c38852a9186db80ffa31c2b8f8c23655600/research/wsp_pocket4_effective_geometry_20261221_0b80)、[独立复核与校准来源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/74c41eaa8fbbaba847cf1dbfe46e898e1be8feb4/research/wsp_allowed_information_robust_endpoint_20261221_0b80)。

## 三、最新WSP研究与实际复现

[作者WSP介绍](https://rikiyat.github.io/blog/weight-space-programming/)展示Agent编写程序、读取结构和权重、提出稀疏修改并评价的方法。其Qwen效果是作者报告，本轮新复现的对象是下述SCAN程序。[WeightCode](https://arxiv.org/abs/2611.25476)把这类任务组织为可执行程序。[12月16日WSP/GRPO分析](https://arxiv.org/abs/2612.25872)提示格式、解析和终止行为会显著影响分数；必须绑定评价和生成设置。

[ASPIRE，12月18日](https://arxiv.org/abs/2612.29914)提供解析子空间修改的新方向；但固定官方仓库只有网站/媒体，没有完整G-Schur执行实现，本轮没有宣称完整复现。论文也包含梯度优化、Adam/AdamW和蒸馏，不能统称全程零梯度。冻结保护特征PhiC和目标PhiT时，允许子空间Z=ker(PhiC)，目标自由度为rank(PhiT Z)。旧单门的保护约束已经消去唯一输出幅度自由度，再调该幅度不能完成非零目标；仅适用于这个固定参数族和保护要求。

[REA官方项目](https://github.com/morluto/rea)可借鉴的是Agent驱动的工件检查和定位流程；其[模型文档](https://github.com/morluto/rea/blob/main/docs/model-artifacts.md)明确区分元数据检查与加载、解释权重和推理。它不是理解任意权重并保证提升的现成算法。

### 官方SCAN程序的实际重放

固定官方执行器297c24db4b63c09a78d3552ac5f90865eaf95c9a和HF revision 4c27541829737b8a4c438634d12792043409706d，运行公开centroid_meanrow_floor.py一次。新任务0/2,568→2,563/2,568（99.8053%）；旧任务996/1,000→996/1,000，没有新增旧错误。

程序将jump输入embedding和JUMP输出行设成walk/look/run三种已学语义行的均值，并用旧语法命令前向margin选bias。实际改257参数（约0.03197%），子模型语义NPZ哈希与作者相同。0梯度更新，本轮没有新的LLM程序搜索。

零梯度仍有数据和计算成本：程序用13,203条无jump命令作前向校准，另有诊断。按固定源码重建20次forward调用、22,396行求值；不是独立样本量或实时counter。编辑wall238.197秒，完整重放wall313.527秒，四线程累计CPU942.239秒；下载和环境准备单列。

这验证了已识别语义载体上的稀疏修改确实可执行且有效；没有证明任意黑盒checkpoint都存在同样可定位向量，也没有证明Hepta收益或相对BP的普遍计算优势。

证据：[SCAN重放](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0779382175f1eb4c7e5ffe5652c5a3e90b9b4b36/research/hepta-wsp-weightcode-scan-20261221-0b80-r1)、[ASPIRE来源及子空间分析](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9b4a4d95a4b055a599a0ba9934c7d08eb98da3cf/research/hepta-wsp-aspire-finite-rank-20261221-0b80-r1)。

## 四、六模块的实际因果定位

| 模块 | 已核实的作用路径 | 这次能够支持的判断 |
|---|---|---|
| 状态表示 | public43、mass33、bank9；固定物理工件和观测likelihood先形成表示，再进入48个tanh单元 | 只改4,324个网络参数不能改变固定mass/bank；物理8个raw参数及表属于另一个受约束编辑对象 |
| First-Passage/Reset | 当前任务预测终点sign(X6)，观测在完成边界进入；物理reset、GRU reset、图首次到达是不同对象 | 未发现足以认定原first-passage/reset实现错误的新证据，不能拿不同事件的公式反例冒充代码bug |
| Call/Put双通道 | 当前SUBMIT0/1支付为1−2p与2p−1 | 这个二元终点任务互补正确；first-hit含survival需3分量、独立ever-hit可能需2或联合4事件；金融Call/Put还未绑定 |
| Belief | 网络第4输出经sigmoid；另有bank[7]对应合法历史下终点预测 | A/B消融能定位学习概率头、解析模型误差和停止规则的耦合；不能直接用评估器truth替换 |
| Continuation Q | WAIT/READ/REPAIR与提交共同竞争合法argmax | 局部Q修复未必影响根；重接正确终点概率仍可能因旧continuation分数而降收益 |
| NDU | 质量、费用、owner、generation、归一化、价格共同绑定 | 未定价只能报告任务毛收益；线性读出最小范数不等于全权重空间NDU最优 |

原接口weight_edit.rs是固定仿射特征下的两次重正交QR，支持256特征、16输出、512约束。最小Frobenius范数结论只针对该线性问题。planner_weight.rs在缺少pricing/context/cost时明确Unpriced，不能自动转成生产激活。源码与历史工件身份在[模块审计](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e2998ee822fe858a4d3e14d75234f667a66941d9/research/wsp_root_aware_three_arm_20261221_0b80/module_audit)中固定。

## 五、直接编辑与BP：开发改善、验证失败都完整保留

旧87字WAIT门在最初597缓存行改变4个动作。精确访问概率检查发现这4点从根均不可达：局部状态改善、根收益严格为0，额外计算正定价后净收益下降。相同门扩展到177世界、76,984状态后，两种law各出现12个负根，仅1个正根。局部样例成功没有迁移。

新门先找父策略有正根暴露、两law均有正优势的目标，设置22,545条有害状态保护，再在相同87字参数族比较LP和两个梯度方案。LP用L∞最小化和硬线性约束；BP分别用ReLU/linear平方hinge加L2，10,000步Adam后L-BFGS-B。两BP最终策略相同，不能算两次独立复制。

| 事件/候选 | 世界数 | 平均根增益 independent / learned | 负根数 independent / learned | 正根数 independent / learned |
|---|---:|---:|---:|---:|
| 旧局部门 | 177开发 | −0.00833552 / −0.00779633 | 12 / 12 | 1 / 1 |
| 新LP门 | 177开发 | +0.00598880 / +0.00621027 | 0 / 0 | 4 / 4 |
| BP两个方案 | 177开发 | +0.00261520 / +0.00267396 | 0 / 0 | 1 / 1 |
| 冻结LP门 | 64验证 | −0.01358674 / −0.01352339 | 2 / 2 | 0 / 0 |
| 冻结BP两个方案 | 64验证 | 0 / 0 | 0 / 0 | 0 / 0 |

原64世界在生成时对4,240个历史世界去重，32 IID/32 OOD，一次固定随机tape，没有重画、再拟合或择优挑样本。LP改变29个动作，在每个law都有51个负价值状态、2个负根；两个BP在全部64世界均不改变动作。LP应拒绝；BP没有严格收益提升，额外执行若正计价也不能通过净收益门。

这组比较保持父模型、参数族、标签池和评价器一致，但LP与BP目标和实际计算预算不同，不能用它证明优化器普遍优越。LP构造wall4.1347秒，BP两臂分别1.6261、1.8249秒；也没有证据说直接编辑总是更快。LP在开发集仍未满足R3逐状态地板，不能只换参照物掩盖失败。

### 同一新环境重放排除了数值生产环境差异

为区分运行环境与数据泛化因素，本轮将固定177+既有64共241世界放到同一ROG数值环境，重做210,800次完整Actor调用、316,200次门计算和2,410次精确DP。CPU48.193秒、wall48.237秒、RSS70,132KiB。全部可比较Q、belief/logit、mass/bank、X85和门输出原字相等，五臂全部241动作和两law状态价值相等。

独立只读审计核验5,546项输出、17,547,000个F64字、527,000动作字节和1,054,000个规范精确值字符串。历史177的R3完整前向没有提供，不能声称这一缺失项逐字比较；其动作与价值完整可比。此重放不增加独立样本。结果SHA256为8df7beaab92be0444e1f1decf67750aa28e3097e6f577401d8ddf29f0b0584f2。

因此，此前开发收益与64验证退化并非由两次生产环境差异解释；泛化失败仍在，继续对同一开发约束加训练步数不是已经得到支持的修复。

证据：[旧门全177与暴露分析](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b192c609cb984105f37621f48444afd2273ffe42/research/wsp_root_exposure_20261221_0b80)、[三臂开发实验](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e2998ee822fe858a4d3e14d75234f667a66941d9/research/wsp_root_aware_three_arm_20261221_0b80)、[原64验证](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5fad6655a29e6204fe75c998d69f29d959a72b92/research/wsp_root_aware_fresh64_20261221_0b80)。

## 六、解析Belief重接：标签与Continuation

A仅在父动作已提交时用bank[7]重选标签；B替换两个终点Q后重新argmax。两者是程序连接修改，不是只改原4,324权重。

| 候选 | law | 平均根增益 | 正根 | 负根 | 负状态 |
|---|---|---:|---:|---:|---:|
| A_submit_label | independent | +0.01886246 | 26 | 4 | 660 |
| A_submit_label | learned | +0.01490556 | 30 | 0 | 0 |
| B_terminal_Q | independent | +0.02123347 | 34 | 18 | 3716 |
| B_terminal_Q | learned | +0.01593886 | 37 | 15 | 3073 |

在177开发世界、76,984状态上，A改4,898动作、B改8,361。A的模型调用数、continuation次数、完整访问概率及任务费用不变，354个根的占用加权奖励差恒等式通过。共享CPU5.17788秒、wall5.19228秒，0新Actor/训练；两候选均未通过双law质量门。

bank[7]与learned后验最大差4.44e−16，首选标签全一致；A全部改标局部收益为正。对independent，最大差0.0613637，1,938状态首选标签不同，363次A改标局部收益为负。曝光最大差不能当未来统一误差界。

B相对A在每个law都有15个负根。反例：真实p=0.6、立即提交价值0.2、继续获完美信息扣费后价值0.5。旧Q_CONT=0.15、旧终点分数0.02时选择继续；只修正终点概率为真值，会改成立即提交，价值下降0.3。局部概率完全正确仍可能整体变差。

A若使用真实条件多数类且保持停止和费用，完整二元支付条件一阶随机占优；但新增执行费用必须另计。learned下147个零收益根仍不支持统一正额外费用下逐根净收益不降。一般NDU不能由局部MSE或平均任务值代替。

证据：[A/B完整事件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/133fec51d7697fd752d901dec13ff5a7ca2ba613/research/wsp_semantic_endpoint_rewire_20261221_0b80)、[误差及收益推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/38815f206a1dc83e02c6d30a9dbb322208ba2c9e/research/wsp_action_support_ceiling_20261221_0b80/NDU_Endpoint_Rewire_Proof_and_Error_Bounds_ZH.md)、[Continuation反例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b254c4787de06cbeb8fe9ff98e53af2a84d3be18/research/wsp_action_support_ceiling_20261221_0b80/Continuation_Consistency_and_Priced_Advantage_ZH.md)。

### 合法信息域与原校准数据

已恢复固定历史训练归档的3,550成员，原64校准记录逐条匹配packet，重计counts=[[32,0],[0,32]]；平滑confusion与物理工件及E6相同。这是固定FullHX decoder对独立生成平衡校准包的预测，decoder没有在这64条上训练。

对固定模型、同一class-conditional iid packet生成族，两个类别各分配失败概率0.025，32次零错给误差上限1−0.025^(1/32)=0.108881160679；若从5个fit中按结果选择并要求整体95%覆盖，两类×5个fit需各0.005，上限0.152591506395。固定fit覆盖不能冒充选择后覆盖；也不自动覆盖OOD生成族。

Actor允许读取checkpoint物理表、confusion和当前公开历史。independent真实转移来自评价truth NPZ，不进入候选构造。现有校准样本只支持条件于其生成族的发射误差推论，没有给未知转移law建立可信集合。故不能把truth参数直接塞入修复再称无标签泛化成功。来源及原样本：[允许信息域审计](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/74c41eaa8fbbaba847cf1dbfe46e898e1be8feb4/research/wsp_allowed_information_robust_endpoint_20261221_0b80)。

## 七、表示可修复性、六臂开发与新确认

固定特征和合法动作掩码相同的状态，对同一个确定性网络必然产生同一动作。若这些状态的完整最优动作集合交集为空，仅改这个读出函数无法全部修复。本轮推导的定量下界为

Σs ws[V*(s)−Vπ(s)] ≥ min_a Σs ws[V*(s)−Q*(s,a)]。

证明允许第一步后的最优延续，因此结论来自比原网络更宽松的问题。需要完整并列最优动作及严格间隔；单一argmax不同、不同掩码或不同环境下的动作不同，不足以直接判为特征遗漏。真实根收益还要计入候选自身到达概率。

源码核对纠正了一个初步假设：pending只有source_tick/due_tick；观察可靠度由公开reliability[due_tick−1]决定，观察时刻就是due_tick。公开特征包含相关时间表和偏移，目前不能据此认定独立pending可靠度被遗漏。后续原字X85审计直接检验实际等价类及其最优动作集合。

完整推导见[表示与权重可达性界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/15083ba7bb3ada1b1353b2e0c4a5f3633aaeb9b4/research/wsp_action_support_ceiling_20261221_0b80/Representation_Repairability_Bounds_ZH.md)，其中分别处理随机策略、逐状态阈值、掩码排序和Lipschitz近邻。

原字别名审计已在ROG作业1a29a0d114d-d253-553c完成：固定241的105,400状态中有11,934组同world、同X85、同合法掩码的重复类，共24,752成员。完整最优动作集合、E6阈值、R3阈值及两基线较大值的可行动作交集均无冲突。395,534个合法Q由不变的V*重建核对，0新Actor/DP。这没有证明48维隐藏表示、有限线性头或真实交易状态足够；也没有证明各类的全部Q数值相等。

### 六臂的固定241结果

六臂为E6、R3、point-A、robust-A、terminal-B、joint-C。robust-A用选择后校准区间做33状态非负前向，仅在整个后验区间严格位于1/2一侧时改提交标签。joint-C从允许checkpoint和公开状态构造完整Q图，联合优化停止与延续；它使用完整有限表，容量和代价高于静态4324参数编辑。

源码冻结c479f00a91ba0ed3a9ffc0c2abea75904145c354b5f725d5e6a7c307ca465fbb。241世界共105,400状态，0新Actor，241次C最大化DP、1,220次新增legacy策略DP、1,672次合法复用、2,892次canonical DP及2,892份完整二元支付PMF。全部241自建图与learned图原字一致；所有395,534合法Q、间隔、完整最优动作集合都经独立witness检查。

| 候选 | learned平均根增益 | independent平均根增益 | independent负根/负状态 | 两law CVaR95恶化根数（learned / independent） |
|---|---:|---:|---:|---:|
| point-A | +0.016116 | +0.020218 | 5 / 947 | 0 / 2 |
| robust-A | +0.015518 | +0.019825 | 3 / 144 | 0 / 2 |
| terminal-B | +0.017820 | +0.022901 | 21 / 4,938 | 21 / 23 |
| joint-C | +0.123505 | +0.128018 | 0 / 859 | 70 / 70 |

表中均相对E6。joint-C两law均183正根、58零根；learned全状态相对E6/R3不退化，independent仍有859/846个负状态。相对R3两law均189正根、52零根，但CVaR各有83个恶化根。robust-A显著减少point-A的错误改标，校准区间仍未覆盖所有转移law偏差。四候选均未通过冻结的全部状态、两基线、风险及严格IID/OOD均值联合门。

### 另一次新64确认

在读取结果前，a714c7bbd11135c36fcad90563dea62dd31924fabb58b5aac2b9ebd34a31b203协议冻结全部六臂原字规则，只将旧采样历史4240→4304。一次131,072B随机带SHA256 e179087792bd9d1a4ecb080f418e0fe2ecda1e895d5c92cbae91cbdd2c52ad99产生32 IID+32 OOD，全64首提案通过历史排除，没有重复。历史总数4304→4368；所有世界和两law图先保存，再做Actor与候选，最后评价。

实际28,811状态、57,622完整Actor；64次C最大化、768次legacy DP、768次canonical DP、768份PMF及108,023合法Q witness。单次作业1a29a095d3c-d253-54f1，CPU28.95074秒、wall29.14059秒，四阶段均exit0，未重试/调参。

| 候选 | learned平均根增益 | independent平均根增益 | independent负根/负状态 | CVaR95恶化根数（learned / independent） |
|---|---:|---:|---:|---:|
| point-A | +0.010716 | +0.011538 | 1 / 265 | 0 / 0 |
| robust-A | +0.009112 | +0.010582 | 0 / 0 | 0 / 0 |
| terminal-B | +0.013517 | +0.013186 | 10 / 1,640 | 6 / 6 |
| joint-C | +0.126905 | +0.126523 | 2 / 300 | 21 / 21 |

表仍相对E6。robust-A两law各3正根、61零根，32个IID根全部零收益；对R3仍各有10负根、11个CVaR恶化根。joint-C learned为48正根、0负根，independent为46正根、2负根，两个负根均为OOD；independent最差根为−0.03923119549。对R3也有2负根/302负状态；两law各有23个CVaR恶化根。四个候选的整体冻结门再次全部为false。

这组结果支持完整延续规划能显著提高平均任务支付，也证明“开发集零负根”不能外推为新分布零退化。已曝光的新64今后只作为开发资料，不能重复称未见确认。

### 从完整支付分布解释尾部问题

按原协议顺序取第一个“independent均值提高且CVaR恶化”的案例，恰为ordinal0。E6与C的终点失败概率分别0.356966与0.176315；任务费用0.05与0.17，调用次数同为7。均值0.236068→0.477370，但最差5%全落在失败原子，CVaR95因此1.05→1.17。误差更少与尾部损失更大可以同时成立。

已证明CVaR对全回合策略混合的概率分布为凹：ρ((1−t)P0+tP1)≥(1−t)ρ(P0)+tρ(P1)。若某根C的CVaR高于E6，任何非零整回合启用概率仍使该根CVaR退化。原始PMF按最差质量截取后，又用独立阈值最小化公式精确核对两law×5个混合概率，10项全通过，0Actor/DP。

后续可在(state,累计费用)上固定η，以终端效用R−λ(−R−η)+/(1−α)做无梯度DP，或固定η求带hinge风险约束的占用量LP。静态根CVaR不是自动等价于现有递归NDU；转移law、真实价格和策略表示仍须另核验。详见[混合障碍与直接风险规划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0bdd1e25a4e0d2606841672a8b98d7736b7dde58/research/wsp_risk_control_planning_20261221_0b80/CVaR_Mixture_and_Direct_Planning_ZH.md)及[精确案例](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f53bcaba29b65087c9fcf2f8fc4faba33a0ffd95/research/wsp_risk_control_planning_20261221_0b80)。

## 八、HeptaRuntime中的实际原生实现

本轮已将部分数学操作接到实际HIA和Runtime入口，形成可运行的研究实现。

| 模块 | 已实际执行 | 有效范围 |
|---|---|---|
| 根可达性 | HIA整数DAG遍历，核验实际278状态和边界用例 | 原局部门四个修改状态从根不可达 |
| 87字LP门 | research HIA固定顺序FP64乘加、ReLU与Q更新 | 177世界76,984状态；461,904个Q字、全部动作和13,164,264中间字相等；质量拒绝仍保留 |
| A六路Q置换 | research v9借用缓冲区ABI，整数原字比较和置换 | 203次native；461,904个Q字及76,984动作相等；17拒绝用例均保持输出页 |
| A标量选择器 | 实际发布v8的artifact→context→candidate→verify→emit→evaluate | 213冻结用例、426次native，动作和拒绝码全部匹配 |
| 参数事务 | 既存原生stdio MCP的patch/restore与严格客户端准入 | 隔离80B夹具改写、拒绝、完整恢复，真实A证据错绑被拒 |

### 已发布v8功能验证

正式Agent ABI接受整数/布尔标量和一个标量结果。本轮实现action-only版本：九个u64原字拆为18个u32，避免JSON大整数失真；返回动作或拒绝码。源码使用已发布的16种整数/布尔原语，由正式后端直接发射，过程未调用LLVM、汇编器或外部链接器。

用例为177个实际根、12个按事前顺序选择的修改状态和24个边界行。每例四通道baseline/candidate的native/VM均等于冻结expected，200例正常动作、13例正确拒绝，0 mismatch。两个native子进程均exit0并确认终止。双方是同一Core，这次评价提供功能证据；模型质量仍以独立实验为准。

完整measurements 829,454B，SHA256 f0b0a1974d02eb7423ea33208903920a3b5e8f8e60399eea5f89e58bff8e4604；完整cost ledger 457,477B。v8模块返回动作，完整六Q写回仍属research v9接口。Core接纳、同Core身份等价、编码复导出和有限输入上的native行为，各自保留范围。

### 原生参数patch/restore事务

desktop现有63,676,760B hepta-runtime通过独立stdio MCP和隔离workspace完成事务。原生接口把80B safetensors夹具[1,−3]改为[2,−3]，改变2字节；客户端CAS切入自己的active文件后，用故意错绑的真实A证据触发六项拒绝，再调用原生restore，逐字恢复全部80B。原source和保留candidate完整不变。

真实A的独立law负根/负状态、未定价NDU及v9完整Q程序与live v8 ABI差别，分别触发准入拒绝。客户端assess还检查parent/candidate、generation/epoch、数值/科学回执和成本绑定，已通过22个结构/身份反例与3个非法JSON控制。

现有tensor patch支持F32/F16/BF16和至多1024元素；87字F64门与语义程序补丁需要对应正式入口。当前完成的是原生参数事务与研究客户端连通。服务端可信证据注册、强制质量/NDU门及生产原子切换仍待实现，客户端判断只授予其明确声明的研究资格。

证据：[LP原生数值](https://github.com/TrillionniumFoundation/hepta-runtime/tree/f3b7c04cc1471d53b688aa3bfeaecffad89eff44/experiments/weight)、[完整A的Q置换](https://github.com/TrillionniumFoundation/hepta-runtime/tree/2de95ad3cc21934ad4c5a02f5157aab30e9f8fa9/experiments/weight/hia_semantic_a_qswap_20261221_0b80)、[真实v8选择器](https://github.com/TrillionniumFoundation/hepta-runtime/tree/f170c71a319c2777bc0454c77dd3df3241de8db9/experiments/weight/hia_live_scalar_a_20261221_0b80)、[真实MCP参数事务](https://github.com/TrillionniumFoundation/hepta-runtime/tree/6d3cb6c9e5c203e328075000e5767193668c6ace/experiments/weight/native_entry_admission_rollback_20261221_0b80)。

## 九、Pocket4真实前向数据入口

13:22:30 EST的新采集片段有0条有效quote、43次SOCKET_CONNECT_FAILED。13:46:55预期tools.sock不存在；gateway反复以TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT退出并重启。13:56:11 execution服务为auto-restart、上次exit6，现场原因码IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID。

故障链为执行服务的重启追账一致性检查拒绝→网关readiness失败→工具socket缺失→采集连接失败。同一原因码对应多个journal/baseline检查分支，具体记录仍需可信成交/取消及现金checkpoint核对。模型权重编辑不能恢复这个数据入口。本轮保持服务、账本与交易权限不变。

完整时点和源码见[数据入口诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cf5ba6b3f1fc88cc1e38561c115cd63b4ac78fa8/research/wsp_pocket4_checkpoint_audit_20261221_0b80/Pocket4_Feed_Readiness_ZH.md)。离线评价持续推进，真实未来报价成绩需要现场数据恢复后取得。

## 十、成本与研究路线

零梯度表示没有通过反向传播更新参数，仍须计入程序搜索、权重读取、校准前向、规划、独立验证、部署准备及新增每步执行成本。本轮保留各事件账本，不把不同环境、线程数或未完整归属的成本简单相加。

| 已完成事件 | 实测CPU / wall | 计数口径 |
|---|---:|---|
| 官方SCAN重放 | 942.239 / 313.527秒 | 四线程累计CPU；环境准备另列 |
| 旧残差177评价 | 90.075 / 90.962秒 | 复用Actor，153,968门调用及两law价值 |
| 原fresh64确认 | 86.5995 / 86.8283秒 | 56,832实际Actor、85,248门、640精确DP |
| 同epoch固定241 | 48.193 / 48.237秒 | 210,800实际Actor、316,200门、2,410精确DP |
| 六臂固定241 | 38.93408 / 39.03888秒 | 0新Actor；全候选、双law、完整PMF与Bellman witness |
| 六臂新64 | 28.95074 / 29.14059秒 | 57,622完整Actor；64最大化与1,536策略DP，768完整PMF |
| A/B语义177 | 5.17788 / 5.19228秒 | 0新Actor；价值、占用与费用核验 |
| LP研究HIA固定177 | 7.10777 / 7.31318秒 | 分块数值核验；链接CPU另0.082917秒 |
| A研究HIA固定177 | 1.37867 / 1.49288秒 | 203原生调用及原字检查 |
| Pocket4有效矩阵读取 | 0.09797 / 0.10377秒 | 三层矩阵及factor；此前完整基础文件哈希另列 |
| 原生MCP回滚夹具 | 0.306 / 0.795秒 | 客户端事务；0模型实验 |

若每次使用毛收益为g，额外执行成本为c，一次准备成本为K，线性目标下N次使用的净优势为N(g−c)−K。只有g>c才存在有限摊销门槛N>K/(g−c)。不同公共世界的独立规划费用不能任意跨世界摊销；零收益根不能承受统一正新增费用。风险敏感NDU还须使用完整支付与成本分布。

当前路线是先用访问概率、动作支持及表示可行性定位问题，再利用解析belief与全Q一致性构造候选；将候选绑定模型、数据和数值环境，在冻结新世界及完整支付分布上检验，最后由同一身份绑定的Runtime实施或拒绝。现有证据支持这条可验证的工程路线，实际交易收益提升和直接编辑普遍优于BP仍待取得证据。
