# 七族 Cell 的首版 HIA 算子开发规范

研究日期：2026-12-29（America/New_York）。源码认识以固定 `14f3088db850d9e957c0adb6a6f9bb6471dfc3f4` 和本轮另外记录的 typed Worker 修复为依据。

**状态：拟议开发规范，尚未实现、编译、安装或完成下列任务验收。** 下文的小写算子名、payload 名和 `pilot-v1` 限额是设计名称，不是现成 HIA 指令、Rust 符号或获准 profile。数值上限是为了让第一条可执行路径有界，不是七类系统的最终容量。若实测需要调整，须发布新 profile 并重新验收，不回写旧协议。

七族职责、当前调用点与尚未接通的能力见 [SEVEN_CELL_SOURCE_MAP.md](SEVEN_CELL_SOURCE_MAP.md)；总体实验与 H0–H7 依赖见 [RESEARCH_PLAN.md](RESEARCH_PLAN.md)。本规范不改变现有 HX、低通、再生性、DirectProgram 或其他科学门，也不把它们的结论扩展到下列新算子。

## 1. 共用 stem：复用现有 typed ABI 与生命周期

复用 `CellDefinitionV1<K>`、`CellKernelV1` 的 associated checkpoint、`CellStateOwnerV1<K>` 以及 `prepare_cell_step → enter_cell_step → decide_cell → commit_cell_step`；通过现有 population/Worker 接缝执行和恢复。拟议参数体放入有版本的 typed 输入，不新建平行 RPC、journal、发布者或权限系统。新增 kernel 仍需遵守 sealed trait 的实现与审查边界，不能凭一个 payload 标签成为可信核。

每次调用绑定现有定义、scope、request、source/frontier、writer epoch、generation、profile/schema 和参数/表示版本。沿用既有编码和身份规则；下述新数值 payload 的布局需另行实现、冻结和审阅，不能重新解释旧 checkpoint。

### 1.1 首版数据与资源合同

| 项目 | `pilot-v1` 固定规则 |
| --- | --- |
| 身份与计数 | 现有身份类型/codec 原样使用；新 payload 中长度用 `u32`、单调序号与费用用 `u64`，算术 checked；不以溢出回绕表示合法结果 |
| 数值表示 | 新数值数组按行优先存储有限 IEEE-754 binary64，payload 每元素 8 bytes、小端；记录原始位模式，包含有符号零。布尔值、复数、NaN/Inf、有损宿主转换均拒绝。此约定不是当前默认 HIA 已有 F64 支持的声明 |
| 首版维度 | 观测前端输出固定 64 维，公共表示固定 32 维，受限读出固定 8 维；只允许表中显式带长度的集合。真实模型维度不同则拒绝该 profile 或另立 profile，不截断状态凑形状 |
| 字节上限 | 每个新输入/输出 payload 各不超过 64 KiB；单 cell 可变 checkpoint 不超过 256 KiB，由 associated checkpoint 单独承载；每个纯算子 scratch 不超过 8 MiB。不能把额外业务数据伪装成 checkpoint 绕过输入限额。外部有权限的不可变 episode/artifact 内容另计，不能从完整存储成本中删去 |
| 执行上限 | 每次纯算子执行最多 1,000,000 微秒，另受各族循环/调用上限约束；取消/超预算拒绝新结果。宿主及调用链累计费用单独记录，不能把子调用各自限额当作无限总预算 |
| 固定参数 | 权重、decoder、训练掩码、目标、评价和表示版本由输入引用的冻结定义指定；请求内不读取可变的“最新模型”。参数块和准备费用计入总资源，不因只读共享而变为免费 |
| 数值实现 | 参考运算顺序、舍入、融合运算、溢出、rank 策略及每算子误差容限须进入数值 profile。当前未规定这些算子的 HIA lowering；未获准的 F64/矩阵/分解操作应返回 unsupported，不能降精度或外调后冒称 native |

固定形状只定义结构，不能证明语义对齐。Perception、Memory、Prediction 和 Control 消费的 32 维向量必须有同一表示版本，或引用单独经过任务验证的对齐器；形状相同而表示版本不同必须拒绝。

### 1.2 统一拒绝、恢复与结果语义

首版拒绝集合至少涵盖：错误 profile/schema/形状、非有限或有损输入、旧 generation/frontier/epoch、未知表示版本、无权限引用、超预算、不支持的数值路径、不可表示结果、状态提交冲突。拒绝由现有错误合同映射；这里不假设已有同名 wire enum。先检查长度和全部形状再分配/转换元素，不消费无界迭代器。未经接受的纯计算不能安装部分新状态；原有准备/失败/费用记录仍按既有 journal 规则保留。

