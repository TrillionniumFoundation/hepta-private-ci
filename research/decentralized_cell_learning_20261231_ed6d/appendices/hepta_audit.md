# Hepta 固定源码审计与真实增量验证

> 本附录为审计整理文本。本次从仍存续的 research/hepta_audit.md 恢复并修正公式、测试计数和后续桥接状态；恢复过程没有重跑或新增实验。构建、测试与训练结论以原始日志、冻结输入和执行回执为准，本文摘要不替代原件。

日期：2026-12-31。语义审计固定到 f7b7fde8da1ef3c96ef904e51eeef686faf538b6，tree fcd1efa290537967efd7bc519e3478d2c79d6c86。审计期间 main 持续推进；root 随后观测到 7974fb0b42303c9c9571a09e4106a824ed825ef4，再到 cd0a961152013bdd93da42261c04750ce4fcb0ea。后两者是明确单列的最新 delta，不冒充本 agent 逐文件语义审计基线。

## 1. 结论与本轮实际完成

Hepta 已有真实的确定性 Cell 内核、角色与状态合同、局部权重编辑、固定表征下的可合并统计、持久路由与部分 HIA 原生数值资格。研究材料也确实包含自然视频训练、0.1B/0.5B/1B 可执行事件 stem 和跨进程状态续算；概括为“只有文档”不准确。

用户要求的任意 agent/MCP 轨迹实时模仿、跨用户并发训练、可验证有用工作、自组织 circuit 和统一新 foundation model，仍不是已完成产品。现有证据支持多个可组合部件与限定任务的资格，不支持任意异构潜变量合并、全面替代 BP，或随用户数单调增长的能力和收益。

本轮真实执行：

- root 的 target-energy 补丁在隔离 f7 源树通过 8/8 focused tests（386 filtered）和 394/394 codex-hepta-neuron 完整回归（0 skipped）；随后在精确发布基线 cd0 通过 400/400 完整回归（0 skipped，见第12节）。head_contract_merge 构建成功；各次回归之后的 just fmt 成功，所改源文件字节未改变。
- 从真实干净历史提交 9d03b7c178fcf250395dbb5757f7f0ed87511952，tree 82dffafa30c30d03b2311bfd0ec33ee707b23ef9，构建 head_snapshot_eval 与 head_contract_merge Linux ELF。
- snapshot evaluator SHA256 为 34c567a1e79e87cc663d99e2bfab505186861ccc3d8e67f6ab58f0cb2db91397；提交给 Chain agent 后，原始 Chain V2 测试 21/21 通过，含原先跳过的 3 项 native，0 skipped、exit 0、source_unchanged=true。Chain 独立保留完整证据。
- 本地运行既有 gain_bounds 单元测试 11/11 通过。这是有限模型测试，不算真实多用户训练。

## 2. 覆盖范围

完成根目录分类、关键子树完整元数据盘点，重点读取 58 份代码、规范与研究报告；不把文件树遍历称为逐行全仓审计。58 份材料均核对到固定 Git blob；初次传输引入的额外末尾换行已消除。原清单曾保存为 /tmp/hepta-decentral-ed6d/hepta_audited_sources.json；该临时目录在环境恢复后已丢失，本次未按记忆补造58条清单。已核对的源副本与既有树元数据仍在持久工作区 research/hepta_source/ 和 research/hepta_evidence/，审计覆盖量不因此扩大。

| 子树 | entries | blobs | 截断 |
|---|---:|---:|---|
| 根目录，非递归 | 56 | 33 | 否 |
| codex-rs，递归 | 11,713 | 10,506 | 否 |
| docs，递归 | 309 | 244 | 否 |
| tools，递归 | 2,497 | 2,222 | 否 |
| research/cell_system_review_20261229 | 862 | 783 | 否 |
| research/hcsn_foundation_20261227 | 207 | 183 | 否 |
| research/hcsn_continuation_20261229_r2 | 23 | 22 | 否 |
| research/wsp_checkpoint_bridge_20261229_c072 | 932 | 822 | 否 |
| research/hcsn_free_boundary_audit_20261230 | 32 | 32 | 否 |

