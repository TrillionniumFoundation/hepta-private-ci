# 七谱系 HIA 开发计划：共同执行基础、最小内核与科学验收

## 1. 范围与当前起点

采用 **一个共同执行 stem、四种内核家族、七个职责谱系、按任务调整的实例数**。stem 指共同的身份、输入、状态、时间、预算与恢复合同；它不要求七份大模型、七套 owner 或七个常驻进程。PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN 是职责划分；一个小核可以服务多个职责，同一职责也可包含多个私有状态实例。[R1][R2]

本文基于研究提交 `70575e6573defc4f82fc9edc6253e3d6a53ff142` 的两份总报告，以及本轮完整读取的仓库源码。「已有」只表示指定来源中存在相应路径；接口存在、有限功能资格、默认生产启用和任务收益分别记录。所有「拟新增」文件、类型、实验及完成条件均为下一步设计，尚未实施；下面的实际完成状态以各自原作业记录为准。

本轮新增状态按各自原件单列：

- MEM–LEARN 双父三核链已有 21 次真实返回：quarter 2、trace 6、MEM 13；两次同进程 drop/reopen 和精确 duplicate 的零新增调用资格，不等于独立进程冷启动。
- 精确损失核已有 14 次数值调用，8 合法、6 零写拒绝。Core A 已发布 `102190b01115d828a8b075a479f8a5fe4fd77313`，普通门为 600 通过、1 ignored、0 retry，最终格式差分另经静审。
- Caller B 新普通 Worker 门为 197 通过、2 ignored。唯一历史前缀实际调用已返回：人工 outcome 的 `read-first-a`、N=1、ΔQ48=−532575944704；原 owner 用量保持 21/21，原参数与 owner 树未变。独立 artifact-only 检查实际 PASS：完整核对 150 个输入文件、保全 658,059 B 原件，独立整数差值相同，新增 native 为 0。B 最终四源经完整差分静审后已推 `0709c7d3d80f1ee1a3a0216b5b5fc2c7a2650089`。参数采用为 0，不登记未来收益、NDU 改善或 RSI。B 在一个新进程中冷开已完成旧 owner 的字节副本，具有限定的历史读取资格；它没有执行原路径中断后继续 WRITE/READ 或 pending 恢复。
- 正式 V4 原失败保持：112 个代际应闭合项中仅 88 已闭合，55 REJECT、16 NO_UPDATE、17 FAILED_NO_CANDIDATE，0 ACCEPT；其余 **24 代未闭合**，learner E 未释放。不能据此计算完整七方法或七谱系的效果排名。[R1]

新增 A/B 状态来自各自实际门、原执行文件、最终源码映射及独立原件检查，晚于固定的两份总报告。A 的 fix 无源码修改，fmt 改六文件；B 的 fix 有四处等价方法指针替换，fmt 改三份 Rust。两阶段均未在 fix/fmt 后重测，测试资格仍绑定各自 tested 字节；最终差分只取得静审资格。Clippy exit 0 仍有 warning。详细来源见 [accepted-prefix 派生结果](mem_conditional_credit_v1/accepted_prefix_public_v1/DERIVED_RESULT.json)。

## 2. 共同执行 stem：沿既有 owner 补接口

保留 AppServer/Agentd 的真实任务主干、原参数/CAS owner、Cell journal、原请求 readback 和 NDU 资源边界。角色适配放在现有上层组合宿主，避免 Neuron 反向依赖 Agentd/Worker，也不另建平行注册表或另造发布权限。[R1][C1][C2][C3]

| 共同字段 | 下一切片的最低要求 | 责任边界 |
|---|---|---|
| 实例与作用域 | principal、run、cell、role/profile、代次、writer epoch、完整 definition table | owner 持有状态与恢复责任；role 名称不能签发能力 |
| 实现与参数 | kernel/state/parameter ABI、完整 head、源码/执行件身份、父参数和原 selection receipt | Reader 核实际 CAS bytes；发布、选择与 FinalUse 权限仍由各自既有主体授予 |
| 真实输入 | 源对象/版本、mask、位置、编码 profile、可用时间、实际 readset | 不把事后最新状态换入旧调用，不把同前缀两 head 一致称未来预测 |
| 时间 | 原单调时钟 epoch、采样/派发/返回/提交时刻、绝对 deadline；另绑任务预测时域 | 新 now 不续旧 READ/调用窗口；跨 boot 须显式迁移 |
| 状态转移 | typed 前驱、完整新状态、原返回和语义校验；CJ03/CJ04 旧编码保持 | 不把 arbitrary bytes 填入 SparseCheckpoint，不仅改 enum 假装异构支持 |
| 事务与恢复 | BEGIN 先持久；完整 RETURN 先保全再解释；缺返回为 UNKNOWN | 多日志是可恢复协议，不宣称跨 owner 原子提交；不重派未知原调用 |
| 能力与效果 | 提案、独立评估、选择、效果执行、后果观测分别绑定 | 数值核/owner receipt 不自动授予发布、工具执行或参数采用 |
| 成本 | 总 wall/CPU、峰值内存、状态/留存 bytes、调用、通信、失败和未知区间 | FFI、宿主、episode 有包含关系，不能重复加总；逻辑 bytes 不等于 RSS |

