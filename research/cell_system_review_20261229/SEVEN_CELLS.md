# 七族 Cell 运行契约审计：固定 main、robust 与 RSI 对照

## 本轮集成更新

以下正文保留首次只读审计的固定版本对照，其中 `main` 专指 b46 基线，不代表交付后的最新主线。根任务随后已在阶段 A 之上整合25份 typed/mixed Cell 源文件，并实际完成 **348项测试全部通过、零跳过**及三个直接消费者的全部目标编译。sealed kernel、17个 role 绑定、Temporal/mixed 分区与 CJ03 owner 的集成现在已有本轮执行证据；默认 Sparse 消费者、专用 MEM/PRED 学习、通用更新和真实宿主接线的边界仍分别保留。

完整选择与执行记录见 [typed_integration/CANDIDATE.md](typed_integration/CANDIDATE.md)、[typed_integration/TEST_RESULT.json](typed_integration/TEST_RESULT.json)。正文中“没有新增 patch”“没有运行这些 Rust 测试”是首次审计子任务的历史范围；不得据此忽略后续根任务已经完成的集成，也不得把后续348项推广为 robust 分支全部模块通过。

阶段 C 又完成版本化 TemporalTrace V2：361项 neuron 回归通过，Sparse/V1/V2 mixed、role-bound 和真实持久 owner 能保留完整低位状态。V1仍是原数值合同，精确MEM寄存器仍是另一个原语。数值证明、Colab独立实验和执行身份见 [temporal_v2/NUMERICS.md](temporal_v2/NUMERICS.md) 与 [temporal_v2/VALIDATION.md](temporal_v2/VALIDATION.md)。

随后补齐 typed 历史读取：`CellHistoricalCheckpointV1<K>`、`CellWitnessedHistoryV1<K>` 与 `witnessed_history` 保留 kernel 和完整 checkpoint 类型，默认 Sparse 访问兼容。本阶段363项回归通过，三个直接消费者编译通过，见 [typed_history/VALIDATION.md](typed_history/VALIDATION.md)。这解除异质 Cell 取得历史原状态的接口限制；通用参数更新与下一代采用没有随之自动完成。

HIA 已进一步实现完整 V2 limb Core，并取得真实 admission、shared ELF emit 与 encoding-check 回执。当前 independent refinement 不支持该 borrowed-buffer 入口，evaluate 按既定 required claim 被拒。512条向量仅为准备材料，native workload执行数为0。准确状态见 [hia/EXECUTION.md](temporal_v2/hia/EXECUTION.md)；不得将其他旧 MEM 核的全输入资格转记给这一新核。

CTRL 的最新主线增量已到限定问题的有限非线性 NDU 控制：实际求解未知 U、Z 和反馈表；非负转移、实际噪声协方差、隐式唯一根和 Z 单调门支撑有限 Bellman 归纳。固定源的既有 ROG 结果包含独立 Brent 根、完整小树和解析线性对照。本次复核确认其源码／产物身份，详见 [NDU_MAIN_INCREMENT.md](validation/NDU_MAIN_INCREMENT.md)。下一步先将预算、截止、合法动作和状态充分性写进 Cell 控制合同，再为学习近似误差单独预算；此增量没有生产 CTRL adapter、自然媒体 encoder/decoder 或神经求解器训练。

HCSN 的 Call/risk 反向极性变体也已有独立复核：对 Call 作互补变换，并将相应 Jacobian 列乘以 -1，保持原外生输入盒和两维状态收缩条件；旧读出权重的任务资格须重新验证。360组单步和20-token序列的保存结果与固定源一致，见 [HCSN_OPPOSED_INCREMENT.md](validation/HCSN_OPPOSED_INCREMENT.md)。这些是上游已执行研究的审阅，不计入本轮 Rust 或 Colab 次数。

后续研究也已补审：GROW 中受限学习程序真实改变过拟合和动作，但独立继承收益未通过，见 [RESEARCH_BRANCH_UPDATE.md](validation/RESEARCH_BRANCH_UPDATE.md)。并发 main 的 HCSN 长时长修复已有49项限定 Torch CPU检查，固定 theta 读出已有预锁定候选的新合成留出结果，见 [CURRENT_MAIN_RESEARCH_DELTA.md](validation/CURRENT_MAIN_RESEARCH_DELTA.md)；这些是对应上游已执行证据，不是七族自然任务能力或本 root 新运行的结果。

## 1. 范围、版本与结论

本报告审计七族 PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN 到 11 个 role、实际 kernel、状态 owner 和学习接口的连接。精读范围是 `hepta-types/src/cell_role.rs`、`hepta-neuron` 的定义、编码、状态、population、runtime binding、head learning 及相关 Agentd 消费边界；不将路径清单可见等同于全仓逐行语义审阅。