发现 50 个 hepta-* crate manifests。研究树、文档、脚本、runtime 与可执行例程是不同层级，必须以实际消费者和冻结运行记录判断能力。

docs/learning/ALGORITHM_STATUS.md 的 global closure 同时明确限定：文档闭合不代表 source implementation、activation、causal efficacy、selection、promotion 或 release；所有 authority flags 为 false。不能只摘取 closed 一词。初次读取 f7 对应 blocking-ci/postmerge-ci/Push on main 均 queued，未记为通过。

[ALGORITHM_STATUS](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/docs/learning/ALGORITHM_STATUS.md)

## 3. Cell、轨迹接入与生产路径

### Cell 真实实现

CellFamilyV1 有 Perception、Memory、Prediction、Control、Action、Verification、Learning 七族；11 角色、17 合法 family-role 绑定。Communication 横跨七族。名称与绑定不等于七套经过任务验证的智能算法。

f7 sealed kernel 包括 Sparse、TemporalTrace V1/V2，另有 role wrapper 与 mixed 分派。HCSN PenDigits、Python/Torch 事件 stem 和 Rust durable kernel 不能互相转记完成。root 发现后续 main 新增 ProgramCell kernel+journal，需单独核对 delta。

[角色](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-neuron/src/cell_role.rs)；[kernel](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-neuron/src/cell_kernel.rs)

### 当前源码已超过部分旧 blocker 文档

propose_cell_update<K: CellKernelV1> 已泛化，验证 scope/generation/frontier/bundle/mask/budget，在 learner 前拒绝 InferenceOnly，返回后验证 owner 与候选声明。它返回 immutable proposal，不执行 live adoption，也不证明质量改善。

cell_split_typed.rs 与 cell_population_genesis.rs 已存在，包含完整精度 TemporalTrace V2 checkpoint、typed genesis、parent fence 与 reopen。旧研究文档中“update 非 generic”“typed split 缺失”已过时，不能原样复制。

[更新](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-neuron/src/cell_update.rs)；[typed split](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-neuron/src/cell_split_typed.rs)；[genesis](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-neuron/src/cell_population_genesis.rs)

### 现有 trajectory store 不能直接承担任意外部训练轨迹

h7_trajectory_store.rs 明确 local_qualification_only，拒绝 Feedback、非零 reward_bps、propensity/support，以及 external effects/KG write/production caller。不能把它当成普通用户 agent 的在线反馈入口，或靠放松该检查制造接入。

Agentd config 默认 intelligence_invocation_provider=None；runtime 只在显式 provider 存在时安装。已读普通入口未展示“请求→真实轨迹→训练→独立评价→采用→后继实际使用”的默认全过程。索引搜索仅为定位线索，索引 SHA 与固定版本不同，不能据此断言全仓无任何其他调用。

需要新版本 adapter，记录授权可访问的输入、公开输出、工具调用与结果、环境 outcome、来源/模型版本、task/user partition 和必要的隐私边界。不能假设读取其他 agent 的隐藏推理；模仿可见动作不等于复制其内部能力。

[trajectory store](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-memory/src/h7_trajectory_store.rs)；[config](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-agentd/src/config.rs)；[runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-agentd/src/runtime.rs)

## 4. 并发训练最可落地的接口

HeadLearningContractV1 绑定 encoder、feature schema、normalization、target units、objective、prior、generation、action IDs。feature width 1..64，actions 1..16；Q24 行包含 bias 坐标，最多 65,536 rows。HeadStatisticsV1 以 i128 精确累计 Q48 Gram/RHS，拒绝重复 sample IDs；merge_exact 要求合同一致，merge_permuted 只允许完整显式 action 映射。

