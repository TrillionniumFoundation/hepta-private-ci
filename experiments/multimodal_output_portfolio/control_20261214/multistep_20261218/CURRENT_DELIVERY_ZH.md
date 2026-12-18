# 全局 NDU 输出组合：当前实物、方法修正和系统连接

更新观察：2026-12-18 07:27 EST（America/New_York；12:27 UTC）。本页接续 [AUDIT_AND_DESIGN_ZH.md](AUDIT_AND_DESIGN_ZH.md)，以已保存的源码、实际运行及完整结果为准。研究分支为 `research/ndu-recursive-multistep-20261218-81f0`。源码发布、数学推导、真实执行和独立读者核对分别标明。

## 1. 可行路线与当前判断

可以把 encoder 初始化的共同条件、模态私有随机状态与后续生成过程接到全局递归 NDU 控制器：状态包括可观察历史、生成 latent/cursor、已交付部分、belief、真实预算和交付义务；动作包括各模态计算分配、信息交换、步长/积分方法、reset 与合法终止。encoder 向量是否单独构成充分状态，取决于其能否确定未来受控联合律。

Merton 提供动态规划、资源边际价值和风险管理的建模方式。多模态生成的状态与金融财富不同：独立内部时钟的计算分配产生 sqrt(u) 扩散，随机路由、并行模态和线性输出混合也有不同动力学。只有明确实际联合质量和协方差来源，才有意义讨论内点最优组合。已有条件公式不能替代真实生成器的校准。

本轮实物覆盖有限递归训练、首达联合核及完整敏感性、多次事件/停止控制、真实图像特征前缀/终点和同费用方法、稳定指数critic、独立读者及HIA原生费用门。真实FINISH暴露简单前缀加大终跳的质量弱点，随后已实际完成Euler/Heun同16 NFE比较。Heun改善MSE而匹配条件下余弦略降，进一步要求用明确的偏好、风险和费用定义选择目标。不利结果全部保留。

## 2. 本轮新增的已执行结果

| 组件 | 固定源码/结果 | 实际完成 |
| --- | --- | --- |
| 单cell有限预算首达核 | 源 ff828405；结果16b10b11 | 122/122；CE、物理质量、预算边界及限定导数 |
| 首达完整law/边界/风险导数 | 源9c5125a4；结果4b29ae41、29c6f4c7 | 248/248；175个独立mp80复数步导数，最大差4.44e-16 |
| 多事件控制v1 | 源1f584d82；失败92e63101 | 原94项只完成40项，N=3触及500万节点；失败完整保留 |
| 解析叶节点降维v2 | 源7c1edf4a；结果df92b565、0640ac84 | 70/70准入及原94/94通过；未放宽时限、节点限额或容差 |
| 真实共享前缀V2 | 源764dce2d；独立结果档案 | 12终点逐字节一致、36 checkpoint、600 batch NFE |
| 共享前缀独立读者 | 源268a92e5；结果176ab3ed、cfc8fe55 | 49成员、11旧输入、600×6 trace字段及实际MAC核对 |
| 真实 FINISH | 源5a5f5233；原件58373d5a | 48终止候选；新增72 batch NFE、576 sample NFE |
| FINISH 独立读者 | 源97f64ce1；结果e6056bc8 | 1,248/1,248比较通过；最大差1.4210854715202004e-14 |
| 动态费用HIA门 | 源19b08df6；结果bb7c260f | 6,785次真实native/VM/独立参考逐例一致，零错配 |
| 全局风险时钟 | 源e8278aba；结果f3cc98c7 | 203/203；联合reward/discount/cost及etaD递推 |
| 可选duration网格 | 源ca09d5b5；结果e9c17747 | 34/34；可选时长、固定网格与物理预算 |
| 同16NFE方法 | 源63c8b045；原件36adbc5b | 24路径，384 batch/3072 sample NFE，210,788,941,824 Linear MAC |
| 同16NFE独立读者 | 源6ab34ced；结果36adbc5b | 1759/1759；状态/trace字节吻合，最大标量差7.1054e-15 |
| 共享预算owner | 源8806759c；结果af6ff89e | 12/12进程内别名、恢复、失败与竞争检查 |
| 真实decoder owner接线 | 源fd41e5ea；结果1f3bb0c3 | 3路由，新增4 batch NFE，10项零调用拒绝 |
| 经验效用候选集 | 源5d5b19a0；结果63a6ebe4、18fe7229 | 1218行与6090次CE核对，双路按完整32 NFE计费 |
| 稳定指数critic | 源164420a1；结果1f42c46b | 1048/1048；一次固定特征LS，456项完整策略路径 |