首片在已选上层宿主增加受检查的角色输入视图，借用原 scope/table/frontier/epoch/pending；每种新状态补独立 codec 与 live/cold 转移校验，再让真实消费者接收它。新纯数值核不得改写源 owner、CURRENT 或外部效果。

跨谱系先使用有界串行 macro-step：冻结当前可用 PERC/MEM 输入 → PRED 保存未来目标及预测 → CTRL 形成完整候选 → VERIFY/原授权者检查 → ACT 执行或拒绝 → 独立 outcome 到达 → LEARN 按原版本归因。每条边记录实际 readset 与成本；后到反馈不被写成当时已知信息。

| 四个内核家族 | 首批形态 | 可服务职责 |
|---|---|---|
| 语义小头 | 一个真实共享 encoder 输出批次，加私有小 head；权重/缓存共享要实测 | PERC、部分 CTRL |
| 时序状态核 | 小型离散 SSM/GRU、已审 HCSN profile；状态与资格迹分开记账 | PRED、部分 LEARN |
| 持久记忆核 | WRITE/HOLD/READ/RESET、完整来源与容量策略 | MEM、延迟信用 |
| 确定性服务 | 原转移校验、预算、执行授权、效果回读与日志恢复 | VERIFY、ACT、共用服务 |

职责映射为 PERC→Representation，MEM→MemoryRead，PRED→Predictor，CTRL→Value/Decision/Planner/Router，VERIFY→Evaluator，ACT→ActionProposal，LEARN→Plasticity；Communication 是跨职责协议。该对应不是普通调用链已完成七路分派的声明。[R1]

## 3. PERC：一个真实表示供多个私有小头消费

### 已有路径与缺口

`codex-rs/hepta-neuron/src/shared_encoder.rs` 的 `SharedEncoderOwnerV1::encode_for_cells` 在一次请求内调用 driver 一次，再共享同一不可变 feature slice。`codex-rs/hepta-agentd/src/cell_parameter_reader.rs` 与 `codex-rs/hepta-infer-worker-host/src/sequence_parameter_reader_v1.rs` 已从真实参数 owner/CAS 读取完整 head，接入普通 Sequence/Cell stage；currentness 失败使新的使用失效。[C1][C2][C4]

concrete encoder driver 仍需实际实现和测量；Sequence 参数适配明确把 base/adapter 作为外部引用，并未在该路径内执行 encoder。引用已绑定或多个 wrapper 共用同一 hash，均不等于实际共享前向。

### 下一最小核、状态和消费者

复用现有 Q24 head，首片只增加真实 frozen encoder→immutable feature batch 适配。**拟新增** `codex-rs/hepta-infer-worker-host/src/perception_feature_adapter_v1.rs`：输出完整形状、mask、采样/可用时刻、encoder/tokenizer/normalizer/量化身份与原返回，不生成第二套参数 owner。原参数 Reader 构造每个 head，经 `PreparedSequenceParameterCellV1::into_stage`，最终由提交后 scorer 消费真实数值。

第一版 head 仍沿既有有界域，不同时扩大 encoder、head、状态和训练域。浮点 encoder 必须冻结转 Q24 的缩放、nearest-ties-even、饱和/拒绝规则和误差，不能假定天然满足整数合同。状态只含请求共享 batch、不可变编码配置和有界缓存；不得跨请求把过期源当新观测。

### 可证伪研究与完成条件

**假设 P：**同一可用原始输入和全预算内，共享真实表示加私有小头可减少重复前向成本，且不降低未来任务质量。

