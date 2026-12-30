# 原仓研究、实现与主入口架构审计

## 结论和边界

审计固定在 commit `82655405824dbd8bd56d55fd86ae0d11ae35d849`、tree `7c7164e1abd9026ae4707f45df802ca4666fb9a3`。本报告是 SOURCE_ONLY：确认源码、类型、调用和配置关系，没有启动服务、导入候选、运行模型／原生核／数值实验、读取权重或媒体，没有 fetch、build、test 或修改 Git。历史文档的结果声明单列为原作者陈述，不冒充本次复验。

原仓具有真实的状态 owner、受控推理端口、只读 NDU 决策、有限算子和训练工件发布链；但原目标仍未成为默认入口可运行的、共享语义的四模态 foundation 主干。关键距离是不同 HCSN 模型类别与状态合同的兼容、自然 encoder/decoder 和七类 cell 的组合、真实联合收益识别，以及研究控制器与产品 owner 的接合。

本次还定位一项确定的源码组合矛盾：direct-stem 构建器及 consumer 仍要求旧上游摘要，而同提交的上游模型已经更新。其默认构建／加载会先被自身检查拒绝。这是静态演绎，不是伪造的一次执行失败。历史冻结源和结果不因此改判。

| 范围 | 实际覆盖 | 限制 |
| --- | ---: | --- |
| 完整 Git tree | 30,311 路径，27,342 个唯一对象 | 元数据不是逐文件语义审查 |
| 本地对象 | 27,218 可用、124 缺失 | 未补取模型、媒体、权重 |
| GitHub 定点补读 | 3 份源码／合同，固定同 commit 并核 Git blob | 没有 Git fetch，本地仍缺 124 对象 |
| 机械源码扫描 | 1,996 份 hepta-* Rust / tools/hcsn Python，27,030,029 B | 字节读取与 grep 不计作人工全文 |
| 人工全文 | 55 文件 | 不等于全仓所有实现无误 |
| 人工完整相关区段 | 另 6 文件；合计人工 14,920 行 | 区段之外未审 |

tree 中 codex-rs 10,502 路径、research 15,766、tools 1,665、experiments 696、qualification 683、docs 244；含 7,057 Rust、4,102 Python、2,543 Markdown、9,716 JSON、32 .hia 和 1 .hiaasm。源码快照和历史证据占相当部分，不能把路径数当作独立模型数。精确元数据见 HEAD_AND_TREE_SUMMARY_V1.json；逐份人工范围、GitOID、SHA256 和路径见 MANUAL_SOURCE_REVIEW_LEDGER_V1.json。

## 1. 真实主入口与调用关系

| 路线 | 已确认接线 | 能力边界 |
| --- | --- | --- |
| CLI / daemon | hepta.rs include 共享 main_impl；Agentd main → AgentdConfig → runtime::run → run_app_server | 没有由 CLI 自动构造四模态 HCSN foundation |
| 模型／会话执行 | run_app_server → Codex App Server 的 run_main_with_transport_options | 原主执行脊梁仍是 App Server |
| 产品只读 NDU | state_control::CognitiveContext → cognitive_context → cognitive_context_core → plan_observed_context → evaluate_prepared_plan_with_ndu | 是真实 caller，但当前候选是验证上下文 read/abstain，效用为记录数、资源为编码字节 |
| 显式学习 owner | with_shared_terminal_runtime → SharedTerminalRuntimeOwnerV1 → Train/TrainBound/Publish/Load/Predict | 真实代码；默认 shared_terminal_bootstrap=None，必须绑定相同 intuition learning sink |
| Neuron 包装 | AgentdNeuronOwner::tick → InferenceControlModelPort → tick_with_inference_control | 真实受控端口，不等于 main 默认安装 |
| 研究 portfolio | ResearchJointPortfolioV1 → frozen joint world model / fixed-eta entropic table → MP1 SessionV1 | 文件明确不装入普通 Agentd dispatch；导出类型不等于启用 |

依据：[main][S01]、[runtime][S02]、[config][S03]、[App Server][S04]、[控制入口][S05]、[真实 NDU 调用][S06]、[上下文规划][S07]、[evaluator 适配][S08]、[研究 portfolio][S09]、[学习 owner][S10]。

SEMANTIC_REFERENCE_QUERIES_V1 和 CALLCHAIN_DISCOVERY_V2 另存机械交叉引用。对已提取的 hepta-* Rust，若干 owner、encoder 与 bootstrap 命中仅为定义／导出／测试，本轮研究 Python 包名未命中。负证据限定在该扫描范围，不能推广成所有动态外部 host 都不存在。