|简称|固定 Git 对象|实际含义|
|---|---|---|
|main|`b46b15eb8009597e4dda0f06fd6603537869bed5`|本次主线基准。Cell V1 主执行接口固定为 Sparse；其他实验目录已有真实训练，须分别记账。|
|robust|`f564ad396e3142fa306b6a40305c6c24b33f539d`|`research/seven-cell-robust-credit-f6484b50`；已有泛型定义、sealed kernel、role seal、混合分区和专用信用／预测接口。|
|RSI|`4c70ce172c273b4acd582653c9253a76ae28609f`|`research/cell-rsi-20261228-6b832395`；本对象的 neuron/types 与上述 main 无 diff，另有 Agentd 装配及独立 HIA 组件／研究证据。|

上述比较使用已取得对象的 `git show`／`git diff`，未切换 checkout。父任务尚在工作区处理的 ledger 修复不并入固定 main 结论。本文的“本次”仅指本审计子任务；引用报告中的“本轮执行”仍属于其原始版本和环境。

**结论：main 尚未把七族角色接入 Cell V1 的类型化运行身份；robust 已经实现这层连接。不能由 main 的缺口推断全仓没有 kernel、角色绑定或学习。17 个允许绑定也不能换算成 17 种专属算法、七种通用智能能力或已部署的七族闭环。**

直接证据：main 的 `CellDefinitionV1.native: SparseConfig` 和 encoder 的 `Option<&SparseCheckpoint>` 在 [cell_types.rs:50][m-types]；robust 的泛型定义在 [cell_types.rs:50][b-types]，sealed kernel 与关联 checkpoint 在 [cell_kernel.rs:71][b-kernel]。本次逐字节核对确认 `hepta-types/src/cell_role.rs` 在两者间相同。

本审计没有确认可在原 main 的 neuron 写区复现、并可作最小根因修复的具体运行 bug，因此**没有据本审计新增 neuron 源码 patch 或回归测试**。缺少接口整合不自动构成运行错误；不得为填矩阵而移植整套抽象或放宽核验。另行授权的 Agentd 回移及其当前集成测试应单独记录，不借用本报告或历史测试宣称通过。

## 2. 七族、11 roles 与 17 个允许绑定

main 的 11-role 枚举在 [hepta-types/cell_role.rs:26][m-role]，七族映射在 [NEURAL_BIOMIMICRY_SPEC.md:634][m-family-spec]。robust 的实际准入判定在 [hepta-neuron/cell_role.rs:50][b-role-map]。

|族|专属 role|另允许的 role|允许组合数|
|---|---|---|---:|
|PERC / Perception|Representation|Communication|2|
|MEM / Memory|MemoryRead|Communication|2|
|PRED / Prediction|Predictor|Communication|2|
|CTRL / Control|Value、Decision、Planner、Router|Communication|5|
|VERIFY / Verification|Evaluator|Communication|2|
|ACT / Action|ActionProposal|Communication|2|
|LEARN / Learning|Plasticity|Communication|2|
|合计|10 个专属 role|同一个 Communication role 分别归属七族|17|

Communication 不是第八族；绑定时必须指定所属 family，该 family 进入 definition 身份，重放时不是通配符。`bind_role` 检查 scope、cell、generation、parameter bundle、state schema、objective、metric profile 及 evidence owner 与 owner 的区分；sealed wrapper 保留底层 kernel 的状态机和检查点类型。[绑定源码:128][b-role-bind]

本次 Python 只读提取了 main 枚举和 robust 测试 MAP，得到 11 roles、17 个唯一组合、7 families。完整 MAP 和逐绑定提交／重放测试定义在 [cell_role_journal_tests.rs:19][b-role-tests]；这是静态源码核对，不是本地执行了这些 Rust 测试。

## 3. 七族的实际执行、状态与学习矩阵

共同基线：main 的 Cell prepare→infer→decide→commit 使用 Sparse 状态；checkpoint 包含 temporal、activation、activity、threshold、eligibility。robust 将该通路泛型化，并增加 TemporalTrace。其混合分区演示配置为 MEM/PRED 使用 Temporal，其余五族使用 Sparse；这是具体已实现测试的配置，不是 family 对 kernel 的强制限制。源码见 [Sparse checkpoint:60][m-sparse-state]、[mixed kernel:22][b-mixed]、[七分区配置:10][b-mixed-tests]。

