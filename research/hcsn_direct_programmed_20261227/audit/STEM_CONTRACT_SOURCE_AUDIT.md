# Hepta HCSN 干细胞接口与 Parameter Field Theory 审计

日期：2026-12-27；本分工为读取代码与研究记录的语义审计，不将历史实验视为本轮重跑。

## 1. 固定版本与审计边界

- hepta-private-ci main：`beab161a409ec0c621d016065c632a7af905cae3`，由当前 branches/main 接口取得。以下简称 M。
- 已有 HCSN stem 研究分支 `research/hcsn-rsi-stem-20261227-49878`：`143a05e75e0c2bc3bb2b7d23196316dff5968eb0`。以下简称 S。root 发现此分支后，本分工补读实际 model/config/runtime/full-latent/bundle 代码及总报告。
- PFT 求解研究分支 `research/pft-dual-risk-20261221-95e8`：`9c6a95edc220021af828db888ba555263b9cc29f`，head日期2026-12-23；该分支 `research/pft_boundary_solver_20261214` 子树5401项。本分工精读README、总报告、端点反演推导与随机端点边界，未逐行审计全部5401项。
- hepta-papers `journal/jmlr`：`da4625531ec6f317aaf05e4e8b8f50040b47a3b4`；已读 `papers/LLM_theory/source/{README.md,main.tex,appendix/08_field_estimation_geometry.tex}`。该source是当前JMLR路线，不应仅引用早期ICLR快照。
- 所有在线读取源另存于本任务 `stem_sources/` 临时目录，供root核对。未修改任何仓库已有文件。

## 2. 核心结论

Hepta 的干细胞首先是一个有版本、共享参数、私有状态、可分化读出与独立采用机制的 DecisionCell 计算契约；它不要求先做自回归语言模型。既有 HCSN 输入条件化 Erlang/phase-type renewal 是适合继续实现这个契约的候选。当前证据不支持任何架构已被证明全局最优，也不支持现存三档模型已具备全部角色的 foundation 能力。

直接填写权重可以可靠地实现**已声明的算子、有限状态模型和明确事实映射**。要把这些可执行知识提升为开放语言、多模态、跨任务智能，还需要输入语义表示、支持域外任务与独立结果。PFT 为在约束下选择参数提供可解的子问题，不会让单条输入输出自动确定一亿到十亿个参数。

## 3. 主线真实API及容量

以下链接都固定 M。

| 代码接口 | 当前真实数据和限制 | 对新干细胞的意义 |
|---|---|---|
| [CellDefinitionV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-neuron/src/cell_types.rs) | cell_id、bundle/state_schema digest、NeuronRuntimeConfigV1、**SparseConfig**、完整候选、输入/队列/驻留预算 | 新角色标签不能自动更换kernel；不要静默重解释旧SparseCheckpoint |
| 同文件 CellInputEncoderV1 | `encode(&CellEncodingRequestV1) -> CellEncodedInputV1`；携scope/frontier/encoder/observation/checkpoint，返回encoder、Q24 features、consumed/truncated bytes | 必须明确真实编码器与信息丢失；一个随机投影不能自称语义编码器 |
| 同文件 CellRepresentationV1 | drive_q24与prediction_q24等长，各1..256，每个坐标Q24在[-8,8] | 较大latent须走显式共享端口或有训练来源的投影，不截断冒充兼容 |
| [NeuronModelPort](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-neuron/src/runtime_types.rs) | `execute(&mut self, &NeuronModelRequestV1) -> NeuronModelOutputV1`；request绑定config/generation/model/encoder/head/weights/input digest、Q24 features、expected width；output含两通道和真实runtime receipt | 是接入实际HCSN后端的现存seam，不能用caller自报digest代替真实调用结果 |
| 同文件 NeuronRuntimeConfigV1 | legacy input维数最多512；modulator最多8 | shared端口的4096上限不会自动扩大legacy接口 |
| [SharedEncoderDriver/OwnerV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-neuron/src/shared_encoder.rs) | 输入与输出最多4096 Q24；最多4096 cells；一份Arc共享features | 同一scope、输入、代际可共享一次forward；不同principal/run不可共享私有state |
| [CellHeadV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-neuron/src/cell_head.rs) | input<=4096、action<=16、参数<=262144；行动分数、value、uncertainty有明确输出次序和边界 | typed角色头可分开建立；不能把任意标量当校准confidence |
| [MultimodalStemProjectionV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-neuron/src/multimodal_stem.rs) | 最多32模态，单模态输入4096/输出1024，总features4096、projector参数262144；Q24值与missing mask | 已有投影与缺失合同，不等于原始图像/音频/视频语义前端已训练 |
| [compile_affine_weight_edit_v1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-neuron/src/weight_edit.rs) | feature<=256、outputs<=16、constraints<=512；二次重正交QR、残差/信任域门、绑定checkpoint/encoder/state/decoder/objective | 可复用的直接有限特征编辑基线；不是1B任意非线性模型编译器 |

