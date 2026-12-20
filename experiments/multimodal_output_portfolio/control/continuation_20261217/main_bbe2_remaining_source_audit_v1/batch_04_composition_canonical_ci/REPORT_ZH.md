# 固定 main bbe2 第四批：组合资源、canonical owner 与 CI 消费边界

## 1. 结论与范围

本批新增全文静态阅读 **22 文件、7,693 行、289,289 B**：19 个按路径分类的实现候选与 3 个 workflow。完整前文继承 186 个去重文件，本批后 **208 是全文阅读文件数，不是全仓功能验证数**。本包没有运行产品源码、Rust/Python 测试、模型、AST、solver、H、CI 或修改 Git ref；唯一执行的是附带的纯保存源码身份 reader，121 项均通过。

固定仓库 `TrillionniumFoundation/hepta-private-ci`，commit `bbe2f802c42748a3fbc53ad04937058f0dc459d9`，tree `620a80deab45f92a0787461bcfd299b4ef337e26`。前包 inventory/Neuron/plasticity/native-provider 范围不重复计数。Neuron 仍为 **50/50 实现全文已读，51 个独立测试/支持文件和 4 个 examples 未读**；本批没有把这些缺口抹掉。

本批未确认新的、可直接修改的生产缺陷；也没有创建 patch。确认的是实际调用边界：生产 canonical 链已经消费真实 owner 算法，但各 owner 的数值材料仍由受信 host 独立提供；NDU 结果摘要、Q24 router、逻辑驻留池和参考 microbatch 均不能自动补成完整四模态生成质量法则。既有研究分支坐标准入修复不在本包重做，旧 23c1 候选仍撤回。

## 2. 逐文件全文范围

“实现候选”是 inventory 路径分类，不自动证明该文件编入默认 target 或存在生产调用。每项全文范围、独立 SHA256、固定 Git blob 和简要语义见 SOURCE_MANIFEST/READ_LEDGER。

| 路径 | 固定 blob | 行 | B |
|---|---|---:|---:|
| `codex-rs/hepta-infer-worker-host/src/composition.rs` | `4bcd105edea9d89dd68500c935cfac0f214f872c` | 656 | 23363 |
| `codex-rs/hepta-infer-worker-host/src/neuron_microbatch.rs` | `ff31386c185bd3d7001d00680dbc79ad796f527b` | 551 | 20797 |
| `codex-rs/hepta-infer-worker-host/src/bin/hepta-neuron-microbatch-qualification.rs` | `03c889d20fbf55bfae52e9bb5b8679613cab71a3` | 229 | 9445 |
| `codex-rs/hepta-intelligence/src/lib.rs` | `6015026bfd07cb98a3cb62f9da044921f9e73065` | 361 | 13785 |
| `codex-rs/hepta-intelligence/src/canonical.rs` | `c2c55e42fd4045bba7727f4546349aaf8ddc4238` | 773 | 26286 |
| `codex-rs/hepta-intelligence/src/cell_circuit_route.rs` | `fb5986c9de97e1a3f2b24b7363a44b9e8cd76d3e` | 297 | 10511 |
| `codex-rs/hepta-intelligence/src/neuron_runtime.rs` | `d8ec317e73cf73b8e971654d977ca436053a018f` | 29 | 975 |
| `codex-rs/hepta-intelligence/src/pipeline.rs` | `1230d9b7c5ce8882451eb4c04065534e987863c5` | 901 | 30121 |
| `codex-rs/hepta-intelligence/src/pipeline_v2.rs` | `0dbc20e5eb0dbee8775d8cc2a74577db13bf05b4` | 191 | 6409 |
| `codex-rs/hepta-intelligence/src/pipeline_v3.rs` | `15c1e916832d014c70feaadfca899fb842580a03` | 103 | 3048 |
| `codex-rs/hepta-intelligence/src/objective_run.rs` | `e06168476c00792fa1780cb0443e30042b0a2d84` | 219 | 9167 |
| `codex-rs/hepta-intelligence/src/capability_snapshot.rs` | `af2d79364efe346ec58aaff7aac3dc60031e457a` | 222 | 7904 |
| `codex-rs/hepta-infer-worker-host/src/final_use_authorizer.rs` | `1a59a211111a8cc62743ee505384f942116c5fcc` | 547 | 20205 |
| `codex-rs/hepta-agentd/src/intelligence_product.rs` | `1781996175ec7f16f44b9f58ac3e2c2bd41358af` | 743 | 28456 |
| `codex-rs/hepta-agentd/src/intelligence_product_runner.rs` | `d287cb7a77a06cf906252e1311bfd3f53fb74114` | 411 | 18121 |
| `codex-rs/hepta-agentd/src/intelligence_ingress.rs` | `ffbe3b17e4dd1926ba87dfeea7764c9b30ff08e4` | 134 | 6023 |
| `codex-rs/hepta-agentd/src/intelligence_evaluation.rs` | `4f749517724ed408ee7b089f061f8e9224cbaef6` | 161 | 6483 |
| `codex-rs/hepta-agentd/src/objective_runtime.rs` | `1bbc54f28975f1939e280148407cb366ef4408ff` | 652 | 26298 |
| `codex-rs/hepta-agentd/src/objective_host.rs` | `478d3320838dd4b099613348785e4f7ff7b1a145` | 76 | 2740 |
| `.github/workflows/hepta-inference-maintenance.yml` | `f260bd655d0efc9b67daebb3ab24541482caff68` | 164 | 8025 |
| `.github/workflows/hepta-gap-agentd-process.yml` | `18a6d4e1108482653ff7560d9e64d91649e41236` | 199 | 8794 |
| `.github/workflows/hepta-browser-agentd-composition.yml` | `1c856bc9231633413cadb9b7f70e8fcfdb14d8d8` | 74 | 2333 |