强对照采用相同冻结 encoder、数据与 head 容量：共享执行、重复执行、单通用 head；另保留同输入/维数的 identity 或静态 affine 控制。若研究表示学习，另冻可塑参数与局部导数，不把下游 head 改善称 encoder 学习。冷启动、常驻、缓存失效、normalizer 训练、编码/校验/日志全部计费；未实际共享的载入不扣重。

验收同时要求真实一次前向与多个消费者同 batch 身份、missing/shape/currentness 拒绝、真实 head 数值进入下游，以及未见任务的感知指标、校准和最终效用。摘要或动作变化只证明接线。依赖共同输入/权限合同，先为 MEM/PRED 提供来源正确的观测，再开放 encoder 可塑性。

## 4. MEM：持久含义、独立进程恢复与依赖退休

### 已有路径与缺口

`codex-rs/hepta-neuron/src/cell_mem_owner.rs`、`cell_mem_credit_owner.rs`、`cell_mem_credit_mem_state.rs`、`cell_mem_credit_settlement_state.rs` 保存原 MEM 来源、伴随信用和恢复转移；Worker 的 `mem_direct_parameter_v1.rs` 从真实 Reader 完整 head 构造参数，`tests/mem_credit_native/` 已连接两完整父参数的真实三核链。[C5][R1]

21 次链具备真实 first/latest、完整返回、条件信用和同进程重开；Caller B 又在新进程冷开该已完成 owner 的字节副本并读取一个保留前缀。两者仍未覆盖原路径中断后的连续 WRITE/READ、pending 恢复、同 owner 长期 macro-step 与真实后续采用。更早持久 MEM 单独四进程恢复试验和 CJ04 连续片各有自己的来源及边界；CJ04 五次完整门取消不能被本轮 21 次链覆盖。

### 下一最小核、状态和消费者

先复用已合格 MEM ABI。**拟新增** `codex-rs/hepta-infer-worker-host/tests/mem_credit_process_recovery.rs`：在受控授权的独立进程中 WRITE、停止、重开、READ、迟到结算；读取原 owner/envelope/head，不重构丢失 RETURN，不把旧生产目录当新状态。

状态保留 first/latest 有效位、值、写入原版本、已提交 read/use、原 READ 窗口、独立 settlement 窗口、accepted/expired/abandoned 分账及真实依赖。历史 duplicate 返回原材料，不覆盖当前 latest/pending；过期信用不经后来及时项重入 eligible cumulative。满槽/日志/消费容量沿冻结上限拒绝，首片不添加未证明的自动遗忘。

消费者从已提交 MEM READ 冻结输出，进入 PRED/CTRL 的同一 readset。独立 outcome 绑定的 use 才进入 LEARN；first origin 的信用不得因新 latest 写入而推进或清空。

### 数值与时间边界

HOLD 是 `m⁺=m`，不会因年龄自动衰减。若快态在含零且正向不变的统一合法域内满足 `‖fθ(x,m)−fθ(x′,m)‖≤q‖x−x′‖`、0≤q<1，且 c、L₀、M 非负、`‖fθ(0,m)‖≤c+L₀‖m‖`、`‖m‖≤M`，则 `‖x_t‖≤q^t‖x₀‖+(c+L₀M)(1−q^t)/(1−q)`。这是快态有界条件，不是全状态严格收缩。[R1] §8.4

比较不同记忆还需独立增量常数 ℓ_m，并保持同一实际 θ/模式序列；同一参数更新规则不保证两轨迹得到同一 θ。HOLD 的联合 Jacobian 含恒等块。m 来自旧参数祖先时，`S⁺=A S+B Dθm+C` 即使 C=0，祖先仍可持续驱动快态；年龄不构成退休理由。

### 可证伪研究与完成条件

**假设 M：**延迟查询、干扰与持久后果任务中，来源正确的持久读和有限选择回放，比同状态预算的 latest-only/ring buffer 更有用。

强对照保持相同可见历史、状态 bytes、读取/回放上限和控制器，增加内容/顺序打乱消融。比较未来损失、保留、干扰、恢复成功及全成本，不只比较 digest。完成条件是独立进程重开后旧 READ/duplicate 零重派、缺件 UNKNOWN、依赖未闭合不退休，以及同预算未来效果；先完成机制，再研究索引/多槽与近似截断。

## 5. PRED：未来目标与当前 drive 分开

### 已有路径与缺口

`codex-rs/hepta-neuron/src/continuous_time.rs` 定义原单调时钟 epoch、整数微秒区间、左端采样/保持和右端输出，明确 forecast horizon 不等于积分 elapsed time。`codex-rs/hepta-bellman-operator/src/joint_world_model.rs` 保存经验 next-state/outcome 联合规律与来源；未知 state/action 拒绝，公开预测保持 detached、DENY_ALL。[C6][C7]