## 2. Hepta neuron 与七类 cell

cell_role.rs 实现七 family 和角色绑定，并核对 cell/scope/generation/body/schema/evaluator/profile。CellRoleKernel<K> 委托已有 K；sealed CellKernelV1 与 MixedCellDefinitionV1 当前提供 Sparse、TemporalV1、TemporalV2 三种具体核。七个 family 名称不等于七个已共同训练的语义模块。[角色][S11] [核][S12] [混合核][S13]

| Family | 主角色 | 不能由名称自动获得的能力 |
| --- | --- | --- |
| Perception | Representation | 原始文字／声画 tokenizer |
| Memory | MemoryRead | 有用长期记忆 |
| Prediction | Predictor | 校准的未来条件律 |
| Control | Value/Decision/Planner/Router | 全局最优或执行权限 |
| Action | ActionProposal | 真实外部动作已发生 |
| Verification | Evaluator | 独立且不可改写的评分 |
| Learning | Plasticity | 可任意修改选中生产参数 |

Communication 可属于各 family，但仍须绑定实际 family。metric join 连接已提交 owner receipt 与独立 observation，不在这里证明七项任务能力。

NeuronRuntime 是真实的 SparseJournal／witness／pending／generation owner，含恢复、rollover 与模型 tuple 检查。非测试 tick 拒绝任意模型 callback；合法路径为 inference-control adapter 或内建 reference memory。它不是同一个 PyTorch HCSNStem，也不自动获得其缓存格式。[NeuronRuntime][S14]

## 3. 必须分别识别的 HCSN 实现

| 路线 | 实际对象 | 已实现与边界 |
| --- | --- | --- |
| unified_cell_r12 | 内容状态、有限生成元、恢复和读取决策 | README 记录矩阵指数训练与 Rust 传播；同时明确未证明强普通核之上的净增益、未过保守成本准入、未改生产 NeuronRuntime。本次未复算历史结果 |
| foundation_20261227 | 四数值输入、七 family、14 通道解析参数场 | 有格点／插值与 x/v/b 参考；无标签／梯度／优化器训练，源码明确语言视觉音频泛化未建立、production cell owner 未接 |
| direct_stem/upstream | 可训练 renewal stem，projection、drive/time/gate/out、每层 b/ready | 已有 state 与 flow_from_preact(initial_state)，顺序／并行 scan；规模 preset 不代表预训练结果 |
| direct_stem/program | DCT 解析赋值与七个 4 维 probe head | 实际参数形状可物化，但 head 明确是坐标探针，不是语义能力；当前 pin 矛盾见下一节 |
| joint_feedback_r2 | 两 cell、四联合状态 CTMC | 矩阵指数／Fréchet 导数，不是 stem 的同一缓存 API |
| theta_clock_r2 | 单时刻 inverse-half-clock law | 文件明确不能作为可重启 Markov transition 迭代 |
| Agentd HcsnPenPhase | 8×2 u8 点、24 cell、10 logits | 真实 load/predict 与工件重验证；是专用数字分类，不是四模态生成 |

依据：[R12][S15]、[foundation model][S16]、[解析 program][S17]、[renewal][S18]、[direct program][S19]、[joint feedback][S20]、[theta clock][S21]、[Pen model][S22]。b/ready、x/v/b、有限联合状态的相似名称不能替代动态模型与状态映射证明。
## 4. Encoder、decoder 与 forward state

SharedEncoderDriver 是 host trait，一次 encode 后以 Arc 共享已钉特征；multimodal_stem.rs 是有限 Q24 仿射投影、缺失 mask 与数值特征合并，不实现自然语言 tokenizer 或原始音视频 decoder。FrozenQ24ProjectionStemV4 实际做 CPU 矩阵投影并记录 forward/MAC，但源码也明确它不是预训练 Transformer、来源认证或批准的推理 driver。[共享 encoder][S23] [数值多模态 stem][S24] [实际 Q24 stem][S25]

表示层的缺失填零加 mask，不能变成效用层对 missing required modality 给零分。generation_rollout 要求至少两个请求模态，非 abstain 的产出 mask 不等于请求 mask 即 hard violation；MP1 EMITTED 固定提交四个输出摘要。它们与实际 one-shot image/speech、text AR、四步 video 的合法推进集合并不自动相同。[rollout][S26] [MP1][S27]

