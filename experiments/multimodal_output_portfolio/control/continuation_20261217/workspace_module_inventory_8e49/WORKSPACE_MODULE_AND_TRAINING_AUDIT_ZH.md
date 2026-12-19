# 固定 main 的完整模块盘点与训练接线审计

本审计固定 `hepta-private-ci` commit `8e49e8b6d8ce994d898e19e336b2aa9c6884374c`，tree 为 `2ea60c716cdbfd5256d71743032ac3156d1bb718`。它补充此前 54 路径模态边界检查和 20 源调用边界检查。本轮没有修改 Rust、其他分支或工作流，没有 build、test、训练、RNG、LP、CDF、H 或 ref 操作。

## 1. 主要结论

仓库已有真实训练代码和浮点神经元内核，不能概括成只有接口或本研究的 147 参数示例。新增全文阅读确认了 Rust 手写 SGD、NumPy Adam memory cell、PyTorch 有限联合状态模型及 GRU/SSM 对照、episode 特征上的 ridge router，以及加载拟合参数的原生推理。它们各有输入、参数、计费、证据与部署范围，不能合并成已完成统一全模态训练。[S20]–[S29]、[S34]、[S41]、[S42]、[S51]、[S52]

新定位的具体接线缺口有：

1. `CellUpdatePortV1` 是外部 learner 接口和结果校验器；固定树精确符号检索只找到测试中的具体实现，尚未找到该共享通道的普通生产 learner 实现。[S50]
2. `accumulate_plasticity` 必须取得 `IndependentModulatorV1`，但后者字段私有、只有 getter，没有普通外部安全 Rust 调用方可用的构造入口；匹配的构造与调用都在测试。[S45]
3. 世界模型输入已有联合 outcome/next-state，预测表却保留整组平均 outcome 与 next-state 边际。这符合已声明基线用途，不是已证实的旧语义 bug；新 entropic 或其他非线性联合备份需要更丰富的预测接口。[S53]–[S55]

与此同时，Agentd 已有长期塑性 owner、请求通道、候选构造和检索反馈账本。不能因上述缺口把整条学习体系写成空壳。[S25]、[S40]、[S48]

## 2. 完整盘点与实际阅读分开记账

| 层次 | 覆盖 | 可以证明 | 不可以证明 |
|---|---:|---|---|
| 固定树文件清单 | 12,592 路径及 Git blob | 当前固定版本路径/身份全集 | 每个文件逐行审过 |
| Cargo manifests | 239 份全部原字节校验与解析 | package、feature、target、声明依赖、workspace 继承 | Cargo 已解析 feature、展开宏或生产调用图 |
| Workspace | 190 member；其中 52 Hepta | 全部这些 crate 的声明入口/依赖盘点 | 52 crate 每一行都通过语义审查 |
| 声明依赖 | 3,483 条 | 含普通/build/dev/target 条件边 | 每条依赖已在实际路径调用 |
| Hepta Rust 路径 | 1,534，含测试 | 源码分布 | 1,534 文件已全文读或测试 |
| 入口词法表面 | 79 文件、759 module 声明 | 模块定位与身份 | Rust AST/cfg 展开或完整 call graph |
| Module registry | 40 项全部交叉核树 | declared root 存在及文件数量 | activation、生产验收或科学效果 |
| 本 agent 新增语义全文阅读 | 55 份，35 代码/20 文档 | 下文对应实现与文档范围 | 其余文件自动获得同样结论 |
| 明确部分阅读 | 4 份 | 账本所列段落 | 未读段落/测试体 |
| 独立 agent 全读 | Bellman 5 份，其中 3 份本 agent 另全文读 | 另增 2 个不同文件的语义覆盖 | 把 5 份都当作不重叠额外全文数 |

55 份全文共 **608,824 原始字节、13,194 物理行**；这只是阅读范围，未声称逐项证明正确。全部身份、完整/部分范围、来源和执行边界见 `source_reading_ledger.json`。