`CellOwnerSnapshotV1` 绑定scope、definition、source_frontier、writer_epoch、revision和checkpoint；`CellInferenceAdmissionV1` 保留完整预调用意图；queue age缺测为None，不能用零代替。原操作恢复应使用已提交回执，不用新权重重算旧动作。

## 4. 七职责族与十一角色

[主线NEURAL_BIOMIMICRY_SPEC](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/docs/learning/NEURAL_BIOMIMICRY_SPEC.md) 的最新检查点和 [cell_role.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-types/src/cell_role.rs) 对应如下。

| Family | CellRoleV1与tag | 需要的数据/能力 | 直接知识构造可先做的有限部分 |
|---|---|---|---|
| PERC | Representation=0 | 带source/模态/缺失/时间/单位的编码 | 明确单位换算、结构化schema、解析特征；原始语义理解需另验 |
| MEM | MemoryRead=1 | 有来源的寻址、修订、撤销、延迟回放 | 精确key/value、版本/时间过滤、有限状态摘要；不能以短状态取代长期事实 |
| PRED | Predictor=2 | 动作条件的未来观测和事件分布 | 已知生成元/转移/发射模型、hazard与first-hit/survival |
| CTRL | Value=3、Decision=4、Planner=6、Router=7 | typed value与policy、合法动作、真实成本、deadline | 可信有限模型的Bellman/Q/NDU线性特例、明确合法mask和确定性tie-break |
| VERIFY | Evaluator=5 | 可训练critic与独立终局评估分离 | 数值不变量、规范范围检查、有限拒绝规则；模型自己给高分不构成独立验证 |
| ACT | ActionProposal=8 | 建议经现有dispatch/intent/readback执行 | 从typed候选生成建议；无自授effect authority |
| LEARN | Plasticity=9 | 真实outcome→credit→candidate→evaluation→adoption/next-use | 解析/约束权重编译、版本化patch、回滚；固定编译器不等于学会改进自身 |
| 横切通信 | Communication=10 | schema/预算/epoch一致的消息 | 类型化消息变换与显式成本 |

`CellCapabilityProfileV1` 含 observation/output/state/input-port/output-port/termination-port/objective/resource/evaluation digests、owner_module、persistence、update_mode、fallback；authority必须DENY_ALL。它是描述层，不是部署命令。

当前主线[BLOCKERS.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/research/cell_system_review_20261227/BLOCKERS.json) 仍明确记录：真实canonical provider、普通请求learning producer、七族/十一角色/kernel绑定、full HIA、独立未来任务、有效circuit、optimal stem/population与improver RSI未闭合；新研究候选的一些Rust标准gate仍待执行或失败。不要将文档 `closed` 等同于实现完成。

## 5. 已有三档stem的实际内容

源：[S总报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/HCSN_Stem_Architecture_Audit_20261227_ZH.md)、[model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/model.py)、[config.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/config.py)。

已有配置24×1024、30×2048、38×2560；旧8维输入与4/4/1读出下为100,780,041、503,599,113、996,582,409参数。每层drive/time/gate/out四个d×d矩阵、无参数RMS、1/sqrt(L)残差。参数全参与前向，但实际端到端能力不能由规模推断。

核心是同层输入条件化rates，移除了旧boundary对同层rate的即时反馈，使两状态 `(b,ready)` 的冻结区间映射成为三角仿射并可结合扫描。它不是一般Brownian QVI，也不是逐个硬脉冲。内部dt由sigmoid给定，未自动识别为物理秒。默认单单元同输入的收缩上界意味着早期状态会衰减；这支持显式长期MemoryRead。