原 local-session 保存 b/ready、事件游标、model/encoder/preprocess/numerical profile，并提供 create-only 原子文件；它明确没有 owner/fencing authority。单个快照 SHA 不能防旧余额恢复或跨进程重复消费。后来研究侧的 JointOwner 是独立控制层补充，不能倒写成原 session 已实现。[状态合同][S28]

上游可微初态入口已存在，值得复用。wrapper 是否真正使用它、E_t 与持续 C 如何参与、终端初态梯度是否可辨、decoder 是否只读合法状态，须按实际图验证。字段 state 存在或零 head 内容恒等性，不等于 encoder→初态的任务效果及收费 NDU 都闭合。

## 5. 确定的同提交 pin 矛盾

原 program.py 的 UPSTREAM.normalized_sha256.model.py 与 HIA comparison 的 MODEL_SHA 都为 `ae37b71c544e7159ed83d7cf728e53e60badd4c351184ad3b82fc3fbbe52cb26`；同提交 upstream/model.py 实际 SHA256 为 `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`。

| 调用路径 | 静态结果 |
| --- | --- |
| DirectProgram.__init__ → check_upstream_source | 在构造前拒绝同目录的新 model |
| consumer.load_direct_stem → check_upstream_source | 在导入 Torch 前拒绝 |
| hia_renewal.compare_upstream → MODEL_SHA | 可选 --source-root 比较拒绝；不代表 standalone affine native 核不可用 |

STATIC_PIN_MISMATCH_V1.json 保存四文件完整 GitOID/SHA256、字面量位置和调用关系。本审计没有运行这些路径来制造失败。应做显式版本兼容修订和新资格，保留旧 manifest、旧源及回执；不得删除或放宽 hash 检查，也不能仅重写历史摘要。已另行冻结新版 loader 的自然实验不受此原工具组合矛盾的重新判定。[program][S19] [consumer][S29] [native comparison][S30]

## 6. NDU 的实现与假设

hepta-ndu 有真实的 feasibility、Pareto、aggregation、recursive utility 和 moment/covariance 接口；产品 context caller 已连接有限部分。NDU_FBSDE_SPEC 明确 documentation closed 不表示 implementation closed，symbol inventory 也不是 consumer。[NDU crate][S31] [规范][S32]

hepta-bellman-operator 已导出 moment scalar/enclosure、finite DAG、stationary、stochastic finite、progress-tail 与 cold-table 路线，共享 WorkControl。它们是声明域内的有限数值算子。旧 train 仍是 build_targets 的兼容别名，仅由给定 continuation 构造 target；真正 tabular fitting、dataset admission 和加载预测为另列 API。库入口不自行激活线上策略或写生产状态。[算子][S33]

ResearchJointPortfolio 使用 fixed-eta joint entropic target，新 moment-NDU 是另一 profile。两者不能因同名而交换风险、时间或费用单位。generation_rollout 是已完成 rollout 的离线 evidence adapter，本身不执行模型、不求动态策略、不认证观察。

Merton 类比可以落实为预算约束、可行输出动作、状态与递归 utility；生成任务必须使用自己的收益和合法推进，并保留同一样本上的联合依赖。四份独立任务相加、输出 lottery、同时输出 portfolio、完整 X 条件律与粗 cell 经验律不是同一对象。原主程序没有在已审路径中提供普适等价转换。

## 7. 训练、WSP 与模型代际

SharedTerminalRuntimeOwner 真实接收 Decision/Outcome、Freeze、Train/TrainBound、Publish、Load、Predict。TrainBound 绑定原 generator 的来源关系；publication 核 payload、dataset、objective、generation、profile 和 current registry，读取时继续重验证。这不是空壳，但已审对象是有限 terminal/tabular 模型与专用 Pen consumer，不是自动训练四模态 foundation。[训练来源][S34] [发布重载][S35] [runtime owner][S10]

WSP planner_weight 是两个候选的只读比较，缺 context/pricing/costs 返回 Unpriced；它严格核真实单位、归一化和 owner 覆盖，并未建立 all-state noninferiority 或 global weight-space optimum。比较也不赋予 mutation、activation 或 rollback 权限。[WSP 比较][S36] [目标注册][S37]

近期 WSP 合同明确，已安装 native guarded linear patch 质量门仍只支持单 tensor 线性图，没有外部完整模型 logits/metrics/evaluation receipt 的原生入口。编辑／字节恢复、模型质量、完整策略收益与不确定执行恢复是分开的证据层；此处引用原合同的接口边界，不复验其历史实验数字。[近期合同][S38] [原生分工][S39]

