# Hepta 原生权重编程子系统：分层设计与证据边界

日期：2026-12-22。本设计将既有工件所有者、HIA 数值内核、宿主规划器和独立质量评价连接起来；各项“已完成”只由其对应最终回执成立。它没有把研究控制器、LP 最优解或一次原生调用等同于生产模型改进。

## 一、三个实现层和两个模型对象

**既有原生所有者**承担模型快照、张量语义、允许修改区、逆补丁与代际状态。此前 Runtime 已有真实 F32/F64 参数编辑、147 值保护、逆 manifest 恢复及完整父工件核验；质量接受与拒绝由可信宿主绑定候选后派生，原生编辑器本身并不判断模型是否更好。[1]

**新增 HIA 区间内核**承担可界定的数值合同：读取有限概率/动作边界，求交、检查空集、处理开闭端点、输出投影或回退。它不能自行证明 posterior 包络覆盖环境，也不能把逐状态可行区间变成一套共享权重。源码、编译、原生执行、实际数据行、正式 Runtime 往返分别需要回执；其中一项通过不替代其余项目。

**宿主规划与评价**目前仍包括 Python/SciPy 的 49 维共享头 LP、同目标 Adam、完整原 Actor 前向、物理 DAG 和 payoff PMF/CVaR 评价。LP 对代理目标的数值最优不等于 NDU 最优；这些部分尚不能统称为 HIA 原生。

模型身份必须贯穿三层。E6 是研究用 renewal 事件模型，结构为 85→48 tanh→4，Belief 控制两个终端分数，另外三个头给 continuation Q。Pocket4 是 Laya encoder、PRICE scorer 与 ACT/ESCALATE adapter；ACT 表示本地回答或升级，不是买卖动作。现场回执显示服务守护进程存活而实际训练 worker 为零，不能把常驻服务或累计作业数当成当前训练。两者的参数、数据、目标与证据不能互换。[2]

## 二、六个模块怎样进入权重编辑

| 模块 | 可定位的缺陷与候选 | 必须保留的验证 |
|---|---|---|
| 状态表示 | 字段单位、仿射归一化、历史缺失、隐藏状态混叠；已知可逆输入变换可折叠到首层 | 比较接口修复与权重修复；缺失信息不能由输出头凭空恢复 |
| First-Passage / Reset | 首达标记、终止掩码、费用前缀、reset 后状态 | 完整轨迹与首次动作分叉；状态机错误须由实际状态合同修复 |
| Call / Put 双通道 | 互补符号分数与边界 tie-break | 保持停止类别仍可能降低收益；翻转符号须由整个 posterior 区间支持 |
| Belief | 置信度偏差、共享头无法同时实现逐行目标 | Brier、动作、实际 F64 producer 三项分开；解析 bank 只给模型自身 law 的条件信息 |
| Continuation Q | Q 排序、legal mask、末端与继续边界 | Bellman 残差与真实 payoff 分开；同时改 Q 后须重新绑定真实父动作 |
| NDU 价值控制 | 局部指标改善掩盖尾部风险、资源成本或能力退化 | 完整混合分布、费用、完成率、成本、固定有效组与独立质量门 |

本轮已发现并修复一个具体逻辑缺口：父概率 0.4、posterior 0.48、候选 0.55 时，Brier 可改善而 Put→Call 使期望收益从 +0.04 降为 −0.04。加强后的规则只在整个区间支持新符号时切换。若转移、费用、停止路径和 Q 均固定，且所有可达 posterior 都被包络覆盖，终端二点 payoff 才能获得一阶随机占优。独立 law 不被包络覆盖时，这个保证即失效。

## 三、REA、ModelRx 与 Hepta 的关系

REA 提供工件发现、结构检查和证据组织思路；检查到模型文件不代表已经解释内部语义。ModelRx 更接近修复流程：先做非权重排查和失败/健康状态分离，再编译条件修改，最后检查能力底线与导出后行为。其 probe 使用激活数据，不能解释为只看权重即可理解能力。[3]

对 Hepta 可迁移的是这种证据顺序，而不是原样复制算子。ModelRx 的 gate/up/down 乘法门与 E6 的 tanh 头不同。对固定隐藏特征，候选目标必须位于共享参数能够实现的函数空间；逐行投影成功并不证明全体状态能由同一 49 维向量实现。真实不可行时，应输出约束冲突与允许修改域，避免在同一受限空间反复训练。

## 四、Agent 的自主闭环

1. **取证。** 固定源版本、父 checkpoint、数据语义、允许参数、受保护值与运行时；把失败状态与完整行为轨迹关联，区分实现错误、表示缺失和参数偏差。
2. **规划。** 在开发集上提出限定编辑，记录结构推导、可实现性、预算和未满足前提。纯权重、运行时 guard、解析 bank 替代是不同候选，不能混报。
3. **编辑。** 在隔离工件生成候选，以父身份和代际条件约束 patch；先保存准确逆变换，验证保护区与重新加载结果。
4. **评价。** 候选字节和确认集动作先封存，再由独立评价器读取两种 law。确认数据不得返回编辑器继续调参；所有失败、拒绝与算力消耗进入账本。
5. **选择或恢复。** 宿主核对完整质量门及当前 HEAD，再提交受允许的研究状态；失败恢复准确父字节。已有单写者、可捕获异常的恢复资格不能扩展为任意断电、并发篡改或生产热切换保证。[1]