|族／role|main 的实际接口和状态|robust 的真实绑定／新增接口|学习和能力边界|
|---|---|---|---|
|PERC / Representation|有界 Q24 多模态线性投影、缺失模态 mask、来源身份；shared encoder 一次调用后给各 cell 共享不可变特征，进入 Cell 后仍是 Sparse。[stem:343][m-stem]、[shared encoder:204][m-encoder]|混合演示使用 `Perception/Representation → Sparse`；已提交的首个 activation 可成为 Decision 的 PERC 输入通道。[通道读取:114][b-decision-read]|stem/shared encoder 与 main 相同；模块没有新增自然模态 encoder 训练／采用链。特征数值投影和 role 名称不足以证明自然媒体能力。|
|MEM / MemoryRead|Sparse 提供活动历史；另有冻结整数参数的 memory model adapter。主 Cell 定义没有专属 first/latest 寄存器 ABI。[memory_model.rs:214][m-memory]|混合演示的 MEM 是 TemporalTrace；另有独立 `CellMemDefinitionV1` first/latest 双寄存器、HOLD/WRITE/RESET 和 `CellMemCreditOwnerV1`，须与 Temporal 状态区分。[cell_mem.rs:77][b-mem]、[credit owner:33][b-mem-owner]|write/read、settle、historical_credit、accepted-prefix 已实现，credit 绑定实际消费与原参数。候选生成不授予 CURRENT 替换或采用权限。[settle:13][b-credit-consume]、[accepted prefix:16][b-credit-prefix]|
|PRED / Predictor|Sparse 计算本次模型 drive/prediction 的误差；这不是独立未来结果标签。QVI/shadow 模块另有研究边界。[sparse.rs:503][m-sparse-error]、[hcsn_qvi.rs:1][m-qvi]|混合演示为 `Prediction/Predictor → TemporalTrace`。数值步是依时间间隔计算的整数低通，持久化 trace、序号、时间及 lineage。[temporal_trace.rs:169][b-temporal]|新增 journal 上的 `preview_temporal_forecast`、`fit_temporal_readout` 及 native 对照端口；训练对象为受约束的两系数残差读出。训练区间隔离、外部结果与跨时域泛化仍须分别验收。[forecast:61][b-forecast]|
|CTRL / Value、Decision、Planner、Router|主 Cell 按候选 mask、Sparse activation、校准与预算决定选择／弃权；head 有 value 输出。四种名称没有各自的 Cell V1 kernel。[cell.rs:207][m-cell-step]、[cell_head.rs:143][m-head]|四种 role 均允许显式绑定。Agentd 最终策略入口要求具体状态为 Sparse，并只允许 typed `Control/Decision`；旧 untyped 表保留兼容。PERC/MEM/PRED 当前见证状态已有接入 Decision 的接口。[policy_role:37][b-policy-role]、[bind_decision_sources:44][b-decision-bind]|Planner/Router 的身份绑定不生成规划或路由算法。现有接线读取三个明确通道，不取得任意调度同伴的权限；强同信息路由和完整成本仍须比较。|
|VERIFY / Evaluator|有模型输出、校准、OOD、预算及状态一致性检查；主 Cell 没有将 Evaluator role 接成独立评价者。[runtime_types.rs:507][m-output-check]|混合演示为 Sparse。角色证据绑定 owner 已提交 decision；population 的 current-metrics 接口再要求当前见证，不能让旧状态充当当前评价。[cell_population.rs:247][b-current-metrics]|`check_role_metrics` 检查结构和身份；结果真实性、独立测量、认证和采用仍由外部 owner 负责。[cell_role.rs:277][b-metric-boundary]|
|ACT / ActionProposal|生成 advisory receipt，authority 为 DENY_ALL；真实效果由 host 另行授权。[cell.rs:287][m-authority]|可绑定 `Action/ActionProposal`，混合演示用 Sparse；role wrapper 保留底层状态和权限边界。[cell_role.rs:103][b-role-wrapper]|受控签名交付与冷恢复已有历史执行；普通部署绑定和原端到端时限须单独过门，不能以 proposal 当实际效果。|
|LEARN / Plasticity|三因子统计、精确 head Gram/RHS、动作排列下统计合并，以及有界下一代 proposal；这些接口不直接发布或替换选中参数。[head statistics:112][m-head-statistics]、[cell_update.rs:61][m-update]|`Learning/Plasticity` 可绑定，混合演示用 Sparse；另增 MEM credit 与 temporal forecast/readout 专用路径。|原 `propose_cell_update` 未泛型化，省略类型参数后仍是默认 Sparse definition/owner；不能由泛型执行推导该旧入口已覆盖全部 role-bound/mixed 实例。专用学习路径与统一入口的覆盖范围应分别记录。|

### 3.1 共同运行契约已有的约束

