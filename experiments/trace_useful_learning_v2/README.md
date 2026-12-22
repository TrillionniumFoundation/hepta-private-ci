# 从轨迹模仿到可验证的闭环 Cell 学习

更新：2026-12-21，America/New_York。

本轮接续既有轨迹学习研究分支，执行冻结协议闭环实验、精确有理数复核和真实
Rust caller 互操作核验，推导有限策略类与上下文版本结果，并修复 Chain 的
跨轮次训练／校准数据曝光遗漏。结果支持分布式专业 Cell 学习路线。真实用户
接入、共同表征学习、完整产品采用和独立 foundation model 仍有实质工作。

## 1. 审计来源与范围

| 仓库与研究线 | 固定基线 |
| --- | --- |
| Hepta main | 7e6060e2290d126527565933ba74a50836990ed0 |
| Hepta research/trace-useful-learning-20261214 | 69be5a4083944f4bed5c1cc6077933b006afd23b |
| Chain main | 59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88 |
| Chain feature/chain-trace-useful-learning-20261214 | 993b3d1153fbf5150715c324f02a7aef67d61652 |
| Chain feature/chain-hia-native | 5c2631ba6723e8b65d683e365fe61103370c8771 |

[本轮库存](AUDIT_INVENTORY_20261221.json)重新枚举远端 refs 和研究线完整文件树：
Hepta 5,843 个分支、12,962 个 tracked paths；Chain 224 个分支、41,872 个
tracked paths。深读与运行聚焦 capture/replay、Cell fitter、context、Circuit、
artifact、useful-learning gate 和 checkpoint owner。枚举不表示全部分支逐行
审查，也不表示分支成果已全部合并成同一产品。

既有入口：[V1 研究](../trace_useful_learning_v1/README.md)、
[既有代码审计](../trace_useful_learning_v1/REPOSITORY_AUDIT.md)、
[原生发布、冷加载、撤回记录](native_validation_evidence/native_owner/README.md)。
历史 434 项 cloud 通过及另一个 desktop parity 通过保留原作用域，原 cloud
parity timeout 也保留；它们没有重复计为本轮新的全仓通过。

## 2. 冻结闭环实验

[原协议](closed_loop/PROTOCOL.md)和 run.py 保持不变。每个种子内，两条 continuation
共享由 256 条教师路径标签拟合的起点；随后各追加两轮，每轮 256 次教师查询。
共 20 个预先指定种子，跨种子参数允许不同；表示、head、prior 和拟合规则相同。

| 完整策略 | 教师路径错误率 | 697-task 总体成功率 | 平均动作 | 精确总体 loss |
| --- | ---: | ---: | ---: | ---: |
| 初始策略 | 9.375% | 25% | 22 | 4223/7680 |
| 追加教师路径 | 9.375% | 25% | 22 | 4223/7680 |
| 学生访问状态纠错 | 9.375% | 100% | 17.5 | 7/96 |

80 次候选判定全部比较实际 installed parent：20 次学生状态第一轮候选通过，
60 次拒绝保持全部参数及 generation。旧能力约束只覆盖无 instruction 锚点任务。

25,600 条训练记录、69,700 条总体任务记录和 100 次拟合有独立精确有理数对照；
最大量化误差为 480/961 个 Q24 单位。精确的是有理数对照，保存的 Q24 参数仍
是量化近似。证据：[汇总](closed_loop/evidence/summary.json)、
[逐项验证](closed_loop/evidence/verification.json)、
[独立分析](closed_loop/evidence/policy_class_analysis.json)。

总体评价另包含 1,526,720 次 policy forward、669,120 次教师路径 probe forward
及对应 669,120 个 probe 真值标签。不能只计训练查询作为全部成本。任务总体是
同一个公开有限模拟器；20 seeds 改变采样，不是 20 个真实用户部署或真实教师。

verify.py 现在把 summary 与独立 replay 结果绑定，拒绝 Python -O 禁用断言，
并记录自身 SHA。新增行为测试拒绝改变成功率/接受数、缺失结果和无效成本。

## 3. 原生数值路径及数学结果

[原生桥](closed_loop/NATIVE_BRIDGE.md)把同一训练记录交给现有 Rust head_ridge_fit。
[机器结果](closed_loop/native_evidence/summary.json)保留每次单批/四分片输出，
100 次拟合、202 次 Rust 调用全部通过；逐项核对 Q24 参数、Q72 残差、非 action
行和行为表，另有两个真实原生拒绝控制。原始请求/输出及构建来源同时保存。
数值互操作没有获得 Memory Replay、安装或奖励授权。

