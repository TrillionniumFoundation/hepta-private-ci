# Cell、轨迹、Circuit 与评价的版本化源码图

本记录区分当前 main、独立研究分支和新反馈修复分支。完整分支/树索引不等于逐行审完所有历史。本轮确认以下路径，不把独立成果合成一条并不存在的全自动生产链。

## 1. 七类职责的准确名称与版本

Rust 枚举来自当前仍保留的 `work/cell-differentiation-complete-20261105`，commit `f83e9323d9f402efa9590b73b4ab402b9fb5af77`，路径 `codex-rs/hepta-neuron/src/cell_roles.rs::CellFunctionalRoleV1`。

| Rust角色 | 中文职责 | Python标签 |
|---|---|---|
| PerceptionEncoding | 感知与编码 | PERC |
| MemoryAssociation | 记忆与关联 | MEM |
| PredictionSimulation | 预测与模拟 | PRED |
| DecisionCoordination | 决策与协调 | CTRL |
| ActionGeneration | 动作生成 | ACT |
| VerificationMetacognition | 验证与元认知 | VERIFY |
| LearningDevelopment | 学习与发展 | LEARN |

Python 可执行 population 集成来自 `research/cell-audit-integration-20261208-043f`，commit `3ade4c445f1994baae54ef4988320e32a5e3a98a`，路径 `scripts/hepta_cells/population.py` 和 `population_owner.py`。标签顺序为 PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN。shared_semantic 家族允许 PERC/MEM/VERIFY 与 shared_head；stateful_temporal 允许 PRED/CTRL/ACT 与 GRU/diag_ssm；deterministic 家族允许全部标签及 retrieval/rule_verifier/numerical/tool_wrapper。CfC 和 HCSN 的独立研究不能自动视作已被该 registry 接受。

该 pilot 的 PopulationPlan 要求7—128个实例、覆盖七标签，默认2个可塑逻辑实例、显式上限0—3。这是一个冻结实验配置，不是研究并发配额，更不是每小时任务次数。角色不等于模型、进程、能力类型或权限。Python owner 实际检查类、bundle、owner、epoch、可更新部位和未消费观察；新版本采用后其他旧epoch run不能继续采用后继。资格回调仍由可信宿主提供。

当前 main `7b19b2269f57776d464d0f5364dd601a2765ba2b` 的树中没有上述 `cell_roles.rs` 或 `scripts/hepta_cells/population.py`。因此准确说法是“七角色研究分支有真实实现”，不能说“当前main已统一包含七类生产细胞”。

## 2. 当前 main 已真正接上的有限训练路径

主线存在有限的 Agentd terminal learning 路径，不能概括成只有记录或mock。

| 段落 | 当前main路径/入口 | 已接线行为与边界 |
|---|---|---|
| 认证决策和结果 | `hepta-agentd/src/intelligence_product_runner.rs::append_decision/append_outcome`；`hepta-learning-ledger/src/production.rs::LedgerWriter` | 生产owner维护认证因果记录和当前cut；不凭调用者填写非零digest制造真实结果 |
| 共享来源 | `hepta-agentd/src/shared_terminal_cell.rs::AgentdSharedReplayHostV1` | 通过Memory的Replay许可读取精确owner/identity/revision/content，训练/装载/使用都重验；同文本不同来源不等价 |
| daemon启动 | `hepta-agentd/src/config.rs::with_shared_terminal_runtime`；`runtime.rs` | 配置默认None；显式配置后启动这一代Agentd的真实owner |
| 运行请求 | `hepta-agentd/src/shared_terminal_runtime.rs::run` | 支持Freeze、Train、TrainBound、Publish、Load、Predict；复用生产intuition sink的唯一writer |
| 数值训练 | `hepta-bellman-operator/src/owner_terminal.rs::freeze_terminal_cell_from_owner_v1/fit_terminal_cell_from_owner_v1` | 从认证Decision/Terminal Outcome提取动作和目标，再调`fit_tabular_operator_strict_v2`；不是外部传入的任意标签 |
| 额外来源绑定 | `hepta-agentd/src/shared_terminal_bound_training.rs::fit_bound_from_source` | 核对原Generator签名的Decision Replay关系，保留原生产Decision来源支持 |
| 发布/后续使用 | `shared_terminal_cell.rs::publish/load_published/predict_published` | 走已有artifact owner并重验来源和ledger；这些动作不自行选择生产发布或执行外部效应 |

数值profile明确是 **constant-state terminal-value tabular baseline**：≤4096源记录、≤128动作，要求同objective、run_snapshot和候选动作集合，结果必须terminal且单位一致，目标不是缺失/待定结果的默认零。它证明真实数据—训练—持久模型—使用链可以成立；它没有覆盖一般外部agent文本/工具轨迹到任意神经Cell的持续学习。

另有 `hepta-memory/src/h7_trajectory_store.rs` 的持久资格轨迹入口，其production/效应标志均为false，拒绝Feedback、非零reward及propensity/support。`h7_feedback.rs` 是纯内存qualification oracle，允许有界反馈/信用/离线估计但明确不放松持久轨迹migrations 0008/0009。这与上面的独立生产ledger路径必须分开描述。

## 3. 神经计算、候选与Circuit的实际边界