令共享特征含 bias 为 x，目标为 y。G=Σxxᵀ、R=Σyxᵀ，在同合同且样本不重叠时各 shard 直接相加等于集中统计；prior 只能加一次。不同 encoder/单位/目标/潜变量坐标不可直接合并。相同模型名不构成合同一致。

原实现没有逐动作目标能量 e_a=Σ_i y_{i,a}²，因而只能恢复与 W 有关的目标项，不能恢复绝对残差。原始特征为零、增广 bias 坐标恒为1时，目标 +a/−a 与两个零目标可有相同 G/R，而不可拟合能量不同。root 本轮补丁增加每 action 的私有 target_energy_q48、getter、建行累计和 exact/permuted merge。完整 affine 平方数据损失为 tr(WGWᵀ)−2tr(WRᵀ)+Σ_a e_a；等价的逐动作损失为 w_aᵀGw_a−2w_aᵀr_a+e_a。

补丁未改变 CellHeadV1 编码或摘要，也未静默改变 head_contract_merge 的 V1 输出。三个新测试覆盖不可拟合能量、带 bias 的直接残差等价、正负输入边界，连同旧五项在 f7 上共 8/8（386 filtered）；f7 全 crate 为 394/394、0 skipped，精确发布基线 cd0 全 crate 为 400/400、0 skipped。若下游要消费 e，应显式新增输出版本。此修改不增加可信标签、泛化保证或链上结算资格。

[contract](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-neuron/src/head_learning_contract.rs)；[merge CLI](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-neuron/examples/head_contract_merge.rs)

既有 tools/parameter_field/mergeable_readout.py 已使用 QR 摘要 R/RHS、正交残差、row IDs 与 coordinate identity。保留研究 256 rows、d=128、vocab=50,304、2/4/8 leaves，最大字段差约 2.75e−15。summary 51,642,376 bytes，树边 payload 约 103/206/309 MB；单进程研究不证明 WAN 加速。应复用此接口与成本框架，不重造平均权重的玩具融合。

[MERGEABLE_READOUT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/tools/parameter_field/MERGEABLE_READOUT.md)

## 5. 编辑与 BP 的实际边界

weight_edit.rs 真实实现冻结 affine 输出的约束编辑：两轮再正交 QR，维度/约束行数上限，秩/残差/实际 delta norm 检查，checkpoint/encoder/state_schema/decoder/objective 绑定，并区分 endpoint/first-hit/ever-hit/ContinuationQ/NDU 合同。

保护的是显式旧锚点，不能推出任意旧任务不遗忘。返回候选不是 live owner 采用。固定特征的闭式读出、有限程序编译、已知数值规律解析赋权和局部编辑可以减少某些 BP，不能直接取代未知非线性表示学习、长期信用分配和一般化验证。

自然 RGB 视频增量是真实训练，使用 loss.backward 与 AdamW。HCSN 6,656 allocated / 6,112 active 参数，MLP 6,328；21 train/7 validation/6 test captures；2 models ×2 seeds，各 400 updates。均值 test MSE：HCSN 0.009777538561，MLP 0.009536693522，copy 0.010498451035。两个模型在全部 6 captures 优于 copy，MLP 在 5/6 优于 HCSN；HCSN update 时间约为 MLP 8.8–10.1 倍。未匹配 MAC/state 完整成本。这是研究进展，也不支持全面训练优势。

[weight edit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-neuron/src/weight_edit.rs)；[自然视频结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/research/cell_system_review_20261229/continuation_7ecbb/LATEST_INCREMENT.md)

## 6. 大参数事件 stem 与真实续算

直接构造事件 HCSNStem 实际参数为 100,824,092 / 503,687,196 / 996,692,508，功能门各 18/18，具有顺序/扫描、逐事件/整段、CPU/GPU、冷加载/回滚等实际记录。CPU 编辑真实改变指定 ACT 数值 probe，保护两个预声明旧特征。