[有限策略类证明](closed_loop/POLICY_CLASS_ANALYSIS.md)证明 (0,0,0,0,1) 是当前
五 bin、无额外记忆的 32 种确定性策略中的唯一最优策略。完整指令教师的 loss
为 1/15，学生仍多 1/160。继续缩小差距需要改变表示或策略类。

[保护编辑与 Cell 生长判据](CIRCUIT_EDITABILITY.md)给出固定表示下保持旧输出、安装新目标的精确可解条件，
并用10个有理数例子核对最小范数解、软约束更新及Q24舍入误差。两个分别有益的Cell更新
合并后可能使完整电路变差；该构造支持联合版本与完整策略评价，不代表自动路由已经学成。

[上下文版本理论](THEORY.md)给出完整旧 native filter state 相同、换 head 后
正确 posterior 不同的反例。静态上下文可保留 Gram/交叉矩支持新 affine heads；
switching context 通常还需要顺序。head/encoder/router 与 recurrent state 的
版本转移需要作为完整策略的一部分评价。

[研究续审](RESEARCH_UPDATE_20261221_ZH.md)保留数据扩张、分片、路由、遗忘和
成本的历史正负结果，推导验证预算与可检测净收益的关系。固定数据增加 cell
没有自动改善 MSE；结构搜索、失败候选和验证成本必须全部计入。

## 4. Chain 已发布的修复

原 gate 只在 pending trial 保留训练/校准来源，完成或中止后可能遗漏历史曝光。
本轮 reservation 原子保存

\[
E_{\mathrm{next}}=E_{\mathrm{previous}}\cup T\cup C,
\]

并在跨 study、冷启动和中断恢复间保留。容量不足不消费 trial、不修改状态。

[修复与不变量证明](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7ee5bbbc91eeaa509079194ff3e2f6755b46bf1f/qualification/trajectory-useful-learning/EXPOSURE_HISTORY_V2.md)
对应提交 7ee5bbbc91eeaa509079194ff3e2f6755b46bf1f，已经正常 fast-forward 推送
并核对远端 ref。旧实现对新增回归产生 9 个失败断言/subtest；修复后在真实
checkpoint daemon 上 42/42 测试通过：22 gate、7 transport、13 native owner。

V2 应用 namespace 明确拒绝同 scope 的 V1 checkpoint，保留原 ledger、journal、
objects 和累计 alpha。真实旧账本迁移未执行；必须恢复原来源历史并保持
lifetime lineage，不能新建 scope 重置同一学习谱系的预算。

## 5. 接线与下一项验收

快更新采用固定表示下统计量、ridge/RLS 和局部编辑。慢更新负责 encoder、
任务表示、split/merge/prune 与路由，计入搜索、验证、通信和长期保持成本。
不同教师首先在动作、结果与技能语义层对齐；相同 shape 不代表同一坐标系。

| 项目 | 已有结果 | 尚需具体结果 |
| --- | --- | --- |
| 固定表示学习 | 分片统计量、原生 fitter、模拟闭环 | 获准真实来源到数值行 |
| Source/Replay | Memory、ledger、Decision relation 的实际 owner | 接入 ridge producer，贯穿撤回与每次使用 |
| 模型采用 | artifact、selection/install 组件 | 同一 parent/candidate 经评价、冷加载并完成下一任务 |
| Circuit 生长 | 稀疏路由、有限树、条件化保持实验 | 真任务净收益、自动上下文、长期保持 |
| Foundation model | 尚无该层级实证 | 多教师多任务共同表示、迁移能力、强同预算基线 |
| HIA | Q48双字矩累积、182次边界调用及3条满容量原生流 | 完整学习/owner接线与全输入native refinement |

[来源接线审查](SOURCE_ROW_INTEGRATION_AUDIT_20261221.md)定位了实际缺口：
现有 Replay host 训练 tabular artifact，尚无 HeadTrainingRow/Statistics/RidgeLearner
caller。最小实现应复用现有 owner，运行固定的 source-byte producer，保留
row→source membership，再由现有 artifact owner 复验。手写数值行再发布 artifact
重复已有覆盖，不能关闭该缺口。

