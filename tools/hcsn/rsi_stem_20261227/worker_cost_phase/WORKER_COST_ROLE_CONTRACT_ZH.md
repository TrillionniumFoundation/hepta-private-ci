# HCSN worker 成本分化接口合同 V1

本合同对应独立实验目录 `worker_cost_phase/`。本阶段用真实 Hepta supervisor 执行元数据，学习条件耗时与非零退出概率两个 Predictor 输出。主体沿用已编辑的 HCSN，新增固定初始化的 16 维输入适配器与实际拟合的 FP32 输出头。它提供非交易领域的角色分化证据；主体参数量不能当成本阶段更新量，执行状态也不能当用户任务效用。

## 需求依据与端口边界

依据审计中的 `codex-rs/hepta-types/src/cell_role.rs`、`cell_role_gates/metric_kind.rs`，以及 `hepta-neuron/src/{cell_types,shared_encoder,head_learning_contract}.rs`。35 个需求 blob 已与 main `9f1ae42` 核对一致。原始核对清单见 `rsi_data_audit/DELIVERY_REVIEW_DEV_ONLY.json`。七个 family 为 PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN；11 个 role 是另一条类型轴，Communication 是横切角色。

`shared_encoder` 允许 1–4096 个完整特征与最多 4096 个唯一 cell 消费者；旧 `CellRepresentationV1` 的 drive/prediction 各为 1–256 维且宽度一致。新的 1024/2048/2560 维 latent 走 shared 端口，旧报价模型的 4/4/1 端口维持独立工件和 schema。worker 输出不塞进 action/value/uncertainty 槽，也不把非零退出率转换成没有标签的置信度。

`CellExecutionCostV1` 是本次模型调用已测量的 latency、queue、内存与字节成本。worker 的预测耗时属于另一个任务的未来成本估计，不能填入这些已测量字段。接口只返回实际测得的模型调用时间；未观测的排队、峰值资源和效用保持缺失。`head_learning_contract.rs` 的旧优化后端宽度上限为 64，本实验完整 D 维求解是独立研究后端，不宣称已经接入该 Rust 后端。

## 事前输入及可用时点

16 维输入仅包括八类 executable 的 one-hot、timeout 秒、CPU quota 百分比、memory cap 字节、nice 调整，以及这四个资源量的有效值存在 bit。存在 bit 表示归档内有有效值；上游可能默认写入 nice=0，因此不表示用户显式设置。执行器源码的写入顺序证明这些 request 字段先于 Popen；归档没有足以重建精确请求接收、排队或标签发布时间的统一时间账本。

八类 executable 为 python、shell、build_tool、repository_tool、filesystem_inspection、system_tool、other_language_runtime、hepta_binary。未读取 argv、env、stdin、cwd 或任务文本。start/end、PID、launch backend、nonce、日志字节、退出状态、request digest 均不进入模型输入；digest 与时间只用于去重、时间隔离和审计。主机仅为 Pocket4，不能据此声称跨主机负载泛化。

固定单位变换为 `log1p(timeout_s)`、`CPU/100`、`log1p(memory/MiB)`、`nice/19`。随后仅用所在训练 fold 的有效资源列拟合 mean/std，缺失值在规范化后置 0；存在 bit 保留缺失信息。模型输入显式 clip 至 ±8 并记数，再按 FP32 与 nearest-even Q24 编码。raw metadata 基线使用未经 clip 的同 fold 规范化输入。绑定内原始单位 digest 与 normalization/profile digest 共同定义编码，编码后的资源特征是无量纲标准分数。

线上 owner 必须提供真实 source frontier、generation、scope、逻辑序号、单调入场时间、deadline、NDU snapshot 与 cell IDs。历史 wall-clock 不能代替线上 monotonic clock。当前研究 wrapper 不能产生 owner 签名或 admission receipt。

## 监督目标与 typed 输出

合格终态要求身份与 nonce 匹配、exit receipt 与 witness 哈希绑定、权威且完整 durable 输出。timeout、cancel、signal、unknown 与跨分区 purge 的行不能当普通零/非零结局；必须使用 `duration_mask` 与 `exit_nonzero_mask`，不能以审计用 `measurement_mask` 代替。