总报告保留了关键反例：首轮三档预测均输persistence、Value均输train-mean；1B未编辑初值的测试Value也优于编辑后。后续增量头和worker角色改善须分别评价，不能据物化和accepted edits宣称foundation成功。当前100M/500M物理共享bundle通过数值资格；1B角色/对照与共享完整链仍未齐。

[SharedLatentSession](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/shared_latent_runtime.py) 真实输出完整latent，支持raw_hidden_v1或显式tanh_unit_v1；原4/4/1 heads保持原语义，action/uncertainty/confidence未提供。完整维数导出不自动得到新role能力。`CheckpointRuntime` 要求至少一次accepted edit，且有真实初末变化证据；新零训练直接编程制品应使用新的 `construction_kind` 与loader合同，不能伪造历史accepted edit以借用旧加载器。

## 6. PFT可用的建设性数学

源：[端点反演推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/continuation_20261217/INVERSE_FIELD_DERIVATION.zh-CN.md)。下列是该文明确区分的标准逆问题/二次子问题，不应重新标为本轮全新定理。

### 6.1 参数态与语义端点不同

输入s可经encoder产生推理初态h0，但PFT训练状态是X=(参数、优化器记忆、闭合上下文)。答案a定义输出约束或终端成本，不是最终参数XT。给定系数和完整终端函数的FBSDE适应解唯一性，不意味着给定一条答案能辨识全部系数和权重。

若Y=u(t,X)，则Z=Σᵀ∇u；Σᵀ有核时Z不能确定全部梯度，Σ=0时Z总为0。utility、参数、costate、噪声系数不可混用。

### 6.2 直接条件读出

固定特征H、目标T、prior W0、样本数n下：

`min_W ||WH-T||_F²/(2n) + λ||W-W0||_F²/2`，λ>0，满足

`W*(HHᵀ+nλI)=THᵀ+nλW0`。

应求解线性方程，不显式逆矩阵。bias是否正则化、sum/mean归一化、单位和样本权重必须固定。若H随body改变，该式仅为条件子问题。

### 6.3 硬保护与可达性

K是需保持的旧特征；N列张成ker(Kᵀ)，令ΔW=A Nᵀ、Z=NᵀH、R=T-W0H，则ΔWK=0。无正则精确目标可达当且仅当 `R=R Z†Z`。旧锚点占满特征空间时N为空，非零修改不可行。不能通过悄悄删掉不利旧锚点宣称保持能力；应新建typed head、增加已验证特征或做显式分化。

### 6.4 多Cell共同残差

各Cell变量a_c、端点Jacobian J_c，问题

`min 1/2 ||Σ J_c a_c-r||² + 1/2 Σ λ_c||a_c||²`

可用共同对偶 `u=(I+Σ λ_c^-1 J_cJ_cᵀ)^-1 r`、`a_c=λ_c^-1 J_cᵀu`。各Cell独立把完整r都补上会重复补偿。若使用JVP/VJP/局部导数，这些仍有成本；用户要求纯知识填写时应选**解析已知J和算子系数**，不要把GPU上的导数拟合改名为直接填写。

### 6.5 分片与部署

主线 [pft_boundary_candidate.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs) 的绑定含graph、variable/residual metrics、layout、batch measure、base/dataset/boundary/code/runtime/generation与预算；要求Converged、全部owner/参数覆盖及线性/完整前向证据。它验证内容身份，不验证数学真值，宿主必须另验实际原始/对偶条件与非线性前向。

[pft_parameter_shards.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs) 有64MiB shard上限，可作为大权重存储方向。`ParameterProposalV2` 至多4096标量修改，不能用它伪装提交整个0.1B–1B。真实编译知识来源若非DatasetDerived，不应借用PFT现存DatasetDerived手工改来源字段；需现有适用artifact路径或新增版本化构造合同。

## 7. 本轮可直接实施的CPU知识权重编译方案

下面是设计建议，不是已存在或已测试的实现。建议新增独立 `tools/hcsn/direct_weight_stem_20261227/`，复用已有纯解析renewal方程，保留旧训练分支作同成本基线。该新profile声明 `construction_kind='analytic_knowledge_compilation'`、`gpu_training=false`、`optimizer_steps=0`，每个参数块列出真正语义来源。

### 7.1 最小接口