## 3. 组合驻留与 microbatch：实际做了什么

`hepta-infer-worker-host/src/composition.rs` 的 SharedEncoderPool 使用 encoder/weights/tokenizer/preprocessor/normalization/quantization/runtime/device 八个身份组成共享键；每 Cell head 保持私有身份与声明字节，加入/删除使用 checked arithmetic 和引用计数，fanout 拒绝重复或跨组合的 Cell。这里的 `encoder_loaded` 是“首次逻辑注册”的回执字段，**没有执行模型加载**。聚合的 encoder/head bytes 是调用者提供的逻辑驻留声明，不是进程 RSS、峰值 working set、GPU 使用量或 cgroup 硬上限。不能拿这一段单独证明推理运行只占给定内存。

`neuron_microbatch.rs` 冻结 Q24 特征、请求/预留/Cell 身份、参数/编码器/代际、deadline 与 NDU 摘要。实现检查维度与范围、计划容量、结果形状和同一身份，持久写入 execution intent 后才调用 backend，终态 metrics 同步后才形成回执；未知执行与重放有独立限制。资源字段为 Option 时以 measurement mask 保留“未测”语义，编码中的占位 0 不等于实测零成本。

无授权的公开 `run_reference` 接口使用固定 `ReferenceNeuronBatchBackendV1`；它复制输入驱动并返回约定参考预测，不是任意自定义模型执行口。自定义 `run_authorized` 则通过 `final_use_authorizer.rs::with_authorized_neuron_batch` 的既有 `claim` 与 `with_verified_effect`，绑定具体计划。该桥实际调用已有 FinalUseAuthority，未在本批新增权限机制或修改密码算法。

`final_use_authorizer.rs` 也真实实现 native turn/start 的独立 Unix issuer 交互、受保护配置、长度/超时界、revocation 同步，以及可选 Linux process/executable/cgroup/boot 观察前后绑定。**issuer/host 仍负责决定是否签发相应业务 grant**。plan 中有 NDU digest 不意味着这个 worker 又计算或认证了四模态质量法则。本结论是责任与数据类型边界，不是绕过演示或缺陷利用结论。

`hepta-neuron-microbatch-qualification.rs` 是显式参考资格程序：64/256/1024/4096 个逻辑 Cell 按上限拆批，固定特征与参考 backend；它可在实际执行时观察 host CPU/RSS，并输出明确的参考范围。源码保留 model accuracy 未知、production acceptance 未建立。本次仅读正文，未执行该资格程序或把它作为真实模型质量证据。

## 4. 实际 Q24 Cell 路由与共享语义

`cell_circuit_route.rs::evaluate_route` 确实调用 immutable native `CellHeadV1::evaluate`，不是接收任意外部 logits。构造阶段约束 branch 数等于 router action width，Cell/edge 身份唯一，encoder/generation/input width 一致，child output width 一致。