同一个已提交 request 的重试返回原结果与原费用证据，不重新调用外部执行者，不把费用改为零。同一已固定定义、输入和前态的参考重算应得到规定的确定性结果，但重算不是再次提交；其额外消耗单独记录。pending 请求必须按原 owner 的读取/协调协议恢复，不能猜测外部效果不存在后重发。跨进程恢复要保存完整 typed checkpoint；Temporal V2 的 Q61 状态不得经 Q24 readout 重建，F64 状态也不得静默换 dtype。

学习结果区分 `already-satisfied/no-op`、`candidate` 和带原因的 `blocked/rejected`。若保护投影 `z=0` 且残差 `r≠0`，表示该目标在保护约束下无法改善；`r=0` 是已满足，不是失败或新增收益。采用权限与这些数学结果分开。

### 1.3 写入所有者的已知边界

| 状态或动作 | 当前可复用的边界 | 接线前仍需明确的事项 |
| --- | --- | --- |
| Cell 动态状态 | `CellStateOwnerV1<K>` 与现有 population/journal 提交生命周期 | 每个新 K 的 checkpoint codec、字段归属及 ordinary host 安装；接口存在不等于七族已有实现 |
| 参数/结构提案 | `propose_cell_update` / `CellUpdatePortV1` 输出不可变候选；Agentd `plasticity_runtime.rs` 持有受限提案 owner | 每族 learner 到该 owner 的调用、候选选择与独立采用/发布所有者。现有提案 owner 明确不授予 installation、promotion 或 release 权限 |
| Episode/外部数据写入 | 由实际存储系统的既有 owner 执行，cell 只提交受限请求或持有引用 | 首个实验使用哪一个 store、何种事务/权限/恢复合同必须点名；本规范不猜一个 MemoryRead owner |
| 外部工具效果 | 由该工具已有执行/授权/终态协调 owner 执行 | 先绑定具体宿主与 idempotency/reconciliation 合同，ActionProposal 不能自己取得效果权限 |
| 独立行为评价及采用 | 复用既有评价、证据和版本采用边界，不由候选持有权威 | 独立 future-task evaluator 与候选采用的具体产品 owner 尚需接通；结构/指标绑定检查不能替代这两项 |

相关源码依据：[`cell_update.rs`](../../codex-rs/hepta-neuron/src/cell_update.rs) 的预算/掩码/InferenceOnly/前后 owner 检查；[`plasticity_runtime.rs`](../../codex-rs/hepta-agentd/src/plasticity_runtime.rs) 的提案 owner 权限范围。下表标为“待接通”的 owner 是上线阻塞，不靠注册一个新名称闭合。

## 2. Perception / Representation

拟议算子：`encode_observation`。首版只验证一个冻结前端及局部线性适配路径，不宣称已实现通用多模态感知。

| 字段 | 开发合同 |
| --- | --- |
| Input | 一条 `u8` 观测，长度 1–4096 bytes；`modality_id`、冻结 decoder/表示版本和 `valid_length`。decoder 产生严格 `f64[64]`。教学目标通过独立的更新请求进入，不混入推理观测 |
| State | 本地 adapter `A:f64[32,64]`、`b:f64[32]`；各模态 count/mean/second-moment。首版最多 2 个模态槽；推理不修改 A/b 或统计，统计更新属于单独候选 |
| Output | `feature:f64[32]`、有效性标记、明确的观测质量诊断与成本。未校准的诊断不得命名为成功概率 |
| Owner | 推理快态如有则由既有 Cell state owner 提交；adapter/统计由 typed update 提案进入现有学习边界。该 Representation learner 与采用者接线尚未实现 |
| Dtype / shape / budget | 共用 binary64 profile；每次 1 条观测、1 次冻结 decoder、1 次 32×64 affine。decoder 内部形状与步数必须进入独立 manifest；准备和编码费用计入本次完整成本 |
| Reject / replay | 拒绝未知模态、非法 mask/长度、decoder 输出非 64 维、表示版本不一致。重放固定原字节、decoder、adapter 与前态，不重采样增强或读取更新后的统计 |
| 首个任务验收 | 在已授权的成对模态任务上比较固定 encoder、局部 adapter、适当常规学习基线；冻结新/旧模态与遮挡划分。测新任务准确率、旧任务保持和完整成本；另注入“形状合法、表示版本错误”输入验证真实拒绝。未证明语义对齐时只认定编码路径实现 |