完整law导数的 [RESULT_ANALYSIS_ZH.md](first_passage_sensitivities/RESULT_ANALYSIS_ZH.md) 保留238个数值比较和10个结构/拒绝检查。mu-law遗漏造成0.4318793755的实际差异；固定max-cap模型的负预算边际值是模型行为，不能裁成非负。科学body wall273.019958秒、CPU243.242499秒；外层278.906919秒。该结果验证有限已知law的导数，没有由此训练真实encoder或权重场。

多事件v2的 [结果分析](event_control/RESULT_ANALYSIS_ZH.md) 记录：解析终端叶在适用域内替代嵌套积分，其余情况退回原积分；原94项的body wall39.336857秒、CPU39.088789秒，最大oracle差2.4780177909633494e-13。N=3完成115095节点、116844积分采样。不得拿v1失败的281秒与v2完整39秒直接算加速比。

三个具体控制例的自适应NDU相对最佳固定顺序分别提高0.000300687、0.000112135、0.000223782，同时实际工作下降。两个例子的平均终端回报略低，原数值保留。这些是含费用/迟延/余额项的合成效用，尚不是现实内容质量收益。

## 3. 真实 FINISH：费用核对通过，质量暴露劣势

完整原件在 [terminal_finish/ORIGINAL_RESULTS.zip](terminal_finish/ORIGINAL_RESULTS.zip)，SHA256为8b32290a174f4800b7bc436cb152d8197e9a2214adfe7dac8c6ec959521317a2。HeptaRuntime desktop job `1a28892714e-774e-4e42` 已权威退出0，完整stdout2049字节、stderr0；生成body最终wall59.648258秒、CPU28.834449秒。

独立读者从保存数组重新计算672个指标数组、48个生成身份和528个摘要字段，核对24个历史端点逐字节一致、432个调用trace字段、37层的实际调用和75个保存权重hash。其外层运行2.471629秒、exit0；不重新调用模型。完整结果、逐例文件、源码和退出记录已公开到研究分支。

matched条件下六个cohort均值如下；三seed和两posterior均复用同八张图：

| 路径 | batch NFE/单路径 | 特征MSE | 目标余弦 |
| --- | ---: | ---: | ---: |
| 完整均匀1步/FINISH0 | 2 | 7.514122933 | 0.816412601 |
| 前缀1后FINISH | 4 | 7.792401116 | 0.814410173 |
| 完整均匀7步 | 14 | 1.068381409 | 0.884328005 |
| 前缀7后FINISH | 16 | 1.499548559 | 0.836451931 |
| 完整均匀25步/FINISH25 | 50 | 0.990548720 | 0.884423286 |

全部12个matched/cyclic cohort中，前缀1后FINISH相对完整1步、前缀7后FINISH相对完整7步，各自都多花2 NFE且MSE/余弦同时更差。这个支配关系针对cohort均值；逐图数据及全部不利结果保留。完整分析和图见 [terminal_finish/RESULT_ANALYSIS_ZH.md](terminal_finish/RESULT_ANALYSIS_ZH.md)。

![已核对的费用与质量](terminal_finish/QUALITY_VS_NFE.png)

这轮新增72 batch NFE、39,522,926,592 Linear MAC；共有35×72+2×36=2592次真实Linear调用。共享前缀采集600与FINISH采集72合计672；原Natural36另已花792。单条部署路径的2/4/16/50不能与整个候选采集费用混用。