route 使用 action logits 的最大值，等值时取冻结列表中最先者；显式 margin 版本还要求胜者超过其余项所需间隔，native uncertainty/abstention 则选择 abstain edge。随后 `evaluate_selected` 复核 policy/request/input/feature/roster 与 encoder/generation，只计算同批中已选择的 child。

这条数值路径不是 D16/Hamilton 计数策略，不是 P50 全策略混合，也不保证 independently trained latent spaces 有相同语义。输入/输出 schema digest 是声明的契约身份，源码注释本身也保留这一限制。宿主负责在 child 计算前持久记录路线并另行授权后续副作用，不能把本数值结果当部署许可。

`hepta-intelligence/src/neuron_runtime.rs::run_neuron_tick_v1` 是真实的薄包装，委派已绑定的 InferenceControlModelPort 给 NeuronRuntime tick；它不制造任何 owner、当前性、质量或成本事实。前包已读的 runtime 与 provider 保持原范围，不因这条 wrapper 重计覆盖。

## 5. Canonical 生产链已存在，不能与 shadow 混为一谈

固定 bbe2 的 canonical facade 有七个 required owner：objective.compiler、utility.ndu、neuron.runtime、prompt.optimizer、intuition.policy、context.compiler、learning.eval。它验证 coherent snapshot、owner generation/implementation/key/epoch、revocation frontier 与冻结候选集合；调用次序沿已读 `canonical_continuation.rs` 保持 objective → utility → neural → prompt → intuition → context → evaluation。本次没有交换 collect/evaluate 顺序。

新增完整阅读的 Agentd 真实 consumer 是：

1. `objective_runtime.rs::submit` 认证有界结构化 ObjectiveStart，调用 `compile_and_publish_objective_run_v1`，经真正 DurableRunStartJournal 持久发表/读回，更新 replay frontier，随后再次复核当前 trust。
2. 已在第二批全文读过的 `state.rs::start_canonical_intelligence` 检查当前 RunStart/Fleet/fence，调用受信 `provider.build(identity, record)` 并验证返回身份。
3. `intelligence_product_runner.rs::prepare_for_run_start` 保留同一 durable generation/fence，通过最多四槽的 blocking worker 调用 `prepare_intelligence_run`。
4. `intelligence_product.rs` 的真实 CanonicalOwnerPorts 分别调用 Objective admission、`evaluate_candidates_with_policy`、`sparse_tick`、prompt optimizer、calibrated intuition、context compiler 与独立 signed evaluation。
5. 返回前与 run/context admission 前重查当前性，随后由 Agentd run coordinator 接受精确 envelope；物理 dispatch 仍是另一个既有授权/执行边界。

`AgentdConfig::from_process_environment` 在已读固定源中把 runner/provider 默认设为 None；显式 host 配置可以附加它们。现有 `state.rs` 同时要求正确的 intuition serving profile，并在半配置状态报错，不能把“缺一个 provider”解释成有意绕过生产准入。当前普通 main 的可选 runner 配置也不能替代 host provider。这里报告固定 bbe2 的已读路径，不泛化成所有 integration/research 分支均无该实现。

关键数值边界见 `AgentdIntelligenceOwnerInputsV1`：utility_contributions/profile/policy、neural_config/tick/previous、intuition_request、prompt/context/evaluation 材料在入场时已分别提供。真实 `evaluate_utility` 计算 NDU candidate receipt，向 canonical 链返回 `evaluation_digest_v2`；`collect_neural_signal` 则要求预先提供的 `tick.ndu_digest` 等于该 predecessor。它没有在本函数中把本次生成 payload、counterfactual chance branches、完整 posterior 或 32 个原 quality floor 构造成新输入。

这不是“canonical 没有 consumer”：consumer 与实际算法调用均已找到。剩余原目标接线需要生产者真实给出相应数据，并保持 actual cost、clock、owner、support/law 的来源。不能用摘要代原始事实、把一条 completed observation 扩成未发生分支、把参考 Q24 output 当四模态 decoder 结果，或把研究 Python 完整树 floor 与 Rust 局部 promise/shadow 等同。

## 6. 预算、当前性与学习事实的边界