| 输出 | 精确定义 | 可消费含义 |
|---|---|---|
| `cost.log_location` | 预测 `log1p(supervisor_elapsed_ms/1000)`，显式投影至非负 | 条件对数耗时位置 |
| `cost.back_transformed_log_location_ms` | `1000*expm1(log_location)` | 反变换位置量；不是算术期望耗时 |
| `conditional_nonzero_exit_probability` | 二类 logits 的 softmax，非零退出类 | 条件于合格未删失完整终态的 process exit 风险 |
| `shared_features_q24` | 全部 D 维 hidden 经显式 tanh 与 Q24 | 在同一 profile 上训练的独立角色头可复用 |
| `decision` | `abstain` | 无动作授权 |
| `confidence_ppm/uncertainty/action_proposal` | 缺失 | 没有对应监督，不伪造 |

supervisor elapsed 从 started 到 exit receipt 的 wall-clock 差，包含启动、输出排空与 fsync，不能称纯子进程 CPU 时间。退出非零不能等同用户任务失败；退出零也不能等同有效任务成功。删失条件会改变总体，当前概率不代表所有请求的无条件失败率。若要输出算术期望时延、删失生存分布或置信区间，必须另设目标、标签与校准实验。

NDU 如需消费此估计，需要独立登记 axis、单位、方向、normalization manifest 和来源；不能把学习到的风险作为硬可行性证明。当前没有学习 NDU UtilityProfile，也没有 Router 的反事实路由收益或跨主机选择标签。

## 全 latent 与模型版本

每个物理执行采用 T=1 cold reset，无历史队列状态或跨请求记忆。完整主体只前向一次，多个 cell 共享相同事件、模型代际与 full latent。显式 profile 是 `tanh_unit_v1/host-f64-math-tanh/nearest-even-q24/full-width`，新成本头在此精确表示上拟合；它是接口选择，不能作为性能提升证据。

新前端 seed=4987801，16→D affine，共 17D 个随机初始化参数，本阶段更新 0 个。主体更新 0 个。新 FP32 头为 cost 1 维与 exit 2 维，共 3(D+1) 个参数；最终以逐 tensor 初末比较记录实际改变元素，不能用候选参数或训练呈现数代替净修改量。原报价输入层与旧 readouts 未重新解释为 worker 特征；工件新 schema 为 `hepta.hcsn.stem.worker-cost-role.v1`，不能 resume 旧交易训练器。

exit 两个 logits 对称编码同一个已拟合 log-odds：`[-f/2,+f/2]`。因此 3(D+1) 是实际存储、可逐元素核对的权重数；独立拟合的系数只有 2(D+1)，不能把对称两行称作两个独立二分类模型。

导入后总参数预期为 100,782,083 / 503,603,203 / 996,587,523，运行时仍须全量 materialize 并断言。主体来源固定为三个尺度的 best64；额外 100M 原始 seed 主体对照使用相同新前端，以区分已编辑主体与随机主体的贡献。

CPU 与 GPU FP32 readout 不假定逐位等价。开始真实数据实验前已冻结拒绝门：最大 log 输出差 5e-4、概率差 5e-5；micro/group log MSE 差 5e-3、Brier 差 5e-5、log loss 差 5e-4。完整 hidden 的同 profile 重载应逐位一致，否则拒绝资格。失败报告保持 `qualified=false`；数值门不代表预测质量或概率校准通过。

## 11 个角色的覆盖与缺口

| role | 本阶段实际支持 | 仍缺的独立证据 |
|---|---|---|
| Representation | worker 事前元数据的完整 latent；固定前端 | 通用语义、跨域/OOD、缺失模态泛化 |
| MemoryRead | 无新监督；每次 cold reset | 可验证检索、写入/读取归因、长期记忆保留 |
| Predictor | 对数耗时与条件非零退出预测 | 前瞻验证、多步事件、删失/漂移校准 |
| Value | 只提供可登记的成本估计 | 独立任务效用、风险偏好与 NDU 目标监督 |
| Decision | abstain | 合法候选、动作选择、拒绝和约束反馈 |
| Evaluator | 有离线指标与独立审阅 | 被监督的独立任务判定器与结果来源 |
| Planner | 成本可以成为外部计划估计输入 | 计划结构、步骤依赖、修复、反事实成本 |
| Router | 可消费 advisory cost/probability | route coverage、load balance、跨主机队列/成本与路由因果反馈 |
| ActionProposal | 无动作输出 | ≤16 合法动作、权限掩码、可执行方案与任务回执 |
| Plasticity | 可复现局部 readout 编辑与版本绑定 | 角色本身的学习策略、跨域保持和闭环晋升 |
| Communication | 共享事件绑定与 typed 输出 | 消息语义、ACK/交付、对端任务结果等监督 |