零标准化向量MSE1.029228218、余弦0.717248036；identity输入MSE0、余弦约1。任务目前是同一图像特征的重建，不能把这些数字写成新的内容生成能力或基础模型优势。原8个预算/重复消费拒绝均未新增调用。随后实现了进程内唯一owner，并已接实际decoder核对跨对象别名拒绝及完成后验证失败不退款。跨进程持久化、崩溃恢复和任意异步取消仍需独立实现。

## 4. 方法正在如何升级

[CONTROLLED_DURATION_AND_BUDGET_ZH.md](CONTROLLED_DURATION_AND_BUDGET_ZH.md) 已证明：强制把最大允许时长用尽，可能导致预算增加而值下降；引入可选时长和预算外固定的嵌套动作网格，才可在明确的law/风险/费用条件下用策略复制证明预算单调。其实现现已实际完成34/34，最大差6.66e-16；N=2、预算2的例子值0.5189957472，期望实际工作1.2065014。联合时长/折扣例子保留原联合事件，不拆分平均。

[可观测控制契约](terminal_finish/policy_contract_v1/OBSERVABLE_FINISH_CONTROL_ZH.md) 将在线可见历史、评分标签和审计身份分开，定义旧有限目录的精确经验CE与actor梯度，并说明新步长立即改变轨迹、旧目录不提供其反事实。局部Euler/Heun误差只能作为已付费观测，不能替代任务质量标签。内容切分须按原内容/近重复/配对依赖组进行；旧八图及所有已查看结果均归开发资料。

相同16 NFE的真实探索已按源码 `63c8b045b4478c9899cd1198a450214af02670c4` 完成：同12cohort分别执行Euler8及Heun4，共24终点、384 batch NFE；原14/16/50 NFE基线保留。每次Heun重新计算predictor斜率，下步在accepted状态重算。独立读者从原始noise及保存field逐运算进行float32标量递推，1759项全部通过，完整状态/trace字节一致，最大指标差7.105427357601002e-15。完整原件、传输失败记录和两次实际进程均在 [equal_nfe_integrators_v1](terminal_finish/equal_nfe_integrators_v1/results_v1/RESULTS_ZH.md)。

matched总体MSE/余弦：Euler8为1.0621468324/0.8845937677；Heun4为0.8836861223/0.8825020564。全部六个matched cohort均为Heun的MSE更好、余弦略差；两方法在全部12个cohort的两项均值质量上均优于同费用prefix7+FINISH。cyclic正确目标recall@1仍为0，积分改善没有修复语义错配。

[经验效用分析](terminal_finish/equal_nfe_integrators_v1/utility_catalogue_v1/RESULT_ANALYSIS_ZH.md) 将每图qM=1/(1+MSE)、qC=(1+cos)/2先变换再平均，对三个配对种子计算经验CE。matched两种posterior的风险中性Euler/Heun交点alpha约0.02117和0.02349；加入费用后Euler7在部分区间更好。独立随机择一路不能凭空改善CE；实际双路必须付32 NFE，联合分数在完整候选集中没有胜出。1218行表与6090次纯方法CE核对、进程原始记录及图已推送。

![明确效用下的真实质量和费用](terminal_finish/equal_nfe_integrators_v1/utility_catalogue_v1/figures_v1/NDU_UTILITY_FRONTIER.png)

固定初始风险下全局折扣回报CE的risk-clock已完成203项：child eta=当前eta乘该原子的实际D，保持reward/discount/cost/successor联合律。实例中正确全局CE为0.05948914803535918，逐状态重置eta所得策略为0.05470989896482035。这两种目标分别定义。

[稳定指数critic](global_ndu_risk_clock_v1/exponential_critic_v1/results_v1/RESULT_ANALYSIS_ZH.md) 使用U=(1-E exp(-eta R))/eta及expm1/log1p，在eta=0连续延拓，保持U Bellman中的D exp(-eta r)和etaD。实际1048项最大恒等误差8.881784197001252e-16。一个64×9设计矩阵、两个Chebyshev头经一次最小二乘求解；safe/risky的全域U误差界分别6.1442e-12、6.8996e-7，来自有理级数及浮点递推包络。注册树CE损失界6.7064e-4，456条独立全路径评价完整保存。负收益实例G=1.46637>1，不宣称一般收缩；D=0也须实际支付交付费用。该已知law线性求解未更新encoder/backbone。

