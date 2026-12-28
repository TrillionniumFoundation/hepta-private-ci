# 固定提交的全树覆盖台账、研究入口及未闭合接口

## 1. 审计范围与实际覆盖

本台账的固定对象为 main `494689d10dde0883f9140b9ed6c42f1c97833fac` 和研究基线 `594175c2801328694e706738ce84b86462d2a581`。本轮后续新增实验、父代理新提交和相邻分支的实现另行标注，不倒写为这两个提交已经具备的能力。

| 完整 Git 树指标 | main 494689d | research 594175c |
|---|---:|---:|
| 全部跟踪路径 | 11,575 | 12,651 |
| Rust 文件 | 6,567 | 6,573 |
| Python 文件 | 398 | 509 |
| Markdown 文件 | 551 | 694 |
| qualification 路径 | 313 | 1,389 |
| codex-rs 路径 | 10,170 | 10,170 |
| 本次稀疏检出实际存在的跟踪文件 | 2,283 | 1,157 |

完整树逐路径、逐 Git blob 身份对比：**新增 1,076、删除 0、修改 0**。新增恰好为 `qualification/hcsn_continuation_20261205` 的 488 项、`qualification/hcsn_reset_identification_20261204` 的 484 项、`qualification/hcsn_rollover_audit_20261206` 的 104 项。因此研究基线没有改动 main 的任何既有 Rust 运行时源码；研究成功不等于这些新模型已经集成进产品运行时。

`main_complete_tree.json`、`research_complete_tree.json` 保留每一路径的 Git 对象身份，`main_to_research_tree_delta.json` 保留完整差异，`tree_summary.json` 给出完整目录与扩展名统计。取得的是完整树，物理检出是有意的稀疏检出；没有把“不在工作目录”误判成“不在 Git 树”。

**覆盖层次必须分开：**

- 所有跟踪路径均完成清单与对象身份核对。这是全树覆盖。
- 科学相关 HCSN 家族按入口进行静态盘点。研究树中家族名含 `hcsn` 的 qualification 路径共 1,087，其中 1,076 项新增研究材料均已物理读取可用；另外 11 项是 main 已有两个原生 reader/phase-repair 包。目录统计包括 111 个 Python 模块、76 个显式 CLI 入口、360 个 JSON、143 个 Markdown、335 个 NPZ 和 57 个分片；111 个 Python 模块完成 AST 入口/定义/导入盘点，无语法解析失败。
- 人工语义审读集中于金融几何、reset/first-passage、完整概率状态、moving-boundary 伴随、训练和读出、原始结果及来源、原生消费与资源执行链。机器盘点记录不等于每个文件逐行人工审读，更不等于形式化证明。
- 所有 796 个名称匹配 HCSN 的分支曾完成名称枚举；没有把这一点声称为 796 个分支逐行审计。相邻原生 population 子步分支在第 4 节单独固定身份。

已有完整科学入口清单是 `hcsn_scientific_entrypoints.json`；每个入口记录路径、Git blob、可用源码 SHA-256、行数、CLI 标识、顶层定义和导入。结果 JSON 记录顶层键和已有 status/gates 字段；不存在的结果不会从 README 的将来时推测生成。

## 2. 研究入口和结果入口覆盖矩阵

以下路径均相对 research `594175c` 的仓库根。这里的“存在”与“已执行”分别依据实际源码和已归档结果，而不只依据报告标题。

