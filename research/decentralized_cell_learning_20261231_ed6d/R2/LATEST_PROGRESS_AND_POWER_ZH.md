## 最新追加：生产接线、保存字段编译、统计功效与图增长

### 固定截面与完整清单

追加覆盖7721ce6f和d532d363两个完整树。7721有39,554个blob文件、937,578,440字节；d532有39,650个blob文件、946,318,987字节。8bf→7721为21提交、160改变路径；7721→d532为23提交、98改变路径。两轮分别使用38个新非截断tree查询，并继承555/641个精确相同子树；所有新tree对象均按Git格式重新计算一致，改变路径与compare完全一致。d532清单gzip为1,729,556字节，SHA256 `4555962c5f0ddfd9ed68e10cdb933c22e503fb5df0466e3d1c19f3a28ceb0861`。

语义和结果审查另固定7721的38文件、333,182字节，以及d532的16文件、125,158字节，逐一匹配Git blob。完整清单不等于39,650文件逐行审阅。Chain main再次读回仍为660e56dd，学习续接和C29发布单列。后续移动main不能覆盖这里的固定资格。

### 生产接线的实际进展

| 上游能力 | 已读的实际变化 | 资格边界 |
| --- | --- | --- |
| 共享学习日志 | 有界固定descriptor、独立ACK frontier、同一writer和live memory组合；不隐式回退到genesis | 已有进程级代码；恢复可处理原合同允许的未ACK尾部，不能称完全只读 |
| Artifact生命周期 | 明确区分已有空根的Genesis与独立CURRENT的Resume | Resume失败不创建替代Genesis；原owner与trust规则保持 |
| Agentd CLI bootstrap | 显式成对descriptor/digest，组合真实runtime、共享memory、激活handle和每请求readiness | 最新52 passed、246 skipped；普通worker handoff和参数resources仍未由该入口自动接入 |
| 原Decision无损交接 | 原predecessor、完整候选集合、Q32 propensity、原Generator evidence字节 | 54 passed、246 skipped；与52项重叠，不能相加为106。四个源SHA逐一匹配d532 |

原Decision编码上限262,144字节、128候选，严格版本、未知字段拒绝和历史owner核对均保留。它解决普通调用方不能从简化snapshot重建原intent的问题；编码/解码不制造当前授权、真实outcome或模型采用。[bootstrap来源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7721ce6f8a0ddc3fc8286633bf3eadd7547b5b18/research/hcsn_live_ledger_20261231/SHARED_PROCESS_BOOTSTRAP.md)；[Decision资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d532d363df85d02505830fe5dc215fbbf6f97ca9/research/hcsn_live_ledger_20261231/ORIGINAL_DECISION_HANDOFF_QUALIFICATION.json)。

本轮same-owner HTTP MCP候选首次真实lib运行188项：187通过、1个新HTTP集成失败，0 skipped。实际工具路由拒绝 `mcp__observed_fixtureecho`，sidecar调用数为0。进一步源码定位发现：原hepta-infer-worker为model-only、deny-only身份，其既有工具路由故意为空；不能通过改client_name、reload或放宽审批把它变成工具Agent。该原driver路径应保持拒绝负控；正向观察者接线须使用本来支持工具调用的普通Agent/AppServer入口，且不能冒称原driver执行了MCP。当前正向集成仍未闭合。历史参数查询003的registry资格11/11通过、77项未选；owner组被实际内存门拒绝，0 owner测试。资源门与语义失败分别保留。

### 保存字段编译与直接求解相容

上游R13固定原目标、物理field和reset，用已有矩与二阶曲率界包围实际编码漂移点。F64/F32各一个字段、15/15原门通过；新ODE、FIELD求值、root/Newton、BP/GD均为0，实际4次字段写入包含两个qualified副本，runtime_adopted仍为false。科学算术0.0980609秒、wrapper0.235565秒；此前离线求解及失败成本保留，没有同硬件重复速度基准。[R13原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7721ce6f8a0ddc3fc8286633bf3eadd7547b5b18/tools/hcsn/joint_rate_fano_compile_20261231_r13/run_v1/RESULTS_ZH.md)。

根侧从本轮PR8910直接求解的原始区间独立核对R13实际编码点，30/30 Fraction检查通过，wall0.235151秒，没有新增ODE、拟合、观测或参数写入。

| 格式 | 漂移比较 | 时钟比较 | 用直接矩区间复核R13字段的误差上界 |
| --- | --- | --- | --- |
| F64 | 完全相同 | R13比直接字段大 `7207/4503599627370496`，约1.6003×10^-12 | rate≤1.2640×10^-12，Fano≤1.9894×10^-11，均小于10^-9 |
| F32 | 完全相同 | 时钟和完整字段字节相同 | rate≤7.4762×10^-10，Fano≤1.6193×10^-8，均小于10^-7 |