真实owner已完成3路由和10项零调用拒绝，新增4 batch/32 sample NFE，75参数和生成RNG不变。下一固定控制路径以同一owner从noise执行continue1、continue6、FINISH，计划2+12+2真实调用。首次远端启动状态未知，已正式future-fence禁止原请求再启动；历史结果仍未知。独立v2现回报exit4：完成第一个真实步后，runner错误地从旧摘要读取不存在的嵌套metadata。实际2 entered/2 completed batch NFE、16 sample、1,097,859,072 Linear MAC；owner封闭failed且不退款，独立audit未启动，原件正在取回。根从旧完整ZIP独立确认state_sha256实际是清单项顶层字段；此前静态复核也漏掉了这个接口错误。修复只进入新源码版本，并增加加载模型前的真实清单/NPZ契约检查；失败原件与原源码保留。

新增8个异质内容已通过固定来源SHA、几何、单帧及旧/新RGB和官方预处理排重，8次请求取得3,162,916字节，精确内容碰撞为0；获取阶段0模型加载、0 forward。新科学源按624 batch/4992 sample NFE准备，另计CLIP/encoder费用。仅旧8训练的三节点固定特征NDU规则在任何新8质量可见前冻结；当前新8生成及该状态条件训练尚未执行。这些摄影、纹理和显微图像不能被写成iid自然照片总体或预训练数据之外的样本。

## 5. HIA 的已完成范围

[hia_muni_cost_gate_v1/results_native_v1/RESULTS_ZH.md](hia_muni_cost_gate_v1/results_native_v1/RESULTS_ZH.md) 保存实际x86-64 ELF调用、官方VM与自然整数参考的6785例。输入包含7个ABI参数、所有固定prefix预算边界、signed极值与全宽scores；每例VM102 ticks。251个固定编译器文件在前后hash一致。

本门按真实剩余NFE处理0/1/7/25节点，FINISH费用2或终点0，advance1/7预留FINISH，到25直接交付。外层wall239.341650秒；1GiB为每进程继承的RLIMIT_AS，不能声称整棵进程树RSS限额。所有13原件和6785行原始比较记录已保存，独立保存后复核没有重执行HIA。

此前合成actor与HIA的61440点greedy串联也已完成。当前native组件负责有限整数合法性和排序；MLP、NDU指数矩、浮点张量与真实生成器状态所有权仍需分别连接。HIA能落实数值/费用/状态契约，但原生执行本身不保证目标最优或训练加速。

## 6. 仓库进度、执行资源和修复

全仓盘点基于main `1c9bba2f4add855f5f47bde99d340bad3b7ab731`：12594 tracked blobs、239 Cargo manifests、52 Hepta crates、初始5792 branch refs。范围是全部路径/依赖及相关neuron/NDU/encoder/learning和研究前沿的深入语义审阅，具体见 [AUDIT_INVENTORY.json](AUDIT_INVENTORY.json)。没有把数千历史分支称作逐行通过。

并发controlled-generation前沿 `afff73a9b9a4eae58c8c0f760f164f1694b3e6c2` 已核对：Q32的实际生产调制路径及局部terminal-tabular学习路径存在；一般CellUpdatePort、共享网络优化及owner-derived联合critic仍未全接通。其新增经验joint world model保留后继/结果成对原子，但相应Rust运行验收不能由本页的Python数值结果替代。

最早共享prefix job `1a2881ad637-774e-49db` 的历史执行结果仍未知。后续同一身份的正式future fence已经确认，独立V2科学job `1a28849b2e8-774e-4bbb` 随后实际成功。旧unknown没有被改写成未运行，旧请求未重放。V2原件和独立读者已形成完整证据链。