## 3. Memory / MemoryRead

拟议算子：`context_advance/reset`、`query_episodes`、`select_replay`。首阶段先接已有研究路径的 C/快态/slot 语义，再独立接 episode store；两者不互相冒充。

| 字段 | 开发合同 |
| --- | --- |
| Input | `context C:f64[32]`、一个有版本事件/查询 `f64[32]`、事件序号与既有 context/kernel 定义；查询最多请求 16 个结果。episode 内容通过有权限引用取得，单条内容不超过 4096 bytes |
| State | C 的原位模式、最多 64 KiB 的完整 kernel-specific 快态 checkpoint、slot/有效长度和 source version；另有最多 512 个 episode 引用及 `f64[32]` 索引键、计数和回放优先级。快态不能按公共 feature 维度截断；整体序列化仍受 256 KiB 限制，超出任一上限即不属于此 profile |
| Output | 新的完整快态/slot、当前表示；或最多 16 个有序 episode ID/score/版本及读取费用。reset 返回保留原 C 的已定义快态初值，不产生新 C |
| Owner | C/快态提交复用 Cell state owner，具体新 K/codec 尚需实现。episode append/delete 必须绑定一个现有存储 owner；store 未点名并接通前，MemoryRead 只允许只读引用，不落盘新 episode |
| Dtype / shape / budget | C/key 为 binary64[32]；每 advance 仅一步既有冻结 transition，每 query 最多扫描 512 键并输出 16 项；每 select 最多 16 项。深层 transition 的费用另计且受总预算约束，不把一次调用当作一步免费操作 |
| Reject / replay | 拒绝 C/快态版本混配、越界 slot、过期 store frontier、无权限/缺失内容和非法 terminal 后缀。固定 priority 并以原 episode ID 破同分；若后续引入随机选择，必须新 profile 固定 RNG 与 counter。append 重试走 store 原 idempotency 合同 |
| 首个任务验收 | 先复现已有 C 保持/reset/terminal 语义并完成真正新进程重开；随后在固定总缓冲和相同数据下比较中央/局部/混合回放的检索及未见技能组合成功率。分别报告状态保持、任务收益与通信/同步成本；不把 14f 的梯度接线资格计作这里的训练收益 |

## 4. Prediction / Predictor

拟议算子：`predict_step`、`bounded_rollout`。首版固定一个动作条件转移模型，模型类型另选 Temporal/HCSN/MLP 等受审 profile，不能因同接口而继承彼此资格。

| 字段 | 开发合同 |
| --- | --- |
| Input | `state:f64[32]`、`action_features:f64[8]`、`dt:f64` 且 0 < dt ≤ 1、`horizon:u32` 且 1–16；模型/表示版本和原有快态 |
| State | 完整关联 checkpoint；残差 count、mean/second-moment 固定 `f64[32]`，仅由明确的已观察结果更新。不能把预测结果当成真实标签自更新校准 |
| Output | 每步 `predicted_state:f64[32]`、一个预测 reward、以残差统计定义的 error-scale 与有效样本数；最多 16 步以及最终快态/成本。error-scale 不预先声称具有置信覆盖率 |
| Owner | 快态由 Cell state owner；参数/校准统计的更新进入受限候选与采用路径。Prediction 的真实结果 observer、learner 和采用者须在首次训练前绑定 |
| Dtype / shape / budget | binary64 数组，固定 32/8 维；最多 16 次 transition、总 scratch/时间受共用上限。duration 和 reset 必须引用原数值 profile，不以裁剪 dt 修复非法输入 |
| Reject / replay | 拒绝超 horizon/非法 dt、未知 action encoding、模型或表示版本不符、非有限中间/输出。相同前态和动作序列按固定顺序恢复每一步；不同数值 profile 不接受原 checkpoint |
| 首个任务验收 | 相同时间序列、动作信息和完整预算下对照 MLP/递归/线性/复制模型；冻结未见动作及分布偏移。报告逐 horizon 误差、实际覆盖率和 Control 是否识别错误预测；trace 平滑或状态不发散不能代替预测收益 |

## 5. Control / Value、Decision、Planner、Router

拟议算子：`assign_credit`、`route_candidates`、`plan_bounded`、`select_action`。四个 role 共用 family，但状态、教学信号与验收分别记录。