| 研究链 | 可执行入口或核心模块 | 已存在的结果入口 | 已实现的准确范围 |
|---|---|---|---|
| He–Xiong 原价与 reset 桥 | `qualification/hcsn_reset_identification_20261204/hx_reset_bridge/{study.py,verify.py}`；`native_source/theory/he_xiong_reference.py` | 同目录 `results.json`、`kernels.npz`、`observations.npz`、`verification.json` | 原价/壁条件、指定 force、重置混合分布及独立线性代数检验；不是任意任务网络的全局最优停止解 |
| reset 识别与信息条件 | 同家族 `reset_mixture.py`、`theory/theory_reset_verify.py`、`theory/fisher_diagnostics.py` | `theory/theory_reset_results.json`、`theory/fisher_diagnostics.json` | 固定支撑混合权重识别和 Fisher 病态；解析解没有消除信息不足 |
| CUDA 局部优化比较 | 同家族 `gpu_experiment.py` | `reports/kaggle_reset_20261204/artifacts/result.json`；`reports/gpu_validation/CLOUD_VALIDATION.json` | 三混合权重、二单纯形自由度、24 主候选同门核验；不是隐藏 encoder 训练 |
| 旧瞬态与网格细化 | 同家族 `hx_reset_transient/{study.py,verify.py,refinement.py}`、`hx_reset_transient_combined/study.py` | 各目录报告/数组与 refinement 结果 | active law 与 refractory queue 的完整递推、固定 reset、空间/时间误差；不把分区缺陷视作已消失 |
| 原有动态反馈伴随 | 同家族 `dynamic_flux_qualification/study.py` | 同目录 `results.json`、`arrays.npz` | 两单元、18 参数、全反馈和初态导数；任务训练步数零 |
| 原有移动壁伴随 | 同家族 `moving_boundary_qualification/study.py` | 同目录 `results.json`、`arrays.npz.parts/` 两分片 | 两单元、40 参数、实际边界层级和速度修正、全部参数差分；任务训练步数零 |
| stationary 正核与压缩 | 同家族 `normalized_flux/{flux_operator.py,build_numpy.py,torch_adapter.py,qualify_torch.py}`；`normalized_compression*/compress.py` | 同目录 build/qualification 结果；`qualification/hcsn_continuation_20261205/compression_v2_run/` | 固定正核通道、解析 VJP、正权压缩及独立区间证书；不能替代完整动态分布 |
| 边界索引 oracle | 同家族 `indexed_boundary_oracle/oracle.py` | `qualification/hcsn_continuation_20261205/indexed_boundary_run/` | 明确索引合同的边界资格；不是新的全模态训练结果 |
| 历史全相位 GPU 网络 | 同家族 `reports/fullphase_replay_20261204/{fullphase_operators.py,fullphase_experiment.py}` | `reports/fullphase_runs/seed65003/`、`seed65017/`；`reports/fullphase_artifact_revalidation/RECOVERY_SUMMARY.json` | 八臂小型分类网络真实 CUDA BP，各 128 次更新；第三 seed65029 未完整回收；不同于新的 density+age 网络 |
| 完整概率状态任务训练 | `qualification/hcsn_continuation_20261205/dynamic_network/{model.py,experiment.py}` | `task_run/SUMMARY.json`、15 臂参数/预测；`PRIMARY_REPORT.zh.md` | 八单元、224 状态、265 参数、实际 80 步隐藏 Adam；几何和边界固定 |
| 强读出和精度控制 | 同网络下 `readout_controls/`、`generic_readout_controls/`、`deployment_precision/`、`query_interaction/`、`standardized_fp32_readout/` 的 runner/verifier | 对应已封存 FIT/qualification/summary/NPZ | 验证固定表示+直接头能够大幅改变主结论，以及 FP32/分布偏移的脆弱性；不是“全网免 BP”证明 |
| 九臂结构归因 | `qualification/hcsn_rollover_audit_20261206/{operators.py,run_attribution.py,verify_results.py}` | `attribution_results/EVALUATION.json`、`RESULT_VERIFICATION.json` | 54 候选、648 推理行；含普通势场/多项式匹配控制，保留 OOD 与时钟失败 |
| 已封存鲁棒头后续 | 同家族 `robust_head.py`、`run_robustness.py`、`verify_robustness.py` | 基线提交有 `robustness_results/FIT.json`、candidates、seals；该提交没有 EVALUATION | 父代理本轮完成新的 756 行推理及独立复核，必须记为本轮新结果；没有借此重新拟合旧候选 |
| 解析 recurrent 与 finite flow | 同家族 `theory/{reset_operator.py,finite_renewal.py,finite_flow_grad.py}` 与三个 test 模块 | `operator_results.json`、`finite_renewal_results.json`、`finite_flow_gradient_results.json` | 常系数有限时间、renewal、JVP/VJP 结果已存在且 source hashes 核对；旧 EXECUTION_RECOVERY 的“待运行”已过时 |
| 状态闭合与可编辑子空间 | 同家族 `theory/state_closure.py`、`weight_edit/{analytic_weight_edit.py,audit_frozen_matrix_gate.py}` | `MATRIX_GATE_FINDINGS.md`、`matrix_gate_results.json`、测试结果 | 两价格矩不能闭合未来 first-passage；54 个设计矩阵满列秩，精确保全全部旧键的该线性头非零编辑不可行 |
| fit53 表示/可观测性 | reset 家族 `fit53_observability/{study.py,verify.py}`、`fit53_encoder_contract/{rank_audit.py,verify_rank.py}` | 各自 exact certificate/报告；`LATEST_FIT53_REVIEW.md` | 有限模型的可观测性和秩证据；实际固定 Q 块已有直接编辑正例，不能再称完全没有正例 |
| 文献程序复算 | rollover 家族 `weightcode_replication/reproduce_scan.py` | `official_result.json`、`replication_receipt.json` | 固定作者程序和评估的复算；不是从任务自主搜索出新的全网训练方法 |