已优先核对正常Colab/Kaggle接口。10:57的Colab CPU配置可用，但正常/研究runner单文件限制为32/128 MiB，现1.315 GB MUNI与932 MB CLIP不能在该已暴露接口直接落地；没有可用的独立预挂载资产参数。Kaggle三个已配置账号正常evaluate均HTTP_ERROR。ROG依赖准备实际遇到Disk quota exceeded。没有改变quota、账号、锁或接口限制。实际图像实验继续使用HeptaRuntime desktop已有CPU参考环境；小型推导验证与独立读者用本地CPU。原始资源证据在runtime_recovery_round4。

在已命名资产目录的只读盘点中，MUNI已有image/audio/text encoder与部分feature decoder；完整媒体链仍有具体缺口：text checkpoint中的Gemma部分为LoRA而非完整基础模型，audio feature输出还需桥接及AudioLDM波形生成，image feature交付还需外部图像decoder，video不在此次核实的MUNI三模态链内。原venv没有相应依赖，检查的默认缓存未找到这些完整外部资产。不能把此有限目录观察扩写成整台机器都没有文件；也不能把同为768维当作不同encoder语义可互换。

PR [#8612](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8612) 恢复r19所需四个原r18依赖，并将shard0命令截止6600秒对齐原120分钟job预算，保留全部测试和fail-closed判定。原失败实际为3600秒外层kill，8891条PASS后未形成完整Summary；未把不完整日志当通过。

main已经推进到 `009f20254945e6a3b7220c9f43a22a0522d35940`。本PR已在保留七个已审文件字节的同时合入三件不重叠的main源，现head `4036f0d5180eaf57884d40eee1400f433275f3e4`；两向diff逐项核对。12:19:54 UTC完整44项检查中8项success、4项skipped、1项neutral、30项queued、1项in_progress，没有已报告失败；PR仍open、mergeable但blocked，auto-merge保持。没有把队列当完成，也没有绕过必需检查。

现有512000字节blob gate已对6ab34ced→acaccea1的4件实际变更运行并退出0；10.24MB不可替代原始结果ZIP采用项目已有精确路径allowlist机制。新critic完整1048行以无损gzip交付，解压与原1,086,660字节逐字一致，没有删案例或更改数值。

仓库要求的just fmt已执行；这些实验路径没有注册formatter owner，输出为No changed files need formatting。源码另做实际AST/compile或完整运行；不能把fmt退出0称为Ruff/Rustfmt内容审查。

## 7. 当前系统完成条件

| 连接 | 当前已达到 | 继续闭合的具体判据 |
| --- | --- | --- |
| 全局目标与训练 | H4有限训练、完整law adjoint、203项risk-clock、1048项稳定critic与线性头 | 未知联合law校准、真实状态策略、新内容验证及encoder/生成器共同更新 |
| 首达/重置事件 | 单cell核/248敏感性、多事件v2、34项可选duration | 共享噪声多cell联合核与真实策略联动 |
| 真实生成状态 | prefix/48终点/同费用方法及独立读者、真实owner终止 | continuation实际执行与独立读者、持久化/崩溃语义、可部署策略 |
| 真实质量 | 不利结果保留、完整费用、明确经验效用、新8资产取得 | 冻结规则后的新内容策略验证及同实际算力质量曲线 |
| 全模态 | 图像feature链及部分模态encoder/decoder参数已查明 | 完整文字/波形/图像媒体/video链与联合质量/同步law |
| HIA接入 | 有限整数native/VM/参考一致、合成actor串联 | 真实owner决策接入、NDU数值与张量后端、端到端实测 |
| 仓库修复 | 依赖与CI deadline修复已推，部分正常检查成功 | 余下必需CI实际结束及受保护合并 |

工作由证明、实现、实际执行、独立读取结果和方法修正连续推进；未创建小时续研任务。当前事实仍不能支持“全模态基础模型完成”“全面替代BP”“全部blocker闭合”或“已完成二十小时主动研究”。
