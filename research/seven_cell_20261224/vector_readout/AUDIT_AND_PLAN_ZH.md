# Hepta 细胞系统：架构判断、七谱系增量与 HIA 开发出口

2026-12-25。最新核读 main 固定为 `ace1a657dbf6fb6782db82fac17465eb04e18c9d`；
原完整路径审计固定在 `c85ff8b89a7111f5deb37e0c42434ab78dac2026`，七细胞研究基座仍为
`68d5180bbc9602e38489528eb76b3cc565b6a800`。本文件是同一份架构与开发计划的增量整合，
本轮实际实现、执行及失败记录以 [README](README.md) 和各固定来源为准。

## 一、结论与覆盖

**问题一：能否形成以 cell 为基本单位的仿生系统并达到 RSI？** 可以沿现有工程基础建设
可恢复、有状态、可分化、可学习的 cell 系统；强 RSI 和全面超越现有 agent 仍是待验证的目标。
已有真实 HIA 前向、局部权重更新、普通任务受控采用和有限策略收益；同时有固定 decoder 不可达、
强梯度与直接编辑得到相同权重、长训排序反转及多代全部保持等证据。可编辑性与局部收益不能替代
“改进器本身在新任务、保持能力和完整成本上持续变强”的验证，定义与四组实验见第六节。
来源：[最新细胞研究](LATEST_CELL_RESEARCH_DELTA_ZH.md)、[HCSN](LATEST_HCSN_DELTA_ZH.md)、
[main/HIA 增量](LATEST_MAIN_HIA_DELTA_ZH.md)及第四节历史结果。

**问题二：选择什么干细胞、分化多少种？** 保持 canonical 的
**一套共同执行契约、四个 kernel 族、七个功能角色、动态实例数量**。
stem 先由版本化执行/状态契约、实际可部署的共享不可变 encoder、私有小头/快状态及更新规则组成；
按同信息、同预算的质量与保持试验选择具体底座。Laya 是现有规范的初始候选，HCSN 是可替换动态核候选，
都不能凭名称直接确定为唯一 stem。七角色是当前工程划分；一个逻辑角色可有多个实例，实例也不等于进程。
第二节给出选择方法，第三节给出角色、状态和 HIA 工作边界。

**问题三：framework 是否适应、是否重构？** DecisionCell→Circuit→Organ 的方向仍适合；
应定向重构向量/时序材料消费、实际 native backend、版本联合采用和全成本调度，继续使用原 TaskFlow、
owner、journal、FinalUse 与 NDU 主体。main 本次只增加 WSP 研究路径，没有改动这些 canonical 架构文件。
不另建总控框架或给每个 cell 复制数据库、恢复服务与执行权威；第七节以同一累积版本的真实任务链验收。