HIA 当前入口已完成一次新的 source/context/Core 检查、直接 x86-64 代码生成、GNU ld 链接、
编码核验及原生工作负载评估。完整输入、作用域与执行回执见
[本轮功能记录](HIA_Q24_NATIVE_INTEROP_20261221.json)，实际编译源码见
[q24_ridge_lhs.hia](closed_loop/hia_q24_functional/q24_ridge_lhs.hia)。

该算子计算两条整数特征样本的正规方程一行左端，系数为 Q24。7条冻结记录包含6组不同ABI
输入；同一共享库分别作为 baseline/candidate，共14次原生调用，HIA VM与独立整数参考均匹配。
超过32位的左端结果为34,493,956,096；host独立计算的精确解残差为(0,0)，改变系数一个最低位后
为(-4,-6)。基线和候选相同，结果为 unchanged；本轮未比较速度，也未建立全输入native refinement。
Core接纳、同实现编码重建和有限原生执行的验证范围在记录中分别保留。

生产合约使用i128存储Q48矩，最坏累积达到2^70；当前读取的HIA Core标量目录最大64位。
后续[Q48双字累积](hia_q48_wide_accumulator_20261221/README.md)已用现有64位标量实现受界累积，
保持Q24输入界和65,536行容量，并取得正负2^70的实际原生返回。91条不同ABI输入的两角色
共144次正常调用、38次预期拒绝均通过独立整数复核；同库对照未比较速度。首轮30秒预算
耗尽的原始记录也保留。单步阶段使用参考构造状态；随后[完整原生流](hia_q48_full_streams_20261221/README.md)
对同一ELF执行三条各65,536行的序列，共196,608行、589,824次标量调用，全部逐行返回记录
通过独立整数前缀回放。正负极限流分别到达±2^70，固定跨正负流回到零。三条有限轨迹
没有建立任意序列的机器码等价证明；生产owner状态集成、通用i128与signed全输入native
refinement仍需独立工作。

此前缺失Python路径而exit127的
[旧观测](native_validation_evidence/hia_availability/live_observation_20261221.json)保留为历史结果，
不能代表当前入口。类型、shape、资源、版本和编辑事务是HIA可承载的实现契约；语言执行成功
本身没有完成表示学习、Cell电路或总训练时间优势的验证。

## 6. 复现与环境恢复

依次运行 closed_loop 下的 unittest discover、run.py --output 新目录、
verify.py 新目录、analyze_policy_class.py 新目录；原生桥命令见其文档。
run.py 拒绝覆盖既有 output。固定行为结果与平台运行时间分别核验。

云 executor 在首轮后离线，重连得到的新容器未保留原 /tmp；共享 workspace
中的原始理论文件仍在。正式交付使用配置内 desktop 的新执行，保留缺失
threadpoolctl 的首次启动失败，再在独立依赖目录安装后复现。增强 verifier
恢复后的 SHA 与云端已审版本完全一致；独立 analyzer 重建为明确的新 revision。
已观察的云端结果不代替这次新运行的原始数据。

[最新 WSP 正向证据](WSP_RECENT_EVIDENCE_20261221.md)补入 WeightCode 的条件化新计算安装、
ICL 内化、Edit-Ready Training 与 ALTER，区分无梯度安装和含 BP 的准备/学习阶段。
可复用的 `p(W,I)` 在目标 cell 上重新测量并构造更新，支持研究能力安装和跨 cell 适配。
四项均为预印本，本轮未复现其 LLM/VLA 实验；现有 ridge 数值桥也不是 WeightCode 主协议复现。

[研究续审](RESEARCH_UPDATE_20261221_ZH.md)保留此前证据和成本结果：AlphaEdit ICLR 2025
官方 target-latent 实现仍含 Adam/backward；本项目 ridge 0.01135 秒、强 L-BFGS 0.00461 秒
的既有对照保留。程序发现、目标测量、教师、验证、通信、安装与失败候选必须计入总成本；
新文档给出相同效果门槛下的复用摊销条件。

## Circuit runtime source audit (2026-12-21)

[The source audit](CIRCUIT_RUNTIME_AUDIT_20261221.md) distinguishes actual numerical routing, durable Circuit V2 execution/reconciliation, and the remaining production host connections at the fixed 69be baseline. It preserves the existing recovery behavior, records the exact Rust caller search, and gives explicit analytical communication budgets rather than claiming a network speedup.

### 真实 Replay 到原生 ridge 首跳接线（2026-12-21）