main 的定义摘要、scope、source frontier、原始请求、model/encoder/head/weights 等绑定、预算、持久提交和重放框架应保留；`CellPopulationRunV1` 已拥有固定分区表与共享日志。它们是后续整合的现有基础。[cell_binding.rs:24][m-binding]、[cell_population.rs:54][m-population]

robust 的 `CellKernelV1` 把 runtime 校验、状态前沿校验和一步更新放在关联 checkpoint 类型下。混合枚举仅分派已有数值状态；错类型 checkpoint 被拒绝，不能失败后静默从空状态恢复，也不能把 Temporal 状态解释成 Sparse。Agentd 决策消费器在 revision 0 也从具体安装配置判断 Sparse 能力。[kernel:71][b-kernel]、[mixed checkpoint access:67][b-mixed-access]、[policy_role:41][b-policy-sparse]

`bind_decision_sources` 读取 PERC/MEM/PRED 的已提交状态，检查目标、NDU snapshot、source frontier、时间／deadline、同一当前 journal anchor、截断及状态类型。所形成的 DCR1 数据是有界三通道读出；它本身不是执行凭证。该接口已经实现，不能再作为本报告提出的新抽象。[cell_decision_input.rs:44][b-decision-bind]

### 3.2 六个重点文件没有随 robust 改变

本次按固定 Git blob 逐字节核对，`multimodal_stem.rs`、`shared_encoder.rs`、`cell_head.rs`、`head_learning_contract.rs`、`runtime_binding.rs`、`cell_update.rs` 在 main 与 robust 相同。

`RuntimeBindingV2` 绑定完整 runtime tuple，native 配置仍为 Sparse；kernel/role 扩展来自另一组接口，不能混同于这个 V2。`HeadLearningContractV1` 固定 encoder、feature schema、normalization、target units、objective、prior、generation 与 action IDs；统计范围为至多 64 个输入特征、16 个 action、65,536 个样本，使用精确整数 Gram/RHS。它没有在该模块内新增求解器或采用者。[runtime_binding.rs:68][m-runtime-binding]、[head contract:24][m-head-contract]

`require_head` 检查数值绑定，语义声明和样本来源仍需 owner。`propose_cell_update` 检查下一 generation、训练 mask、数据／步骤／时间／内存预算并返回 immutable candidate。这里识别的是接口覆盖边界，没有据此放宽既有门或编造源码缺陷。[require_head:89][m-head-require]、[propose_cell_update:68][m-update-call]

### 3.3 main 的实验训练能力另有真实进展

固定 main 的 `initial_state_hcsn_sampling_20261228` 已连接 adapter、初态、反馈 rates、readout、actor 和实际停止路径。其归档 Colab 资格包含全部 29 个参数张量的梯度连接，以及 H=4、128 个 IID 合成输入的一次 SGD 更新；接口接受 H=1…128，但实际资格 horizon 是 2、4、32。原始媒体 encoder 与自然 decoder 不在该图内。本次只读源码与保存报告，没有重跑训练。[main HCSN README:3][m-hcsn]、[已执行结果:57][m-hcsn-results]

因此，“Cell V1 主路径固定 Sparse”和“仓库已能训练特征域 HCSN 模型”可以同时成立；两者不能互相替代为普通 Agentd 已完成自然任务学习闭环的证明。

## 4. 研究实验的实际结果与未通过项

下表引用 robust 固定 HEAD 中的归档结果。本次没有运行模型、远端工具、部署、native ELF 或真实外部效果；这些实验的不同任务、二进制和成本范围不拼接成一次七族联合验收。