研究 GRU/SSM/HIA temporal profile 是可复用候选，并非所有普通 model port 已有未来预测。`memory_model.rs` 明确 prediction 为零；Sparse 现有 prediction 主要进入误差/校准和选择路径，不能把 checkpoint hash 变化描述成数值时序状态变化。[C8][R1]

### 下一最小核、状态和消费者

首片采用 **拟新增** `codex-rs/hepta-neuron/src/cell_forecast_v1.rs` 与 `scripts/hepta_cells/hia_diagonal_forecast_v1.py`：固定小维数（提议 8 维）的离散对角状态，绑定真实输入的可用时刻、预测起点、一个正 horizon、完整前驱及后到 outcome ID。它们尚未实现；实现前冻结最终维数/范围，不扩成通用连续求解器。

用 Q=2²⁴ 明确整数尺度：候选合同为 `x⁺_{q,j}=RNE((a_{Δ,q,j}x_{q,j}+b_{Δ,q,j}z_{q,j})/Q)`，以及 `ŷ_q=RNE((Σ_j w_{q,j}x⁺_{q,j}+Q c_q)/Q)`。RNE 表示 nearest-ties-even；每个分子的完整和先在已证明不溢出的宽整数域累加，再作一次舍入。Δ 从预冻有限正微秒表选系数；域外 gap 拒绝，缺失输入用显式 mask 和声明的保持/推进规则。统一 `|a_Δ|≤q<1` 只约束该实数参照的对角增益；整数递推另计舍入，不声称逐步严格收缩。合法输入、系数、中间量、量化残差和不变域另证，状态与资格迹分开计量。

上层宿主把原 PERC/MEM readset 交给预测核，先保存预测再等待真实目标；CTRL 只读取当时已发布预测。经验联合模型作为另一 baseline/后续 profile，不能用均值替代联合 outcome 规律后仍声称风险值不变。

### 可证伪研究与完成条件

**假设 PRED：**正确的时间/缺失语义和小型状态，在相同历史与全预算内改善未来 proper loss、校准及实际控制效果。

强对照至少有 last-value/persistence、同容量 causal linear、线性滤波、同维固定核、合适容量 GRU/SSM，以及在相同合法信息下的完整历史预测器。完整历史臂的存储/前向成本实计；拒绝、延迟、状态成本同分母。按不规则间隔、缺失、延迟标签和分布变化分层，不按未来真值选 profile。

完成条件是 forecast-before-target 的原时间证据、跨段/恢复等价、数值范围与冻结参考一致、独立未来 forecast 指标，再检验 CTRL 效果。同前缀两 head 一致或恒零 prediction 均不满足本项。依赖 PERC 输入/MEM 读集，首片不同时开放在线结构变化。

## 6. CTRL：有限 HIA 值核接真实 belief 与后果

### 已有路径与缺口

`scripts/hepta_cells/hia_mem_horizon_bridge.py` 已有分离的 H12 planner 与原 MEM microstep 传输，保存原请求/结果并保持原 deadline；它不是任意环境的控制器。`codex-rs/hepta-bellman-operator/src/joint_action_table.rs` 预检完整动作表和结构工作量，返回 detached estimates，不选择动作或授予执行权。[C9][C10]

原 h=0/1/2 核和公开消费者分别有有限资格；高折扣仍可能大量未决。经验联合规律/七矩闭包有被动环境和固定可见信息等前提，动作改变环境时不能直接沿用原被动转移核。[R1] §6.18–6.19

### 下一最小核、状态和消费者

先复用原 H12 数值域；**拟新增** `codex-rs/hepta-infer-worker-host/src/mem_forecast_control_stage_v1.rs`，消费同一 macro-step 的 MEM READ、PRED 模型/预测、允许动作集合、目标与剩余预算。首片限制原 h≤2，不以增加 horizon 掩盖模型语义缺口。

区分两 profile：原被动 MEM 任务只复用其已证语义；动作影响环境的新任务必须给出按 action 条件化、由真实 outcome 支撑的转移。后者单独冻结数值域与误差，不把 PRED 平均 MSE 当作统一总变差/阶段成本界。