[实现说明与边界](SOURCE_ROW_IMPLEMENTATION_20261221.md) 记录了真实 Memory Replay、原始认证 Decision、原生 `CellHeadRidgeLearnerV1`、现有 Cell/artifact owner 与当前来源复核之间的有界接线。最终语义修订 v4 的 Agentd 集成测试 **15/15** 通过；此前 v3 的 Intelligence library **100/100** 通过，版本与日志分别保留。

本轮支持固定 identity encoder、确定性零 prior 的一次 action readout 更新，包含真实撤回、历史 ACK、owner 冷重开和 payload 字节回读。相同 feature schema 的不同动作空间可共享 encoder，但 Replay 目标与实际训练 contract 仍分开绑定。

持久化 pin/request 恢复、真正新进程自恢复、native 动态时钟调用链、外部完整轨迹、多代训练与 PoUW 效用证明仍是独立未闭合工作。历史 [source-row 审计](SOURCE_ROW_INTEGRATION_AUDIT_20261221.md) 保持当时记录；本轮实现追加说明不回写历史结论。

[原生源码与验证包](source_row_evidence/README.md) 保留完整测试和版本对应。

## Fixed-anchor online ridge recurrence (2026-12-21)

The [fixed-anchor recurrence diagnostic](online_ridge_recurrence_20261221/README.md) derives exact addition/removal updates for the same linear objective, documents moving-anchor and Q24 inverse-storage counterexamples, and records 126 independently checked states. It does not alter the first-hop production eligibility rule or claim full-model BP speedup.

## 最新 main 推进与研究分叉核查（2026-12-21）

[最新主线静态审计](HEPTA_MAIN_DELTA_STATIC_AUDIT_20261221.md) 核对了本轮期间 main 的6个提交/10文件变化，以及真实共同祖先下的研究分叉。研究侧 ridge 求解器与 artifact 是独有增量；不能用主线覆盖，也不能把无直接覆盖视为已完成合并兼容。完整固定对象与未应用的三方预览保存在[证据包](main_delta_evidence/README.md)。

[完整三方整合候选](main_merge_preview_20261221/README.md) 已在独立索引重放并独立核对全仓路径，保留研究增量与主线功能。它尚未应用到生产源码；随后 main95db28a 的完整根树核查只发现 research 子树推进，新增研究内容另行审阅。

[Source-aware Circuit 候选与中断证据](circuit_pending_evidence_20261221/README.md) 保存12文件完整增量、编译与实际取消日志。完整行为门槛尚未通过，联合新进程恢复路径另行验收；本快照未替换生产源码。

[最新 main 研究增量审计](latest_main_research_20261221/README.md) 固定95db28a，核对新增1233条路径和52份README全文，保留现有SCAN局部成功、head196七臂质量拒绝与HIA功能结果的实际边界；包内原始来源和完整研究树可核验。

[保存策略的精确 regret 分解](ownc196_saved_regret_20261221/PUBLISHED.md) 对原305世界的2135候选根值与305个E6根值进行精确自洽核验，保留每策略自身占用、分层差异、原始失败及未执行v2修正。完整结果和原始来源依赖均可重查。

[以实际父策略为基准的闭环改进条件](policy_alignment_20261221/PUBLISHED.md) 已给出完整推导、12个策略的精确核验与独立数学审阅；局部最优 gap 不增仍可能显著降低整体收益，逐状态改进约束也可能排除有益协同。

[多代来源与实际安装审计](multigeneration_audit_20261221/README.md) 已固定27份生产/边界源码与3份RLS参考并复核。底层learner支持g→g+1，但当前published/selected不能代替installed；完整来源、跨代行去重和真实运行owner adapter仍需落实。

[跨进程恢复与真实 Circuit 代码交付](restore_circuit_evidence_20261221/README.md) 已将26个最终Rust文件装入研究分支，保留 Agentd 29 PASS（2个helper跳过）与原生路由11 PASS、完整失败历史及机械格式化来源。它实现恢复后三头的真实Decide/Exit与learned-abstain，未宣称跨多代在线训练和公开奖励已闭合。

[占用与masked-gap精确分解](ownc196_occupancy_gap_20261221/PUBLISHED.md) 已发布全部31个原包文件与执行证据：2135个world-arm、6405个通道差精确闭合；同一joint196 continuation退化的占用项随锚变号，T_to_C单通道负项也不等于该类别总收益为负。保存资产诊断没有新增策略或重跑训练。