| 字段 | 开发合同 |
| --- | --- |
| Input | 固定目标/NDU 版本、`state:f64[32]`、最多 16 个动作/路由候选、最多 8 个评价通道、最多 16 个目标 cell 的资格迹引用、真实 outcome 与成本 |
| State | eligibility `f64[16,8]`、局部 value/credit 统计、固定容量候选图及队列；目标与任务答案不在可学习状态内。eligibility 时间和来源 request 显式保存 |
| Output | 带 cell/generation/目标版本的 credit `f64[16,8]`、最多 16 个排序候选及 1 个动作选择或 abstain；完整路由、预测调用数与成本记录 |
| Owner | Cell owner 只提交自身数值状态；目标/NDU 的权威来源保持原 owner。路由/执行仍由现有 host 记录并授权。局部 credit 及 Planner/Value 专用 learner、普通请求接线尚待实现 |
| Dtype / shape / budget | binary64；规划最多展开 64 个节点，每节点分支最多 4、深度最多 8，全请求最多 256 次预测 transition；任一总预算先到即停止并返回有理由的 abstain/拒绝，不隐藏更多搜索 |
| Reject / replay | 拒绝旧 objective、跨 cell/epoch 的资格迹、未知候选类型、重复候选 ID、无费用来源或未获准 effect。排序同分按冻结候选 ID；重放使用原预测/效果回执，不重做外部动作 |
| 首个任务验收 | 同数据/反馈比较标量、局部向量、打乱向量；另测延迟奖赏、未见技能组合、路由拥塞和单 cell 失效。只在完整搜索/通信成本下计净任务收益；NDU 模型内改进与真实环境控制分开验收 |

## 6. Action / ActionProposal

拟议算子：`propose_skill`、`observe_skill_result`。前者输出提案，后者接收已有执行所有者的原始结果；两者都不自行获取工具权限。

| 字段 | 开发合同 |
| --- | --- |
| Input | `state:f64[32]`、冻结 skill ID/version、最多 `f64[8]` 参数与受限前置条件引用；结果观察输入必须带原执行 request/receipt 与真实状态变化证据 |
| State | 最多 64 个 skill schema 引用、参数版本、最多 256 条局部 replay 引用及状态；外部执行的终态账本仍属于原工具 owner，不复制成 cell 自己的权威账本 |
| Output | 一个有原 scope/身份/预算的动作提案或 abstain；观察输出为 outcome/保留能力指标与受限更新依据，不以工具返回成功直接宣布目标完成 |
| Owner | 提案/局部状态由既有 Cell 生命周期提交；具体工具 owner 执行并负责终态协调。首个工具、授权接口与 reconciliation owner 必须在集成 manifest 点名，未确定时禁止实际效应 |
| Dtype / shape / budget | 参数 binary64[8]，每调用最多一个 proposal；内核外部工具调用数固定为 0。工具运行时限与费用另由工具请求合同限定并纳入任务总账，不能套用纯算子 1 秒限额掩盖效果运行时间 |
| Reject / replay | 拒绝未知 skill、前置条件失效、越权参数、无来源回执及失配 request。pending/unknown-effect 只能由原 owner 协调；成功重试返回同一执行事实，不能再次派发 |
| 首个任务验收 | 一个可观测目标的真实工具任务：注入延迟、工具失败、环境变化、提交边界故障及“工具成功但目标未成”。验证新进程恢复不重复效果，并测技能更新后的旧任务保持 |

## 7. Verification / Evaluator

拟议算子：`compare_candidate`。候选没有选择评价目标、读取封存答案或修改评价器的权限；该算子输出证据，发布权限继续由既有采用所有者持有。

| 字段 | 开发合同 |
| --- | --- |
| Input | 冻结评价 profile/任务划分/父代与候选身份，最多 256 组已完成的成对 outcome/费用引用；最多 8 个有单位、方向和范围定义的指标。答案和原数据只由独立评价 owner 解析 |
| State | 只读评价定义、保留集版本、已消费证据引用与审计位置；候选不能写评价阈值、任务划分、答案或保留锚点。变化这些定义必须开启新研究 profile |
| Output | 有理由的 accept/reject/inconclusive 建议、逐任务差异、成本和保持量、证据引用。结构上合法的 receipt 不直接升级为行为上有益 |
| Owner | 现有 metric/evidence join 可验证绑定；独立 future-task evaluator 及候选采用者仍需具体产品接线。Verification cell 不自封发布者；owner 未绑定不得宣传已闭合采用 |
| Dtype / shape / budget | 计数为 checked u64，标量指标为有限 binary64，最多 256×8；每调用只比较已取得的证据，不在比较中无界生成新任务。评价集运行、统计分析及失败候选的费用全部另记并汇总 |
| Reject / replay | 拒绝证据缺失、任务集合/单位/方向不一致、父代候选错配、评价泄漏或费用不完整；缺证据返回 inconclusive，不能补零当通过。重放同一冻结证据序列得到同一建议 |
| 首个任务验收 | 固定答案的真实任务集加错误输出、伪报成功、选择集泄漏与能力回退；检查接受/拒绝的误差。独立评估者不能是候选可改写的同一对象；不同 ID 本身不证明独立 |