输出完整动作成本/区间、同分顺序、实际 readset 与工作量，只有原选择/授权路径能产生可执行动作。预算不足或未决返回 abstain/None；可选 HOLD 细化先保存完整基线，再按真实剩余预算准入。未来可见分支先合并再选择，禁止隐藏 tag 泄漏。

### 可证伪研究与完成条件

**假设 C：**有限未来信息价值在真实保首写/不可逆后果任务上，能抵偿额外规划成本，优于强 myopic/margin。

强对照使用相同 belief、模型训练信息、允许动作、剩余时域与全预算；包含 h=0、强 margin、原 h=1/2、保留基线的细化。模型复杂、NLL 较好或节点较少均不是控制收益。评价真实累计损失/后悔与资源曲线，保留高折扣未决和自然预算拒绝。

完成条件是实际 MEM/PRED 状态进入控制、每个动作所用信息可重建、ACT 后果对应同一动作、过期结果不执行、同预算未来效用成立。依赖 PRED 目标语义和 ACT 效果合同；不能靠预填 scorer 值替代消费者。

## 7. VERIFY：共享转移语义，独立保留终评

### 已有路径与缺口

`codex-rs/hepta-neuron/src/cell_journal_transition.rs` 的纯检查用于 live append 与 cold replay，重算有界 Sparse 状态及时间/前驱/策略关系；伴随 MEM owner 有对应完整 replay。`codex-rs/hepta-learning-artifacts/src/learning_iteration.rs` 区分 trainer/evaluator/selector/next-use owner、七阶段和原 deadline；它不自授采用权限。[C11][C12]

### 下一最小核、状态和消费者

首片保留这些确定性服务。**拟新增** `codex-rs/hepta-infer-worker-host/src/cell_transition_admission_v1.rs`，把新 PERC/PRED/CTRL profile 的 typed transition 接原 owner 的 scope/readset/参数前沿；同一语义函数用于 live/cold，失败 apply 在 prospective state 上完成，持久提交后才发布新状态。

若纯整数跨字段校验确为瓶颈，可另片增加 **拟新增** `scripts/hepta_cells/hia_transition_checks_v1.py`，只输出范围/计数/状态不变量判定；身份、授权、日志仍沿现有实现。该 HIA 核数值成功不是可信来源或授权证明。首片不要求将签名、文件系统或全部 evaluator 迁入 HIA。

状态只存必要的已验证前沿、预算累计、pending/UNKNOWN 与失效条件；资格缓存必须绑定实际不可变内容和生命周期，mtime/同路径/旧 PASS 不足。S1 聚合回放已通过，但 live 只能接真实新 fsync 的成本记录；冷恢复/末端完整审核及缺失原件另验，replay_only witness 不成为 live 权限。[R1][R2]

### 可证伪研究与完成条件

**假设 V：**统一转移判定加有界增量检查，在保持原完整拒绝语义时降低长期审核成本，且不增加误接受/误拒损失。

强对照为原完整 live/cold auditor；使用同源事件、同失败注入、同原件留存。合法边界与损坏/过期/混配同样重要，报告误拒、未决比例、诊断成本和任务损失。增量可按原数据确定性对照，效用仍用后续独立任务。

完成条件是每个已确认前缀逐字段等于原 auditor，恢复/末端核查保持，未知成本不缩成零或未经证明的有限上界，失败不发布部分状态。admission、候选选择评分与未来 E 分开；参与选择的评分已成为选择信息。

## 8. ACT：一个真实授权效果与原后果闭合

### 已有路径与缺口

`codex-rs/hepta-agentd/src/operations_host.rs` 已用 `DurableOperationStore` 保存 intent，由独立 grant provider 与 FinalUseAuthority 授权，交 automation owner queue，并以目的端 receipt 做重开 reconciliation。`cell_sequence_bridge_v1.rs` 对计算原请求另有 pending/readback 路径；计算返回与外部任务效果不可互相冒充。[C13][C3]

### 下一最小核、状态和消费者

复用一项现有授权目的端的事务/幂等语义。**拟新增** `codex-rs/hepta-agentd/src/cell_action_outcome_adapter_v1.rs`：输入已选择动作、真实参数/readset、原 operation 和 deadline，输出目的端真实回执及独立 outcome 引用；不由 HIA 自造 grant，不扩大工具可见性。

ACT 的最小 HIA 内容是可选、无副作用的 action payload 编码/范围检查；核心状态仍为原 intent、claim fence、dispatch、目的端 receipt、未决/完成/拒绝。首片限一个效果类型与有界 outstanding 数；超时不表示已未执行。只在目的端已证明幂等/可回查的域内谈防重复，不声称任意外部系统 exactly-once。