在旧 `c85ff8b` 上，本轮完整枚举 18,326 个跟踪路径和当时的 5,920 个远端 heads。
由路径推导 2,468 个目录、23 个顶级目录；`codex-rs` 10,423、`research` 4,943、
`tools` 1,193、`qualification` 683、`docs` 244 个路径。
该旧 main 的 13 个 `.hia` 文件全部位于 research，未见 `.hepta` 后缀；这不是当前全仓 HIA 能力上限。
后续 `c85→ace1` 完整差分为 4 提交、38 新增路径；引用快照为 5,923 heads。
另有 HCSN 固定 `c5bc7582` 的完整 503 新增路径差分、HIA 集成固定 `86b606cd` 的 953 变更路径差分，
分别做定点语义核读。NDU/WSP 的部分 compare 返回 300 条上限，未把它们称作完整文件覆盖。
具体范围及固定来源见上述三份增量报告，不把不同分支的数字累计成同一次全仓复审。
目录及引用清单完整枚举与关键调用链语义审阅是不同覆盖层级；本轮没有声称逐行复审所有分支。
上轮较广的树与语言扫描及其边界保存在[基座 README](../README.md#二仓库覆盖及版本边界)。
本轮未恢复 main 已撤回的敏感原件，也未读取旧研究的封存正式 E。

### 与现有整体方向的关系

本报告从属于现有[全局开发规范 v8](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ace1a657dbf6fb6782db82fac17465eb04e18c9d/docs/DEVELOPMENT.md)，不建立另一份全局执行权威。
该规范的目标已是有状态、向量化的 DecisionCell，组成类型明确的 Neural Circuit，再由稳定端口封装为 organ/CNS。
共享 base、organ adapter、cell adapter/head，事件驱动的稀疏激活、快执行与慢学习两循环，均已有明确设计。
TaskFlow 的持久 run/step/outbox/reconciliation 是 Circuit 的执行基础；应沿现有模块演进。
当前问题主要是这些目标与具体 Reader 的标量投影、实际 native 材料消费、分支组合和长期效用证据之间的差距。
已有向量 trait 及本分支 affine 参数准入，并不等于具体 ordinary Reader 已加载并调用该 HIA 镜像。

该规范将 Laya 作为初始可训练实现候选，同时明确后端中立及未因此激活产品。
所以先测实际可部署的共享 encoder/小头，再比较 Laya 或其他候选的质量、驻留内存和全费用，
不能仅凭名称确定最终 stem，也不需要每个实例复制完整模型。
NDU 主体仍只有 System/Domain/Agent/Episode；DecisionCell 是所属主体的局部计算与适应单元。
细胞或 organ 的组合不等于另建 NDU 主体，也不要求每个细胞同步调用中央求解器。

[静态 STATUS](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ace1a657dbf6fb6782db82fac17465eb04e18c9d/docs/STATUS.md)
列出40模块、205合同、67持久域、91工作包，并明确动态事实另查真实候选。
这些清单和旧 baseline 标签不是当前分支运行完成率；下文将实际新增代码与运行结果单独核对。

### 已有增量应复用

- [主线角色](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ace1a657dbf6fb6782db82fac17465eb04e18c9d/codex-rs/hepta-types/src/cell_role.rs)
  是 11 个语义枚举值；运行时 `CellDefinitionV1` 没有按七谱系通用分派。
  HNMF 的七类记忆群体是另一套分类。
- [typed-owner 分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f42e3301166abb982cf98653c71f2cee1fd436d9)
  已有 sealed `CellKernelV1`、泛型 checkpoint、第二种 Temporal 内核和冷恢复兼容。
  保存的历史 gate 为 330 passed；本轮未重跑该 Rust gate。
  production provider、异构 microbatch、分裂和迁移仍需接上泛型路径。
- [MEM next-use 分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/77db76adc3fde321d5b21cd4d3daac2f619e5225)
  已有 append→sync→witness CAS、原锁内 currentness 检查、原 clock/owner 绑定及普通 reader 消费真实 head。
  保存的历史 gate 为 593 passed、10 skipped；这不是本轮执行结果，也不是断电或新任务泛化证据。
- 七谱系基座已经记录 43 个 HIA 数值核、50 个新进程恢复核对和真实迟到反馈。
  研究宿主与默认产品仍是两条路径。角色名、内核数量和单测数不能换算成完成率。
- 元数据增量核对补入此前遗漏的 [robust-credit 候选 `546cc151`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/546cc15113cb397f4d9748a27e31d845997fd268/research/seven_cell_robust_credit/README.md)。
  其 [CJ06](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/546cc15113cb397f4d9748a27e31d845997fd268/research/seven_cell_robust_credit/CJ06.md)
  已将 Temporal 与 MEM 放在同一 journal/witness，验证双未决次序及截断恢复；两项提交仍分开，未证明业务原子发布。
  [可选普通 Agentd 学习入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/546cc15113cb397f4d9748a27e31d845997fd268/research/seven_cell_robust_credit/AGENTD.md)
  已接来源、拟合、选择、下一任务及两代冷读，采用/保持场景使用受控模型与评分键，默认命令行不自动启用。
  [21 库/25 导出候选](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/546cc15113cb397f4d9748a27e31d845997fd268/research/seven_cell_robust_credit/CANDIDATE.md)
  包含 20 个标量库和一个借用缓冲区寄存器；其历史三包 gate 为 959 passed、8 skipped，后续不同切片不可累加。
  已核对 [candidate_image.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/546cc15113cb397f4d9748a27e31d845997fd268/research/seven_cell_robust_credit/candidate_image.py)：唯一 buffer 导出是固定寄存器 `f0`，不是批量矩阵头。
  因此本轮定位为针对 SITE 范围限制的明确向量 profile 与新域实验，不宣称全仓首次使用 buffer 或批量计算。
- [native-gate 最新 `3c3ceed`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3c3ceeda60689fb16cc51c16f2416ef72471b6ed/research/cell_system_audit_20261225/selected_next_use_v1/README_ZH.md)
  已完成原 ArtifactOwner 选中头的一次普通 Reader 再消费，Q24 得分同为 8,235,710，外层 durable exit 0。
  它新建消费者参数 owner，不等于恢复旧 CellParameterOwner；该已预测窗口不增加独立泛化样本，physical I/O 成本仍未完整。
  上述均为新增核读的上游记录，不是本轮重新执行的 Rust gate 或实验。
- 新 NDU 分支的[自然四模态接口审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/93e79359785803ff055f9bd7e1b972f1cf2ba1dd/experiments/multimodal_output_portfolio/natural_four_modality_audit_20261225/README_ZH.md)
  定位了旧 16 个 context 的 64 次真实 encoder forward、四路 768 维冻结表征及 head8 anchor。
  旧一次 stateful 更新的 proxy 增益与实际 codec 退化方向相反；`93e7935` 快照侧重恢复接口/原件身份，未新增自然训练。
  因而不能称全仓没有真实多模态前向；默认产品接线、新 profile 迁移与未见数据的品质仍需分别验证。
  该阶段定点核到 `2da76ba2706f226b9183ca3a16e3c7d138e5cf9d`：[1,024 例原生复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2da76ba2706f226b9183ca3a16e3c7d138e5cf9d/experiments/multimodal_output_portfolio/hepta_all_boundary_control_20261225/native_validation_replay_v1/RESULTS_ZH.md)
  真实覆盖旧 validation 的 59 条 depth-2 路径、128 次 refinement，原生与 NumPy 最大绝对差约 `1.15e-14`；不增加独立 holdout。
  [策略准入及采样修复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2da76ba2706f226b9183ca3a16e3c7d138e5cf9d/experiments/multimodal_output_portfolio/hepta_initial_state_20261225/INPUT_CONTRACT_REPAIR_ZH.md)
  统一冻结 NPZ 元数据/child identity 检查，修复精确 CDF 及零概率尾隙；保存的 Rust gate 为 352 passed，本轮未重跑。
  [真实 Colab 验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2da76ba2706f226b9183ca3a16e3c7d138e5cf9d/experiments/multimodal_output_portfolio/control_qualification_20261225_418/README_ZH.md)
  复验有限可见反馈及指数矩校准；另有[一般递归偏好参考](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2da76ba2706f226b9183ca3a16e3c7d138e5cf9d/experiments/multimodal_output_portfolio/recursive_observable_feedback_20261225/THEORY_ZH.md)
  的本地 162 配置/2,484 完整策略对照。这些已超出单纯接口恢复，但仍不是新增自然训练或普遍收敛证明。
  [最新旧结果核账](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2da76ba2706f226b9183ca3a16e3c7d138e5cf9d/experiments/multimodal_output_portfolio/audit_20261225_418/LATEST_RESULTS_REVIEW.json)
  中两 seed 的 all8 仍选静态路线，continuous 所选路线均零 allocator 调用，独立 confirmation 为 0；不能把校验通过当动态分配优于直接基线。
- 最新 [NDU/WSP 增量](LATEST_CELL_RESEARCH_DELTA_ZH.md)继续核到 output `9733331d`、completion `ca146412`、WSP `6ef3fd22`。
  新 critic/tree 确实拟合参数，但两 seed 仍选静态 Emit；All8/continuous 的 44 模型原件在该窗口没有变化，不能重计训练。
  七固定完整策略的精确 LP、可见输入条件组合及 Q32 表内验收已增加正证据；它们的“七策略”并非七功能细胞。
  shared Encoder→原 generation session 有新增源码，固定尖端的八项新测试尚未运行。
- [HCSN `c5bc7582`](LATEST_HCSN_DELTA_ZH.md)已有相关/刷新序列模型、配对三龄状态、局部逆写、真实任务和 HIA 前向/学习核。
  其 503 项增量全是新增研究路径，没有修改生产 owner 或服务入口；采纳其状态/神经元公式需要单独的 profile 和公平比较。
  [HIA 集成 `86b606cd`](LATEST_MAIN_HIA_DELTA_ZH.md)新增成对 outcome/next-state 的 Rust entropic backup，
  以及原 Memory writer 退休和 handoff fences；结构工作量不等于物理成本，Rust 数值函数也不等于已 HIA lowering。
- 本分支已实现 [affine 材料准入](../../../codex-rs/hepta-infer-worker-host/src/affine_parameter_profile_v1.rs)
  和 [原 Reader 的同步 `with_current_material`](../../../codex-rs/hepta-agentd/src/cell_parameter_reader.rs)，沿原 parameters→artifacts 锁序执行并在结束后复验时间。
  返回引用的 `current_material()` 不保持 CURRENT 到计算完成；新的持锁接口也没有替代 source 时效/权限或 FinalUse。
  该[七文件冻结版本](results/rust_final_source_manifest.json)的[真实双包门禁](results/rust_final_gates.json)已通过 598 项（Agentd 401、worker-host 197）；
  17 项 targeted 测试包含在 401 项内，原配置另有 12 项 skip，未新增排除；初次缺少 codex 前置产物的失败记录仍保留。
  实际 image 加载、同一材料的 native 计算及原 receipt 适配仍按 [native 接口审查](NATIVE_INTEGRATION_PLAN_ZH.md)继续，门禁结果按其精确版本单列。
- 新增 HIA simplex 数值核已[真实编译](results/simplex_build_v1.json)，并通过 [11/11 原生测试](results/simplex_tests_v1.stderr.txt)：
  覆盖输入盒上的模型约束、每行 Q24 总质量精确为 `Q`、联合舍入及拒绝时输出不变。
  [执行记录](results/simplex_tests_v1.json)明确未使用真实数据。随后 [Rust simplex 准入](SIMPLEX_ADMISSION_ZH.md)也已实现，
  新冻结七文件版本通过 [602 项完整包门禁](results/rust_simplex_gates.json)（405+197，原配置仍跳过 12 项）；
  21 项 target 是其中子集，旧 598 项证据保持原字节。精确概率合法性仍不证明任务质量或生产接线。
- 研究用 [held-image owner](HELD_IMAGE_ZH.md) 已通过 [13 项独立进程门禁](results/held_image_tests_v2.json)：
  同一主 ELF 快照、kernel seals 和真实导出映射相绑定，路径替换与外部旧 FD 路径缓存不会返回错误 reader。
  FIFO 首败与修复前后原件保留；该实现仅覆盖可信 Linux 研究进程的主映像，不覆盖完整动态依赖，也未接入 ordinary/FinalUse。

**分支边界：上述实现不是一个累积产品版本。** 定点树核对确认 `546cc151` 不含 `77db76ad`
的 parameter Reader、next-use、ordinary SequenceCell stage 与 canonical V3 文件；它有自己的普通学习入口和 CJ06。
所以两边成功记录不能相加为一条已闭合运行链。须先在同一组合 commit 验证，具体符号、调用次序和
数值范围约束见 [INTEGRATION_GAP_ZH.md](INTEGRATION_GAP_ZH.md)。

## 二、如何选择“干细胞”

基本单位定义为带谱系、版本、状态和受限端口的计算单元：

`Cell = (identity, lineage, role, original owner binding, kernel/model profile,
         parameters, fast state, eligibility, time/reset semantics,
         typed ports, budget, generation)`。

共同 stem 包含共同执行契约与可共享的不可变 encoder。每个实例保留私有小头、状态、
资格迹及更新规则；按任务条件分化，而不是给每个实例复制完整大模型和工具进程。
同一 encoder 的缓存键至少包括输入内容、可用时点、缺失掩码、用途及 encoder/preprocess 版本。
不能仅凭文本相同复用跨时间或跨权限的观察。
现有[仿生规范中的 Laya 审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ace1a657dbf6fb6782db82fac17465eb04e18c9d/docs/learning/NEURAL_BIOMIMICRY_SPEC.md)
还指出其输入联合编码 question、options 与 state。不同问题或动作选项不能只按 state 命中旧 embedding；
共享权重不自动节省这次前向。若采用独立的公共感知编码与私有决策头，必须检验拆分后的信息充分性和任务质量。

四个 kernel 族承担不同状态与效果，候选 profile 分别准入，不要求相同 checkpoint 字节布局：

| kernel 族 | 初始实现/候选 | 共同契约之外必须显式绑定的内容 |
|---|---|---|
| 小型数值头 | 已实现 Q24 affine、多头；后续有界低秩/小 MLP | 特征轴、头坐标与单位、bias 布局、量化/舍入、范围和输出语义；独立 `[0,1]` score 不自动是概率 |
| 显式时间动态核 | 原 Temporal；GRU/SSM、HCSN 三龄/刷新等各自比较 | dt 的单位和范围、事件/可用时、旧状态读取顺序、跨层 pipeline 延迟、缺失、reset 与完整恢复状态 |
| 持久读写核 | 原 MEM、CognitiveStore、parameter journal/witness | 单写者、CURRENT、迟到反馈依赖、退休/恢复 fence 与实际字节持久化；数值写入建议仍由原 owner 提交 |
| 确定性服务核 | 原校验、报价、动作 mask/解码与工具协议端口 | 输入拒绝、取消/截止、效果身份与原 TaskFlow/FinalUse；计算成功和物理效果完成分别记账 |

具体 encoder 先采用当前实际可部署版本作为冻结基线，比较独立编码、共享编码、共享加私有适配器。
选择指标为任务质量、负迁移、冷启动、驻留内存、总延迟和训练成本；不能仅按参数量选择。
语音和图像前端可不同，时间/缺失/来源接口保持明确。HCSN 的部分事件实验使用整段录音归一化，
不能直接当作即时因果流；共享时钟网络有 L−1 宏步延迟，必须随端口合同和评价对齐。
选择动态核时保留同形 BP/AD、普通 sigmoid/LIF/GRU 及去相位对照，先验证机制收益再扩大谱系实例。
来源：[HCSN 状态与对照](LATEST_HCSN_DELTA_ZH.md)、[共享时钟接线](LATEST_MAIN_HIA_DELTA_ZH.md)。

七是目前合适的职责划分，不是生物学或最优化定理。谱系内允许时间常数、容量、
私有秩、回放率连续变化；只有冲突长期状态或净收益值得时才产生新实例。
仓内 7..128 实例及默认最多两个可塑实例是研究配置，不能当成最优数量。
先比较一个通用单元加七端口、固定七实例、连续表型七谱系、再加分裂合并四组。

## 三、七类的实际进度与具体下一步

下表整合[已有逐角色源码映射](../ARCHITECTURE_ZH.md#3-七个职责的实际进度和下一次实验)、
[最新细胞研究](LATEST_CELL_RESEARCH_DELTA_ZH.md)、[HCSN](LATEST_HCSN_DELTA_ZH.md)及
[main/HIA 接缝](LATEST_MAIN_HIA_DELTA_ZH.md)。同一行可能包含不同 commit 的成果，不能视为共同运行；
七个 head 或七个完整策略都不等于七个已绑定 owner。各角色须在同一组合版本从普通任务追踪到下一次消费。

| 谱系 | 已有研究/工程实现 | 主要剩余缺口 | 下一项 HIA/集成工作与验收 |
|---|---|---|---|
| PERC 感知 | 旧自然四模态真实冻结前向；HCSN 标准化输入后的两层 HIA 前向；shared Encoder→原 generation session 新源码 | 原始预处理、默认共享 stem 与实际 driver 尚未同链验收；该 completion 分支八新测试未运行 | 先用已有 matrix readout 消费完整同源 feature row；再将有界掩码 gather/归一化做成独立 HIA profile，保留 encoder/时间/输入身份 |
| MEM 记忆 | MemPair/CJ04、next-use、CJ06 同 journal 恢复；HCSN 三龄/标记状态；新 Memory writer 退休与 handoff fences | 参数记忆尚无同路由 exact reader 优势；三龄保持不等于长期任务记忆，跨服务原子采用未证 | 原 owner 下实现有界环形/衰减与 WRITE/HOLD/RESET 数值步，接原 journal/witness；未知物理清理状态继续持有原 fence |
| PRED 预测 | 原 GRU/SSM/Temporal、moment-ridge 正结果；相关/刷新似然、联合律 VJP；本轮 signed 多头 | 现实后验校准、同优化器静态对照和新域收益不足；原 decoder/输出域可能限制目标 | 先接一 owner、一 row、≤16 head 的真实 native Reader；时间状态另以 dt/reset profile 接入，不把研究 signed 全域直接装入旧 wire |
| CTRL 调控 | NDU、季度购买正结果、七完整策略精确组合；真实 critic/tree 拟合；成对经验模型及整动作价值表 Rust 积木 | critic/tree 净收益仍未胜静态；表内最优未完成物理分发，Rust entropic 不等于 HIA lowering | 复用路线报价、finite-bit 比较和整数根门；先固定有限动作/成本/continuation 表，再给完整 backup 单独数值域和误差合同 |
| ACT 执行 | 原请求、outbox、未决恢复及受控 128 笔经济结算；main 新固定 decoder 不可达见证 | 合法动作/终端分数可与目标冲突；受控服务不代表外部真实工具效果 | HIA 先做固定 action mask/解码/报价的有界纯计算；物理效果仍经原 TaskFlow、FinalUse、validator 和 completion |
| VERIFY 验证 | 原来源/冷读/账本拒绝、本轮全批校验；HCSN 独立整数核对、公开字节身份与局部界 | 公开摘要不等于 issuer/registry；合法概率目标未保证更新后输出合法，独立评价边界尚需建立 | 保留独立 Fraction/Decimal/整数 oracle；HIA 预校验与后验范围核分开，实际参数更新后再验完整输出约束 |
| LEARN 学习 | 两代受控采用/保持；HCSN HIA 矩统计及局部逆写；公开 MLP 真实编辑与强 PGD 同字节结果 | 已知教师轨迹不等于末奖励隐层目标；旧112次全保持，尚无改进器跨域增强 | HIA 从有界矩累计、head/低秩更新与候选回读做起；复用原采用/保持流程，将真正改变行为的权重、控制、decoder 一起版本化 |

Communication 是所有谱系共有的传输能力；CTRL 合并 Value、Decision、Planner、Router，
其余分别映射 Representation、MemoryRead、Predictor、ActionProposal、Evaluator、Plasticity。

### 每类切片必须带上的状态、时钟与学习对象

以下是下一实现的合同，不宣称表中所有组合已经交付。共同输入都带 source/encoder/schema/generation；
批量 HIA 会计算每个 row×每个 head，实际所有组合都须获准读取该 row。共享 buffer 不能扩大原读取授权。

| 角色 | 状态和时间 | 输入→输出 | 可学习对象与固定部分 |
|---|---|---|---|
| PERC | 编码缓存、归一化版本；event time 与 available time 分开，mask/窗口边界固定 | 获准原观察与缺失标记→完整向量、轴/单位、可用时与来源身份 | 先冻结 encoder，比较私有 adapter/head；更新 encoder/预处理时一并失效旧缓存与材料 |
| MEM | 有界快历史、慢统计、未结信用、持久引用；显式 dt、迟到到达、每段/缺口 reset | 查询/写建议/真实反馈→记忆值、来源和写入/保持结果 | 学习检索/写入/回放策略；原 durable owner、单写者和 witness 提交规则固定 |
| PRED | 冻结或因果 EMA 统计、Temporal/GRU/HCSN 状态；预测后更新、真实 horizon/dt | 时间向量及完整历史 mask→源单位多 horizon 预测；不确定性另有校准合同 | head、动态参数、相关/刷新参数或联合律；目标不静默裁剪，UnitInterval 不附赠概率语义 |
| CTRL | 剩余预算、风险/费用版本、有限模型状态、未决动作；原 deadline 与观察时点 | outcome/next-state 联合关系、值及报价→选择/继续/停止/询问建议 | critic/策略和风险校准；NDU 主体、价格单位、合法动作及已声明约束由原合同给定 |
| ACT | request/effect 身份、outbox、未决结果及 codec/decoder 版本；截止与单次消费 | 已选 proposal 经原准入→实际输出、终态及可核对效果回执 | 可训练 decoder/动作分数必须在合法支持内；执行权限不由数值 head 产生 |
| VERIFY | 固定 checker/评价版本、已曝光记录、失败及原件摘要；截止、时效和评分快照 | 参数/材料/输出/回执→有界通过/拒绝和证据 | 校准评分员可学，但硬合同与独立 oracle 分开；不能让同一候选自行修改验收标准 |
| LEARN | optimizer/资格迹、候选谱系、采用记录和保护子空间；反馈到达后才更新下一代 | 真实外部回执与可用训练样本→完整版本候选、采用或保持 | 参数、状态 schema、控制/decoder 联合候选；改进器代码和搜索规则在后续 RSI 实验中另作对象 |

### 独立验收和必须计入的实际成本

| 角色 | 下一切片退出条件 | 实际成本项 |
|---|---|---|
| PERC | 同输入共享/独立编码逐位或按预定误差核对；未来扰动不改变因果前缀；在受试者/时间分组上测质量与负迁移 | 原预处理、encoder、缓存 miss/失效、打包/复制、驻留内存、adapter；不能只报后段 HIA 时间 |
| MEM | 精确键/同成本检索/均匀回放对照；迟到、重复、顺序、截断与故障恢复；退休旧 writer 不可重获写入，业务结果不重复 | 读写字节、检索、状态更新、journal/sync、恢复与等待、占用内存、未采用回放 |
| PRED | 持久值/前日/前周/均值/岭回归及同优化器静态对照；两 horizon、校准/保持、精确 oracle、冷恢复；新确认数据另冻结 | 解析、特征/状态、全部拟合与拒绝臂、ABI/批量打包、逆变换、独立数值核对和全流路径 |
| CTRL | 同信息强静态/条件规则、有限 DP/LP 对照；联合后继、同 μ、K/K+1 格点检查；真实 ticket 与单次策略执行 | 全候选扫描及未选动作求值、初始化/carry、native 调用、随机源、获取观察、等待/通信；结构 units 与 MAC/秒分别报告 |
| ACT | 先验可达性见证；在提交前后中断，核原请求恰好一次、未决恢复和外部独立后果；decoder/权重同代验收 | 工具/codec、外部费用、真实延迟、失败/重试/调和、未决占用，完整输入输出费用 |
| VERIFY | 最后坐标/形状/范围错误失败原子性；独立参考与真实镜像一致；正确区分时效、CURRENT、FinalUse；严格输出可行性 | 全量检查/哈希、证明或高精度参考、保全/评价数据、失败核读；验证成本不能隐藏在“免费宿主” |
| LEARN | 强 PGD/BP/AD 与直接法在同信息/目标/域/预算下比较；有限保护外另测旧任务；候选经原 owner 冷读后由下一普通任务消费 | 全部训练/搜索/失败候选、制表、编译、验证、持久化、回放、保持损失；计入历史预训练，不能只报最后一次闭式解 |

已有 HCSN 前向不应被遗漏：其标准化输入后的两层投影到分类在 HIA 真实执行，2,947 窗、3,836,994 输出整数逐字一致；
特定 HIA 学习核还记录 100 次训练、53,760 决策。原预处理/训练/制表/加载的边界仍须单列。
NDU output 的路线报价与 finite-binary64 位序小核也已完成 1,024 次 native、1,024 次 VM 调用和相应固定 profile 资格，
baseline/candidate 为同一镜像，结果 unchanged；不能继续记作待运行或宣称获得优化。[实际结果](LATEST_CELL_RESEARCH_DELTA_ZH.md)
Q22 的 ties 向正无穷、本轮 Q24 ties-to-even、Q30 边界核是不同 profile；参数、状态和误差界不得直接互换。
后者仍有 independent lowering unsupported 的记录；成功的有限原生调用不能补写成该证明通过。
来源：[HCSN 原生范围与费用](LATEST_HCSN_DELTA_ZH.md)、[集成分支 Q30 边界](LATEST_MAIN_HIA_DELTA_ZH.md)。

## 四、必须保留的反证与设计含义

[memory-v6 历史报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/qualification/memory-cell-v6/RESULTS.md)
记录 known language 128/192、OOD false accept 13/96，未过门；参数 reader 对同路由 exact reader
没有准确率增益，延迟约 1.80 倍。完整搜索成本下 split 两预算均 0/5 净收益，
learned routing 工作量比强固定路由高约 39.3%。这些是历史记录，不冒称本轮复跑。

[两代迁移](../TRANSFER112_ZH.md)的 112 次选择全部保留父代；96 个实际更新在同一后续
350 个窗口均更差。这 96 对不是 96 个独立数据域。
[改进器交换](../DISCOVERY_ZH.md)第三代对初始程序 1 胜 5 平 2 负。
更新成功、程序可编辑和净能力增长应分别衡量。

[SITE 下界](../SITE_THEORY_ZH.md)给出旧49参数头在曝光C区段的平方损失下界约0.09040789，
而同六通道趋势岭回归诊断值0.036989。信息投影秩与读出范围限制先于优化器。
因此本轮优先扩大明确数值域并提供真正向量输入，随后用新域检验；曝光C只作开发复算。

**固定 decoder 是另一个更早的阻断。** main `ace1a657` 的 159 参数 continuation 只编辑 WAIT/READ/REPAIR；
正概率可达 deadline 行仅允许 STOP 与两个 SUBMIT。目标 STOP 固定分数 0，竞争分数固定为
`593601072100493/2251799813685248 > 0`，都不依赖可编辑权重。原合同内该指定目标不可达，
增加梯度步数或只修改这三个 continuation 动作无法消除分差。原运行保留 12 次 actor 预测、8 目标行，
0 新 LP/梯度/权重候选；这不等于所有 159 参数策略都无用。须先另立合法 decoder/控制版本再验完整策略。
来源：[精确见证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ace1a657dbf6fb6782db82fac17465eb04e18c9d/research/wsp_continuation_20261225_3b67/continuation159_fixed_decoder/FIXED_DECODER_WITNESS.json)、
[main 审查](LATEST_MAIN_HIA_DELTA_ZH.md)。

最新真实比较还要求保留以下约束，而非用内核数、训练时长或新名字替代：

| 固定证据 | 实际正负结果 | 对下一开发的约束 |
|---|---|---|
| WSP 直接解与强 PGD | 六问题的最终四个 F32 tensor 全部逐字节相同；PGD 真实执行 6,144 更新 | 直接法在该固定特征凸问题有效；早期弱 Adam 差距不能证明其具备充分训练达不到的能力 |
| HCSN HAR 五种子 | HCSN 89.96%，LIF 87.61%，Transformer 91.67%，去相位 90.13% | 相对指定 LIF 的收益成立，相位必要性及全面模型优势未成立 |
| HCSN 内部反馈/长训 | HAR 直接写入 87.0037% 对 BP 88.8474%；文本900步定价三龄 3.0109 bit/byte 对 GRU 2.9850、四字节前馈 2.9225 | 反馈改变动力学后需重新验收；保留训练曲线和早期排序反转 |
| 隐压力刷新 | 动态 EM 达标 0/12，L-BFGS/AD 12/12；缺 static L-BFGS 对照 | 分离模型与优化器收益；解析梯度、EM、局部学习均不自动更快或无需反向消息 |
| HCSN 原生前向 | 同合同三次中位：逐窗 HIA 1.144秒、逐窗 PyTorch 1.561秒、批量 PyTorch 0.199秒 | 固定有限数值一致性成立；排除打包/编译/预处理的结果没有批量吞吐优势 |

来源：[WSP 强对照、曝光与费用](LATEST_CELL_RESEARCH_DELTA_ZH.md)、[HCSN 真实比较](LATEST_HCSN_DELTA_ZH.md)。
WSP 已暴露 test 上全 head 编辑仍丢失 32 个原正确例；两个 Fashion 来源共享 test，不能扩大独立样本数。
HCSN 相关模型预测改善也未恢复真实 κ/α，目标单调与有限保护子空间不能代替旧任务保持。
概率写入已有“目标合法、更新后输出为 `0.1−sqrt(2)/5<0`”的反例；严格输出约束需在实际更新上
重新求可行性/受约束解并核对，不能只投影目标后宣布 VERIFY 闭合。

### 新增上游候选中的正结果及边界

[moment-ridge 固定 V2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3c3ceeda60689fb16cc51c16f2416ef72471b6ed/research/cell_system_audit_20261225/moment_reader_validation_v1/REPORT_ZH.md)
在三个 subject、151 对窗口/302 次普通 Reader 中，六组等权 Brier 从 0.2500023108 降至 0.2471799660，
改善 0.0028223448，超过原门 1/512；平衡准确率从 0.49562458 升至 0.68170046。
这是旧表示与 box 内一次研究选择的正结果，不推翻另一个曝光 SITE C 区段的下界，也不等于多代收益。

[M4 Quarterly 全部 24,000 条](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/546cc15113cb397f4d9748a27e31d845997fd268/research/seven_cell_robust_credit/QUARTER.md)
每方法各预测八个未来位置，共 192,000 次；主继承者误差 68,337,279、购买 142,380、净分 14,831,471。
它超过九个预设对照，相对初始固定规则 +138,039；相对最强主对照“只学相位强度” +58,862。
但逐条差值截到 ±512 后为 −52,119，针对性删除最有利 27 条也反向；23,930 种完整定点轨迹不等于独立任务域。
次要组合净分 16,020,768，相对 B 四选一 +49,438，少买 11,074 次但误差多 659,298；八组四胜四负，
去掉最有利一组为 −12,929。其固定路径优势要求读取单价 >59.54 点；计算、传输、验证尚未折入任务点数。
[留一周期修正](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/546cc15113cb397f4d9748a27e31d845997fd268/research/seven_cell_robust_credit/QUARTER_OPTIMISM.md)
事后增加净分 766,973，不能当独立确认；[月频方案](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/546cc15113cb397f4d9748a27e31d845997fd268/research/seven_cell_robust_credit/MONTH_PLAN.md)
才预设新频率及两种等读取成本扩张对照，本次核读未见其结果。季度结果不能外推为跨域、全计算成本或 RSI 优势。

[真实 Agentd 结算切片](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/546cc15113cb397f4d9748a27e31d845997fd268/research/seven_cell_robust_credit/QUARTER_HOST.md)
将 128 笔输出后的经济效用签入账本，34 正/56 零/38 负，合计 +500；动作不符或拒绝结算时不追加。
历史 Agentd gate 343 passed、6 skipped；模型/评分仍在同一可信测试环境，未用这些回执再训练并独立验收下一代。

最新 NDU completion 在 P1078/C512 固定表上将风险 moment 降低 20.4947832123%，合法 `x[64]` 条件化
再比最佳固定比例改善约 0.0096273416%。这是完整策略的有限目录与共同分布约束结果，不是七细胞联调或通用质量百分比；
七终点重评分实际 4,877,975,872 MAC，神经参数更新为0，Q32 结果仍为 `physical_mixture_verified=false`。
output 的风险 critic/tree 有真实新参数，但两个 seed 最终均选 Emit；其中 CE 指确定性等价效用、越高越好。
main 的三预算控制 primary 改善，已曝光 secondary 的 J 却从 0.0260678232 降至 0.0243582548；
合格的整数根门未消除上述 terminal decoder 冲突。来源：[细胞增量](LATEST_CELL_RESEARCH_DELTA_ZH.md)、
[main 增量](LATEST_MAIN_HIA_DELTA_ZH.md)。这些边界与旧正结果一同决定后续退出条件。

## 五、近期研究转为可检验干预

这些是软件实验假设，不把生物观察直接当成 Hepta 的性能证明。

| 原始研究 | 对 Hepta 的具体启发 | 必须保留的对照 |
|---|---|---|
| [Nature 2025：皮层细胞连续分化](https://www.nature.com/articles/s41586-025-09644-1) | 固定谱系中允许连续表型和阶段性分化 | 固定七类、连续配置、额外分裂同预算比较 |
| [Nature Communications 2026：GLE](https://www.nature.com/articles/s41467-025-66666-z) | PRED/LEARN 的局部时空信用、资格迹与在线动力学 | 同信息 BPTT/adjoint；局部学习不等于无需梯度或无需训练 |
| [Nature Communications 2026：iTDS](https://www.nature.com/articles/s41467-026-70920-3) | 慢输出统计调制可塑性，抑制更新震荡 | 同回放预算、普通衰减、固定学习率和 BP；慢调节不单独升格为新谱系 |
| [Nature Neuroscience 2026：星形胶质时序](https://www.nature.com/articles/s41593-026-02448-0) | MEM/CTRL 保存慢变量和跨事件状态 | 时间常数匹配的普通平滑器；相关观察不证明软件必须模拟胶质细胞 |
| [PNAS 2026-12-14：目标配置动作编码](https://knowledge.uchicago.edu/records/n4ydr-xzm14) | 固定观察改变目标/费用，测试CTRL动作是否按效用变化 | 目标打乱、普通条件策略、同信息最优阈值 |
| [Science Advances 2026-11-25：价值及不确定性](https://www.science.org/doi/10.1126/sciadv.aej2870) | 联合估计价值、置信与相关错误 | 单头校准、独立核验、同费用多头；相关头不能当独立投票 |
| [aNCA，NeurIPS 2026 作者实现](https://www.neural-cellular-automata.org/) | 输入依赖邻域与动态通信 | 固定图、普通图算法、长程连接，计入迭代和通信成本 |
| [HyperAgents，Meta 2026](https://ai.meta.com/research/publications/hyperagents/) 与 [ALMA，NeurIPS 2026](https://yimingxiong.me/alma) | 更新规则、搜索器和记忆布局也进入可编辑空间 | 同底座、同预算、固定档案与平面搜索；新名字不能替代跨代归因 |

## 六、可证明的局部性质与 RSI 的实验定义

**稳定性。** 若共同输入下某状态更新满足 Lipschitz 常数 rho<1，每步离散/量化误差不超过 eps，
则误差递推给出 `e_t <= rho^t e_0 + eps*(1-rho^t)/(1-rho)`。
这是有前提的稳定性保证。硬路由阈值、状态重置和分裂需要另证边界，不能直接套用。
对于多个相互反馈的细胞，rho 必须约束完整耦合更新，不能只检查每个细胞的自反馈系数。
[本轮耦合推导及原生实验](COUPLED_STABILITY_ZH.md)用两个固定2×2系统验证这一差异：
局部系数1/2的合法网络仍可在32步放大约1262倍；另一普通行和大于1的系统可按正权向量收缩。
64次HIA调用全部匹配精确参考和误差界；这不是实际七谱系业务网络的稳定性证明。

**表示下界。** 若 q(x1)=q(x2) 而所需输出不同，任何只读q的后继f在两点中的最大误差
至少为两目标距离的一半（由三角不等式）。调权无法恢复已丢失的信息；要先改变观察/表示。

**分化收益。** 对亚群z和有限动作a，允许按亚群选动作的收益上界可写为
`E_z[max_a Q(z,a)] - max_a E_z[Q(z,a)] - C_full`。
所有亚群共享同一个最优动作时，前两项相消，新增实例只有成本。
而允许读取z的普通条件路由也能取得第一项，所以这个信息收益本身不能归因于“更多细胞”。
独立状态、不同更新时间或更高效执行还需单独消融；状态存储、通信、搜索和恢复都进入成本。

**批量头。** Q=2^24、d<=64、输入[-Q,Q]、权重与bias[-8Q,8Q]，
每一累加中间值绝对值<=8(d+1)Q²<=520Q²<2^58。
clip 为1-Lipschitz。输入、参数各一次最近舍入，加最终一次舍入，d维预测误差界为
`(9d+2)/(2Q)+d/(4Q²)`。已量化行再求特征时需重新累计误差，不能套单次舍入界。
这些只证明本数值域的性质，不证明通用编译器或全程序安全。

**采用保证的条件。** 对每轮在开发历史条件下重新独立采样的差值Delta∈[-1,1]，
可用 `mean(Delta)-sqrt(2*log(1/delta_t)/n_t)` 作保守下界，并令sum(delta_t)<=delta。
这是条件独立采样及预定预算下的Hoeffding/union-bound论证。
相关时间窗口、反复查看的holdout或事后挑选候选不自动满足前提；本轮时间序列不宣称该概率保证。

**RSI。** 将底座B与改进器I分开。固定原底座，比较I_old与I_new产生后代的未来质量与完整成本；
再在另一底座复核，交叉四组(B_old/B_new)×(I_old/I_new)。除任务得分，还测保持能力、
学习曲线、跨域迁移、候选/验证/路由/通信/恢复总费用。提高最终得分但搜索更久不自动是改进器变强。
用[NDU项目规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ace1a657dbf6fb6782db82fac17465eb04e18c9d/docs/learning/NDU_FBSDE_SPEC.md)统一单位；将计算、等待、记忆与保持损失
纳入效用时必须说明价格标度，不能任意拼成“全局最优”。

## 七、实现次序和退出条件

1. **先验可达性与共同版本。** 固定 role→kernel/state/model ABI/objective 映射，逐项核输入信息、
   输出范围、合法动作、decoder 和终端支持。复用 SITE 与 fixed-decoder 见证的方法，先判断目标是否受可编辑量控制。
   退出条件是完整行为合同可实现且数值域明确；不以增加拟合步数绕过同一不变合同的不可达性。
2. **沿原 Reader 打通最小 native 消费。** 本轮已有向量多头、signed 核、全批预校验、oracle、成本记录、
   affine 参数布局/身份准入及原 Reader 同步持锁接口；这些不重新列成待实现。下一切片固定为一原 owner、一已准入 row、
   ≤16 heads：绑定实际宿主/持有 image/compiler/export/ABI，在现有 backend 调用位执行，接回原 observation/receipt。
   parameters→artifacts 持锁的同步 callback 必须有界、不 await、不重新取得同一锁；原 source 授权和 FinalUse 边界继续生效。
   `current_material()` 的单次检查不提供该锁区间。signed 实验全域可达 ±520Q，旧 wire 仍限制 ±8Q；
   兼容 profile 的每 head `|bias|+sum|weight|≤8Q` 是充分准入条件，不能静默剪切实验系数。
   退出条件是同一普通任务真正执行冻结 HIA、来源/时间/参数世代不替换、失败无部分结果、下一任务和冷恢复消费同一版本。
   具体接缝沿 [native 审查](NATIVE_INTEGRATION_PLAN_ZH.md)，不另造 loader stub、服务或第二套 receipt。
3. **受控 PRED/MEM 时间实验与工程并行。** 保留当前共同窗口、显式 dt、预测后状态更新、缺口 reset 和原 Temporal 宽整数范围。
   R3 真实 Metro 资格因 fit466<512 停在拟合前，selection426/final1866、85周以及失败均已保留；
   [R4](PRED_DEVELOPMENT_R4_ZH.md)只把开发 fit 门改为400，复用原16条件/四基线/一次final。
   R4 在 `ce5b9ed463c4730933a354cc240731a3badf3ee6` 冻结后已[单次完成](results/metro_r4_run.json)，selection 规则保留 `previous_week`。
   [Final 原件](results/metro_r4_final.json)中候选 `s1_n1_p0_c1` 的 NMSE 为 `0.2592799997`，基线为 `0.0897859336`；
   85 周中候选 10 周更好、75 周更差，`prespecified_source_development_positive=false`，实际采用基线，新头带来的改进为 0。
   它是资格结果之后修改的开发比较，不是项目级未见确认。后续独立域/时间块须另冻结，不能在本次 final 后重新选臂。
   后续 [R5](PRED_DEVELOPMENT_R5_ZH.md)在 `dc9813dee7bab5f0116d6c55f91a53077cbfdad9` 冻结 31 源后单次完成：
   保持 24 维/50 系数，仅换两个目标相位记忆坐标，selection 选 B；[final](results/metro_r5_final.json)
   B/周基线 NMSE 为 0.07046172/0.08978593，双头 NMSE 都改善，双头 MAE 都变差，85 周为 41 胜/44 负。
   它说明修正记忆提供的信息可改善这个开发任务，不构成跨域确认；所有原 R3/R4 结果保留。
   [独立 HIA MEM 环](MEM_PHASE_RING_ZH.md)已完成真实编译、11 项门禁和完整成本：原生后解码异常的发布缺陷已修复，
   冷恢复 338 步逐字节相同；完整包装在 d=4/64 的 2,048 事件为 48.4107/364.1515 ms，慢于本轮 deque。
   它尚未接入已冻结 R5，接入须经过原 MEM owner、source/FinalUse 与 journal，并保持严格/可信状态路径的合同区别。
4. **在一个累积 commit 组合 MEM/PRED/CTRL/ACT。** 先核 typed-owner、next-use、robust-credit、HCSN 与 HIA 集成的差异，
   只组合实际需要的原接口。MEM 留存迟到反馈依赖并用原退休/handoff fence；CTRL 使用完整 outcome/next-state 联合关系，
   把有限表结论接到真实 ticket、同一 carry 和完整策略费用；ACT 经原 TaskFlow 和效果提交。
   退出条件是同包同代的来源、真实外部任务、独立后果、下一次消费和故障恢复全部通过；跨服务业务原子性另测，
   不能把两个 journal 提交或不同分支历史 gate 合称一次原子发布。
5. **联合学习和保持。** 比较保留/仅改MEM/仅改PRED/两者都改，强 PGD/BP/AD、直接编辑、精确记忆及廉价条件规则同预算竞争。
   输出不合法、目标不可达、数值或保护门失败时保留父代；需要改变 decoder/控制/归一化时，按完整候选版本共同采用或回滚。
   回滚遵守原 generation/退休语义，不能复活已退休 writer。退出条件是新普通任务上的净质量与保持改进，
   并计入全部搜索、失败候选、验证、持久化、通信和恢复；WSP/HCSN 的有限子空间保护不替代未覆盖旧任务评价。
6. **分化及 RSI。** 再比较第二节四种组织形式，确认独立状态/时钟/执行效率带来超过普通条件路由的净收益，才扩大实例或分裂合并。
   将改进器代码、搜索和记忆 schema 作为可回滚候选，用第六节底座×改进器交叉实验、独立任务和新未来段验证多代收益。
   退出条件是改进器跨底座迁移及完整成本下的持续净改善；生物相似性、更多细胞、一次选中权重都不替代这一证据。

当前仍开放的是默认共享多模态 stem 与真实 native ordinary 接线、跨故障/跨服务业务恢复、现实后验与稳定跨域学习净收益、
全成本分化优势和改进器多代迁移。研究分支的真实进步与负结果都保留，完成状态只由对应版本的实际退出证据决定。