在单个事件上，状态空间结构提供统一接口、共享前向与局部角色权重编辑的工程路径。本实验不检验 HCSN 的序列优势，也没有把时间戳当作输入重建跨请求记忆。长期 RSI 应另接持久 MemoryRead 与有实际 dt 的事件序列，并验证遗忘、检索与跨代状态迁移；不能从本次 cold-state 成本分化推断全局 RSI 稳定。

## 可复现数据与选参约束

实际数据为 `hepta_worker_cost_v1.npz`，SHA256 `cefbf1043cd34b9a2b269b6039197a98eacfd98f6b381f5e55cbb56f91148405`，6,519,687 字节。使用 39,974 个训练与 6,682 个开发有效物理执行。数据构建已经按 request group 做外部分区 purge，并去除同一次物理执行的重复观测；相同请求在同分区的真实不同运行保留。原始归档的请求身份没有通过再次读取私人内容重算；真实任务 episode 的独立性也未建立。

外部训练时间为 UTC 2026-12-04 至 12-16。固定内部边界为 12-07、12-10、12-13、12-16，构成三个 rolling folds。各 fold 的训练/验证有效执行数分别为 10,718/8,277、19,002/13,945、32,947/7,023。request group 必须整体落入对应区间；其最大时点包含已有 start 与 end，未知 end 的迟发记录也不会穿过 purge 门。每个 fold 独立拟合规范化，最终头仅用全量训练拟合。prepare 白名单 staging 会校验并转换开发标签，拟合/选参程序不使用它们；开发指标在选中配置与 patch 冻结后才计算。worker test 没有物化或评价。

固定候选含训练均值、训练条件退出率、exe 类别 shrink=20 基线，以及 alpha∈{1e-6,1e-4,1e-2,1,100,10000} 的 ridge/二项 logistic。head 按内部验证的 request-group macro MSE 与 Brier 分别选择。readout 使用 FP64 加权中心化 economy SVD 与显式 Newton/PCG IRLS；没有穿过 HCSN 的全局反向传播。

只对相同 Q24 输入、同固定主体、同 profile、同 cold state 缓存一次前向。全部 fold 与最终训练/开发共 6,612 个唯一编码输入；训练原始输入本身有 1,869 个精确组合。优化统计保留每个 physical execution 的计数、目标和正例数。缓存减少计算，不能减少指标分母或把出现次数当独立任务。有限训练组均值拟合下限只描述训练标签的异质性，不能解释为 Bayes 界或泛化保证。

真实运行代码为 `worker_cost_phase/{common,data,fit,phase}.py`。四个文件在第一次 prepare 前冻结，plan、特征块、selection、patch、父 checkpoint、最终工件与规范化均有 SHA 绑定。续采集只重用匹配 source/profile/weights 的完整块；已完成 arm 再次执行仅校验返回。实际全规模结果另外记录于实验报告，不提前把本合同中的目标当结果。

复现 CLI 顺序：`phase.py prepare --dataset ... --output ...`；`phase.py collect --output ... --arm ... --parent ... --parent-sha256 ... --model-source ... --scale 0.1B --time-budget 180`；采集完成后 `phase.py fit --output ... --arm ...`；最后 `phase.py materialize --output ... --arm ...`。500M/1B 使用各自父文件与 scale。此程序没有自动 test，也没有行动执行权限。

## 相关证据文件

- `rsi_data_audit/WORKER_PRODUCER_REVIEW_ZH.md` 与 `WORKER_PRODUCER_SOURCE_MANIFEST.json`：实际 runner 和固定 Git 源的字段/写入语义核查。
- `WORKER_COST_DATASET_ZH.md`、`rsi_data_audit/hepta_worker_cost_v1.verification.json`：真实数据构建、物理身份、mask、分区与完整数组核验。
- `rsi_data_audit/WORKER_PHASE_INDEPENDENT_REVIEW_ZH.md`：独立防泄漏与加权求解复核。
- `worker_cost_phase/numerical_solver_qualification.json`：压缩与展开 ridge 最大差 3.55e-15；只属数值 fixture。
- `worker_cost_phase/cpu_qualification/qualification.json`：tiny CPU 一次共享前向、完整 latent、直接/shared 数值一致、资源拒绝和权重代际门；没有把 tiny 结果当目标规模实验。