系数来自低维规则，真实参数数量不等于独立学到的语义知识；七个四维 probe 不是七族任务质量。不能把功能通过记为 owner/generation/route cutover 通过。

后续 0.1B local_session_v1.1 已有三个独立 Python 消费者进程：不中断基线、前 3 事件保存、重启后 4 事件续算，hidden/七 heads/b/ready 的 dtype、shape、原始字节全相同。因此不能说只有默认初态冷加载。此证据仍是同机 CPU、未编辑 head、有限序列的研究 session；没有分布式 owner fencing 或跨设备逐位恢复承诺。

[功能复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/research/hcsn_foundation_20261227/direct_stem/INDEPENDENT_FUNCTIONAL_REVIEW.md)；[续算](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/research/hcsn_foundation_20261227/direct_stem/local_session_v1/README_v1_1.md)

## 7. Neural Circuit 与 HIA

CellCircuitRoutePolicyV1 使用真实 native router CellHead/child heads、shared encoder、schema digests、margin/abstention；Host 先持久记录决定再评价 child。automation/circuit_v2.rs 提供 typed graph、round/activation 上限、延迟反馈、route receipts 和 fleet leases。这是受控专家图的基础，不是自组织学习收益的证明。

图边应具有明确 port 语义：encoder/decoder 身份、维度/单位、state frontier、abstention、成本和可回放因果引用。优先本地高频边与远程稀疏事件/批量统计，比较新边任务收益和通信/路由成本。当剩余误差集中且现有专家无法低成本覆盖时提出 Cell 拆分，再独立评价其收益与保留任务退化，成功后更新路由。把用户数或 Cell 数本身当目标无法验证智能增长。

既有 gain_bounds 理论依赖共同正权重 w、所有图 G(t)w≤qw 且 q<1、有界延迟 D、滑动窗口 B 内每坐标更新，以及扰动 R；得到以 B+D 分块收缩至 R/(1−q) 的包络。各图单独谱半径<1 不足以保证任意切换稳定，测试保留反例。稳定也不等于任务正确。

本轮 11/11 gain_bounds 单测通过；未重新执行完整 qualify panel。已有合成轨迹不能记为真实用户网络。

[route](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-intelligence/src/cell_circuit_route.rs)；[circuit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-automation/src/circuit_v2.rs)；[gain bounds](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/tools/hcsn/cell_graph_20261229/gain_bounds.py)

HIA 的价值在固定数值 ABI、失败语义、编译/机器身份与可检查执行；不生成训练信号、不对齐 teacher latent、不自动改善成本。

| HIA 范围 | 现有结果 | 不能外推 |
|---|---|---|
| Q24 field/phase | 实际 shared ELF 调用；phase 包含查表/边界松弛/32次二分 | 尚无相同范围的独立全域 native refinement |
| TemporalTrace V2 borrowed-buffer | 保留 emit/encoding 结果；该资格的必需 refinement 未闭合 | emit 不等于 native workload 已运行 |
| 新 fixed-gain CMOV | 固定 scalar refinement 与冻结 workload 真通过 | 无 adoption、无 proved optimization benefit |

旧 fixed-gain 候选 unknown、evaluate拒绝、0 native；新 CMOV 是独立后续成功候选。512 distinct inputs 每 arm 一次，798 returned native calls+226 abort probes；另 1,024 VM cases/read-only reproduction不额外算native。evaluation receipt明确 adopted=false、outcome=unchanged、net_optimization_benefit_proved=false。不能以旧失败否定新成功，也不能将新成功推广到所有 ABI。

[HIA审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/research/cell_system_review_20261229/continuation_7ecbb/HIA_EXECUTION_AUDIT.md)；[CMOV证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/research/cell_system_review_20261229/continuation_7ecbb/graph_gain/hia_fixed_gain_cmov/README.md)

## 8. Blocker 台账