本轮真实 NDU 更新或固定样本梯度若接回产品，仍须转成新的 Dataset/Artifact/Selection/Generation 组合，并经过实际 owner。旧请求应继续绑定旧权重与旧 state；改变 SHA 标签不会使旧缓存自动成为新参数的执行。

## 8. HIA 的实际用途

HIA 适用于可冻结、定界、输入输出可核验的算术与编辑核：原源有 Q24 lerp、phase、renewal affine、scalar limb、checkpoint word patch。renewal FFI 只把两状态仿射 transition 交给 ELF，projection、channels、指数及系数准备仍在 host。field/phase 也各自声明精度与模型范围。[field][S40] [phase][S41] [renewal][S30]

scalar limb README 区分 mac32 原生阶段与尚未闭合的 151-element buffer 整核、carry/符号/舍入组合，明确没有由此证明完整 HCSN/NDU 动态或端到端提速。32 个 .hia 文件不代表全模型已 HIA 化。本审计未读取 ELF、加载动态库或重做原生证明。[aggregate 边界][S42]

HIA 不提供自然语义、状态充分性、条件 law 校准或 decoder 质量。实际迁入应逐段绑定真实输入→有界核→返回值→owner/输出，并记录预处理、原生调用、求解、失败和恢复成本。局部 proof 不能扩大成全链能力。
## 9. 本轮 94 源条件 selector 接续关系

这里只绑定已独审候选身份，不重复新 17 个 Python，也不判定之后的实际运行状态。V2 SOURCE_FREEZE_V2 为 `0e74cbe13d65658fe2ba3c76950001d0a9fedf780759218fdfa6327f56303077`，总源与依赖 94 项；V1 和深快照修订独审保留。

| 原主线 | 研究侧具体接合 | 仍未接合 |
| --- | --- | --- |
| 多模态 feature/state | 真实 image/video decoder、同 capture past 输入、typed state、真实费用 | 原 SharedEncoderDriver、CellKernel 与七 family 的统一 owner |
| 有限 NDU 控制 | paid setup、冻结经验 law、合法 plan、原生求值；输出 seal 后评分 | 普通 Agentd/ObjectiveRuntime 对该生成模型族的安装 |
| 持久状态与 provenance | 独立 Python JointOwner/JointForward，pending、共同提交、epoch 恢复、真实 output | 原 NeuronRuntime witness/journal 和生产 artifact 世代的等价桥 |
| 学习／联合效用 | train bank、past feature cell、paired video return vector、声明 image 点预测 | text/audio 对应、完整 X 条件律独立标定、七 cell 共训和全任务净收益 |

这是补原目标缺口的真实候选工作，不能写成普通 Agentd 已启用。图像仍重建过去 frame3，video 对应未来帧；同 capture 来源也不自动形成四模态语义训练。缺 required 模态应不可用，不能以 dummy 或零分满足 MP1。

## 10. 剩余 blocker 与闭合证据

| ID | 定位到的距离 | 已有基础 | 具体闭合证据 |
| --- | --- | --- | --- |
| B01 | direct-stem 版本组合矛盾 | 旧 program 与新 3e9 上游 | 独立兼容版本；旧 manifest 仍可核验；同版本加载→state/参数映射→导出资格 |
| B02 | 多种 HCSN 动态和 state 不统一 | renewal、CTMC、inverse clock、解析场 | 明确主干的事件、初态、参数域和读出；其余用有界 adapter，不按同名替换 |
| B03 | 七 family 尚非七项共同训练能力 | role/kernel/metric 接口 | 各 family 真实任务输入输出和训练支持，跨 family 状态与费用一致性 |
| B04 | 四模态共同语义来源不足 | 同 capture image/video、独立 text/speech | 可复现的真实配对来源、时间和标签，不拼造同 context |
| B05 | 初态接口不等于有效条件记忆 | state/initial_state、真实 decoder | 固定干预、局部与终端梯度分开，独立任务效用；弱零信号保留 |
| B06 | one-shot/AR/video 与 MP1 不等价 | 实际 forward adapters、MP1 types | 合法 action/terminal/输出 ack 的版本化映射，不虚构 refine |
| B07 | 经验粗 law 不等于真实完整条件律 | paired law、moment/covariance、误差理论 | 固定评分/费用/分区下的独立校准，保留联合风险 |
| B08 | 有限 solver 最优性不等于全网最优 | WorkControl、有限图、区间 | catalog/状态充分性/近似误差/拒绝边界；扩域另冻，不抬旧门 |
| B09 | 研究更新尚未进入原工件生命周期 | shared-terminal、artifact owner、WSP | 新 generation 的数据/目标/价格/模型链和旧请求 drain/restore |
| B10 | 局部 MAC 不等于完整净效用 | budget owner、native work、pricing | encoder/controller/失败/初始化/head 额外成本均计，硬预算与效用价格分开 |
| B11 | HIA 局部原语未覆盖全计算图 | affine/lerp/phase/mac32/word patch | 真实依赖输入、支持操作组合、全图数值和实际成本证据 |
| B12 | 默认入口未安装研究生成控制链 | 产品 context-NDU、可选 learning owner | 显式 opt-in host、objective/artifact 权限绑定、正常/拒绝/恢复执行证据 |