|归档证据|实际结果|可支持的结论与限制|
|---|---|---|
|CELL_FAMILY / CELL_POPULATION / MIXED_CELL|17 个绑定有提交／重放测试定义；最初七分区全为 Sparse；后续 mixed 对 MEM/PRED 的 Temporal 与其余五个 Sparse 分区作两次操作、重开、重放及错类型拒绝。|类型化运行和异构状态恢复已有实现；模型为受控输出，指标夹具不等于独立任务质量。[family][b-family-report]、[population][b-population-report]、[mixed][b-mixed-report]|
|REG121 实际终端选择|24 组完成；11 次切换提议，10 次否决、1 次采用，另 13 组未提议；实际 C 10/24，B 多数 15/24。|主判断未通过。保留提议数曾被误加为 12 的纠正，不能仅用审批器通过率解释整体能力。[结果:5][b-reg121]|
|REG123 同信息路由|HIA 加权在分歧题 314/389；逻辑回归 315/389。全量分别 926/1064、927/1064。|改进了弱基线，但未胜过最强同信息对照；不能升级成默认优势。[结果:5][b-reg123]|
|REG124 第二来源迁移|Cornell 1026 条上 HIA 784，逻辑回归 789，ExtraTrees 790。|预定主判断未过；原生与参考一致属于执行正确性，不能代替任务优势。[结果:5][b-reg124]|
|REG125 八代选择|2 次采用、6 次保持；双层继承 3250/4160，冻结零代 3225，直接采用 3260，全 A ExtraTrees 3265；清空外层速度误差与双层继承每条选择相同。|相对零代有收益，外层继承效应未识别，未胜强对照。旧任务最终保留 2849/3640，双清对照 2854，原保留条件也未过。[结果:5][b-reg125]|
|REG129 已见数据诊断|固定已见 6720 条重新划分的报告期望：继承 3268.692，ExtraTrees 3273.407，差 −4.715736。|不是新的盲测或新增独立任务。此处仅引用固定 RSI 对该归档的审阅，不重算或重复作为新统计方案。[RSI README:50][r-experiment-summary]|
|REG96 双机 16 路交付|128 路完成 B1/B2/C/冷读；平均主窗口从 10.586571 秒降到 9.318196 秒，最慢候选批 9.686125 秒，八批全部超时。|工程加速成立，原四秒门未过；重复合成任务不计 128 份独立学习证据。[结果:5][b-reg96]|
|REG119 资源生命周期诊断|修复测试夹具目录提前释放与错误报告顺序；六次诊断 82 路均在首次 B 前停止。历史 Agentd 包级记录 478 pass、13 skip。|不能把失败耗时用于成功服务排名，也不能把该包结果转记为本次 main 集成通过。[报告:5][b-reg119]|
|最新 HEAD 的 REG130|同一测试程序下比较按批创建空库模板，初始化／复制／封存／接收都计费，要求四批 T 均完整通过且各不超过四秒。|该 HEAD 保存的是预注册计划，没有结果可据以宣称四秒门通过。[计划:18][b-reg130]|

主线保存的旧 `cell_system_review_20261227/review/SEVEN_CELLS.md` 第 5 行冻结更早的主线和 robust `7488adeb…`，其缺口判断保留历史含义。当前审计必须使用 f564 的实际源码，不能以旧报告否定后续 role seal、混合日志和学习队列。[旧报告:5][m-old-report]

## 5. HIA 开发进度与逐族验收

### 5.1 已有原生组件的版本和证据范围

RSI HEAD 的独立组件不能因 neuron/types 与 main 相同而被忽略，也不能自动算作 main 的 Cell V1 已安装后端。以下均为该固定版本保存的执行／核验记录；本审计未重新加载 ELF、运行 solver 或取得新科学样本。

|组件|固定报告已保存的进展|尚不能推出的结论|
|---|---|---|
|原生 phi／完整 cell 数值步|phi 记录 8,849 次新核返回及 384 次桥状态返回；后续完整 cell-step 将系数及两状态更新放入原生入口，记录 2,983 次新入口返回，连旧桥共 4,903 次有效返回。[RSI README:70][r-hia-step]|通道仍由外部准备；有限输入域的完整数值步不等于完整模态 encoder、梯度图或学习器。|
|冻结学习门与旧 MEM|原七参数模型不重训，门控与旧 MEM 在保留的 12 个 episode 上真实串行回灌，加边界资格共 100,329 次新原生调用；8 个干净 episode 正确，4 个污染 episode 仅 2 个正确。[RSI README:182][r-hia-gate]|数值一致和精确存储没有修复错误写入来源；再次执行既有 episode 不增加独立评价样本。|
|位模式 MEM 精化|新的 unsigned MEM 入口在指定 Core/x86/ELF 模型中保存了独立全输入精化结果；同一新 ELF 又实际执行旧批次 352,724 条请求，0 mismatch。[RSI README:204][r-hia-mem]|证明范围限定于该确切映像和模型；旧 signed ELF、其他核、loader、完整 HIA 工具链及 RSI 不继承它。|
|冻结 readout|51-op unsigned 入口；262,443 次实际调用，16,472 个合法返回与原 F64 affine readout 逐位一致，245,971 个非法输入拒绝。[readout README:3][r-readout]|readout 输入为先前保存的 MEM 末态；这不是一次新增的 gate→新 MEM→readout 三核整链运行，污染错误也保留。[组合边界:77][r-readout-boundary]|

原生算术、Core 到机器码精化、实际加载返回、持久 owner 接入、独立任务收益是不同验收项。开发报告应同时固定源、Core/object/ELF、参数、输入、实际返回和调用环境；声明范围外的 native 参数拒绝、溢出、饱和、舍入、validity 和 reset 必须可复核。宿主仍负责来源、权限、谱系、独立评价和发布。