文本连接器曾把非法UTF-8转换后返回，16/8字节变成32/14字节，根侧拒绝使用。此次字节检查从原RESULTS的hex重建，再验证Git blob恰等于提交对象；这与直接下载原二进制不同。d532上游另有7原件、18检查的独立保存算术复核，实际读取字段、0新ODE；它不被计为本轮新求解。[上游独立复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d532d363df85d02505830fe5dc215fbbf6f97ca9/tools/hcsn/joint_rate_fano_compile_20261231_r13/saved_review/run_v1/REVIEW_RESULTS.json)。

这支持“解析算子可避免某些重复求解”的具体路线。有效范围仍是同一个已验证局部场和固定双参数目标，不能扩展成从任意Agent轨迹直接得到整网权重。

### 新研究的成功、失败与未执行项

精确NDU行约简在20表280行中保留106行、去掉174行，配置95,296→38,464字节。18个冻结查询的policy、动作、包络、regret及稳定性检查相同；真实HIA调用为18次查询加6次构建资格，共24次。相同动作支配、原tie顺序与保留索引共同约束删除。尚未被严格worker采用，没有新模型或自然任务收益。[结果与条件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7721ce6f8a0ddc3fc8286633bf3eadd7547b5b18/research/ndu_exact_row_reduction_20261231/RESULTS_ZH.md)。

IntegerMass Bellman的240个固定条件中，直接递归/剪枝节点1276→656、核心备份1036→416，112次上界停止；完整比较17,904个alpha向量、89,520次点积。它保持精确未量化策略，不能沿用旧F32赢家；rank位数仍可能随horizon指数增长。证据为V8参考，非新增HIA资格。[理论范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7721ce6f8a0ddc3fc8286633bf3eadd7547b5b18/research/ndu_mass_bellman_20261231/THEORY_ZH.md)。

CTMC v3完整6行、1252节点、2504个transform jet、581次切分均完成。细网格6个通道界通过1/100；粗网格6个固定majorant下界超过1/50，原整体状态保持 `bound_method_rejected`。这是所用绝对值包络方法不足，不能推出真实误差必超门。后续只读复核确认完整树覆盖及原区间。wrapper的shape=false包含了全门通过条件，不能误读成6行缺失；provider身份与release仍以外部正式回执为准。[保存复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d532d363df85d02505830fe5dc215fbbf6f97ca9/tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/replication_v3/results/SAVED_ARITHMETIC_REVIEW.json)。

R14已补充六阶参数Taylor场、三角残差传播、部分面板积分与联合L1读出半径。联合系数误差在查询时只计一次，不是每个系数重复加同一总误差。固定截面仍为设计/推导；四次系数求解、42个常漂移系数检查和15目标的30个实际编码字段未完成。[R14读出推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d532d363df85d02505830fe5dc215fbbf6f97ca9/tools/hcsn/parameter_taylor_field_20261231_r14/TRIANGULAR_READOUT_ZH.md)。

直接NDU头训练V2证明固定条件law、固定特征、有界log-softmax头的递归凹性，给出同点梯度全局gap。头与混合权重联合优化不凹，另用相切下界实现有条件单调改进及驻定。该方法显式使用头/NDU梯度，新头类也不完全满足旧M9概率floor，不能继承旧资格。多模态V2的20案仍为源码和计划，没有该20案实际运行。[直接NDU稿](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d532d363df85d02505830fe5dc215fbbf6f97ca9/research/ndu_portfolio_continuation_20261229/direct_ndu_residual_joint_theory_v2/DIRECT_NDU_TRAINING_V2_ZH.md)；[多模态计划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d532d363df85d02505830fe5dc215fbbf6f97ca9/research/ndu_portfolio_continuation_20261229/fixed_law_multimodal_optimizer_v2/QUALIFICATION_PLAN_V2_ZH.md)。

### useful-work 检验的有效性和检出能力

新增证明直接对照Chain已有clustered-usefulness实现。它按预承诺cluster聚合、完整cluster更新一次，使用可预测投注和8账户等权混合，候选预算α_j=α_total/[j(j+1)]。源码位于学习分支，尚非Chain main。完整推导、六组控制与独立审阅见 [SEQUENTIAL_USEFULNESS_POWER_ZH.md](R2/sequential_usefulness/SEQUENTIAL_USEFULNESS_POWER_ZH.md)。