canonical 类型中的 per-stage budget 是声明并向 owner 传递的限额。Agentd 每个 owner 调用后量实际 Instant elapsed，并有总 await timeout。blocking worker 的 semaphore permit 保留到实际工作结束；timeout 后计算可能继续，但结果被丢弃且 worker 没有 dispatch/ledger 能力。故不能声称同步 owner 一旦超时就被硬中断，也不能据这段推断物理资源组的总上限。

`intelligence_evaluation.rs` 真正消费独立签署的 evaluator evidence，并绑定 run/objective/snapshot/context/candidate-set/selected candidate 与当前 evaluator。这里使用既有验证库，不做密码分析。eligible-for-independent-selection 仍不等于模型部署或 raw media quality 重新评分。

`intelligence_product_runner.rs` 的 legacy Decision/Outcome append 方法受 `qualification-legacy-learning-write` feature 限制，使用 qualification journal append 并保留 indeterminate exact replay 对象。本文不据这些方法存在宣称默认生产学习已经完成，也不把学习评价摘要当 real terminal observation。

`objective_run.rs` 实际校验 native objective semantic bytes 与协议投影一致，保存显式 abstain 或冲突，并通过 sealed owner journal 发表；成功返回只证明该 journal 契约下的 durable run-start，不产生模型调用许可。

本批还全文读了 `objective_host.rs`。在已读固定 Agentd lib/main 根中，该旧文件没有作为本次 ObjectiveStart 模块挂接；当前实际链是 objective_runtime/state/runner。本文不因此声称全仓无任何 path/include 消费者，也不把旧字段与当前类型差异报告成已编译产品 bug。它仍计入全文已读文件，而不计作已验证生产 consumer。

## 7. 三个 CI 入口读到的准确范围

| workflow | 声明的验证范围 | 本批不能推出 |
|---|---|---|
| hepta-inference-maintenance.yml | source-head/PR prospective merge 身份；infer-core/types owner tests、format check；可选文件历史规模资格；保留 source input/command evidence | fixed bbe2 已运行或通过；全部 helper 脚本已全文审完；真实 multimodal quality 成立 |
| hepta-gap-agentd-process.yml | derived checks、owner formatting、typed catalog、Linux/macOS process suites；显式 plasticity/lifecycle tests；特定资格 feature；lint/clean checkout | source test 名称等于实际 pass；qualification-cognitive-write 等于默认产品启用 |
| hepta-browser-agentd-composition.yml | pinned exact source 的 JS private-parent/worker-driver tests，browser_servo tests、named bin check、lint/clean checkout | 完整 neuron/encoder/plasticity 质量或端到端 NDU 性能结论 |

三者都是 workflow_call/workflow_dispatch 定义；自动 fan-out 由另外的 aggregate workflows 所属。这里未触发、查询或取消任何 CI。workflow 声明里的第三方 action 固定 ref 与工具版本只按源码记录，不重装、不验证当前发行状态。

## 8. 可实施方向与未读范围

当前最有价值的后续不是再添加同名 shadow wrapper，而是沿已读 host invocation/provider 的实际构造点核真实 input producer：它能提供哪种单位的 settled/prospective cost、实际时钟/owner epoch、哪些 raw output 和候选 support，以及谁生产 utility/intuition 使用的数值。若新的 producer 尚无这些原件，应明确 unknown 或拒绝相应完整组合，不能补零或猜质量。

目前只确认边界，未提出会覆盖其它分支已修接线的源码变更。下一批优先查看实际 Group/Cell composition、caller 侧 utility/decision 材料生产及未读 qualification/CI helpers；测试与 example 单独列账。

本批后，完整 inventory 中仍未全文阅读：全仓实现候选 **4,101**、测试/支持 **2,037**、examples **57**、workflow **61**；49 个 Hepta crate 中实现候选 **715**、测试/支持 **585**、examples **24**。优先 16 crate 尚余实现候选 **220**、测试/支持 **274**、examples **9**。vendor、generated、saved results 与资格样本未冒充自研实现覆盖。

检索工具此次返回索引 revision `a7c6c37848ffaddba8f4addd808c4a97945b3975`，仅用于定位路径。所有本包结论均以固定 bbe2 的完整文件为准；空搜索不作为“不存在”证据。没有新增产品运行负记录；SOURCE_MANIFEST/IDENTITY_CHECKS 只证明字节身份与阅读覆盖算术，不证明功能通过。