### 5.2 逐族开发验收出口

下表是利用已有组件继续整合时的验收要求，不表示本次已经实施或通过；不新增文献综述，不把已有理论／脚本重报为新提案。

|族|HIA／运行接口的明确开发边界|必须保留的验收与对照|
|---|---|---|
|PERC|从来源明确的实际模态 encoder 接入带单位、模态、缺失、可见时点和版本的输入；复用已有投影／归一化／残差核。|同信息原始输入、单模态、固定融合与共享融合；缺失、饱和及同观测异历史；完整 encoder 成本和最坏子组。维度增加不作为质量通过。|
|MEM|区分活动 trace、精确 HOLD、事件／检索状态、参数及学习规则父指针；把已有状态 ABI、寄存器和原生门接入持久 owner。|整段／分片／重启一致性与任务正确率分别过门；未知 cue、相反顺序、长延迟、误写、旧任务保留；比较精确索引、有限窗口、冻结父代并计入读写／恢复。|
|PRED|输出适用动作、时域、单位、不确定性和缺测；复用已有 forecast/readout 及有限数值核。|同特征直接估计、线性／树模型和固定预测；校准、错误切换、后悔及付费后效用。未选动作无结果时不得补成失败，训练损失下降不替代未来评价。|
|CTRL|价值单位、目标、候选容量、预算及实际位移绑定；停止、投影、路由和有限 rollout 保留既有门。|固定规则、无预测、强同信息路由、随机重连、关键边删除；候选容量、最坏子组、恢复后保持及总成本。外层参数变化须先能改变实际决策。|
|VERIFY|有界数值检查和统计量可原生化；来源、独立性、权限及采用仍由现有 owner 负责。|父代错配、标签替换、过期、乱序、重复消费、断线和冷读；保留强简单对照和全局错误预算。已有 admission 消费器不能自行认证来源或授予采用权。|
|ACT|核只输出有界建议与有效期；effect owner 绑定 scope、generation、幂等操作和实际回执。|普通入口到效果与读回、取消、撤销、部分就绪、队列过期和冷恢复；保留原 16 路、单端 0.25 CPU／2 GiB、四秒门及全部持久提交成本。|
|LEARN|把实际 outcome、eligibility、局部残差、参数增量、有效期和消费版本连接到已有候选／评价／采用流程；逐个原生化有限核。|outcome→credit→candidate→独立 B→采用／保持→C 下一次使用→冷恢复；固定父代／改进器四格、快慢历史重置、随机交换、强固定规则和同预算搜索；新任务效率、旧知识保留及尾部退步。|

已有 [MEMORY_ACTIVITY_COMPOSITION.md][r-memory-composition] 处理精确记忆与活动状态的条件性组合误差及门控条件；已有 [improver_identifiability/admission.py][r-improver-admission] 和 [PROTOCOL.md][r-improver-protocol] 处理四格、独立改进 episode、预定候选／family 错误预算及采用输入契约。本页引用并复用它们，不再将这些问题写成尚不存在的理论或新抽象。把真实来源、耦合常数、未来评价和 owner 证据接入这些既有边界，仍须有对应执行回执。

## 6. RSI HEAD 的 Agentd 装配范围

`bootstrap_agentd_intelligence_v1` 接收部署提供的 authority、activated trust、真实 invocation-provider Arc、policy pins、同一个 learning sink 和 shared terminal；在核验后安装四个 owner，失败保持原配置。它不签发权限、不启动 actor、不调用 provider，也不改变默认启动行为。[源码:28][r-bootstrap]、[安装:45][r-bootstrap-install]

该阶段报告保留初次 332 pass／6 fail／6 skip，后次 339 pass／6 skip，以及 fix/fmt。它声明最终五源与成功测试输入逐字节相同；provider probe 若被调用会报错，不能将这组测试解释为成功生产 invocation。本次仅阅读这些历史记录。[bootstrap 报告:41][r-bootstrap-tests]

f564 的 committed-run、typed Cell/evaluator、OpenRun/OpenPublishedRun 和相应生命周期没有随该 bootstrap 自动迁移。固定 RSI 报告明确保留这条接口边界，HIA acquire/invoke/release lease 也不直接实现该 provider。[剩余整合边界:84][r-bootstrap-boundary]

## 7. 本次核验、历史测试与源码修改决定

### 7.1 本审计实际执行