这些是从原目标到固定 HEAD 的接口距离，不是全仓安全漏洞清单，也不否定已完成的有限资格。B01 可直接进入最小版本修订；B06/B09/B12 可形成受控产品 profile。B04/B07 的数据和识别条件不能用延长计算、添加类型或变更分数单位替代。

## 11. 交付与限定

本主稿配套 ARCHITECTURE_GRAPH_V1.json、REMAINING_BLOCKERS_V1.json、MANUAL_SOURCE_REVIEW_LEDGER_V1.json、STATIC_PIN_MISMATCH_V1.json。后两份绑定61份人工源和静态矛盾；完整tree、机械扫描及源副本保留在ROG审计目录，无媒体／权重进入新交付。

本审计不证明全仓无 bug、实际部署等于所读源、完整 foundation 已完成或神经网络全局收敛。旧不利结果、历史资格和失败按原身份保留。后续 B01 patch 是独立 SOURCE_ONLY 候选，不会静默覆盖本次所读提交。

## 精确源引用
[S01]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-agentd/src/main.rs
[S02]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-agentd/src/runtime.rs
[S03]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-agentd/src/config.rs
[S04]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-agentd/src/app_runtime.rs
[S05]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-agentd/src/state_control.rs
[S06]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-agentd/src/cognitive_context_core.rs
[S07]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-control-plane/src/planner_context.rs
[S08]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-control-plane/src/planner_ndu.rs
[S09]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-agentd/src/research_joint_portfolio.rs
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-neuron/src/cell_role.rs
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-neuron/src/cell_kernel.rs
[S13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-neuron/src/cell_mixed.rs
[S14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-neuron/src/runtime.rs
[S15]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/tools/hcsn/unified_cell_r12_20261031/README.md
[S16]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/tools/hcsn/foundation_20261227/model.py
[S17]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/tools/hcsn/foundation_20261227/program.py
[S18]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/tools/hcsn/direct_stem_20261227/upstream/model.py
[S19]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/tools/hcsn/direct_stem_20261227/program.py
[S20]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/tools/hcsn/joint_feedback_20261229_r2/model.py
[S21]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/tools/hcsn/theta_clock_20261229_r2/model.py
[S22]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-agentd/src/hcsn_pen_model.rs
[S23]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-neuron/src/shared_encoder.rs
[S24]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-neuron/src/multimodal_stem.rs
[S25]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-infer-worker-host/src/model_worker_stem_v4.rs
[S26]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-ndu/src/generation_rollout.rs
[S27]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-ndu/src/modality_portfolio_protocol.rs
[S28]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/tools/hcsn/direct_stem_20261227/session_state_v1.py
[S29]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/tools/hcsn/direct_stem_20261227/consumer.py
[S30]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py
[S31]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-ndu/src/lib.rs
[S32]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/docs/learning/NDU_FBSDE_SPEC.md
[S33]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-bellman-operator/src/lib.rs
[S34]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-agentd/src/shared_terminal_bound_training.rs
[S35]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-agentd/src/shared_terminal_publication.rs
[S36]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-control-plane/src/planner_weight.rs
[S37]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/codex-rs/hepta-control-plane/src/wsp_context.rs
[S38]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/wsp_checkpoint_bridge_20261229_c072/WSP_IMPLEMENTATION_CONTRACT_ZH.md
[S39]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/wsp_continuation_20261225_e044/WSP_NATIVE_SUBSYSTEM_ARCHITECTURE.zh.md
[S40]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/tools/hcsn/foundation_20261227/hia_field_operator.py
[S41]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/tools/hcsn/foundation_20261227/hia_phase_operator.py
[S42]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/tools/hcsn/hia_weighted_aggregate_20261229_r2/README.md