矩阵覆盖入口的作用域。完整逐文件明细在 JSON 目录清单中，未将重复 source snapshot、failed source、validator 副本和 NPZ 片数当成独立实验次数。

## 3. Rust ↔ Python 路径与字节闭合

### 3.1 原生 shadow-readout 的历史 Python producer 没有进入这两个树

`codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs:304–309` 固定要求 `LegacyStepInitialActiveRisk` 及 `qualification/hcsn_streaming/backend.py`、`qualification/hcsn_adaptive/batched_flow.py` 的历史 SHA-256。它的 fixture `codex-rs/hepta-neuron/tests/fixtures/hcsn-readout-contract.json` 总计列出 12 个 Python provenance 路径，全部不在 main 或 research 的完整 Git 树中：

- `qualification/hcsn_adaptive/{__init__.py,batched_flow.py,budget.py,finite_control.py,flow_semantics.py,impulse_execution.py}`。
- `qualification/hcsn_streaming/{__init__.py,backend.py,backend_tests.py,request.py}`。
- `qualification/hcsn_training/{__init__.py,population_generator.py}`。

这是 producer 重建与出处闭合缺口，不是 Rust 的动态文件打开错误：Rust 加载器比较已封存的哈希字符串和图合同，并不在运行时执行这些路径。该 reader 只接受七个特征及冻结 flow；不能把本轮四单元/旧八单元全分布新网络直接改名塞入此旧合同。需要新增真实 schema、状态/精度/时钟语义、参数和训练规则绑定，然后完成训练产物到原生消费的整链回读。

### 3.2 原生 phase 读取链确实存在，语义不同

`codex-rs/hepta-neuron/src/hcsn_pen_phase.rs` 实现 HCSNPD01 24 单元标量 FP32 相位模型；`codex-rs/hepta-agentd/src/hcsn_pen_model.rs:37–55` 将它固定为 raw-u8 8×2、24 cells、10 logits、analytic-hit-reset、`dt=0.2` 的 native CPU 合同。fixture 文档明确只保留八个原始 test 行，并记录原全测试 scalar/ATen 最大 logit 差及一个类别平局，不能将标量 reader 迁移检查夸大成任意设备数值等价。

`codex-rs/hepta-neuron/src/continuous_time.rs:1–6,116–118` 明确是 interval planning/时钟与 backend state digest，不是数值核，也不自行持久化/校验 tensor 内容。`population_v2.rs:1–7` 是不同的 Q24 population competition 机制。二者的文件名不能作为 active-density HCSN 内核已接入的证据。

`codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs:95–135` 已有真实发布约束：逻辑 cells 2–16、完整 optimizer steps/gradient parameters/cells、非空 gradient digest，并要求 learning rule `TaskLossBackpropagation`。直接 ridge/LP 编辑不能伪装成这一 BP 规则；需要单独诚实的学习规则及证据合同。现有发布机制可以复用，它没有自动证明任意 Python 模型已完成原生闭合。

### 3.3 历史 manifest 字节一致性

对全部科学 JSON 递归提取有明确文件路径和 SHA-256 的引用，共 427 次引用，按完整路径、父目录相对路径、已归档精确副本和分片拼接分别核验：

| 结果 | 引用次数 | 解释 |
|---|---:|---|
| 解析后的路径上精确匹配 | 241 | 当前树直接闭合 |
| 精确字节在已归档其他路径 | 67 | 包括原失败源码 `.py.txt`；不能误报成源码丢失 |
| 精确原结果以分片归档 | 2 | `result.json.parts` 按序拼接摘要匹配 |
| 唯一区别为末尾一个 LF | 99 | 早期结果 seal 与后来 SOURCE_BYTE_ALIGNMENT 的来源差异；不是数值算法变化，但严格复验仍须恢复原字节 |
| 树中未找到 | 18 | 三个 fullphase metadata 各引用同六个历史 preparation 源路径 |

最后 18 次引用涉及旧 `smooth_phase/followup_run/{build.py,PROTOCOL.zh.md}`、`smooth_phase/scalar.py`、`smooth_phase/conjugate_flow/flow.py`、`hcsn_stopped_voltage_20261201/deep-native-direct/{native_graph.py,native_contract.py}`。三份完整封存 launcher 和数学/训练 fixture 已存在，因而当前冻结实验的回放并不依赖现场重新执行这些旧 preparation 路径；从最上游重新构建 fixture 的出处闭合仍应补齐固定历史提交或精确源码归档。