真实 outcome 保存效果时刻、可见时刻、原动作和环境前后关系。新的结算窗口只解释历史，不能恢复过期执行权限；缺回执留 UNKNOWN，通过原目的端核对，不为取得成功状态自动重发。

### 可证伪研究与完成条件

**假设 A：**把动作、真实后果和原版本联结，能改善延迟任务的恢复可靠性与信用质量，优于仅把工具返回文字当反馈。

强对照保持相同授权动作、可见信息和工具/费用预算：即时结果基线、真实延迟 outcome、对象或时间打乱反馈。打乱只在隔离研究副本中影响学习，不改变用户真实授权。评价任务完成、错误副作用、重复效果、恢复时间及后续学习效用。

完成条件是单效果正常/拒绝/丢回执/重开有完整原件，重复请求不产生第二次已确认效果，未知不伪完成，outcome 可追溯至原 use。依赖共同权限边界与 CTRL 提案；扩大并发、跨目的端事务放在其后。

## 9. LEARN：真实局部信用进入可验证采用

### 已有路径与缺口

`codex-rs/hepta-neuron/src/cell_mem_credit_evaluation_owner.rs` 提供保留 owner 的 opaque accepted prefix；`cell_mem_exact_loss.rs`/`cell_mem_exact_loss_math.rs` 规定精确损失 ABI/整数计算。Worker 的 `mem_direct_loss_v1.rs` 使用真实完整 head、原候选编码与父材料；`learning_iteration.rs` 承接 Experience→Dataset→Training→Evaluation→Proposal→Selection→NextUse。[C14][C12]

原版本迹、quarter、三核 21、exact-loss 14 和 Core A/B 普通门范围不同。Caller B 本次历史一次调用及独立检查状态见 §1；不能把 ignored 项或一次局部 ΔF<0 登记为生产采用或未来效用。

### 下一最小核、状态和消费者

当前 retained-prefix 独立原件复核、最终源码/ELF关系和有限分母已核对；下一片 **拟新增** `codex-rs/hepta-infer-worker-host/src/mem_credit_proposal_v1.rs`，把诊断交原独立评价/选择/发布路径，采用后由普通 Reader 实际读取新完整 head。不得只更新摘要、追加 fixture 常量或重开 latest 路径替换真实 parent。

当前条件 profile 中 Q=2²⁴，`k_q,k′_q∈4ℤ`，`m_q=k_q/4`；**m_q 与目标 y_q 无须是 4 的倍数**。原已接受且去重的 N 个 use 给 S_q=Σy_q，精确式为 `Q²ΔF=(m′_q−m_q)[N(m′_q+m_q)−2S_q]`。当前核 N∈[1,256]、|k_q|≤Q、|k′_q|≤Q、|y_q|≤Q/4；checked 中间量/输出域按原 ABI 拒绝，数值核的 256 上限不扩大 owner 的容量：当前 owner 在至少一次 WRITE 后的 accepted-use 结构上限为 254；这不保证其他预算准入。本次 N=1。N、原 target/credit、accepted/expired/abandoned 计数、原父与完整候选 bytes 一并绑定。

保留原两阶段 RNE 与 checked 累加；不能为声称下降事后把累计和改成均值。连续代理曲率 N/8，固定 η≤1 不保证任意 N 下降。精确代理诊断只用于固定参数无关目标与条件信用域；输入、目标、路由或后续参数依赖祖先 θ 时另列链式项。量化映射没有通常意义的处处实导数。[R1] §8.3–8.4

后续向量化只选一个固定小状态/参数域，明确完整 eligibility 与对角/低秩近似表示哪条导数；状态×参数、舍入、投影与反馈生成成本实计。分别保存写入、READ、outcome、结算、候选、采用时刻；晚结算不续原 READ，expired 信用不进入后来 timely 总和。

### 可证伪研究与完成条件

**假设 L：**真实版本归属的局部信用加有限候选规则，在相同信息与全预算内产生更多可采用且有未来效用的更新。

强对照包括 no-update、同任务真实 reverse-AD/BPTT、适合固定线性子空间的 BVLS/解析或强优化 baseline、同预算有限搜索；增加接收对象/符号/时间打乱信用消融。各方法获得相同合法标签，计前向、反馈/梯度形成、失败候选、选择、保留与恢复；不能给某方法免费外部真梯度。