| 层 | 固定版本与源路径 | 已有实现 | 尚不能由它推出 |
|---|---|---|---|
| 共享特征 | main；`hepta-neuron/src/shared_encoder.rs::SharedEncoderOwnerV1` | 一次Encoder forward，绑定encoder/input/feature/generation后共享给逻辑Cell | 两个不同encoder隐空间天然兼容；实际host driver无条件可信 |
| 轻量Cell | main；`hepta-neuron/src/cell_head.rs::CellHeadV1` | 有界Q24 affine action/value/uncertainty头，绑定固定encoder | 全foundation model、可训练共享backbone或跨教师表示自动对齐 |
| 可塑统计 | main；`hepta-neuron/src/plasticity.rs::accumulate_plasticity`及temporal/real_time_credit | eligibility与modulator投影到注册参数组，产生next-snapshot统计 | 任意eligibility就是任务梯度；模块自行读写权重或采用模型 |
| 候选owner | main；`hepta-agentd/src/plasticity_learning_producer.rs` | 真实非test façade提交parameter/topology候选；原owner重验独立证据和rollback anchor | 外部教师轨迹已自动生成候选、所有候选都净有用 |
| 执行Circuit | main；`hepta-automation/src/circuit_v2.rs`、`hepta-plasticity/src/topology_v2.rs`、`hepta-runtime/src/topology_execution.rs` | 类型化端口、DAG/显式延迟反馈、持久候选与授权代际替换 | WAN并行张量网络；当前activation一次选择推进一条next edge |
| 真native路由 | `50ce475aaa7ad687ad14091238a254eb1ac5ae8c`；`hepta-intelligence/src/cell_circuit_route.rs` | 实例化真实CellHead；固定共享encoder与generation，route/request/input/feature/有序roster绑定；只执行选中child | 全图可微、跨边界硬路由Lipschitz、未见任务优于普通强基线 |
| 动作语义修复 | `34b75b02f2846d37e6dc871722a379c20afd660a`，集成`a3782938127ebcf921c3201e004d523ccef6609e` | ordered动作labels、router margin/rule、child action规则入哈希output_schema；native loader/consumer一致检查 | 原生软件资格自动等于任务收益或生产全栈资格 |

native路由历史已有真实SQLite冷恢复及93项资格控制；既有96次3072D调用复用16个已暴露语义任务，不是96个新语义样本。所审router select8结果为4/8，与pooled和BP同为4/8，不能宣称优于强普通方法。当前main dense-calibrated-router final报告则新任务1564/1902通过数量门，但旧任务61项回退违反零退化门；该final已消费，不能调参后重用成独立final。

## 4. 新反馈/评价分支3ffe的增量

固定分支 `fix/learning-feedback-and-eval-contract-26fe`，head `3ffe1e370c2759322f6598b1221e11e7521f4c8e`。相对main共同祖先15文件、2013新增行。实际新增包括：

1. `hepta-learning-ledger/src/feedback_projection.rs::rebuild_terminal_feedback_v1`：从原LedgerWriter的当前已见证cut重建terminal反馈；缺失/pending/censored不变成零标签，预检查全部记录后才调用fold，纠正/撤回要求fresh cut再从seed重建。整ledger≤4096记录，回调要求确定、有界、无外部效应；Rust不强制pure，禁止效应不能回滚。它不是无限streaming cursor或exactly-once外部训练器。
2. `hepta-intelligence-eval/src/artifact_product_runner.rs`：借用不可变≤16MiB实际候选/基线bytes，连同generation/runtime/adapter语义绑定冻结plan；先消费holdout再把bytes交可信host provider，返回身份不符拒绝。宿主仍负责真正解码、推理、权限、随机种子、环境和预算；hash不证明已执行。
3. `hepta-intelligence-eval/src/risk_budget.rs`：原CAS journal上累计family_alpha_ppm，一campaign一binding；只允许单项append或更高fence原历史takeover，拒绝同fence no-op、reset/batch和超额，provider失败不退款。实际统计保证仍依赖条件有效的单次界、唯一campaign及没有绕开wrapper，不是无限e-process。

全仓对三项新API的符号查询只找到定义、导出和测试，没有生产daemon调用点。artifact测试明确使用synthetic OPE fixture，其payload为`b"candidate model"`/`b"baseline model"`。这些是有意义的所有权/恢复/字段绑定软件证据，不是已运行的神经模型推理。对应测试包含真实文件CAS、进程退出及冷恢复控制，但本轮只读审查这些既有测试，没有把它们记成新执行通过数。

生产评价合同也明确分层：`ProductEvaluationRunnerV1`有sealed estimator/holdout消费/持久publication链；`evaluated_shadow.rs::run_evaluated_shadow_v1`与cross-owner terminal要求sealed资格和实际artifact绑定；普通Agentd `intelligence_evaluation.rs`及`plasticity_product.rs`仍使用较弱的signed V2证据。不能把某一强入口保证推广到整个仓库。

## 5. 外部教师在线学习仍缺的具体接线

已存在真实owner、特征共享、轻量头、有限训练、候选、拓扑和独立评价组件。用户目标仍要求：可授权的外部agent适配器捕捉可见输入/输出/工具参数与结果；可重放且不泄漏future的状态/动作语义；教师轨迹与学生自身访问状态的覆盖机制；真实terminal反馈与选择倾向来源；学生参数/状态更新及current epoch迁移；冻结联合Circuit后完整成本和未见任务评价；真实task效用与Chain奖励的结算绑定。不能用H7资格oracle或新feedback纯重放接口替代这些消费者，也不能否认主线窄terminal链已经存在。

新增数学推导见`router_gain_derivation.zh-CN.md`：softmax完整增益≤max专家增益+专家直径×pairwise logit增益/(4τ)；共同参考残差、延迟history与epoch漂移均显式计入。这个结果补强Circuit验收前提，不构成当前模型已经满足它们的声明。