99 次换行差异已由 `qualification/hcsn_rollover_audit_20261206/SOURCE_BYTE_ALIGNMENT.md` 解释。不能默许忽略来源摘要，也不能把这些纯文本差异当成 99 个科学算法错误。本轮继续执行的 17 文件 robustness bundle 是按其自身 seal 精确恢复、验证后才运行；此后续结果不受旧 seal 的换行差异冒名替代。

所有引用及分类见 `rust_python_reference_closure.json`。这是一份出处检查，不是自动 import resolver；未将目录存在等同于所有运行前提都满足。

## 4. 必须分层报告的能力状态

| 层次 | 实际已经具备 | 当前证据边界 |
|---|---|---|
| 源码/方程/梯度资格 | 原价参考、完整离散 active+age forward/adjoint、常系数有限时间算子、原移动壁 40 参数检查；本轮新 pilot 322 坐标全部通过 | 数值差分和离散守恒不是任意移动壁、变量系数连续 PDE 的解析解证明 |
| 小任务隐藏学习 | 旧八单元完整概率网络有三 seed、80 步 Adam；已有小相位 GPU 分类网络真实 BP | 弱固定 ridge 不能作为充分基线；新 pilot 必须独立报告强 frozen 头、实际隐藏变更与选中 epoch |
| 分布变化和内部时钟 | 已有 amplitude/timing/noise/mesh 的封存评估和失败；父代理本轮追加未重拟合旧候选的 756 行评估 | ID 好并不保证 timing、噪声或改变步长后好；非负、守恒与输出条件数是不同指标 |
| GPU 局部优化/算子 | 真实 T4 reset-mixture 同质量比较存在；normalized flux 有 Torch adapter 和资格 | 二自由度优化收益不是全 encoder/整网加速；不能从 closed form 推出 kernel 融合收益 |
| 旧全网络 GPU | 24 单元相位/共轭八臂 PyTorch 模型，真实 T4 两种子输出完整归档、各 5,680 项复核 | 第三种子未闭合；这是旧相位模型，非新完整概率 moving-boundary 网络；约束与负例完整保留 |
| 新完整概率 moving-boundary GPU 网络 | 本轮 staged 四单元模型为真实完整状态和全伴随，待父代理执行其 Kaggle 任务 | NumPy 在 Kaggle CPU 上运行仍是 CPU；尚需整个 full-law 递推、反向、batch/sequence 布局和数值门的 GPU 实现及测量 |
| 原生完整 probability 子步 | 相邻分支 `fd29c60b50bd730042a8ebcd3f3a63615504ad11` 的 `codex-rs/hepta-neuron/src/hcsn_population.rs` 有 26 active+2 age 的 FP32 Thomas/escape/reset 子步 | 该分支不属于此二树；它接收外部 rate frames，不含训练、非线性反馈、exp/tanh、候选采纳或整个新网络 |
| 多模态接口 | `multimodal_stem.rs` 有实际 Q24 仿射 projector、缺失模态 mask、摘要绑定；`shared_encoder.rs` 有单次 shared Encoder driver 合同 | 它们不是训练好的视听语言模型；48/85维 fit53、PenDigits 或小 Flickr8k 研究不能变成全模态大模型规模结论 |

旧 GPU 代码证据：`fullphase_operators.py:121–175` 定义 24 单元 CircleNet，`208–218` 验证多数臂 2,194 参数、full-bias tanh 为 2,230；`fullphase_experiment.py:123–139` 明确调用 `loss.backward()`、Adam 并记录 CUDA event 时间。局部 CUDA 优化 `gpu_experiment.py:17–20,68–130` 则只优化三混合权重。两个实验族不能合并为同一个“免 BP GPU 全网”结果。

多模态原生源码证据：`multimodal_stem.rs:1–7,124–178` 是确定性 Q24 仿射计算与缺失 mask；`shared_encoder.rs:143–150` 是具体 backend 必须实现的 trait。稀疏检出的相关 crates 里发现的 SharedEncoderDriver 实现为测试 driver，不能据此推断未检出的所有 crate 都没有别的实现；能确认的是研究新增 1,076 文件没有改动这个原生接口或提供新模型原生适配。

## 5. 剩余 blocker 应以可复验出口定义