目前这条闭环的各部件具有不同成熟度。64开发、128确认的正式实验已经完成；新纯49参数候选未满足严格质量门。恢复版r2区间核完成20次真实原生调用，32条实际开发状态与冻结host guard逐位一致；参数owner经19次正式worker API和3次native参数调用完成no-op、真实候选拒绝、196词恢复与冷重放。参数规划与持久owner仍有宿主代码，自主电路解释和生产全局NDU还没有因此完成。

固定teacher分支的共享参数违反量有精确正下界；后续完整union以136次LP完成当前128个分支组合和数值诊断，仅得到父identity，完整Actor同producer复核466/466通过但无新增改进。另对一致的精确实数固定特征模型，已用严格正依赖与满列秩证明：逐状态Brier不退化的49参数改动只能为0。该结论不证明硬件F64参数唯一，也不意味着全局NDU必须逐点不退化。应改变表示或预先登记全局风险权衡；不能只追加同域训练。确认数据已经曝光，新候选须使用新的独立确认。

资源计划优先提交 HeptaRuntime 的 Colab/Kaggle 可执行合同；记录实际准入、原请求和完成状态，不以定时续研任务替代实验。诊断前向、失败候选、solver、Adam、守卫、打包与 Agent 成本分别入账；未知费用保留未知，不能默认零。

本轮 LP 与 Adam 的比较冻结同一数据、49 坐标、参数 box 和代理目标；单一学习率、固定步数的结果只说明该配置的表现。相同数据预算不等于相同计算预算，宿主求解器更低的目标值也不能外推为传统端到端训练已被替代。

## 五、NDU 接入不能越过的边界

既有 Rust NDU evaluator 接受 utility、risk、resource 和 uncertainty 贡献，执行风险/资源上限、Pareto 与可选已登记 scalarization；返回建议，不授予选择或实际效果权限。planner 入口要求候选与可信宿主观测的 owner 贡献完整覆盖，并绑定冻结 policy 与评价摘要。[4][5]

相对地，当前 Hepta HIA Agent 的 OBJECTIVE_SCHEMA 仅列 latency_ns 和 artifact_bytes；不能把另传的“收益分数”悄悄当成已有原生 NDU 目标。[6] 正式连接还需要声明收益单位、归一化、风险/资源上限、未知成本处理、评价数据角色和所有者归属，并以真实 NDU receipt 核验适配器。

本轮可报告 expected payoff 与整个世界混合 PMF 的 CVaR。平均单世界 CVaR 不等于混合 CVaR；因此固定基线有效组诊断只分解可加收益分量，不能代替全局风险目标。固定 κ 网格、未定价的物理计算、E6 的条件风险效用都不应改名为生产 NDU。

真正闭合生产目标需要：Pocket4 的独立可用未来数据、实际部署语义与权重候选的同一身份、完整模型和风险/成本评价，以及满足采用合同的真实回执。研究成功或全部功能测试通过不会自动补齐这些证据。

## 固定来源

[1] [Runtime B49 正式编辑、质量决定与恢复记录](https://github.com/TrillionniumFoundation/hepta-runtime/blob/53b9c3f74400f08e5ae0686717eeaa69d5e69bee/research/wsp_b49_saved_quality_formal_bridge_20261222_0b80/README.zh.md)。

[2] [Pocket4 Laya resident 语义](https://github.com/TrillionniumFoundation/heptatrader/blob/f897bdb82071939c530e5c3c55ccadcbcb97a6b6/research/neuron_learning/laya_cell/RESIDENT.md)；[本轮现场记录和原部署判定器诊断](https://github.com/TrillionniumFoundation/heptatrader/tree/3576ba394b3847255ccec79c718216edf4df91b2/docs/research/wsp_checkpoint_20261222_7b12)。

[3] [ModelRx v1](https://arxiv.org/html/2612.32829v1)。官方代码与权重链接尚未核到，不能声称官方能力复现。

[4] [NDU evaluator.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3f73e2a24371ddea2d72e50733649bb4c50d298/codex-rs/hepta-ndu/src/evaluator.rs)，Git blob 072b84f7abd0cd4276092b0afd24af22a49f4032。

[5] [planner_ndu.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3f73e2a24371ddea2d72e50733649bb4c50d298/codex-rs/hepta-control-plane/src/planner_ndu.rs)，Git blob 9ed0897a941bed8b1a688a7733271c9644bf40f9。

[6] [hia_agent_contract.py](https://github.com/TrillionniumFoundation/Hepta/blob/1e72dae6b52f52ff2fe67fdc3dbd02d76e54fcfa/hepta/hia_agent_contract.py)，Git blob c169984efd8d75f1a5026bb06b3afb933b57e8ec。


## 六、新增CCF候选算子与真实loader桥接

固定官方CCF源码后，独立NumPy验证完成34项检查、31次小矩阵调用，0模型前向/梯度/生产写入。A'=A(Sc+epsilon I)(mu Sg+Sc+epsilon I)^(-1)是给定二次目标的局部候选生成器，不包含完整NDU或停止风险。父adapter参考必须处理BcAc−BpAp；组合rank可能超过固定槽容量。Hepta `.A/.B`与官方PEFT自动发现接口不同，PRICE两层和ACT前64列都需要各自真实输入统计。完整说明与原始源在Runtime PR558的CCF目录。

本轮实际生成/采用CCF模型候选为0，HIA Cholesky与LoRA布局owner也尚未由这一算术资格完成。全局NDU、激活采集和实际模型质量不能由小矩阵测试代替。