## 8. Learning / Plasticity

拟议算子：`projected_readout_edit`，随后才扩展 `recursive_statistics_update`。先实现已明确的受保护线性读出问题，不借名称声称完整非线性终身学习。

| 字段 | 开发合同 |
| --- | --- |
| Input | 父代 `W:f64[8,32]`、`x:f64[32]`、`y:f64[8]`、保护键 `K:f64[32,32]` 与有效列数 0–32、有限 `eta>0`、冻结 trainable mask/credit/数据版本和预算；首版一次只编辑 1 个样本 |
| State | 保护基/秩策略、递归统计 `G:f64[32,32]`、count、归一化状态及谱系；持久统计不因换 request 重置。不可学习字段和原始保留集独立保存 |
| Output | 不可变候选 ΔW/下一版统计及来源、实际残差/保持量/成本，或 already-satisfied、protected-target-blocked、numerical-reject 等原因。此处是内部拟议结果分类，接入时须映射既有 typed outcome |
| Owner | 通过现有 `CellUpdatePortV1` / `propose_cell_update` 预算、掩码、InferenceOnly、前后 epoch/frontier 检查；Agentd proposal owner 可承接受限提案。选择、采用、发布与回滚 owner 接线仍单独验收，learner 不写 live W |
| Dtype / shape / budget | binary64，固定 8×32/32×32；一次 rank-aware projection 和一次编辑，最多 32 个保护方向。QR/SVD/投影/求和等路径须独立规定并验证；缺相应 HIA primitive/lowering 时明确 unsupported，不调用宿主后声称 native |
| Reject / replay | 拒绝非法 eta、越掩码更新、旧父代、无合格 rank policy、非有限诊断、保护保持量不满足。rank-0/rank-32、z=0、r=0 分支分别记录。重放固定输入和长期统计；恢复不能重复统计累加或悄然采用两次 |
| 首个任务验收 | 先用独立线性参考核对公式、保护保持量和真实拒绝；再做固定顺序的多轮新/旧任务编辑，对照独立编辑、RLS/投影与带归一化更新，计完整成本。最终改进器实验必须交叉 P/U 代际，单步编辑正确不算 RSI |

## 9. 验收顺序与结果命名

每个 family 先完成 **A：有界参考算子与拒绝语义 → B：现有 owner 下的准确提交/新进程恢复 → C：明确 target/profile 的 HIA 实现与独立数值对照 → D：任务收益与保持实验**。可以并行开发参考算子和 HIA 原语，但不能用 A/B 结果声称 C 已完成，也不能用 C 的数值正确声称 D 有优势。

执行首个任务前冻结数据权限、训练/编辑集、候选选择集、未来任务集、随机种子、基线、数值容限、主要任务终点、允许的保持损失与完整费用上限。这些任务数值阈值未在本文件假装已经选定；未填齐并审阅任务 manifest 前不得宣告 D 通过。实现通过而收益无优势时如实记录“算子已实现、该任务未证实优势”，不回调指标制造胜出。

所有架构臂保有相同任务、信息、工具权限和目标。完整成本从首次数据编码、特征/统计构造、候选生成开始，覆盖训练、搜索、编译、验证、失败/拒绝候选、回放、通信、回滚和持久化；共享参数、缓存与准备工作也须归属明确。既报告首次使用与冷恢复成本，也报告重复使用后的费用，摊销次数必须一致。

七类是否有益，仍由 1/3/7/自适应类型数及消融决定。递归改进仍需在独立新任务上比较 `(P0,U0)、(Pg,U0)、(P0,Ug)、(Pg,Ug)`，加入冻结更新器和同预算搜索对照；候选不改变独立评价权威。上述接口和神经机制类比本身不构成工程优势或 RSI 的证据。