|操作|实际结果及解释|
|---|---|
|读取根 AGENTS、指定主线源码及两个已取研究 HEAD|完成；研究对象只读，没有切换 checkout，没有修改 CODEX_SANDBOX_*。|
|`just test -p codex-hepta-neuron`，工作目录 codex-rs|退出 127：`/bin/bash: line 1: just: command not found`；没有启动 Rust 测试。|
|本地工具发现|just、cargo、rustc、rustfmt 均不在 PATH；未安装或替换工具链以改变原环境。|
|Python 枚举／字节核对|得到 11 roles、17 唯一组合／7 families；六个重点文件 main/robust 相同，main/RSI 的 neuron/types diff 为空。只读静态检查，不称 Rust 测试通过。|
|归档源码指纹脚本|首轮误将 family manifest 的相对文件名当仓库根路径，退出 1；修正路径解析后退出 0。没有修改归档、测试、阈值或源文件。|
|审计结束时 neuron 的 status／diff／diff --check|status 和 diff 为空；diff --check 退出 0。这里只证明该子任务未修改 neuron，不宣称共享工作区其他任务无改动。|

### 7.2 历史通过数不能转记成当前 gate

|归档阶段|原实现提交|保存的历史结果|该 manifest 所列文件与 f564 相同的数量|
|---|---|---|---:|
|Cell family|`208c7f4d1ad230dec14a66e33f336b133e0900ed`|neuron full 447 pass、0 skip；原基线 442；focused 7 pass、440 未选。|3/8|
|Role population|`22a610e5fd3d714f531f9d49f6b792bcbea8da4a`|neuron full 449 pass、0 skip；Agentd 414 pass、13 skip。|3/10|
|Mixed state|`7feb0d2f69259a59acd93efd5b611fd2d941df6f`|neuron full 451 pass、0 skip；focused 8 pass、443 未选；首次编译失败也有记录。|3/4|

数量来自本次对 f564 文件字节与三份 manifest 的 SHA-256 比较；它只说明 listed files 的匹配情况，不是新构建、不覆盖所有依赖，也不重新验证原日志真实性。归档见 [cell_family_result.json][b-family-result]、[cell_population_result.json][b-population-result]、[mixed_cell_result.json][b-mixed-result]。447／449／451、REG119 的 478 以及 RSI bootstrap 的 339 都须保留原提交、profile 和执行环境，不能移记为本次 main 或 f564 全包通过。

### 7.3 源码 patch 决定

本七族审计没有独立复现新的 neuron 运行 bug，因而没有可证明正确的最小源码修复，也没有以检查常量或镜像实现的测试制造进度。没有修改 types、角色门、预算、核验、报告中的既有失败或 AGENTS；没有创建代理、执行部署／真实外部工具效果、进行 cryptanalysis 或 commit/push。

本文件是审计文档交付。父任务的 README、validation、ledger 修复及单独授权的 Agentd 精确回移由各自范围和真实当前 gate 记录。原运行契约和门限应保持；后续集成可以复用已实现的 robust/RSI 工作，但通过结论必须来自实际共同源码的测试与目标任务证据。

## 固定来源

所有以下链接固定到完整 40 位 Git SHA；行号只指对应版本。本报告没有使用分支名或浮动 main URL 作为源码证据。