1. **新动力学的定义和适用域。** 把学习控制器生成的壁与 He–Xiong 内生最优停止壁分开；说明绝对/相对状态、壁速度、物理 reset、完整 age law、边界跨越正则性。已有相关方程与本轮梯度资格，尚不能宣称任意耦合参数域仍有原金融解析解。出口应是明确假设下的方程/证书或诚实的数值近似边界，而非增加一个名称。

2. **完整状态任务学习及必要性。** 本轮新四单元 moving-boundary pilot 增量是真实隐藏任务训练，matched current-control 与强 frozen-head 已预声明。出口是三 seed 全部 attempts、全部预测和参数块变化，明确选中 checkpoint 是否实际用到隐藏训练。无需先承诺获胜，但不能用零训练梯度测试代替任务结果。

3. **误差与鲁棒输出。** 长时、分布变化、时间/空间网格、FP32 的共同风险必须落到输出误差和 head conditioning。旧结果的失败是真实 blocker；单步正性/守恒不足。可执行出口为固定候选、同物理输入的 clock views、独立 dense/别算法回读、训练数据限定的稳定化和新封存 holdout，保留不改善的对照。

4. **研究模型到原生消费。** 补齐确切模型/完整状态 schema、时间与 delay 语义、数值精度、参数数组、预测/事件合同和 training-rule 身份；完成同一冻结候选 Python→原生 round trip 与 invalid/stale/revoked 输入处理。现有 seven-feature shadow、HCSNPD01 和新 moving-boundary 不能共用一个未经区分的模型标签。上述 12 个历史 producer 路径的固定来源也应可重建。

5. **整个新网络的 GPU 实现。** 从完整 law 的并行 batch 三对角求解和转置求解开始，保留 escape/reset/age/boundary 全路径，做真实性检查、数值和完整任务质量门。报告 H2D、kernel、BPTT/scan、内存、checkpoint、warmup、端到端训练 cost。旧相位 CUDA 和局部 mixture CUDA 是有价值先例，尚未实现这一出口。

6. **有限编辑与一般信用分配。** 保留已经成立的 ridge、QP/LP 和 #8030 固定 Q 块正例；不再误报“没有任何直接编辑正例”。隐藏 dynamics/encoder 的目标如何由未知任务取得、是否可表示、保留约束是否留有非零方向及总成本仍缺一般解决方案。满列秩精确保全限制不能用算法名避开；允许近似保留、增容或改变旧键约束时须重新明示任务。

7. **模型比较和多模态规模。** 需要真实模态 tokenizer/stem、异步时间语义、数据与 split、长程检索/选择记忆、同参数/状态/训练 token/更新/质量门、强 attention/SSM/SNN 对照和重复设备计时。原生接口和小任务是工程基础，不能提前填为通用优势、能耗优势或更快预训练。

8. **历史资源事件与科学结果齐套。** 原 fullphase seed65029 的 provider 提交效果未知是一个历史结果闭合缺口，应先查原 run/job，而不是盲目重复提交。它不妨碍独立的新 sealed 任务；父代理已确认新的 Kaggle 路由可用。Colab 的 allocation-unknown 也须依据实际观察处理，不能把名义 GPU 配额、任务 COLLECTED 或报告文件存在当成训练成功。

这些出口分别衡量机制正确性、已执行学习、分布鲁棒性、原生集成、GPU 工程和大模型能力。某一层已经通过，不应被反复重跑当成下一层完成；下一层尚未通过，也不应抹去已经取得的真实结果。

## 固定源码与结果索引

- 主运行时：[main 494689d](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/494689d10dde0883f9140b9ed6c42f1c97833fac)。
- 研究基线：[research 594175c](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/594175c2801328694e706738ce84b86462d2a581)。
- 新旧全概率任务：[dynamic_network](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/594175c2801328694e706738ce84b86462d2a581/qualification/hcsn_continuation_20261205/dynamic_network)。
- 历史真实 GPU 网络：[fullphase 源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/594175c2801328694e706738ce84b86462d2a581/qualification/hcsn_reset_identification_20261204/reports/fullphase_replay_20261204)。
- 历史 GPU 网络独立回读：[recovery summary](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/594175c2801328694e706738ce84b86462d2a581/qualification/hcsn_reset_identification_20261204/reports/fullphase_artifact_revalidation/RECOVERY_SUMMARY.json)。
- 相邻原生概率子步：[hcsn_population.rs at fd29c60](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fd29c60b50bd730042a8ebcd3f3a63615504ad11/codex-rs/hepta-neuron/src/hcsn_population.rs)。

完整清单与引用闭合是本次新生成的审计证据；没有运行新的训练，没有改动任何已有仓库源文件，也没有改动已封存的 `moving_boundary_task`。