- `compile(spec: StemProgramSpec) -> WeightBundle`：CPU确定性构造；输出实际tensor与完整参数清单，不调用autograd/optimizer，不读评价标签。
- `step(bundle, state, event) -> StemReadout`：按scope和generation维护状态，输出typed ports与支持状态；不支持输入明确reject/abstain。
- `compile_patch(parent, constraints, protected_anchors) -> Candidate`：只在声明可写块内做解析/线性可达性求解；返回完整新artifact、实际参数变化和保护残差。
- `evaluate(candidate, frozen_tasks, independent_reference) -> Evidence`：评价可在CPU/GPU；构造、调试集、冻结评价集明确分开。

### 7.2 可以真正填写的知识模块

| 算子 | 填写的参数 | 输入支持域与输出 |
|---|---|---|
| 物理时间记忆 | 正时间常数τ_j、输入路由和读出系数 | 零阶保持使用上一事件输入；`m'=exp(-dt/τ)m+(1-exp(-dt/τ))x_prev`；事件脉冲需另profile |
| 已知有限状态Belief | 行随机转移T、非负发射E、初始prior | 明确有限状态/观测；Bayes分母为0须拒绝，不补造后验 |
| first-hit/survival | 明确hazard/瞬态生成元与吸收侧路由 | 左/右首达+survival同一单位归一；ever-hit不能误用互补假设 |
| continuation/Q | 已知有限时域转移、奖励/成本、终值和合法mask | 用有限Bellman后向解析填写；无支持状态不给无限外推值 |
| NDU线性特例 | 明确折扣/instant/terminal系数和真实单位 | 仅该声明递归aggregator；不称完整随机FBSDE |
| 类型化知识槽 | 显式key ID/关系/数值value、source/revision/expiry | 精确查表和可撤销版本；不把字符串哈希当语言语义 |
| router/critic有限头 | 由任务合同给出的规则系数、阈值、支持域 | 只产建议/拒绝，独立验收owner与effect权限保持在系统层 |

这些模块是可复用算子基座的种子能力。它们可成为PERC/MEM/PRED/CTRL/VERIFY/LEARN的数值工具，但开放语义ACT能力仍需真实任务前端与证据。

### 7.3 参数规模诚实计数

同时报告：存储标量数、共享后独立标量数、解析构造的非零/有效块、实际执行块、参数净变化、支持任务数。若大矩阵只是重复块、恒等映射、零输出或不参与预测的填充，不能把总字节数称为0.1B/0.5B/1B已训练知识能力。实际有用的程序化基座可以很小；扩大容量是否有收益由任务对照决定。

### 7.4 最小科学验收

1. 对每个解析算子，使用独立实现生成留出数值测试，覆盖极小/极大dt、近重根、概率边界、missing/unsupported输入、reset和长序列。
2. 连续编辑保留旧锚点；重复特征冲突目标和满秩保护必须拒绝；撤销采用新generation而非删掉坏评价。
3. 对记忆任务比较精确记忆、无记忆、固定多尺度bank与HCSN；对有限控制比较已知最优oracle、固定policy和同预算小模型。
4. 同一新任务在三个尺度记录质量、latency/RSS/GPU峰值与实际活跃参数；不能只验证前向shape。
5. 部署接口单独验收：真实工件加载→NeuronModelPort或SharedEncoderDriver→owner checkpoint/journal→cold replay→下一generation→rollback。
6. 只有独立跨任务/跨角色收益后，才讨论foundation能力；只有模型×改进器2×2未来比较后，才讨论改进器RSI。

## 8. 与用户当前约束的相容性

用户明确要求CPU直接填写，不以GPU训练。已有S分支的local finite differences、MSE/CE导数与ridge候选虽然不调用autograd，仍是数据驱动数值优化；它是历史基线，不应当成本轮纯知识手工构造的完成证明。新profile可以直接写入解析知识并实测，但不能从ChatGPT的自然语言知识直接导出其私有隐藏模型权重，也不能把没有语义训练的初值声称为通用语言模型。

当前最强可执行决策是：以**输入条件化连续renewal状态 + 明确物理时间 + 有来源精确MemoryRead + typed可编辑算子/知识头 + 既有owner生命周期**做新干细胞候选，按上述已知算子先建立可证明的能力，然后用真实跨角色任务检验规模与共享主体是否值得扩展。