旧完整 tree 清单 `ab92a94aa129459b45d45fc3e88a5a2851f5bbdc` 对应 ce719，14,255 node/12,586 file 是当时事实。真实 compare 至本次固定 head 为 ahead 51/behind 0，完整 22 项变化中 6 个新增、无删除或重命名，故重建为 12,592 文件。没有把旧总字节数和旧目录数量机械复制成新 head 的总量。

本轮辅助执行仅为 Git 原字节/SHA 检查、Node 元数据整理和标准库 `tomllib` 解析。完整文件索引、Cargo 数据、词法入口、40 模块交叉表和实际阅读账本分别交付，不将扫描混称全文审计。

## 3. Workspace 和设计文档的边界

52 Hepta member 覆盖 authority/evidence、runtime/Agentd、推理/Cell、NDU/objective、intuition/prompt、ledger/artifacts、memory/cognitive、matrix/control。239 Cargo 中还包含 vendor、fuzz、test-support、qualification、独立 RRSNN 和 UI/browser；workspace 外 49 份不能统称 49 个生产 crate。完整表见 `WORKSPACE_CRATE_INDEX_ZH.md`。

`docs/DEVELOPMENT.md` 区分 neuron、decision cell、neural circuit 和 NDU 的职责。`ALGORITHM_SPECS.json` 的 6 项 specification、14 个 critical module、13 类 gate、20 个 protocol 是设计/覆盖声明；文档关闭不等于数值实现或闭环训练完成。[S01]、[S15]、[S17]

40 个 registry declared root 全部存在，`production_implementation` 仅 `objective.compiler`、`cognitive.store` 写 true。尤其 cognitive.store 同一条 narrative 又写 production_implementation 在特定证据齐全前 remains false，存在字段与文字不一致。本审计记录矛盾，不替作者决定实际生产状态。原值在 `module_registry_crosswalk.json`，源 blob `fd25123a5af3c62633ed3819a9fd678d031a8dc0`。

`codex-rs/codex-app-server`、`external/HeptaBao` 各只有两个非 Rust 文件；它们的 root 存在不能等同完整服务源码已经在该位置。反过来，registry 的 false 也不等于对应 crate 没有任何可执行算法。

## 4. 新确认的真实训练实现

| 路线 | 真实计算与训练对象 | 实际边界 |
|---|---|---|
| Rust memory cell lab | 32 个 hashed features，rank 1–32 的 tanh 低秩双头，手写 SGD，固定步长/迭代 | 小型 memory/两 domain 资格实验，不是通用 LLM 或自然四模态训练。[S07]、[S21] |
| Memory-cell-v6 | 冻结 ONNX MiniLM 384 维文本编码；NumPy tanh MLP、Adam、clipping、F64 训练到 F32 artifact | tokenizer/encoder 不训练；有限 procedure catalog；revoke 重建排除 lineage，不等于统计遗忘证明。[S09]、[S20]、[S22]–[S24] |
| Cell-circuit router | 3,072 维 Q24 episode features，ridge 多候选，实际 native inference 后选 frozen candidate | 固定 fit/selection episodes 和离散候选，不是任意全模型策略梯度。[S12]、[S27]、[S35] |
| Unified-cell R12 | PyTorch Adam、有限 joint-state matrix exponential/因果 posterior、GRU 与对角 continuous SSM 对照 | synthetic sequence law；fit 后先冻结再 confirmation，不能外推自然全模态。[S19]、[S29]、[S51]、[S52] |
| Learned-native R19 | 读取拟合 CTMC 参数/head，有限状态传播、posterior、tanh readout 和 value/threshold 控制 | 有实际 native 数值计算，仍受离散化、输入和 rollout 域限制。[S34] |
| Bellman empirical table | 完整 sensor×action 网格上的 mean/min/max/count/evidence 拟合 | target 由调用方提供，不自动构造一般 NDU driver、critic 或 joint model gradient；独立五源审阅 ad183d… |