| 项目 | 本轮状态 | 最小验收出口 |
|---|---|---|
| 绝对平方损失常数项 | target-energy 已补齐；f7定向8/8（386 filtered）、完整394/394；cd0完整400/400，两次完整回归均0 skipped | 下游需要时版本化导出 e |
| Chain native evaluator 与本地候选生成 | 真实9d ELF+manifest；原Chain21/21、0skip；受控QR训练正文→候选→冷评价→next-use接线已完成 | 普通入口、真实用户轨迹、owner采用与后继使用仍需接入验收 |
| main/研究分支交付差异 | f7无snapshot example，9d真实有 | 明确合并/交付策略，禁止冒称main committed |
| 外部轨迹adapter | 现有qualification sink不允许生产反馈 | 新合同、真实任务、来源与holdout隔离 |
| 表征/目标对齐 | 同合同精确合并已有 | 异构teacher显式共同输出/encoder适配与漂移版本 |
| 学习到后继使用闭环 | 受控合成样例已完成局部训练与selected-head next-use；普通入口完整证据未见 | 同owner提案/评价/采用/next-use/恢复实测 |
| 目标kernel状态恢复 | Python0.1B续算与Rusttyped状态分别已有 | 实际目标kernel接owner、编辑后状态迁移/cutover |
| 七族真实语义任务 | 名称/probe不足 | 每族可操作任务、校准、错误边界、成本 |
| 稳定真实circuit | 条件定理/有限测试已有 | 真Cell增益与真实延迟/公平预算 |
| 自组织质量增长 | 未见用户规模到质量实证曲线 | 固定图/随机图/集中对照与全成本 |
| PoUW有用性 | 正确数值不足以结算 | 独立未见任务、next-use、去重/相关性与成本资格 |
| 全面替代BP | 不支持 | 相同质量/数据/容量/成本多seed，含未知特征学习 |
| 新foundation能力 | 未成立 | 跨领域通用任务、保留能力、分布外泛化 |
| HIA一般状态内核 | 部分scalar已过，buffer资格有缺口 | 保持同required claims，refinement+consumer+成本 |

其中部分是可修工程 bug，部分是产品接线，部分是尚未成立的科学假说。允许负实验结果是科学验收的一部分，不能靠扩张 closed 的含义全部关单。

## 9. 可立即复用的目录

- codex-rs/hepta-neuron/src/head_learning_contract.rs：合同固定的精确统计合并。
- codex-rs/hepta-neuron/src/weight_edit.rs：受约束 frozen affine 编辑。
- codex-rs/hepta-intelligence/src/cell_circuit_route.rs；hepta-automation/src/circuit_v2.rs：真实路由/执行图。
- tools/parameter_field/mergeable_readout.py：大输出空间 QR 摘要、残差与成本。
- tools/hcsn/frozen_readout_rls_20261222/run.py：RLS与BP/顺序编辑对照入口。
- tools/hcsn/direct_stem_20261227：constructor/consumer/head_patch/session_state。
- tools/hcsn/cell_graph_20261229：稳定性证书、反例、HIA和有限图实验。
- tools/hcsn/program_cell_20261231：有限控制程序编译与明确CANCEL缺陷修补，不是未知语义学习。
- research/cell_system_review_20261229：旧总览要对照更新子目录。
- research/hcsn_foundation_20261227：实际档位资格与session continuation。
- research/wsp_checkpoint_bridge_20261229_c072：本轮完整tree盘点，未独立重跑所有实验。

## 10. 执行身份与交付

远端隔离根 /home/qian-qi/work/hepta-decentral-native-ed6d；未改已有共享工作树。repo 是 f7+patch，snapshot 是干净9d；target分离。

| 命令范围 | 结果 | 总命令秒 |
|---|---|---:|
| just test -p codex-hepta-neuron -E test(head_learning_contract::tests) | 8/8、386 filtered | 11.713 |
| just test -p codex-hepta-neuron | 394/394、0skip | 8.128 |
| cargo build --locked -p codex-hepta-neuron --example head_contract_merge | exit0 | 0.465 |
| just fmt，测试之后 | exit0，源字节未变 | 0.265 |
| 9d的两个native examples cargo build --locked | exit0 | 7.934 |