[m-types]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-neuron/src/cell_types.rs#L50
[b-types]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-neuron/src/cell_types.rs#L50
[b-kernel]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-neuron/src/cell_kernel.rs#L71
[m-role]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-types/src/cell_role.rs#L26
[m-family-spec]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/docs/learning/NEURAL_BIOMIMICRY_SPEC.md#L634
[b-role-map]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-neuron/src/cell_role.rs#L50
[b-role-bind]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-neuron/src/cell_role.rs#L128
[b-role-tests]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-neuron/src/cell_role_journal_tests.rs#L19
[m-sparse-state]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-neuron/src/sparse.rs#L60
[b-mixed]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-neuron/src/cell_mixed.rs#L22
[b-mixed-tests]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-neuron/src/cell_mixed_journal_tests.rs#L10
[m-stem]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-neuron/src/multimodal_stem.rs#L343
[m-encoder]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-neuron/src/shared_encoder.rs#L204
[b-decision-read]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-neuron/src/cell_decision_input.rs#L114
[m-memory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-neuron/src/memory_model.rs#L214
[b-mem]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-neuron/src/cell_mem.rs#L77
[b-mem-owner]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-neuron/src/cell_mem_credit_owner.rs#L33
[b-credit-consume]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-neuron/src/cell_mem_credit_consume.rs#L13
[b-credit-prefix]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-neuron/src/cell_mem_credit_evaluation_owner.rs#L16
[m-sparse-error]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-neuron/src/sparse.rs#L503
[m-qvi]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-neuron/src/hcsn_qvi.rs#L1
[b-temporal]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-neuron/src/temporal_trace.rs#L169
[m-cell-step]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-neuron/src/cell.rs#L207
[m-head]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-neuron/src/cell_head.rs#L143
[b-policy-role]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-agentd/src/intelligence_cell_completion.rs#L37
[b-decision-bind]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-neuron/src/cell_decision_input.rs#L44
[m-output-check]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-neuron/src/runtime_types.rs#L507
[b-current-metrics]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-neuron/src/cell_population.rs#L247
[b-metric-boundary]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-neuron/src/cell_role.rs#L277
[m-authority]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-neuron/src/cell.rs#L287
[b-role-wrapper]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-neuron/src/cell_role.rs#L103
[m-head-statistics]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-neuron/src/head_learning_contract.rs#L112
[m-update]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-neuron/src/cell_update.rs#L61
[b-forecast]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-neuron/src/cell_temporal_forecast.rs#L61
[m-binding]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-neuron/src/cell_binding.rs#L24
[m-population]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-neuron/src/cell_population.rs#L54
[b-mixed-access]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-neuron/src/cell_mixed.rs#L67
[b-policy-sparse]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-agentd/src/intelligence_cell_completion.rs#L41
[m-runtime-binding]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-neuron/src/runtime_binding.rs#L68
[m-head-contract]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-neuron/src/head_learning_contract.rs#L24
[m-head-require]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-neuron/src/head_learning_contract.rs#L89
[m-update-call]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-neuron/src/cell_update.rs#L68
[m-hcsn]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/experiments/multimodal_output_portfolio/initial_state_hcsn_sampling_20261228/README_ZH.md#L3
[m-hcsn-results]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/experiments/multimodal_output_portfolio/initial_state_hcsn_sampling_20261228/README_ZH.md#L57
[b-family-report]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/CELL_FAMILY.md#L19
[b-population-report]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/CELL_POPULATION.md#L19
[b-mixed-report]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/MIXED_CELL.md#L9
[b-reg121]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG121_RESULT.md#L5
[b-reg123]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG123_RESULT.md#L5
[b-reg124]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG124_RESULT.md#L5
[b-reg125]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG125_RESULT.md#L5
[r-experiment-summary]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c70ce172c273b4acd582653c9253a76ae28609f/research/cell_rsi_audit_20261228/README.md#L50
[b-reg96]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG96_RESULT.md#L5
[b-reg119]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG119_PROVIDER.md#L5
[b-reg130]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG130_PLAN.md#L18
[m-old-report]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/research/cell_system_review_20261227/review/SEVEN_CELLS.md#L5
[r-hia-step]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c70ce172c273b4acd582653c9253a76ae28609f/research/cell_rsi_audit_20261228/README.md#L70
[r-hia-gate]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c70ce172c273b4acd582653c9253a76ae28609f/research/cell_rsi_audit_20261228/README.md#L182
[r-hia-mem]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c70ce172c273b4acd582653c9253a76ae28609f/research/cell_rsi_audit_20261228/README.md#L204
[r-readout]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c70ce172c273b4acd582653c9253a76ae28609f/research/cell_rsi_audit_20261228/native_memory_readout/README.md#L3
[r-readout-boundary]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c70ce172c273b4acd582653c9253a76ae28609f/research/cell_rsi_audit_20261228/native_memory_readout/README.md#L77
[r-memory-composition]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c70ce172c273b4acd582653c9253a76ae28609f/research/cell_rsi_audit_20261228/validation/MEMORY_ACTIVITY_COMPOSITION.md#L1
[r-improver-admission]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c70ce172c273b4acd582653c9253a76ae28609f/research/cell_rsi_audit_20261228/improver_identifiability/admission.py#L1
[r-improver-protocol]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c70ce172c273b4acd582653c9253a76ae28609f/research/cell_rsi_audit_20261228/improver_identifiability/PROTOCOL.md#L1
[r-bootstrap]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c70ce172c273b4acd582653c9253a76ae28609f/codex-rs/hepta-agentd/src/intelligence_bootstrap.rs#L28
[r-bootstrap-install]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c70ce172c273b4acd582653c9253a76ae28609f/codex-rs/hepta-agentd/src/intelligence_bootstrap.rs#L45
[r-bootstrap-tests]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c70ce172c273b4acd582653c9253a76ae28609f/research/cell_rsi_audit_20261228/agentd_intelligence_bootstrap/README.md#L41
[r-bootstrap-boundary]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c70ce172c273b4acd582653c9253a76ae28609f/research/cell_rsi_audit_20261228/agentd_intelligence_bootstrap/README.md#L84
[b-family-result]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/cell_family_result.json#L1
[b-population-result]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/cell_population_result.json#L1
[b-mixed-result]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/mixed_cell_result.json#L1