`training_language.py` 是构造语言样本与 split 的数据文件，不能仅因名字将其计成训练器。[S23] `research/rrsnn_v4/hepta/native_owner/src/model.rs` 则是固定 Q24 projection/drive，prediction head 为零；RRSNN 目录名不能替代已拟合模型的证据。[S31]

本轮发现固定 main 的 qualification 有 689 文件、tools/hcsn 有 364 文件/24 个工具族；experiments 只有 37 文件，research 只有 8 文件。这与当前研究分支的大量新增证据是不同集合。`related_nonworkspace_paths.json` 保存文件名关键词发现的 846 路径/29 组，属于线索，不是语义完备性证明。

## 5. Hepta neuron 的真实能力

### 5.1 已有实际数值内核

`sparse.rs` 实现 Q24 稀疏动态、局部选择、阈值适应和 eligibility。`population_v2.rs` 实现有版本的 population/projection/inhibition，区分局部 top-k 与全局竞争。这些代码有实际运算，校准、状态 owner 和提交协议仍有外部条件。[S43]、[S44]

`hcsn_qvi.rs` 是 research-only F64 CPU 有限全 law 内核，有 age bins、FIFO、reset deposit、mass/escape ledger 和 166 参数布局。`hcsn_pen_phase.rs` 从原始 PenDigits 坐标进入 F32 analytic-event cells/features/logits。不能把 Hepta neuron 全部描述成没有浮点、原始输入或数值 dynamics。[S41]、[S42]

这些 CPU Rust 算法不等于 HIA 指令集已有 F64 tensor 或 GPU kernel。HIA compiler/整数 ABI 来自另一个 Hepta 仓库的独立审阅与原生原件，本次 fixed-tree 清单不替它升级能力或重新打开旧分支。

### 5.2 调度、推理和学习统计分别是什么

`continuous_time.rs` 管理 interval、clock 和分段执行请求/receipt；它安排并验证执行边界，不自身实现理想连续 SDE 求解。[S32]

`task_head_native.rs` 有 F32 权重/F64 accumulation、gated low-rank、GELU 和 temperature softmax。虽然 schema 认识五类 modality bit，已读 profile 的 required mask 是 text+image 的 0b11；布局含 concat/product/absdiff/cosine。输出仍是 shadow-only/deny-all，不能据此声称音频视频 encoder/decoder 全部训练接通。[S28]

`head_learning_contract.rs` 构建受限维度的 Q24→Q48 Gram/RHS 和证据集。`weight_edit.rs` 在固定 features 下解 affine 约束的最小范数 head edit，并检查 represented delta/residual。它们是实质训练构件，不自动训练 encoder、转移 law 或整个 Cell。[S26]、[S33]

### 5.3 两个具体接线缺口

`propose_cell_update` 验证 source frontier、generation、dataset、trainable mask、budget、changed parameters 以及 owner 前后状态，然后调用外部 `learner.propose`。本体不拟合模型。固定树符号检索找到的具体 `CellUpdatePortV1` 实现与调用都在 cell_tests.rs；该共享 Cell 更新通道仍需生产 learner adapter。此结论限定已核符号/路径，不推断宏生成、外部插件或未来分支绝不可能实现。[S50]

`IndependentModulatorV1` 只有 Clone/Debug/Eq/PartialEq、两个私有字段和 getter；公开 `accumulate_plasticity` 却必须取得此类型。普通安全外部 Rust 调用方不能从独立 observation receipt 构造第一份值，目前匹配构造均在同模块测试。这是准入/构造入口缺口，不是数学公式缺失；temporal/real-time credit 另有自己的 public research 数据接口。[S45]–[S47]

证据保存在 independent_modulator_callsites.txt 和 cell_update_callsites.txt；检索固定 ref 的 codex-rs/tools/qualification，并核完整定义。没有跑 compile-fail test，也未通过公开字段绕开独立观测要求。

## 6. Owner 与闭环的实际接线

