# Hepta 去中心化在线学习、Cell Circuit 与有用功：R16 系统评估

研究日期：2026-12-13（America/New_York）。

**获得授权的轨迹接入、局部学习、稀疏模块协作和贡献评价可以构建；用户增长必然产生新基础模型、直接编辑能够替代全部BP，目前均没有得到证明。** 本报告区分代码、历史实验、数学条件和本轮数值改进。

## 1. 审计范围

| 对象 | 固定提交 | 范围 |
| --- | --- | --- |
| Hepta main | `e76b324a27d8fdb4a3aeddbf2794123c860c48d5` | 全路径清单及Neuron、Cell、统计合并、Circuit关键源码 |
| Hepta R15 | `791783001fdc277486e13fbbafed48560306b1fc` | 轨迹、递推撤回、规模、路由、编辑、HIA、终局与57项验收 |
| Chain main | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` | 全路径清单，与后来候选分开 |
| Chain usefulness | `432b52fad4a1bfe62ea6240ee73312a57db88be6` | 原生Cell、V2效用、panel、admission及共识状态 |
| Chain HIA | `d0b9e9954893150f142757b56b3cba202a57e09c` | 分支及已有整合入口，与usefulness分开 |

Hepta main有12,548个跟踪路径，Chain main有41,834个；本地已提交HIA快照`49e378983e644e4f1189a3937d40118b69290549`有47,910个。GitHub分支清单观察为5,795和192条。完整路径清单不等于逐行审计，不是完成率；本轮没有逐行审计所有历史分支，也没有把未提交工作当作远端状态。

主线`HeadLearningContractV1`和Q48充分统计绑定编码器、特征、归一化、目标单位、目标函数、先验、代次和动作ID，并拒绝重复样本。该契约最多64个输入、16个动作；`CellHeadV1`最多4,096个输入、16个动作。R15/R16的27动作头因此不能冒充原生持有者已加载的模型。[H1][H2]

`CellCircuitRoutePolicyV1`执行真实原生头并绑定请求、输入、候选顺序、代次和权重。它提供固定的并列/弃权规则，没有证明自动图发现。模式摘要固定声明，不能证明不同编码器的隐藏坐标兼容。[H3]

## 2. 现有结果对原目标的含义

下表复核R15原记录，不是本轮重新执行的模型效果实验。R15相关Chain执行来源为`c8cdaf300e5d690c890e6811e90ad783f03c8763`，不同于本轮源代码审阅的`432b52fad4a1bfe62ea6240ee73312a57db88be6`；旧运行结果不自动转移到新提交。[H4]

| 问题 | 原实验 | 结论 |
| --- | --- | --- |
| 旁路学习 | 15,607个消息块、2,624个终局；先预测后写标签；撤去244条后重建15,363条 | 有限本地影子入口已可运行，真实外部Agent与正式消费者未完成联调 |
| 用户与节点 | 固定192条不同输入，8到32户命中率53.40%到56.09%；同数据分1/4/32节点的640组权重相同 | 新信息可有价值，复制节点不创造信息 |
| 自动连边 | 24条自动选择边在留出少中115次 | 边数不是成功指标 |
| 编辑与BP | 编辑加4轮BP比冷启动16轮少41.48% CPU；68.44%对68.27%，差值区间跨零，平均多误发61.33次 | 可研究混合更新，没有同质量通用替代证明 |
| 终局收益 | 四来源订单取消89.375/114，保持现状96/114 | 系统级正收益尚未成立 |
| HIA | 有限仲裁约29.52ns，手写C++约7.90ns | 部分等价性已验，不预设该kernel更快 |
| 多教师互补 | 278题最佳固定61.51%，事后oracle77.07%，跨选择验证67.48%且每题多12次运行 | 互补空间存在，事后oracle不是部署路由 |

R15保留57项义务，16项仅在局部范围通过，41项仍是部件、协议、集成或科学问题。本轮残差证书只改善第25项中的数值接受条件，不改写为全系统闭合。原义务表随审计材料保留。

## 3. 目标架构与Cell连接

应有两个不同速度的循环。快循环由本地编码器和少量Cell完成预测，原授权执行器决定实际效果。慢循环吸收示范、提出候选、独立评价、传播接受版本并处理退出。链记录必要的承诺、版本和结算；逐个神经消息都等待全网确认会把共识延迟引入推理。

授权事件需要任务/会话/事件身份、当时可见观察、教师与编码器版本、动作及完整参数、工具返回、终局、用途许可和撤回代次。请求时、动作后、终局后可见字段分开，避免把未来答案放进当前特征。隐藏推理不是必要输入；可见日志也不包含教师全部能力。

共同编码器加独立读出、解析状态算子和小适配器是可验证的起点。教师选择尽可能逐样本依赖环境/答案验证，不按领域标签无条件相信。2026年的MT-SDPO给出相近的多教师可靠性研究。[S3] 黑盒只提供可见文本/动作时只能从这些示范学习行为；教师概率可用且词表/分布对应时，才能采用相应的分布蒸馏，不能默认外部Agent暴露这些信息。旁观轨迹存在状态覆盖缺口，学生偏离后会访问日志之外的状态；需要可重置环境、受限rollout和重新标注。DAgger研究说明了这种分布偏移。[S2]

Circuit首先采用有类型的技能/状态接口。边声明语义、编码器和归一化版本、状态归属、代次、成本及截止时间。隐藏向量同维度不等于语义同坐标；共享latent需要共同编码器或经校准的映射。优化目标可写为终局效用减去计算、通信、延迟和边数成本，比较时固定总调用预算。

给定已有信息S和新消息M，最优信息价值

$$V=E[\max_a E(U_a\mid S,M)]-E[\max_a E(U_a\mid S)]\ge0.$$

这里要求效用可积、两种情况采用相同可行动作集、允许忽略M，且尚未扣除获取成本；实际估计误差和通信成本仍可使净收益为负。两个相互独立的公平比特的异或说明单边无收益而组合有收益，单边贪心剪枝会删掉有效组合。应做成组消融、重连和相同容量的替代控制。

“自发组织”需训练前未硬编码角色、多起点出现可重复分工、移除组引起对应任务特异性退化，并通过恢复/替换排除纯容量因素。七类角色枚举、手画图和激活聚类本身不能证明它。同机适合细粒度连接，跨公网优先技能级调用和异步更新。Petals和Decoupled DiLoCo提供协同推理/训练工程先例；后者有中心synchronizer，不能当作无许可拜占庭训练已完成。[S5][S7]

退出应覆盖原数据、充分统计、受影响参数、派生版本和在途请求。冻结表示下减去一个来源再重解，只证明该读出等于剩余数据解，不证明所有副本、缓存或非线性模型已删除信息。继续使用现有Hepta owner和Chain admission，不建立第二套owner。[H5][C1]

## 4. 解析编辑的可证明范围

固定特征X、标签Y、先验W0和λ>0时，

$$J(W)=\tfrac12\|XW-Y\|_F^2+\tfrac\lambda2\|W-W_0\|_F^2,\quad (X^TX+\lambda I)W^*=X^TY+\lambda W_0.$$

正定性给出唯一全局解，可用QR/Cholesky求解而不用BP迭代。RLS/Woodbury可在线增减样本；分片可合并未加正则的`X_i^TX_i`、`X_i^TY_i`。先验只加一次、版本语义一致、样本去重才成立，统计量本身不提供隐私。

保护旧特征P要求PΔ=0。取标准正交零空间基N，使PN=0、NᵀN=I，令A=XN，解为

$$\Delta=N(A^TA+\lambda I)^{-1}A^T(Y-XW_0).$$

P张满参数空间时只能Δ=0；相同特征的互斥目标不能靠增加节点消除。需要新特征、上下文、新Cell或放宽保护。解析算子的阈值、衰减、reset和价值参数确实更便于解释编辑，但改它们会改变未来状态与X，不能沿用冻结X的全局结论。新模态表征、离散工具效果和长程信用均需另验。

EMMET统一知识写入的等式/最小二乘视角；AlphaEdit利用保护key的零空间减少干扰，不能推出所有未知任务无回退。MEMIT官方`compute_z.py`用Adam及`loss.backward()`生成目标隐向量，最后闭式写矩阵不代表整条流程零BP。[S9][S10][S18]

2026年11月WSP作者报告展示了部分直接权重修复和小网络构造。Qwen实例的重要收益来自修复循环；独立`Edits Without Abilities`研究表明输出行为可改善而缺失感知能力仍未补出，代理指标也可能损害私有测试。[S11][S12] 合理分工是解析线性块、定向结构修复、保留强BP与检索对照；全部计入编码、教师、搜索失败、验证、编译、通信和服务成本。

对参数较少的解析Neuron，还可研究前向灵敏度。沿固定输入序列、输入对phi的偏导为0时，若光滑区间内状态满足`s[t+1]=F_phi(s[t],u[t])`，则`P[t+1]=F_s P[t]+F_phi`，其中`P=ds/dphi`。闭环输入依赖phi时还需`F_u·du[t]/dphi`，或把输入生成和环境并入增广状态。这能改变梯度的计算方向和历史存储需求，但仍在运用链式法则；状态维数乘参数数的成本并未消失。触发与reset还须处理事件时刻和不光滑边界。解析局部动力学不自动给出全局NDU的闭式最优参数；局部误差下降也不保证完整任务效用增加。

### 当前观察是否足够：新的有限数据诊断

本轮对同一15,607行、61位输入的全部等价类计算经验表示上界。对一个固定、只读X的函数，若`n(x,y)`为行计数，则最多匹配`sum_x max_y n(x,y)`个记录标签；增加同输入下的参数容量或复制Cell不能突破这个定义下的上界。逐组多数标签oracle能达到该上界，因此它是紧的，但oracle读取了全部答案，不是部署模型。[D1]

| 输入限制 | 不同输入组 | 冲突组 | 最少无法同时匹配的行 | 行等权上界 | owner等权上界 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 仅61位X | 7,519 | 591 | 914 | 94.14365% | 94.98224% |
| X加owner，仅诊断 | 9,192 | 423 | 556 | 96.43750% | 96.84859% |

owner等权对每个owner先按其行数归一，再为共享函数逐X选择标签；不能偷换为每户独立最优模型。两种加权指标也不保证同一个函数同时达到。程序以精确计数和有理数计算，并用13个小例、896个穷举函数独立核对。[D1]

这说明当前压缩观察有信息区分限制，不说明所有冲突示范都错误；可能存在多个有效动作或未编码上下文。带历史、时刻、循环状态、变化权重或更丰富编码器的策略不属于这个上界。94.14%既不是业务终局成功率上界，也不是未来样本泛化结果，更不能与另一划分的模型得分相减当作已知提升空间。此分析扩展R15已有的另一订单面板冲突分析，不声称提出新理论。

## 5. R16为何引入精确残差证书

R15记录递推权重误差约1.33×10^-10仍能在全部来源撤回后的空状态翻转15,607个首选，`1e-8`阈值没有跨平台覆盖证明。[H6]

R16取零先验W0=0、λ>0。令G=XᵀX+λI、T=XᵀY，候选为Q/D且D>0，精确残差R=GQ-DT。一般非零先验则需把λW0计入T。对候选动作a和竞争动作b，令m=xᵀ(Qa-Qb)。由逆矩阵谱界和Cauchy–Schwarz，当m>0且

$$m^2\lambda^2>\|x\|_2^2\|R_a-R_b\|_2^2$$

时，两动作顺序与理想ridge解一致。所有竞争类通过才确认。可证明的精确并列采用首项规则；T=0直接给出W*=0。未通过时，重解也要再验，否则明确未确定。

实现使用精确二值行、整数Gram/RHS、二进制有理数权重和任意精度整数，不把舍入Gram假设为λ正定，不以浮点argmax作为真理。Q24和binary64是不同profile；它证明动作相对理想ridge解的一致性，不证明Q24网格上的目标最优，更不证明业务动作正确。27动作研究头没有部署到原生16动作CellHead。实际拒绝率和全部额外CPU见本目录实验记录，不能预设证书比重解更快。

原冻结协议已完整运行8组合，每组合31,214次判定，包含先预测后增加及来源撤回。binary64四组合均全部认证；Q24分别保留8、15、7、6次拒绝，共36次。所有已认证判定与浮点重解的诊断输出一致；该一致性不是证明依据，正确性依据是精确残差界。[D2]

| 批量 | 浮点重解CPU秒 | binary64精确认证CPU秒 | Q24精确认证CPU秒 | 原Q24拒绝数 |
| --- | ---: | ---: | ---: | ---: |
| 1 | 2.949 | 203.374 | 109.745 | 8 |
| 8 | 0.656 | 48.879 | 32.505 | 15 |
| 64 | 0.171 | 12.731 | 3.345 | 7 |
| 256 | 0.0295 | 4.869 | 1.916 | 6 |

每组只有一次本机计时，认证成本包含精确状态更新、转换、证书及实际fallback，独立状态重建等诊断另列；这明显没有建立训练加速。原始36次拒绝、数组及逐阶段成本完整保存，未从结果删除。

随后针对这36例另作post-hoc修复。对查询近似解`G^-1 x≈S/E`，令`e=GS-Ex`、`r=R_a-R_b`、`c=Em-Sᵀr`，可得`DE·gap=c+eᵀG^-1 r`。因此`c>0`且`c²λ²>||e||²||r||²`也能严格认证排序；近似求解器只提案，误差仍精确核验。独立64,800个小系统判定中43,105个获证、21,695个拒绝、无错误认证；实际原36例全部复现拒绝，再逐例通过新界，提议动作均未改变。[D2]

这次附加面板约10.248 CPU秒，其中dual认证约0.1482秒；不能把后一个数替换原完整程序成本。附加协议承诺分项CPU/wall，实际仅保存分项CPU和总体wall；初始输入加载/验证与最终写文件不在计时内，执行偏差明确记录。方法要求单线程保持同一状态快照，尚非并发事务API，也不是新泛化证据。

## 6. PoUW及仍未闭合的目标

执行证明回答程序是否按绑定版本正确计算；效用证明回答独立目标上扣成本是否有增益；结算/共识回答唯一归属、新鲜性、成本和网络安全。三者互不蕴含。昂贵计算可能无用，有用编辑可能极便宜；学习加速不能同时凭空提供工作硬度。

Chain已有V2分簇混合证据账本和实际native panel接口。相关session按完整cluster统计，登记候选占用其预分配错误预算，失败不退款。计算成本用保守区间扣除；未登记的搜索、训练或服务成本不会被本地账本自动发现，目前也不认证全局风险owner、真实样本来源或完整物理成本。[C2][C3] 本轮在独立分支修正文档里仍写“只接V1”的陈旧段落，已发布[C5]和[Draft PR 1103](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1103)，尚未合并到目标或主线。

例如Dt∈[-1,1]且E[Dt|过去]≤0，ηt∈[0,1]仅依赖过去，令K0=1，则K=∏(1+ηtDt)是非负超鞅；对α∈(0,1)，越过1/α的概率至多α。该解释依赖条件前提、冻结规则和全局历史，不由本地数据库唯一键自动成立。现有V2已处理更完整的混合过程，无需再造同类账本。

现有`quality_is_work=false`及`historical_training_is_fresh_work=false`应保留。[C4] R15的44组主比较两臂均84/123、净差零、证据资本1、门槛40；另一个42户订单面板即使完美、零成本，其资本上界约9.68379617，仍低于该试验门槛20。这是两个不同试验；继续在同一面板调参无法获得新的独立证据。[H4]

必要的下一层是：同一条真实授权宿主→现有owner→可靠局部更新→可撤回传播→正式消费者链路；预先冻结的未来用户和有区分力的终局；同质量完整成本比较；分别干预用户、数据多样性、计算和边数。为证明模型本体获得新增能力，应另做关闭教师、旧答案检索和人工规划器的消融，检验跨任务、组合、多模态、生成和长期能力；这不意味着所有基础模型都必须禁止使用工具或检索。

PoN还需真实资源成本、完整交付、动态参与、共同历史及原生执行到chain-growth/quality/common-prefix模型的映射。本轮局部数学证书不代替这些条件，不把41项降为关闭，不声称已执行20小时或全系统部署。

## 固定源码与原始文献

- [H1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/head_learning_contract.rs) 统计合并契约；[H2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/cell_head.rs) CellHead；[H3](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-intelligence/src/cell_circuit_route.rs) Circuit。
- [H4](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/791783001fdc277486e13fbbafed48560306b1fc/qualification/decentralized-cell-learning-r15-20261213/README.md) R15结果；[H5](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/791783001fdc277486e13fbbafed48560306b1fc/qualification/decentralized-cell-learning-r15-20261213/architecture.zh-CN.md) 架构；[H6](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/791783001fdc277486e13fbbafed48560306b1fc/qualification/decentralized-cell-learning-r15-20261213/recursive/README.zh-CN.md) 原递推数值问题。
- [C1](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/432b52fad4a1bfe62ea6240ee73312a57db88be6/trillionnium/crates/trnm-research-protocol/src/hepta_handoff.rs) admission；[C2](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/432b52fad4a1bfe62ea6240ee73312a57db88be6/scripts/dev_clustered_usefulness.py) V2账本；[C3](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/432b52fad4a1bfe62ea6240ee73312a57db88be6/scripts/dev_retained_panel_ledger.py) panel；[C4](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/432b52fad4a1bfe62ea6240ee73312a57db88be6/config/pon-nakamoto-v1.json) PoN状态。
- [C5](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/012bc4a49e38ecf83785ff8f90bdd0f8e4d86d33/docs/development/CLUSTERED_NET_USEFULNESS_V2.md) 本轮V2文档修正；同一提交还含中文Chain审计与R15集成评估。
- [D1](capacity/README.zh-CN.md) 本轮固定观察经验上界及复现；[精确结果](capacity/results.json)。
- [D2](residual/README.md) 本轮残差证明、完整回放及post-hoc修复；[原结果](residual/results/results.json)、[附加结果](residual/posthoc_results.json)。
- [S2](https://proceedings.mlr.press/v15/ross11a.html) DAgger；[S3](https://arxiv.org/abs/2609.02548) MT-SDPO；[S5](https://aclanthology.org/2023.acl-demo.54/) Petals；[S7](https://arxiv.org/abs/2604.21428) Decoupled DiLoCo。
- [S9](https://aclanthology.org/2024.findings-emnlp.903/) EMMET；[S10](https://arxiv.org/html/2410.02355v4) AlphaEdit；[S11](https://rikiyat.github.io/blog/weight-space-programming/) WSP作者报告；[S12](https://arxiv.org/abs/2611.39858) Edits Without Abilities。
- [S18](https://github.com/kmeng01/memit/blob/80426fd9316cf9a50c5ba15e0912f2c2c5bfe84b/memit/compute_z.py) MEMIT官方代码，核验blob `9aceb7c4a4b7fde9d66965c7d234fe262abb9fdd`。