诚实下界L≤真实配对净收益D，条件零假设E[D_t|过去]≤γ，且X=(L−γ)/(M+γ)∈[-1,1]时，资本是非负超鞅，Ville界允许实际观察过程中停止。固定来源/类别全部通过的交集门可控制整体错误批准，不能将其改成对各分层分别作同时显著性声明。全候选风险求和受总预算约束；单个本地数据库尚不能提供全网owner和去重语义。

无限预算、IID有界正均值δ时，原可预测自适应投注趋于δ/2，渐近log增长至少δ²/4；足够小的正δ却能使七个固定投注账户的平均log增长全部为负。这个无限预算结论不覆盖当前4096个cluster上限。

对水平α的任意有限停止检验，若观测为IID ±1、均值从0变为δ，其他元数据不额外区分两种law，精确似然比二阶矩给出

\[
P_\delta(\text{批准})\le\alpha+\frac12\sqrt{\frac{N\delta^2}{1-N\delta^2}},\qquad N\delta^2<1.
\]

N=4096、δ=1/10000、α=1/40时，上界≤0.028201。它是明确观测模型下的功效上界，不是实际任务收益估计；增加Cell名字、复制轨迹或反复查看同一数据不能补足这种信息。另一δ=1/16例子在16384样本时满足95%功效的一个充分条件，4096时该充分条件未满足；后者本身不等于实际功效低。

6/6精确控制一次通过，wall0.138419秒，0 ledger执行、0数据库修改、0模型/训练。独立审阅后补充观测law条件及“前20正收益、后100负收益”的历史门解释。过去首次通过不保证未来分布漂移后的收益；撤销和再验证须绑定新数据epoch。

### Neural Circuit 边与组织的反馈预算

新增 [CIRCUIT_GROWTH_V2_ZH.md](R2/circuit_growth/CIRCUIT_GROWTH_V2_ZH.md) 在同一完备不变域上，以A≥0约束全域Cell增量。ρ(A)<1等价于存在w>0、q<1满足Aw≤qw；完整映射偏移d引起的逐坐标固定点误差不超过R d，其中R=(I−A)^−1。

增加j→i边、比较增益γ时，严格稳定的精确比较矩阵条件是γR_ji<1。加入新Cell，旧到新耦合c、新到旧耦合b、自反馈a的条件为a+c^TRb<1。组织内部块D稳定时，跨组织C还须满足ρ((I−D)^−1C)<1。这些使用经典正系统与块逆原理，不宣称新数学优先权；对具体非线性系统是有前提的充分条件，不通过不等于实际系统一定不稳定。

快速路径保持共同w/q并检查受影响行；只有精确旧行和已缓存且绑定同版本，单边核验才为常数算术，否则为O(degree)。新Cell权重区间须与(0,∞)相交，独立审阅补上了“区间只有{0}”的边界。冻结V1、修订V2及审阅保留，8组Fraction控制一次通过，0模型/训练/native。通用稠密逆不因此变成免费的在线操作。

这些条件明确允许哪些连接、如何留反馈余量和分组织检查。实际异步运行还需原B、消息/参数年龄及完整映射漂移界；图是否提高任务质量，仍需同预算结构消融。

### 最新权重编程论文与HIA分工

2026-12-29的一手稿 [Weight-Space Programming as Compilation](https://arxiv.org/abs/2612.46094) 将已知程序编译为权重/网络结构。正文同时包含通过冻结planner反向传播训练视觉部分，以及在前向网络中实现优化器的情形。“调用时只有forward”不等于内部算法不用梯度，也不意味着未知任务知识无数据产生。死槽/剪除槽的无干扰拼接条件不能仅凭槽位范数小而移用。

[MapWSP](https://arxiv.org/abs/2612.45923) 区分流畅度与知识转移；[Closed-Form Last Layer Optimization](https://arxiv.org/abs/2510.04606) 区分闭式最后一层和仍使用梯度的backbone。结合R13与九臂消融，优先把有解析可达域的编辑做成低成本子系统，保持表示学习和任务质量独立验收。HIA承接类型、布局、增益/数值界和确定执行；语言本身不提供新任务能力证明。

### CI 第三次修复已推送

[PR #8906](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8906) 的新提交 [`be599e56`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/be599e560f470963cfc46d4157b75a823cd1e082) 正常CAS快进，合并原PR head与d532，保留其余主线。新增不可变PR事件merge对象、有序base/source父、重算merge-tree，以及最终required job的实时base新鲜度检查；原矩阵门及只读权限保持。

最终43/43控制、锁定Ruff0.15.13、diff-check通过。Mac首次42/43的临时目录别名失败保留，仅用canonical任务目录对同源重验；执行器重启丢失的早期Linux原日志明确标记，保留当时计数和SHA而未重造。新Architecture53012069978、blocking53012069992、v8-canary53012070040已触发，发布回读时queued；推送成功不等于远端必需CI通过。