| 位置 | 已读实现 | 不能自动推出 |
|---|---|---|
| plasticity producer/runtime | facade 经 bounded channel 请求长期 owner；owner 持有 artifacts/ledger/verifier/anchors；Agentd 有实际 compose 调用 | 所有 daemon 默认启用、候选已安装、有质量增益。[S25]、[S48] |
| generator_v3 | 有界尺度枚举、参数覆盖、固定点 delta、候选去重/no-change | 有限族枚举不是全参数全局搜索；也没有据此自己选择/写权重 |
| cognitive_retrieval_learning | 对实际 delivered candidate/exposure/propensity 调用持久 LedgerWriter | 预测可当独立事实、已完成 teacher/critic 闭环。[S40] |
| iteration.rs | 有界 candidates/files/bytes/sandbox lifecycle | 自动产生 optimizer、approval 或 adoption。[S36] |
| hcsn_pen_model | 实际 artifact admission、revocation、cold-load 和 native predict | 已证明泛化，或可跳过当前 owner/manifest 条件。[S49] |
| calibrated.rs | 校验 supplied calibration/OOD/confidence/profile，返回 deterministic 或外部随机字下 Q32 choice | 自身学习 calibration、自动选择新策略或获得生产权限。[S38]、[S39] |

generator_v3.rs 只将真正读过的 1–746 行记作生产体阅读，后续测试不冒称全文。Agentd runtime.rs 只另读 62–125 行确认 compose，也不冒称整份 daemon。源码已有 owner 和文档仍要求上游 self-iteration coordinator，可以同时成立。[S08]、[S16]

## 7. 世界模型：旧用途没有被证明有 bug，新 NDU 需要联合接口

本 agent 在独立五源审阅外，再完整读 world_model.rs、lib.rs、NATIVE_MAPPING.md，并核 verified wrapper 与 qualification 调用段落。[S53]–[S55]

WorldModelSampleV1 原本含 sample_id/state_id/action_id/next_state_id/outcome/evidence_digest。信息在拟合时压缩：Group{outcome_sum,count,next_counts,sample_digests} 输出 TransitionEstimateV1{mean_outcome,branches}。每个 branch 有 next-state/count/Q32 probability，没有该 branch 的 outcome 分布。digest 绑定来源却不能逆推出联合数值；原数据若仍在可正常另读，不能说全仓永久丢失 joint。[S53]

Q32 probabilities 用最大余数法严格和为一，各项不一定等于经验有理频率；mean outcome 也有固定点舍入。对风险中性线性式 E[R+gamma V(S')]=E[R]+gamma E[V(S')]，一阶量在数学上足够，不要求 R 与 S' 独立，但仍需另记舍入。文档明确它是 qualification baseline。lib.train 是 build_targets 别名，计算调用方给定的 reward + gamma * next_value，未宣称一般非线性备份。[S53]–[S55]