Rust1.96.0 ac68faa20c58cbccd01ee7208bf3b6e93a7d7f96，LLVM22.1.2，x86_64-unknown-linux-gnu；Cargo1.96.0。CARGO_BUILD_JOBS=4、debug=0、incremental=0；Cargo.lock未改写。历史构建有既有 imbl patch未使用、memory_head_edit dead_code warnings，不将成功等同无warning。

格式化后源 SHA256：

- head_learning_contract.rs：9f152e3706f87ec617bac334ae511f66ea2a6c791221429f3daeb116935597de。
- head_learning_contract_tests.rs：38ad1d4971abb8b09970ae63a1a15857e2bd57c8ef58d7d60e7ecbd5b373ae4c。

最初本地 /tmp/hepta-decentral-ed6d/native_evidence 汇集了完整 focused/regression stderr、target_energy_validation.json、target_energy_formatted.patch、formatted两源、snapshot_build_manifest.json、snapshot_build_receipt.json、build stderr、format空stdout/stderr。该临时汇集目录随后丢失；远端隔离执行树与已保留原始运行日志仍是证据来源，恢复文本不能替代这些原件。

snapshot manifest包含正确profile、真实commit/tree、source_state=committed、8源SHA256和实际ELF SHA256。它绑定构建来源，不提供未执行的额外证明。

Chain原始运行：/home/qian-qi/work/chain-decentral-native-ed6d/native-v2-run-001，job 1a2cb63534e-13a23-2ef6，固定Chain264ee884，21项原测试全通过，无源码或阈值修改；详细身份与验证由Chain审计报告提供。

本 agent 没有推远端。root负责最终差异复核、Library保存与GitHub整理。


## 11. 后续增量：真实训练正文到 native CellHead 的最薄桥接

初版审计完成后，root 继续授权关闭“候选参数手工构造、没有实际 trainer 生成”的局部缺口。本轮没有修改生产 schema、H7 边界、Chain 原测试或权威 flags；新增独立 162 行研究适配器，复用 f7 的 tools/parameter_field/mergeable_readout.py 中 leaf/recover 和固定 Chain 的 head_digest/validate_head。

固定合成两类样例为 8 training、0 calibration、6 future、4 retention、4 next-use。两动作 read/search，输入宽度 2，所有五分区的 task、cluster、event、outcome、feature 身份按原 V2 规则隔离。标签由受控数值规则构造，不能称独立用户轨迹。

适配器只接收 training.jsonl、parent.json、六字段拟合声明。将 Q24 输入转换为固定浮点特征并加 bias，目标明确为 indicator(action=label)−1/A。实际 solver 使用 rcond=1e−12 的 QR/SVD closest-to-prior centered-score 目标，无 ridge 参数，也不是 teacher logits。action-common 和不可观测分量按既有 prior 语义保留。

真实运行更新两个 action 权重行及其 bias：权重行约为 [−0.2,0] 和 [0.2,0]，各 bias 0.015625；最近偶数 Q24 后为 −3355443 / 3355443，bias 各 262144。value/uncertainty 两行及各自 bias、abstain threshold 完整保父。generation 从 1 到 2；candidate JSON SHA256 为 88d614e71455946a9a57286d303b15d2a15c6773f125f348ec4b0fc0ef6111af，head digest 为 764b203b58267d27f46b1a2e82ff2406d85cea03d95657fc8ea961df485ce02b。

