# Hepta Weight-Space Programming：实际权重、方法复现、因果定位与原生实现

**状态：持续进行。实际Checkpoint、七臂196参数对照、精确QP与可达边界诊断、F64实际权重回滚、WeightCode/WeightLoop/CoreTab原程序重放均已完成。直接拟合的Hepta候选尚未通过冻结质量门；固定C构造已收回160世界，剩余145与完整审计继续推进。HIA风险hinge核仍有独立机器等价证明UNKNOWN。工程入口与方法复现的成功、实际收益不足、资源事件未知各自保留。**

日期：2026-12-21（America/New_York），综合报告第3版。当前文件在研究事件完成后整理；具体观察时间与算力成本以各事件协议、原始结果和回执为准。报告区分本轮实际运行、以前已保存的结果、条件数学推导和仍未成立的目标。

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

### 固定552行的实际父／子尾部重放

本轮把两批原capture的32条PRICE训练、40条ACT保护、480条已曝光PRICE历史行固定，共552行。对实际父／子各做552次PRICE+ACT尾部，复用原scorer1_input与pooled输入，0新encoder、0拟合、0权重编辑。父ACT为实际base层，子ACT包含后续适配器，因此它用于补足父预测基线，不能当同容量优化器对照。

| 固定数据 | 父正确 | 子正确 | 父平均交叉熵 | 子平均交叉熵 |
|---|---:|---:|---:|---:|
| PRICE训练32 | 1/32 | 1/32 | 2.3527058083 | 2.3504292292 |
| ACT保护40 | 20/40 | 20/40 | 1.8301577084 | 1.8300084954 |
| 已曝光PRICE480 | 28/480 | 28/480 | 2.3398695805 | 2.3376258785 |

全部552行的PRICE首选答案父子相同，paired wins/losses均为0。共同v2研究门下，两臂552行全为ESCALATE，研究成本均0.5。损失的小幅下降尚未变成这批数据中的准确率或动作收益。40保护行经过父正确性20/20选择，480也非独立自然总体样本；这些比例不能解释为线上准确率或交易PnL。

此次唯一正式事件仍记FAILED：全部1104次尾部完成后，严格CPU边界断言失败；保存原字的独立分析另发现264/552行内部ACT隐藏值超出预定NOOP门，最大绝对差0.00140380859375。其他五类张量、PRICE argmax与v2建议通过其各自门，不能替代完整NOOP资格。未改容差、未重跑原1104次。CPU9.260069秒、wall11.230028秒；完整raw、失败和来源已归档。见[实际552父子对照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8d9346d46b53ea37ce378628b5a525f4b07b6a3c/research/hepta-wsp-pocket552-parent-current-tail-20261221-0b80-r1)。

独立15步、0尾部的初始化探针观察到：该Pocket4环境在torch.__config__.show()之后首次打开/dev/kfd、/dev/dri及额外的/dev/accel设备描述符，cuda.is_initialized始终为false。原552源码在前向循环前调用同一配置查询；新观察给出了相容的设备打开路径，但原进程未记录子条件，不能回填其具体失败时点。探针CPU1.853769秒、wall2.867056秒。见[初始化探针与原源码次序](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/abe2af15d627a88a4706c1d11ba500e846a84662/research/hepta-wsp-pocket-torch-initialization-probe-20261221-0b80-r1)。

### 原W3权重族的精确不可达上界

对已保存的32条PRICE训练输入，本轮独立核验192个成对分数上界、三层完整F32预算及88个输入身份，总输入6,708,315bytes；没有重新求界、SVD、encoder、forward或拟合。31个原错误各有严格负的上界排除，即使给W3整个共享向量自由度，在原0.005层预算及剩余全局预算内也不能翻转到正确类别；唯一原正确行是row7。因此这个理想固定隐藏表示族的正确率上限为1/32。

这里的W3可用半径平方约4.33550635864e−6，父/当前原字满足核验。结论严格限于固定原H、理想合并线性层及声明的精确预算；不覆盖新的W1表示修改、实际未合并F32算序或其他世界。它解释了为什么继续在同一个窄输出族里优化可能始终只降低交叉熵、不能改变top1。独立检查CPU0.287059秒、wall0.396394秒，192项全部通过，原上界未重新计算。见[实际原W3上界核验](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d02476ce7671783849a7e57464abe9c14af0da1c/research/hepta-wsp-pocket-original-w3-upper-bounds-verified-20261221-0b80-r1)。联合W1+W3可达范围仍在推导，不能从这个受限上界直接推断整个网络不可修复。

### 19:52 EST 的状态复核

2026-12-21 19:52:32 EST（原记录2026-12-22T00:52:32.488325Z）只读复核：守护服务active，但ADMITTED=0、RUNNING=0，COMPLETED=114、FAILED=2。当前hold为HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE，原因含HOST_FULL_MEMORY_PSI_PRESSURE。候选和9988B adapter身份不变；本次643835514B基础文件只核stat，完整哈希来自先前审计，未冒称重新全量读取。

现场feed仍为CAPTURE_UNAVAILABLE：42次socket失败、0有效quote、valid ratio=0，最后有效quote时间未知。尚无新的未来窗口收益证据。本轮没有启动训练、修改生产权重或交易服务。见[最新状态与读取回执](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/491afc9faac5849b6bbd061eba4706c07b622a28/research/wsp_pocket4_status_20261221_1952_0b80)。

### 扩大输出族后的同目标对照

保存的32训练行与480已曝光历史行上，新增7×7列单纯形读出：49系数、42自由度，共享目标、初值与正则化。1024次块坐标更新与1024步PGD各有7168次投影。F32网格解精确Frank–Wolfe差约2.26308×10^-8，目标约0.74264270。0新encoder，2048次读出，CPU0.478秒、wall0.528秒。

候选训练32行13正确，480历史行115正确；仅用类别先验已193正确。原raw scorer是28/480，部署V3混合结果是193/480。只选raw作为弱基线会隐藏新读出相对强基线的退步。候选还有8项无限NLL，来自类别0的七个系数全零。见[同目标单纯形对照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5ad6b35cfcd21355f8b696d44a10ab39784d88cc)。历史行已曝光，不能充作新泛化成绩。