完成条件分三层：原 N/S/head/ΔF 与实际核原件一致；独立选择后 CURRENT 和普通 next-use 真正消费采用版本，拒绝则保留原版；全体预定单元闭合后用未参与选择的未来 E 检验收益。修复后正式研究另冻原 56 单元/112 代与预算，旧 V4 的 24 未闭合及所有失败保留。局部 exact-loss 下降不是 NDU 改善。

## 10. 按依赖推进的交付顺序

| 切片 | 最小交付 | 可核对出口与停止条件 |
|---|---|---|
| D0 当前 exact-loss 消费收尾 | 已完成：A/B 源码已推；600/197 普通门及单次真实前缀返回 | 独立原件检查 PASS，150 文件；最终源静审通过，fmt 后未重测；无自动采用 |
| D1 stem/VERIFY/ACT | typed 角色视图、原来源/阶段域、一个真实授权目的端 | 完整 live/cold 转移与未知恢复；不新增平行 owner/registry |
| D2 PERC 与独立进程 MEM | 一次真实 encoder batch、原 head、同 owner 跨进程 READ/信用 | 实际共享、恢复、duplicate 零新调用；源/epoch/容量失效按原合同拒绝 |
| D3 一个未来 PRED + 原 CTRL | 单 horizon/小状态预测、原 h≤2 控制、固定有限任务 | 目标可用性正确、同 belief、完整动作表/预算、实际后果；预测指标不替代控制收益 |
| D4 连续延迟信用闭环 | PERC→MEM/PRED→CTRL→ACT→outcome→LEARN | 多 macro-step readset、依赖退休、实际采用后 next-use；独立任务总成本/效用 |
| D5 固定表示的完整两代受控学习 | 修正 BVLS producer/consumer 字段与 live 成本接线后另冻协议，可与 D2–D4 并行 | 原固定表示/25 参数域的 56 单元、112 代全部终态；满足原释放条件才唯一 E；未闭合即 INCOMPLETE |
| D6 profile 与有限结构演化 | 时间常数、rank、稀疏度、回放/扇出；复用 CJ05 安装 | 通用体/固定七职责/连续 profile/受限 split-merge 四臂，按未来收益与全生命周期成本选择 |
| D7 改进器后代能力 | 系统自身产生并采用改进器规则/结构的新版本 | 冻结 I₀、标准再训练、强 archive 搜索与 I_g 的未来配对比较；人工补丁单列 |

D5 的原固定表示、25 参数受控研究只依赖 BVLS 接口与完整 live 成本修复，不需要等待新的七谱系 PERC/PRED/ACT 实现；它应作为独立路线并行推进。新的跨谱系任务评价则依赖 D4，二者不混用同一科学分母。

新增纯数值 HIA 核须交付实际 `.hepta` 源码、固定 B3 构建所得 object/ELF、ABI/范围说明及真实消费者。上述 Python 脚本是候选生成器、参照或资格入口，Rust 沿现有 owner/Reader 宿主接线；仅提交脚本不算完成 HIA 内核。该计划的核级 HIA 开发与“整个 framework 已全量 HIA 重写”分别验收，当前不作后者声明。

D2/D3 的静态实现可并行；执行和科学采用按依赖门串联。各片先冻结源码/实际 binary/输入域/单次预算，再执行足够覆盖风险的受影响完整门；新增目标作为门内成员，不重复子集凑计数。平台资格单列，Linux 不替代 Windows；fmt 后作范围/语义映射，不把未重测 final 字节冒称原 tested 字节。

共同接口稳定前，不加更多角色 wrapper、任意异步调度、通用迁移或大规模结构搜索。CJ05 安装能力可复用，但 selection/final fence 前不退役 parent；10→5+5 功能资格不是最优分化数量。

## 11. 同信息、同全预算与未来评价

每个假设事先固定 task/seed/episode、可用时间、允许工具、训练/校准/选择/未来评价划分、主要效应、失败处理和停止规则。反馈给候选的评分不再是独立终评。完整 episode/环境 seed/meta-run 是比较单位；时间步、调用帧、同一改进器的多个后代不是独立样本。[R1][R2]

共同上限至少包括参数、持久/暂态 bytes、留存日志、通信/读取、模型/工具调用、wall、CPU、峰值进程树内存；共享 encoder 和一次准备的分摊事先固定。报告实际用量，不为凑预算添加无用调用；成本未知保留区间/INCOMPLETE。硬期限、合作式检查、实际返回和最终落盘尾部各自说明。