entropic 的 E[exp(-eta R) Z(S')] 通常需要联合信息。等概率 law A 为 (x,+1),(y,-1)，law B 为 (x,-1),(y,+1)，两者 mean reward 为零、next-state 边际半半。取 eta=log2、Z(x)=1、Z(y)=1/2，partition 分别为 3/4、9/8。此纯代数反例未新增 fixture/运行，证明现摘要不能决定该目标。

固定树 fit_transition_model、predict_transition、mean_outcome 检索覆盖 codex-rs/tools/qualification/experiments，只见导出、verified wrapper、测试、文档。读到的 lane_e_closure_tests 检查 world-model authority，再独立提供 Bellman cells；未发现误把 mean/marginal 用作非线性 NDU kernel 的消费者。故分类为**新目标接口能力缺口**，不据此修旧 Rust，也不说全仓没有其他 joint-law 实验。[S51]、[S53]–[S55]

最小接点是保持旧 V1，从已验证联合 samples 增加并列 joint predictor/backup profile：明确 action 条件化、joint atoms/weights、terminal、precision 与 evidence。world sample 没有 terminal 字段，需外部冻结 state/终端合同；不能猜测 next-state 是否终止。verified wrapper 保留原 samples，可复用来源边界，非零 hash 本身不自动准入。

WorkControl 是样本/格子/组边界的 cooperative checkpoint，不是对 sort/hash/allocation 硬抢占或 CPU 指令计数。fit_tabular_operator 的经验 table 拟合是实质实现，targets 仍由调用方提供。独立五源全文审阅为 ad183d3547bff5b65045700b718bb39a16bbfd16。

## 8. 递归 NDU、entropic 与全模态目标

固定 eta 的 exp/CE、正 kernel、预算势和局部 odds selector 只覆盖特定 entropic profile。一般 recursive driver 的条件值与 adjoint 不能仅换名称就成为同一算法。action 抽样前后 conditioning、driver 的 value/gradient 依赖、隐藏过去费用的 risk-information state、未完成 decoder 的 terminal law 都必须保持原目标。本轮沿已发表主线/canonical scope 的限定，不借目录覆盖冒称重读全部论文或重验所有 NDU 实算。

pipeline_v3.rs 校验 NDU profile 引用/digest，再委托 V2 shadow path；引用不是一般 recursive driver 执行证据。[S37] mean table、finite joint-law filter、neuron kernel、standalone verifier 应分别列出，不能拼成已部署统一 NDU 控制器。

原全模态目标仍需闭合：共同可训练 encoder/信息状态；文本、音频、图像、视频的输入 law 和输出 decoder；外部质量与完整费用；合法动作/预算/forced STOP 或 FINISH；driver-compatible critic/梯度；训练、独立评价、实际载入与回滚。已读源码提供许多构件，在本 fixed-main 范围内尚未形成整条统一实际闭环。[S03]、[S06]、[S10]、[S15]、[S28]、[S50]

这是已读边界，不是证明未读路径、研究分支或外部仓库不存在相关能力。近期自然36、teacher、TT、recursive、joint 的状态由 root 原件与 CURRENT_STATUS 更新，不回填成 main8e49 已执行结果。

## 9. 从明确边界推进

| 优先点 | 已有基础 | 最小需补 |
|---|---|---|
| Cell learner 接线 | 共享接口与有限训练器 | 一个明确 profile 的 adapter，绑定 dataset/mask/费用/candidate |
| 独立 modulator | eligibility、三因子 accumulator、owner | owner 验 observation receipt 后的安全构造/传递，不公开字段绕过语义 |
| 非线性备份 | 原 joint samples、verified dataset、Q32 | 并列 joint prediction/backup 与 terminal/precision，不改旧 V1 |
| encoder/decoder | 冻结 MiniLM、typed features、text+image head | 明确可训练层、真实生成内容与任务，不把 features 当四模态输出 |
| 选择/部署 | owner、registry、artifact、native reload、ledger | future evaluation、selection、retention/rollback 实际链 |
| registry 一致性 | 40模块与实际 roots | 修 cognitive.store flag/narrative 矛盾，保留证据 |

本轮没有新增实验或改执行语义。历史报告结果按“原文报告”保留，未重命名为本次已验证。unknown-generator 的 unseen-family 失败和 learned/native 有限域，不因存在真实训练代码而消失。[S13]、[S19]、[S34]

## 10. 交付范围

source_reading_ledger.json 是全文/部分/独立审阅账本；workspace_coverage_summary.json 与 WORKSPACE_CRATE_INDEX_ZH.md 给完整52 crate；module_registry_crosswalk.json 保留40原字段与实际 roots。四份调用行文本记录精确检索范围。完整机器盘点不能替代未读源的语义审查。

此前 MAIN_AND_PROGRAM_STATUS_ZH.md blob 604314097167e3cc44d45ef6b2efc9b7e531d4f1、独审 e013dcc0d7bf4118f61612c75f9d7319f7d0f0c5 随交付保留。后者只覆盖原 HIA/自然资产准入段，不冒称覆盖本次55全文或全部 Cargo。Bellman 五源另有 ad183d3547bff5b65045700b718bb39a16bbfd16，本报告实际读取它，并另全文读其中三个源。

### 固定版本源链接

S 编号仅对应本 agent 真正完成全文阅读的文件；链接固定 commit。

[S01]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/docs/learning/ALGORITHM_STATUS.md
[S02]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/docs/learning/README.md
[S03]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/docs/learning/CELL_EXECUTION_IMPLEMENTATION.md
[S04]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/docs/readiness/VALUE_LEARNING_CORE_IMPLEMENTATION.md
[S05]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/docs/lane-e/END_TO_END_LEARNING_SEQUENCE.md
[S06]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/docs/learning/SHARED_ENCODER_STEM_CELL_EXPERIMENT.md
[S07]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-intelligence-eval/MEMORY_CELL_LAB.md
[S08]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/docs/modules/learning.plasticity/CURRENT_IMPLEMENTATION.md
[S09]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/qualification/memory-cell-v6/README.md
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/qualification/memory-cell-v6/native/INTEGRATION.md
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-learning-artifacts/SELF_ITERATION_RUNTIME.md
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/qualification/cell_circuit_route_20261208/ROUTER_FIT_PROTOCOL_v1.md
[S13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/experiments/hcsn_unknown_generator_r19_20261101/REPORT_ZH.md
[S14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/research/rrsnn_v4/hepta/README.md
[S15]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/docs/DEVELOPMENT.md
[S16]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/tools/hepta-engineering-control/INTEGRATION_HANDOFF.md
[S17]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/docs/learning/ALGORITHM_SPECS.json
[S18]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/EXECUTION.md
[S19]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/tools/hcsn/unified_cell_r12_20261031/theory/ACTUAL_MODEL_REVIEW.md
[S20]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/qualification/memory-cell-v6/v6/encoder.py
[S21]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-intelligence-eval/examples/memory_cell_lab/model.rs
[S22]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/qualification/memory-cell-v6/v6/learning.py
[S23]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/qualification/memory-cell-v6/v6/training_language.py
[S24]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/qualification/memory-cell-v6/v6/cells.py
[S25]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-agentd/src/plasticity_learning_producer.rs
[S26]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/head_learning_contract.rs
[S27]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/qualification/cell_circuit_route_20261208/fit_router.py
[S28]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/task_head_native.rs
[S29]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/tools/hcsn/unified_cell_r12_20261031/training.py
[S30]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/experiments/hcsn_unknown_generator_r19_20261101/model.py
[S31]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/research/rrsnn_v4/hepta/native_owner/src/model.rs
[S32]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/continuous_time.rs
[S33]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/weight_edit.rs
[S34]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/tools/hcsn/learned_native_r19_20261102/model.rs
[S35]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/qualification/cell_circuit_route_20261208/native_inference_port.py
[S36]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-learning-artifacts/src/iteration.rs
[S37]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-intelligence/src/pipeline_v3.rs
[S38]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-intuition/src/production_native.rs
[S39]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-intuition/src/calibrated.rs
[S40]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-agentd/src/cognitive_retrieval_learning.rs
[S41]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/hcsn_qvi.rs
[S42]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs
[S43]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/population_v2.rs
[S44]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/sparse.rs
[S45]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/plasticity.rs
[S46]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/plasticity/temporal_credit.rs
[S47]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/plasticity/real_time_credit.rs
[S48]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-agentd/src/plasticity_runtime.rs
[S49]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-agentd/src/hcsn_pen_model.rs
[S50]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/cell_update.rs
[S51]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/tools/hcsn/unified_cell_r12_20261031/models.py
[S52]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/tools/hcsn/unified_cell_r12_20261031/run_fits.py
[S53]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-bellman-operator/src/world_model.rs
[S54]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-bellman-operator/src/lib.rs
[S55]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-bellman-operator/NATIVE_MAPPING.md