[512行正支持修复](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f5996d92271289e1ffaaf02869bf1bea23ab5020/research/hepta-wsp-uniform-affine-saved512-20261221-0b80-r1)随后按事前固定的均匀仿射式直接修改49系数。8项无限NLL全部消除，512个首选类别全部不变；480行Brier约0.800177588948→0.800177572473，改善约1.65×10^-8，仍弱于先验约0.795143。准确率仍115/480，NLL约1.8820也弱于先验约1.7040；训练Brier略变差。

这是概率正支持修复，不能写成准确率或NDU突破。0新encoder/拟合/DP/原生运行，实际3584个七项点积，CPU0.192秒、wall0.260秒；先前49个原生整数返回独立归档。新矩阵属于新的F64概率族，不冒称仍在原F32网格内。

## 三、最新WSP研究与实际复现

[作者WSP介绍](https://rikiyat.github.io/blog/weight-space-programming/)展示Agent编写程序、读取结构和权重、提出稀疏修改并评价的方法。其Qwen效果是作者报告，本轮新复现的对象是下述SCAN程序。[WeightCode](https://arxiv.org/abs/2611.25476)把这类任务组织为可执行程序。[12月16日WSP/GRPO分析](https://arxiv.org/abs/2612.25872)提示格式、解析和终止行为会显著影响分数；必须绑定评价和生成设置。

[ASPIRE，12月18日](https://arxiv.org/abs/2612.29914)提供解析子空间修改的新方向；但固定官方仓库只有网站/媒体，没有完整G-Schur执行实现，本轮没有宣称完整复现。论文也包含梯度优化、Adam/AdamW和蒸馏，不能统称全程零梯度。冻结保护特征PhiC和目标PhiT时，允许子空间Z=ker(PhiC)，目标自由度为rank(PhiT Z)。旧单门的保护约束已经消去唯一输出幅度自由度，再调该幅度不能完成非零目标；仅适用于这个固定参数族和保护要求。

[REA官方项目](https://github.com/morluto/rea)可借鉴的是Agent驱动的工件检查和定位流程；其[模型文档](https://github.com/morluto/rea/blob/main/docs/model-artifacts.md)明确区分元数据检查与加载、解释权重和推理。它不是理解任意权重并保证提升的现成算法。

### 新的Agent诊断工具与基线成本

本轮另外读取了[WSP-Harness作者说明](https://huggingface.co/blog/jpacifico/fanning-the-sparks-of-weight-space-programming)与[固定源码be98196](https://github.com/jpacifico/wsp-harness/tree/be98196fec246322dedb87738a337e7d5162dcd9)。它把分支归因、激活反事实patch、从中间位置重新生成、目标/控制漂移与特征检测交给Agent操作。detector把样本分成构建/检查两半，使用均值差或带ridge的协方差白化方向；这是有校准数据的统计定位，并非模型能从裸权重直接读出任意语义。它没有自动保证某个编辑有效。

作者案例需要单独核算数据曝光、校准、生成与工具调用；一次pass可含至多512次生成或1024条teacher-forced文本，并非统一算力单位。源码/文章已审，未在本轮运行其大模型，因此作者报告不能计作Hepta复现。它对Hepta的可借鉴点是把“定位某通道”落实为可重放的对照和局部干预，而非仅让GPT描述张量。

另读取了当前Library中的[已保存Radar记录重聚合报告](https://chatgpt.com/library?file_id=libfile_fde3_f-0ac417eef2148191bf1ba10f21f419c2_8da960a3c0b48191a74898256d846263&account_id=personal)。这是另一个已完成事件的13份原JSON、1,440题和34,560个索引排列的评分复核，0新模型/权重搜索。MATH原thinking为7.6%、修改后thinking为50.0%；但原模型4答案一致性已经50.7167%，平均8,243 tokens，修改后单答案约21,861 tokens。这个结果要求认真比较同生成策略与成本，不能直接把7.6→50.0全部归因为权重获得了新推理能力。它与本轮SCAN实际程序重放、196参数实验是三个独立对象。

截至本轮再次读取，ASPIRE仍是12月18日v1。附录明确包含机器人蒸馏、mirror/depth、speaker等AdamW更新，进一步支持把其解析子步骤与梯度训练总流程分开。早先“官方仓库只有网站/媒体”的描述只绑定当时固定仓库快照，不由本次网站读取失败推断当前所有代码仍未发布。

### 官方SCAN程序的实际重放

固定官方执行器297c24db4b63c09a78d3552ac5f90865eaf95c9a和HF revision 4c27541829737b8a4c438634d12792043409706d，运行公开centroid_meanrow_floor.py一次。新任务0/2,568→2,563/2,568（99.8053%）；旧任务996/1,000→996/1,000，没有新增旧错误。

程序将jump输入embedding和JUMP输出行设成walk/look/run三种已学语义行的均值，并用旧语法命令前向margin选bias。实际改257参数（约0.03197%），子模型语义NPZ哈希与作者相同。0梯度更新，本轮没有新的LLM程序搜索。

零梯度仍有数据和计算成本：程序用13,203条无jump命令作前向校准，另有诊断。按固定源码重建20次forward调用、22,396行求值；不是独立样本量或实时counter。编辑wall238.197秒，完整重放wall313.527秒，四线程累计CPU942.239秒；下载和环境准备单列。

这验证了已识别语义载体上的稀疏修改确实可执行且有效；没有证明任意黑盒checkpoint都存在同样可定位向量，也没有证明Hepta收益或相对BP的普遍计算优势。

证据：[SCAN重放](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0779382175f1eb4c7e5ffe5652c5a3e90b9b4b36/research/hepta-wsp-weightcode-scan-20261221-0b80-r1)、[ASPIRE来源及子空间分析](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9b4a4d95a4b055a599a0ba9934c7d08eb98da3cf/research/hepta-wsp-aspire-finite-rank-20261221-0b80-r1)。

### 最新仓库新增的短程BP对照

本轮后续读取了仓库另一已完成事件[65fab9c：SCAN真实反向传播对照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/65fab9cbc89a2c2f62cfc8575caf0287ff106516/research/wsp_scan_backprop_comparison_20261221_a467)。它使用相同公开父模型、65条原经验，实际完成80次Adam更新、80次反向传播与8个候选。三个官方支持集按冻结训练CE选择保留父模型；额外same257支持集选择的候选在一次完整原NumPy读出中为新组合0/2568、旧组合996/1000，直接程序是2563/2568与996/1000。

same257与直接编辑虽都改变257坐标，L2改变量分别约0.07428和9.73960，方向余弦约−0.1187。该对照未匹配语义信息、查询预算或编辑幅度，也未完成作者完整8点网格与开发集选择。经验CE本来已约5.23×10^-9，继续降低它没有提供组合泛化信号。结果支持“相同坐标与更低局部损失不足以确保能力修复”，不能推出强训练基线普遍无效。

该事件由其自身协议、失败与计数绑定；这里只读新增已保存结果，没有重新运行80步或将其机器时间并入本轮SCAN重放。此前直接程序已查询全部1000个旧测试输入和299个新测试输入但未用这些测试标签，这种输入曝光也不能省略。Hepta的同目标直接/梯度比较继续以真实196参数实验为主。

### WeightLoop：原程序已重放，成本与梯度边界明确

[作者固定实现](https://github.com/limengran98/WeightLoop/tree/cbd76b57e6ecfc0be0fda3c797146cb06e82f7be)的seed17演示和18项原测试已经执行。演示使用75反馈点、150查询点，修改128个输出权重，隐藏层bias和标量输出bias原字未变。MSE约0.00464080645→0.00195880605，BU20近0→0.8476527，重新载入差0，18项测试通过。

演示没有BP，但测试套件包含80步Adam，整个执行事件不能称零优化。12个recipe与原基线完整保留，其中6个output/multilayer配对结果相同。原演示w0全零，初始隐藏层有限Jacobian也是零，故这次未展示隐藏电路修复。CPU0.972秒、wall0.985秒，0新外部LLM；完整物理前向次数未插桩。

ridge解析步和径向缩放在相应理想二次目标下有下降依据，但径向缩放一般不是球约束二次问题最优解。四种论文native adapters和Hepta真实迁移没有由此自动复现。见[本轮重放及数学审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0d19da41d8b47d216d84b03cbb0104c3a974bb37/research/wsp_weightloop_official_replication_20261221_0b80)。

### CoreTab：严格无拟合合同与实际搜索成本

[CoreTab论文v1](https://arxiv.org/html/2612.01168v1)和[CoreWSP固定源码](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/tree/996acb066e45753a0e597afefd0709a8b194ee98)已审。Agent可读开发标签和统计量、用20轮反馈直接构造稀疏网络；优化器和闭式多权重拟合被禁止。这一合同比允许ridge的部分WSP实验更窄，也仍有开发数据自适应。

作者报告30任务、4 splits、120网络，中位数238个非零W/b；预处理数值另记，238不是全部描述复杂度。构造耗80.5小时墙钟、2610万输出tokens、按标价1224美元。部分推理速度比较使用不同硬件，不能直接换成Hepta同条件优势。353270127B完整bundle和102006B小fixture已发布；旧TODO不能证明工件不存在。源码的600秒build限制是在返回后检查，完整梯度控制复现链仍有缺口。

本轮已在正式Colab CPU完成原churn round02的一次evaluate(full=True)：6次build、5次forward、6次AUC，原job正式收集并释放。CV AUC=0.9267693756411562、pooled=0.9097471665472306、五折AUC、34个网络F64字与预处理JSON均与作者保存内容相等。预选OFFICIAL_COMPATIBLE及额外严格内容门都通过；环境不是作者锁版本，未把成功后标准重命名。0新LLM/optimizer/test，3333前向行，CPU快照1.575848秒取于最终写盘前；完整main guard至archive/fsync约1.946609秒。作者未提供原逐行OOF logits，未声称这些3333行与作者原字相等。见[完整原程序重放与字节对照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9219c4e2a2f2415c69c470233372291d31dd61ad/research/hepta-wsp-coretab-churn-fixture-compatible-20261221-0b80-r1)及[合同审计](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a27c2d58566e3e969178138ad41fcdd77b19f1d0/research/hepta-wsp-coretab-contract-and-transfer-audit-20261221-0b80-r1)。13个原F64二进制文件的Git读取通道曾返错字节，额外发布lossless base64伴随文件并逐字回读；没有把原通道称通过。

### 12月21日Twig工作稿：语言、来源与浮点边界

[作者固定仓库a6136de](https://github.com/k-oconnor/WSPL/tree/a6136debe19d6bb1dc52828bebac1597322370e2)公开了12月21日工作稿、34张证据表的524899B归档、46个transformer构造程序和51项candidate身份。代码与文稿已读取并固定原字；截至本综合版尚未执行其重建或游戏，不把作者结果记为本轮复现。

Twig 0.4将循环、函数、线性求解放在构造时，推理只运行所得网络。`solve_readout`在捕获激活上解T u=1、P u=0，再用rank-one write更新投影；它是数据依赖SVD求解，不能称无需校准。源码显式记录父权重、层、layout、input/output角色、存储舍入和候选身份，适合借鉴Hepta的可回放编辑合同。[投影检查原节](https://github.com/k-oconnor/WSPL/blob/a6136debe19d6bb1dc52828bebac1597322370e2/paper/06-verification.tex)报告Twig与显式checked NumPy对472项决定完全相同；如果host把外层激活伪标成本层，两者都会接受，说明来源检查仍依赖可信捕获。

原transformer结果4081/6000来自一个被继续扩展的作者轨迹；五次练习后看到两架构成绩才选择继续transformer。非零attention权重尚无完整消融，不能由此证明attention贡献或普遍作者成功率。原语言证明覆盖实数affine/ReLU图，不包括浮点运行舍入；当前存储格式为F16/BF16/F32，不能直接替代Hepta F64合同。工程借鉴需独立实现并保留来源与许可证边界。

### 外部基准与本轮结论的关系

[BenchWeights](https://arxiv.org/abs/2611.37936)在有意植入缺陷、限制编辑量和反馈的条件下评估修复能力；不意味着任意生产checkpoint都具有同样稀疏的可定位缺陷。[Tool-use压力分析](https://arxiv.org/abs/2612.27474)及前述GRPO研究要求固定生成和解析合同。

原程序重放、Agent新搜索、Hepta实际编辑和只读数学审计分别计账。SCAN和WeightLoop提供本轮可复核正例；Hepta是否改善仍由自己的父模型、强基线、完整成本与独立评价决定。

## 四、六模块的实际因果定位

| 模块 | 已核实的作用路径 | 这次能够支持的判断 |
|---|---|---|
| 状态表示 | public43、mass33、bank9；固定物理工件和观测likelihood先形成表示，再进入48个tanh单元 | 只改4,324个网络参数不能改变固定mass/bank；物理8个raw参数及表属于另一个受约束编辑对象 |
| First-Passage/Reset | 当前任务预测终点sign(X6)，观测在完成边界进入；物理reset、GRU reset、图首次到达是不同对象 | 未发现足以认定原first-passage/reset实现错误的新证据，不能拿不同事件的公式反例冒充代码bug |
| Call/Put双通道 | 当前SUBMIT0/1支付为1−2p与2p−1 | 这个二元终点任务互补正确；first-hit含survival需3分量、独立ever-hit可能需2或联合4事件；金融Call/Put还未绑定 |
| Belief | 网络第4输出经sigmoid；另有bank[7]对应合法历史下终点预测 | 49字直接解平均改善但仍有负根/尾部退化；A/B分离学习概率、解析误差与停止规则，评价truth不进入构造 |
| Continuation Q | WAIT/READ/REPAIR与提交共同竞争合法argmax | 147字拟合降低自身目标却破坏development174可达边界；该例根损失全部来自Continuation而非终端 |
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

原字别名审计已在ROG作业1a29a0d114d-d253-553c完成：固定241的105,400状态中有92,582个不同原字X85，11,934组同world、同X85、同合法掩码的重复类，共24,752成员。完整最优动作集合、E6阈值、R3阈值及两基线较大值的可行动作交集均无冲突。395,534个合法Q由不变的V*重建核对，0新Actor/DP。

后续独立值审计还确认：每个重复类内的V*、全部合法Q及其gap精确相等；由类内数值跨度导出的误差下界全为0。原状态中唯一变化的字段是history。故在这批固定own-law世界中，没有检出“X85相同但所需最优值冲突”的表示障碍。它不证明48维隐藏层或有限线性头足够，也不覆盖独立真实law或Pocket4表示。完整证据见[原字X85与值别名审计](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0c07181633c1346a4beef6e43774371b84ff4eee/research/hepta-wsp-fixed241-representation-alias-audit-20261221-0b80-r1)。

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

### 四头压缩：七臂对照、精确QP和可达边界定位

固定W1、H48与解析核心，只修改147个Continuation Q字、49个belief字或联合196字。直接解与20/100/500/2000步PGD共享Gram、RHS、球约束和world-equal目标，比较的是同一个末层凸二次问题。177世界拟合、两个64世界组隔离审计；这些世界目前均已曝光。

v1的父输出原字失败已定位为前241世界矩阵乘法与后64世界显式求和的AST差异，随后按各自生产者绑定。v2遇inode限制，301世界/132478状态结果保留；v3只补4世界/1733状态，0重新拟合。完整失败和恢复链见[七臂对照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ee71992b317f7af6de27b6fd554d91e5303804c3/research/wsp_ownc_head196_comparison_20261221_0b80)。

| 候选 | own平均根增益 | own负根 / 风险恶化根 | independent平均根增益 | independent负根 / 风险恶化根 |
|---|---:|---:|---:|---:|
| Q147直接解 | −0.05181666 | 165 / 208 | −0.04545734 | 164 / 208 |
| belief49直接解 | +0.00682227 | 31 / 21 | +0.00941307 | 27 / 21 |
| joint196直接解 | −0.04396126 | 166 / 210 | −0.03477167 | 161 / 209 |
| PGD20 | −0.04418008 | 159 / 202 | −0.03524803 | 154 / 201 |
| PGD100 | −0.04787079 | 172 / 214 | −0.03815281 | 165 / 213 |
| PGD500 | −0.04396126 | 166 / 210 | −0.03477167 | 161 / 209 |
| PGD2000 | −0.04396126 | 166 / 210 | −0.03477167 | 161 / 209 |

均值沿原legacy根价值口径，风险为完整PMF的CVaR95。七臂均拒绝；belief49均值改善伴随负根/尾部退化。joint196与PGD500/2000在134211状态的动作完全相同。

[实际精确QP审计](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e487315222cf4c4400308b0c27ab33eb4a667676)以保存F64精确有理数和整数Bareiss检查四个49维块的A−I/2048正定性。joint196目标约−0.01996171494518245，离受限全局最优的上界约5.14891×10^-15；PGD2000约6.55259×10^-19。CPU约0.769秒、wall0.775秒，0拟合/前向。因此求解精度不足不能解释该目标的端到端失败。

[保存因果诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/928d13efaf144b373169080e5778ca9c830dfaa5/research/wsp_head196_saved_causal_diagnosis_20261221_0b80)以0新模型/DP/PMF核验305世界：8540个首次分歧身份、610个父regret、2135个候选regret及4270个terminal/Continuation分解全部通过。development_174/state18的父Continuation1被改成Continuation2，首次分歧概率1。父9个可达状态全部teacher最优，候选11个可达状态中5个非最优。根损失约0.74022084全部来自Continuation，terminal为0；independent贡献约−0.69573778。双方calls都是7，风险仍恶化约0.22。四头MSE和全状态非最优计数下降，仍破坏关键可达边界。

joint196的两law平均根增益均负、平均调用增量均正（约+0.91379/+0.91264）。对“平均任务价值−非负每调用价格−非负摊销编辑成本”这一明确目标，它被父策略严格支配；不外推为所有NDU。

#### 六组表示冲突的量级

[费用通道定位](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fb62276bd763c49fc44b86c4b835bc2aa2a8bd56/research/wsp_hidden_alias_cost_channel_20261221_0b80)复核6组13成员：8个配对的X85只有index3 charges不同，W1[:,3]的48权重全零，384个W1·ΔX精确为零；无需tanh饱和解释。完整teacher最优集合虽无交集，共同行动的最小最大regret很小：

| 世界与组 | 全部状态 | 最小最大teacher regret |
|---|---|---:|
| development000第一组 | 29、46 | 2^-54 ≈5.55×10^-17 |
| development000第二组 | 35、52 | 2^-54 |
| development001 | 14、20 | 2^-56 ≈1.39×10^-17 |
| development077 | 30、31、37 | 2^-56 |
| development114 | 5、8 | 2^-54 |
| previous_validation056 | 5、8 | 2^-55 ≈2.78×10^-17 |

这些精确微差不能解释约0.74根损失，也不能据此要求扩大模型。它们不等于实际网络regret，亦未证明一个全局仿射读出可同时实现各组共同行动。原精确门没有加容差。费用对风险决策仍有独立意义：固定全局eta的hinge效用会随已支付费用改变终端相对STOP的评分，风险中性剩余收益则常消掉共同费用。

下一提案固定belief、H48与原q147参考差，分别投影到reward-safe和reward+固定父根eta的hinge-safe约束。以父动作为锚点，返回父动作只算恢复基线。canonical父value、真实边费用、全部合法路径和F64实际算序必须一致绑定；费用势检查与后续求解分别冻结，准备完成不计为质量改善。

### 仓库新增：完整MLP训练与表示传输的第二次确认

继续读取最新main时，另一路已发布[16模型第二批确认](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9e86064ce7fa839fe51383535d8a32cc687e4c8e/research/wsp_e6_transport_confirm64_20261221_a467)。它比较4个实际端到端MLP训练产物、8个保持E6隐藏层的闭式读出传输、2个READ49及E6/R3。完整模型家族先冻结，随后一次取得32 IID+32 OOD的新世界；这些结果现在已经曝光。

8个传输和4个BP模型相对E6的两law平均任务效用全部为负。两个传输改善各自较弱教师的平均效用，仍落后于E6；两个READ49根指标严格零变化，虽有4个动作改变但不在根路径上。A2在前一批independent均值+0.03301，第二批−0.02134，未复现首批正均值。8个传输在开发177的平均根效用也都下降，不能把失败全部归因于未见域。

这补足了不同于本轮同末层PGD的真正全MLP BP对照，但比较问题不同：8个传输以已经训练的4教师为目标，须计入教师成本。10,000次Adam更新对应原训练CPU29.7653秒；8次传输拟合CPU8.0894秒另有307936教师前向；不能把后者当成从零无训练取得同能力的成本。

另一个关键发现是风险聚合方式。B2/1e-3传输的independent平均逐世界CVaR改善约−0.02138，等权混合CVaR却恶化约+0.04685。成本下降主要来自更早提交，所有模型根STOP仍为0；不能据此推断弃权学得更好。预先冻结的44项比较没有一项确认总体正均值；两轮置信界也没有被拼成未经调整的全研究95%保证。

该报告给出了固定16候选族内的有理数NDU价格区域，例如零风险价格时，independent每调用价格超过约0.015828后，某些较低效用、较少调用的传输可以胜过E6。价格尚未绑定生产测量，且这里只是该固定候选族的条件包络。本文只读整合这一已完成事件，未重复它的训练、新世界或DP。

### 从完整支付分布解释尾部问题

按原协议顺序取第一个“independent均值提高且CVaR恶化”的案例，恰为ordinal0。E6与C的终点失败概率分别0.356966与0.176315；任务费用0.05与0.17，调用次数同为7。均值0.236068→0.477370，但最差5%全落在失败原子，CVaR95因此1.05→1.17。误差更少与尾部损失更大可以同时成立。

已证明CVaR对全回合策略混合的概率分布为凹：ρ((1−t)P0+tP1)≥(1−t)ρ(P0)+tρ(P1)。若某根C的CVaR高于E6，任何非零整回合启用概率仍使该根CVaR退化。原始PMF按最差质量截取后，又用独立阈值最小化公式精确核对两law×5个混合概率，10项全通过，0Actor/DP。

对这个固定费二元案例还推得明确阈值：q≥5%时CVaR95=1+f，否则为f−1+40q。若费用保持0.17且要求CVaR95≤1.05，失败率必须降至不超过4.7%；当前independent约17.63%，需要约73.34%的相对错误削减。仅降至10%仍不能改善该尾部。两law的闭式混合与原10项精确值全部一致，0Actor/DP。见[固定费用风险阈值](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d136f4e4c7447333a905257d6d39fc8e0e0ae12c/research/wsp_risk_control_planning_20261221_0b80/Case_Report_ZH.md)。

后续在(state,累计费用)上固定η，求带hinge风险约束的有限占用量问题；对偶支持oracle由exact DP实现，保留所有上下界及未解项。静态根CVaR不是现有递归NDU的自动等价形式；转移law、真实价格和策略表示另核。数学入口见[混合障碍与直接风险规划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0bdd1e25a4e0d2606841672a8b98d7736b7dde58/research/wsp_risk_control_planning_20261221_0b80/CVaR_Mixture_and_Direct_Planning_ZH.md)。

### 真实风险预检的Colab失败与下一项结构检查

优先通过HeptaRuntime正式路由提交的唯一305世界支持预检，在私有归档上传阶段失败。36条绑定阶段记录与对应控制源码一致显示：archive_put/archive_upload抛ConnectionError，科学wrapper尚未执行；后续FileNotFoundError来自未建立的状态文件。没有305世界支持展开结果，没有资源完成凭据，也没有第二次执行。正式路由仍为RECONCILIATION_REQUIRED/UNKNOWN。一次只读stage-inspect观察四个对象在该次读取中不存在，不能据此重试、释放或修改账本；当前正常释放及历史固定范围清理条件均不适用。

[原始失败与控制来源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9650de84ba78485c0185843f030391a2e996b794/research/wsp_allowed_risk_preflight_20261221_0b80)保留全部绑定、协议和归档。后续全DAG风险oracle先在小型合成图上对照完整策略/混合枚举，真实预检不会改用另一账号或本地重新启动来掩盖UNKNOWN。

### STOP、风险偏移和有限执行概率

[行动几何推导与精确检查](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/491afc9faac5849b6bbd061eba4706c07b622a28/research/wsp_action_geometry_risk_20261221_0b80)已把终端结构写清：原STOP=0，两提交分数为±(2p−1)，故实数意义下STOP只有p=1/2时可获平局，无法形成有严格间隔的弃权区域。浮点sigmoid可能有平台，但依赖具体舍入实现，不能把条件数学界当作NumPy exp已获正确舍入证明。

固定全局eta的风险效用把两提交相对STOP的分数改为±A(2p−1)−rho，其中A≥1、rho≥0，弃权条件为|2p−1|≤rho/A。其宽度由已支付费用、风险倍数与全局eta决定；它是结构变化，不能假装仅靠更准的belief自动获得。对固定父策略，所有新策略可达状态的均值优势非负、同一根eta的hinge优势非正，足以保持根均值和CVaR；该条件保守而非必要。

固定C的信息收集路径后，只优化终端提交/STOP保留概率，已得到按有限eta枚举的一约束box LP。每个候选eta最多一个分数控制，完整枚举和精确可行性后才记OPTIMAL。[首个正式Colab批](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/649bffe6e3d1b06f157d96bec204ba399126d515/research/wsp_fixed_c_terminal_305_controller_20261221_0b80/first_real_colab_batch)的16世界、57个eta已全部完成并核封，科学child CPU0.451210s、wrapper wall0.555926s；原路由外层execute约78.598s另列。构造完成不代表独立law和完整305最终门已通过，全部参数封存后才进入审计。截至本版，c00..c09共160世界、555eta已收集并验证；c10原资源分配事件按正式观察退休，历史分配结果仍为UNKNOWN且旧请求不得回放。v4仅将剩余145世界映射到新资源请求，科学代码、输入和门保持；root已核138项字节/轴检查，完整独立审查后按正式资源门继续，不从局部160宣称305全部通过。

[分数控制执行推导](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e6ef0de0a13fd9df9d15a08bb0ec1e5f66c7bb5e/research/wsp_fixed_c_terminal_305_controller_20261221_0b80/fractional_control_mathematics)还给出不可忽略的边界：概率3/4的+1、1/4的−1，以x保留该提交、否则STOP，均值x/2、CVaR95=min(1,5x)。若要求均值≥1/30且CVaR≤1/3，唯一可行为x=1/15。固定有限个公平随机bit只能实现二进有理概率，无法精确实现1/15；无限拒绝采样虽可精确，具有不同的最坏终止合同。因此分数LP可行不能自动升级为有限无环HIA控制器在无裕度门下可执行。

固定策略的完整剩余损失分布还能直接写成ReLU风险bank：G(f)=sum p_k ReLU(f+ell_k−eta)，权重来自解析分布而非拟合。质量量化使用显式总变差和价值误差界，margin不足则不接纳。当前三版奇数权重HIA原子已通过Core准入和编码核对，最后的独立Core→机器返回等价均在60秒限额内UNKNOWN；0native/VM评价。此前已经通过的196参数字核不能替代这个新风险核的证明。三次完整失败证据、来源固定与质量量化误差界见[风险hinge原生证明状态](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3a9273936ce54529b2a370a338aed99d863026a0/research/wsp_risk_hinge_compiler_20261221_0b80)。

### 全局NDU：混合尾部与确定性直接构造

[本轮新推导和独立精确检查](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/92ae30808e83e2de9daf9c642c99aa8cfef5caef/research/wsp_global_ndu_risk_construction_20261221_0b80)证明：逐世界均值/CVaR门全通过仍可使混合CVaR95从1/10升至19/100；共享父混合阈值eta0的聚合hinge门才对应这一充分条件。它与第二批64的实际风险聚合反向现象一致，但反例不是该模型重新运行的结果。

固定信息收集路径C、终端到达权重、提交方向与单一概率律，只优化平均回报−线性调用成本−κCVaR时，候选η取所有损失原子即可；每个η按终端仿射系数的正负直接选择提交或STOP，至少存在一个确定性全局最优控制。所有零系数按冻结规则STOP。此结论要求κ≥0、0≤α<1、固定共同摊销，不涵盖硬均值/风险门、多个law的minimax、共享表示耦合或任意权重族。

已唯一完成108个固定目标、648个独立顶点评价、125个四分之一网格和48个区间结构检查，全部精确Fraction通过。参考按排序截取尾部，不与候选共用η公式；CPU0.348秒、wall0.680秒，0真实模型/DP/PMF。原305实验未改门，这个可构造特例尚未转为生产NDU提升。

## 八、HeptaRuntime中的实际原生实现

本轮已将部分数学操作接到实际HIA和Runtime入口，形成可运行的研究实现。

| 模块 | 已实际执行 | 有效范围 |
|---|---|---|
| 根可达性 | HIA整数DAG遍历，核验实际278状态和边界用例 | 原局部门四个修改状态从根不可达 |
| 87字LP门 | research HIA固定顺序FP64乘加、ReLU与Q更新 | 177世界76,984状态；461,904个Q字、全部动作和13,164,264中间字相等；质量拒绝仍保留 |
| A六路Q置换 | research v9借用缓冲区ABI，整数原字比较和置换 | 203次native；461,904个Q字及76,984动作相等；17拒绝用例均保持输出页 |
| A标量选择器 | 实际发布v8的artifact→context→candidate→verify→emit→evaluate | 213冻结用例、426次native，动作和拒绝码全部匹配 |
| 参数事务 | 既存原生stdio MCP的patch/restore与严格客户端准入 | 隔离80B夹具改写、拒绝、完整恢复，真实A证据错绑被拒 |
| v8准入核 | 两个纯整数导出，128/108个u32参数 | 128次native、128次VM共256观察一致，真实A拒绝 |
| 实际adapter事务 | 实际9988B child的scorer.3.B单F32字修改与原生restore | 11次正式MCP调用，完整9988B恢复，隔离generation 0→1→2 |

### 已发布v8功能验证

正式Agent ABI接受整数/布尔标量和一个标量结果。本轮实现action-only版本：九个u64原字拆为18个u32，避免JSON大整数失真；返回动作或拒绝码。源码使用已发布的16种整数/布尔原语，由正式后端直接发射，过程未调用LLVM、汇编器或外部链接器。

用例为177个实际根、12个按事前顺序选择的修改状态和24个边界行。每例四通道baseline/candidate的native/VM均等于冻结expected，200例正常动作、13例正确拒绝，0 mismatch。两个native子进程均exit0并确认终止。双方是同一Core，这次评价提供功能证据；模型质量仍以独立实验为准。

完整measurements 829,454B，SHA256 f0b0a1974d02eb7423ea33208903920a3b5e8f8e60399eea5f89e58bff8e4604；完整cost ledger 457,477B。v8模块返回动作，完整六Q写回仍属research v9接口。Core接纳、同Core身份等价、编码复导出和有限输入上的native行为，各自保留范围。

### 原生参数patch/restore事务

desktop现有63,676,760B hepta-runtime通过独立stdio MCP和隔离workspace完成事务。原生接口把80B safetensors夹具[1,−3]改为[2,−3]，改变2字节；客户端CAS切入自己的active文件后，用故意错绑的真实A证据触发六项拒绝，再调用原生restore，逐字恢复全部80B。原source和保留candidate完整不变。

真实A的独立law负根/负状态、未定价NDU及v9完整Q程序与live v8 ABI差别，分别触发准入拒绝。客户端assess还检查parent/candidate、generation/epoch、数值/科学回执和成本绑定，已通过22个结构/身份反例与3个非法JSON控制。

随后把实际Pocket4当前9988B adapter复制到既有正式允许根下，完整核对源和snapshot。在model.scorer.3.B的F32[1,1]元素0，把当前字5107e93b替换为谱系parent的f75d813a；只有文件末尾9984..9987四字节改变。候选SHA为2e8d86f031e08ac0f4a12e134e01d289565909834942ac0dfdef2f5206af6312。客户端因缺少该候选的科学质量与NDU定价而拒绝，然后正式原生逆补丁逐字恢复全部9988B。11次MCP工具调用与完整转录均独立核验；0模型forward/fit/DP，不能将事务成功解释成改动有效。

恢复目标是当前child，不是整个9572B谱系parent。已有运行时配置和允许根未改变，二进制完整SHA已绑定但构建source commit尚未独立核验。该早期二进制的tensor patch当时只支持F32/F16/BF16和至多1024元素；后续F64发布与实际196参数资格见下节。服务端可信科学证据注册与强制NDU选择链仍未由此建立。详见[实际adapter往返](https://github.com/TrillionniumFoundation/hepta-runtime/tree/7771c16975141de0769036582182255dce990163/experiments/weight/pocket4_real_adapter_roundtrip_20261221_0b80)。

### F64 编辑入口与真实 196 参数回滚已完成

此前“F64 研究头仍缺正式入口”的工程缺口已补上。[HeptaRuntime 发布实现](https://github.com/TrillionniumFoundation/hepta-runtime/tree/323844955219b62b509b3e8b7bf3c1507b053544/research/wsp_f64_actual196_qualification_20261221_0b80)支持单张量最多1024个有限F64原字补丁、完整文件身份与逆向恢复；每元素用16字符的小端十六进制，不经过JSON浮点或F32。

实际192个W2字和4个b2字经14次MCP请求完成读取、父快照、两次patch、质量拒绝与两次restore。隔离活动版本0→1→2，最终完整2040B文件逐字恢复，父快照不变。两张量衔接和质量门由隔离主机编排，尚非跨张量原子提交或服务端完整NDU门。候选对应的305世界质量仍拒绝，0新增forward/DP/fit。

源码固定后，all-features完整测试2971通过/46跳过，no-default完整测试2926通过/34跳过，11项发布检查均符合预期。发布二进制27724608B、SHA256 `de2ac85fd52b4d5dd455451cc5f43a65a5652b37014e6220d78a13e7580ef9a6`；all-features测试命令本身exit0，但同一外层随后另一命令因空间不足exit100，这个外层失败完整保留；原临时目录/inode/namespace失败同样保留。成功事务wall0.286557s是事务时间，编译、完整测试和失败成本另记。

[真实196参数的HIA资格](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d86b215ad0e9cec57938f11330b9337a2bf45e80/research/wsp_hia_actual196_admission_20261221_0b80)另完成两个固定内核合计784次native与784次VM调用，全部原字与边界返回符合冻结期望。资格实验使用baseline=candidate，检验数值接口而非提升；两个核各有独立Core/object/最终ELF和五项SMT义务，结论限于声明的无符号、无环、单函数模型及调用前提。旧派生header与旧AXIS_BINDING完整原字仍未恢复；新2040B视图有独立新身份，没有冒充旧文件。

### 真实v8准入核与目标接口

本轮又把有界身份和质量判断移入正式HIA v8纯整数函数。两个导出比较完整256位摘要、u64代际、epoch、schema、计数、双law负根/负状态、数值资格及未知成本。原28条记录加4条独立epoch边界记录，共128次native与128次VM，256个观察全部等于各自冻结期望。真实A仍被拒绝：v9 Core/ABI不支持、independent退化、NDU未定价，并且原mean Fraction超出本u64有理数ABI。超界明确拒绝，不截断或转F64。

独立审阅发现旧Python参考对单边epoch缺失/空串漏记一个拒绝位，另立v2修正并保留v1；HIA本身已按声明语义比较。两个合成正控制只达到此有限研究合同的review-eligible。JSON解析、来源真实性与两次调用配对仍属客户端；该核没有自动给服务器新增科学质量强制权限。详见[原生准入核](https://github.com/TrillionniumFoundation/hepta-runtime/tree/93d2354d69fce84186f848bb8ab096e6918bdd0b/experiments/weight/hia_live_admission_gate_20261221_0b80)。

原六臂“全状态/根/尾部不退化”是研究protocol自行设定的严格门，不能冒称用户原始NDU的定义。已读HIA性能caller的objective metric只有latency_ns与artifact_bytes；private-ci的typed NDU另要求注册UtilityProfile、贡献轴、risk ceilings、resource与owner覆盖，再做可行性、Pareto及可选scalarization。后续风险规划会保留这个区别。

证据：[LP原生数值](https://github.com/TrillionniumFoundation/hepta-runtime/tree/f3b7c04cc1471d53b688aa3bfeaecffad89eff44/experiments/weight)、[完整A的Q置换](https://github.com/TrillionniumFoundation/hepta-runtime/tree/2de95ad3cc21934ad4c5a02f5157aab30e9f8fa9/experiments/weight/hia_semantic_a_qswap_20261221_0b80)、[真实v8选择器](https://github.com/TrillionniumFoundation/hepta-runtime/tree/f170c71a319c2777bc0454c77dd3df3241de8db9/experiments/weight/hia_live_scalar_a_20261221_0b80)、[真实MCP参数事务](https://github.com/TrillionniumFoundation/hepta-runtime/tree/6d3cb6c9e5c203e328075000e5767193668c6ace/experiments/weight/native_entry_admission_rollback_20261221_0b80)。

## 九、Pocket4真实前向数据入口

13:22:30 EST的新采集片段有0条有效quote、43次SOCKET_CONNECT_FAILED。13:46:55预期tools.sock不存在；gateway反复以TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT退出并重启。13:56:11 execution服务为auto-restart、上次exit6，现场原因码IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID。

故障链为执行服务的重启追账一致性检查拒绝→网关readiness失败→工具socket缺失→采集连接失败。后续15:09:13 EST观察服务仍在auto-restart，PID为0、累计重启49,250；15:16左右的四条最新日志仍为同一原因码。

本轮完整读取47,519条有效journal行、两种现金checkpoint、已安装二进制及构建manifest。在checkpoint截止时点后，指定agent来源只存在同一订单的意图、发送尝试、发送、接受和PreSubmitted共5条生命周期事件，没有execution或完成取消。固定catch-up源码会拒绝这种尚未完成、也没有有效零成交取消的序列；journal与代码相符，但这不是完整C++重放，也不是来自券商的权威当前订单状态。真实业务状态仍需可信对账才能恢复，不能直接删记录或跳过校验。见[完整重启生命周期审计](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/03f9ada9f061b26f2b8101c71f177ad16d9dcd27/research/wsp_pocket4_restart_lifecycle_20261221_0b80)。全部步骤只读，0生产权重、服务、账本或券商操作。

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
| 实际9988B adapter往返 | 客户端0.315 / 2.233秒 | 11次正式MCP调用，完整恢复；0 forward |
| 实际552父子尾部 | 9.260 / 11.230秒 | 1104尾部完成，但CPU与完整NOOP资格失败 |
| Torch初始化探针 | 1.854 / 2.867秒 | 固定15步、0尾部；配置查询后观察设备打开 |
| 原W3上界独立核验 | 0.287 / 0.396秒 | 192保存上界、3层预算；0求界/forward/fit |
| 四头v1失败 | 0.196 / 0.408秒 | 父输出原字不等；0教师/拟合/DP，hidden尝试1..368 |
| 精确QP检查器合成验证 | CPU在计时精度下0.0 / 0.000858秒 | 12功能检查；其后实际A/g审计另列 |
| 真实196拟合与同目标PGD | 3.1655 / 3.2782秒 | 七个冻结候选，0未见收益改善声明 |
| 真实保存QP有理数审计 | 0.769 / 0.775秒 | 四个49维块；0重新拟合/前向 |
| 保存196因果诊断 | 35.7787 / 39.912秒 | 0新Actor/DP/PMF，最大RSS181412KiB |
| WeightLoop原演示与18测试 | 0.9716 / 0.9851秒 | 演示无BP；测试另含80步Adam |
| CoreTab原churn round02 | CPU快照1.5758 / main guard1.9466秒 | 6构造、5前向、6AUC；3333前向行 |
| Pocket7×7读出对照 | 0.4775 / 0.5277秒 | 1024BCD+1024PGD；0新encoder |
| 512行概率正支持修复 | 0.1921 / 0.2601秒 | 3584点积；0拟合/新encoder |
| 固定C首16世界构造 | child0.4512 / wrapper0.5559秒 | 路由外层execute78.598秒另列，57eta |
| 全局NDU精确夹具 | 0.3481 / 0.6799秒 | 108目标、648顶点；0真实模型/DP |

若每次使用毛收益为g，额外执行成本为c，一次准备成本为K，线性目标下N次使用的净优势为N(g−c)−K。只有g>c才存在有限摊销门槛N>K/(g−c)。不同公共世界的独立规划费用不能任意跨世界摊销；零收益根不能承受统一正新增费用。风险敏感NDU还须使用完整支付与成本分布。

当前路线是先用访问概率、动作支持及表示可行性定位问题，再利用解析belief与全Q一致性构造候选；将候选绑定模型、数据和数值环境，在冻结新世界及完整支付分布上检验，最后由同一身份绑定的Runtime实施或拒绝。现有证据支持这条可验证的工程路线，实际交易收益提升和直接编辑普遍优于BP仍待取得证据。