| 验证 | 实际结果 |
|---|---|
| 两个独立 Python fitter 进程 | exit 0；candidate 与全部 mapped numerical bytes 完全一致 |
| frozen inputs 与 source 前后 hash | 全相同 |
| QR/SVD 诊断 | rank 3，condition 2.2360679775，centered training objective 0.8000000000000002 |
| 越界负控制 | 两行 ±1 Q24-unit 特征经过真实 solver 后，在参数范围门拒绝；exit 1，无 candidate 发布 |
| 原 Chain V2 冷 parent/candidate 评价 | future 3/6 → 6/6，retention regressions 0，Selection |
| 独立 selected-head next-use 冷进程 | 4/4 正确；独立 review 与已保存结果一致 |
| 权威/生产/支付/完整训练历史资格 | 全部原 FALSE_FLAGS 保持 false |

本 agent 另外直接读取真实 SELECTION.json 和 NEXT_USE.json：文件 SHA256 分别为 9fe1db6ea565529be1b5ea9f237e9b8e797b27d93b524b0cbc3175a939b22c6f 与 3a8a9dad90b51922b848e93ff4de386dd4c45b3833ccd0f68c418b93cbccbd19。parent/candidate 的 declared selection 门保持原规则，没有用新的成功结果修改验收阈值。

两次 fitter 的整个子进程墙钟 0.142385187s / 0.084103157s，OS wait4 peak RSS 为 39,260 / 38,684 KiB。该小样例没有 BP 对照，不能当作学习算法速度优势。Chain agent 独立记录三冷进程 CPU 0.154928s、wall 合计 0.608634345s；这些评价成本与训练成本分列，未声称全系统成本完整。

evaluation_partitions_read=false 是这份固定程序与这次输入的运行范围声明，不是任意第三方 trainer 的权限隔离证明。training_lineage_verified、independent_user_evidence、candidate_adoption_authorized、production_activation、learning_reward_authorized、settlement_authorized 仍为 false。关闭的是受控监督样例中“真实训练正文→计算参数→原生评价→选中头后继使用”的局部接线，不是普通生产入口、真实用户 learning、通用化或 foundation-model 结论。

最初本地适配器、说明和运行资料汇集于 /tmp/hepta-decentral-ed6d/trainer_bridge/。完整共同原件仍以 ROG /home/qian-qi/work/chain-decentral-native-ed6d/qrfit-v1-original-run-001.zip 为准：107项、738,852字节，SHA256=b847d875b21a946101ea78ed5631919aa10efe9b1f229fe5dc15ece201c2dfb5。它包含两次 raw inputs/candidate/mapping/solver 源、external argv/exit/CPU/RSS、越界负控制、冻结分区和完整 native-run。远端 trainer 原件已冻结，不再改动。

## 12. 发布基线复验：cd0a961 的 400/400

root 指定发布分支从 cd0a961152013bdd93da42261c04750ce4fcb0ea 创建。为消除其与最初 f7 测试基线的差异，在独立 current-base worktree、独立 target-current-base 中取确切 cd0 源，核对适用 AGENTS 无变化，应用同一格式化 target-energy patch。源 tree 为 8aab6b0fbbc8fe670af6f22d4266793308465bcc。

实际只运行 codex-hepta-neuron crate：400 tests run、400 passed、0 skipped。总命令 19.712438583s 含首次编译，nextest 执行 7.551s。随后 just fmt exit 0，0.264634132s；没有在 fmt 后再跑测试。两补丁文件前后 SHA256 仍为 9f152e3706f87ec617bac334ae511f66ea2a6c791221429f3daeb116935597de 与 38ad1d4971abb8b09970ae63a1a15857e2bd57c8ef58d7d60e7ecbd5b373ae4c。

新的真实完整日志与回执最初汇集于 /tmp/hepta-decentral-ed6d/native_evidence/current_base/；恢复阶段不把已丢失的临时汇集目录宣称为当前可读副本。validation.json SHA256=e34a4938a6209c47650c308decf1941b7b7e0bbb39371da29059122155b10cee；完整 regression stderr SHA256=f0072314c3ab1b7a874bac9baf44f2033c9fca6d2ee480af2310b303bb09d19d。保留原 f7 的 394/394 证据，不能将其改写为 400，也不将 cd0 的通过外推到此后未测试 main。