用质量—全成本前沿与预定 NDU 权重解释结果，不把事后选权重称预注册。冻结 baseline、强数据驱动 baseline 与消融享有相同信息和合法动作；开发 D/未来 E 分开，失败/取消/未决进入原分母或预定缺失规则。

软件分化受职责、时域和资源制约。生物发育中类型逐步细化可启发连续 profile，该发育结论不是细胞类别组成连续分类空间的证明，也不推出软件必须七类。组织四臂分别记录职责数、逻辑实例数、可训练参数化数、实际进程数；7–128、最多 1,024 等既有边界属于各自合同，不是最优数量定理。

固定改进器 I 训练更好的 M 是自动学习。递归增强还需真实 `I_g→I_(g+1)` 来源、采用与未来改进能力：给各改进器相同 M_b、合法信息与预算 B，比较 `G(I,M_b,B)=Q(M′)−Q(M_b)`，再比较 I_g 与冻结 I₀、同累计资源标准再训练、强 archive 搜索。外部 GPT 写出/挑选的补丁登记为外部工程；本轮修复、数学审查、核资格或一次局部损失下降均不构成自主 RSI。

## 12. 精确来源与核对方式

本计划的来源核对与撰写未运行 Cargo、native 或 formal/model；计划随研究分支发布。各已完成执行门仍分别绑定其原作业，发布文档不新增执行资格。没有读取未解封 E，没有重新获取、重建或发布撤回的私有原件。下列代码/方法入口不把不同历史 head 的资格拼成一次新全系统资格。

两份主报告固定于 `70575e6573defc4f82fc9edc6253e3d6a53ff142`，Git blob 分别 `ae2d833144211bb2b964b28fe14ec45d888e54b3`、`8fde14c37d79b60ec6c2655dd451d80039579c8c`。C1–C13 为本轮针对已发布产品 `541a00a2fb357221db9dd912db5ff73a8b792beb` 精确核对的实现入口；C5 目录仅作已审 MEM 源码索引，不声明整个目录逐行审阅。C14 使用本轮已逐文件审阅、随后发布的 Core A `102190b01115d828a8b075a479f8a5fe4fd77313`，不将旧 541a 源归为新增 core。

[R1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/70575e6573defc4f82fc9edc6253e3d6a53ff142/research/cell_system_audit_20261223/AUDIT_ZH.md
[R2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/70575e6573defc4f82fc9edc6253e3d6a53ff142/research/cell_system_audit_20261223/CELL_SYSTEM_STATUS_AND_PLAN_ZH.md
[C1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/541a00a2fb357221db9dd912db5ff73a8b792beb/codex-rs/hepta-agentd/src/cell_parameter_reader.rs
[C2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/541a00a2fb357221db9dd912db5ff73a8b792beb/codex-rs/hepta-infer-worker-host/src/sequence_parameter_reader_v1.rs
[C3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/541a00a2fb357221db9dd912db5ff73a8b792beb/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs
[C4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/541a00a2fb357221db9dd912db5ff73a8b792beb/codex-rs/hepta-neuron/src/shared_encoder.rs
[C5]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/541a00a2fb357221db9dd912db5ff73a8b792beb/codex-rs/hepta-neuron/src
[C6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/541a00a2fb357221db9dd912db5ff73a8b792beb/codex-rs/hepta-neuron/src/continuous_time.rs
[C7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/541a00a2fb357221db9dd912db5ff73a8b792beb/codex-rs/hepta-bellman-operator/src/joint_world_model.rs
[C8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/541a00a2fb357221db9dd912db5ff73a8b792beb/codex-rs/hepta-neuron/src/memory_model.rs
[C9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/541a00a2fb357221db9dd912db5ff73a8b792beb/scripts/hepta_cells/hia_mem_horizon_bridge.py
[C10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/541a00a2fb357221db9dd912db5ff73a8b792beb/codex-rs/hepta-bellman-operator/src/joint_action_table.rs
[C11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/541a00a2fb357221db9dd912db5ff73a8b792beb/codex-rs/hepta-neuron/src/cell_journal_transition.rs
[C12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/541a00a2fb357221db9dd912db5ff73a8b792beb/codex-rs/hepta-learning-artifacts/src/learning_iteration.rs
[C13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/541a00a2fb357221db9dd912db5ff73a8b792beb/codex-rs/hepta-agentd/src/operations_host.rs
[C14]: https://github.com/TrillionniumFoundation/hepta-private-ci/commit/102190b01115d828a8b075a479f8a5fe4fd77313
