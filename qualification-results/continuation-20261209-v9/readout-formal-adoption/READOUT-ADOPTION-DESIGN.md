# 3073 参数 readout 的正式采用连接

## 当前源码依据

这份设计以 `17a0511ddcde014164268341f8b447d56a5b0a19` 的完整源码图为基准。该提交新增显式 Python 部署输入，以下 Rust 源与父提交 ef9 的字节相同。17a 的实际 CLI 构建正在运行，正式采用入口尚在设计阶段。

| 现有接口 | 已有责任 |
| --- | --- |
| `ResearchDecisionReadoutV2` | 分别通过 FreshGen2、SelectedGen3 的真实冷解码器读取完整产物、manifest、Dataset 与祖先 |
| `ProspectiveProgramCaptureV1::freeze_original_ips_evidence` | 从原 signed Decision、Outcome 和当前 Memory 生产独立 Evaluator 签名的完整 Dataset，以及两个冻结策略的 IPS/SNIPS 输入 |
| `prepare_self_evolution_selection_v2_unix_millis` | 校验真实纵向评估、冻结计划、Dataset、当前 ledger、角色分离和原时间窗口，返回 opaque preparation |
| `ResearchLearningNamespaceV1::selector`、`FileSelfEvolutionSelectorV2::select` | 对真实 preparation 和独立评估 Dataset 再核当前 writer，再保存 Selector 原签名及 admission 结果 |
| `ArtifactSelectionVerifierV1::verify`、`load_selected_candidate` | 验证独立 Artifact 选择签名与当前 head，允许精确、可重新校验的不可变产物读取 |
| `RegistryMemoryAuthorityV1::dispatch_readout_model_v1` | 在同一真实 Registry 中联合验证 Memory 与新 ModelUse，并进行一次实际模型 dispatch |

现有普通 readout 命令已经能够训练、发布、冷恢复、申请下一次真实 ModelUse，并执行下一任务。其实际结果保留 `NO_ADOPTION`。独立选择资格目前有库级生产接口，3073 参数 readout 还缺连接该资格与持久选择引用的普通入口。

## 需要分别绑定的对象

| 对象 | 绑定内容 |
| --- | --- |
| 候选模型 | artifact ID、generation、完整 payload SHA、readout SHA、完整 manifest SHA、全部祖先、训练 Dataset 集合 |
| 独立评估 | 冻结计划、任务级独立单位、候选与原模型两套实际输出、预算及总成本、校准、旧能力、时间窗口、独立 Evaluator 与 Observer |
| 采用决定 | 原模型和候选的完整身份、独立评估 Dataset、原 Selector 签名、选择摘要、有效期、当前 trust、原 operation ID |
| 下一次使用 | 新任务输入、当前选择引用、新 Memory 与 ModelUse、实际 Registry 和 SQL 前驱、独立 intent、预算、期限、结果和原反馈 |

readout 的 `ArtifactManifest.support_digest` 当前等于完整 manifest 摘要。其训练 Dataset 存在完整 V2 manifest 内。`SelfEvolutionSelectionReceiptV1.dataset_digest` 表示独立评估 Dataset。连接实现必须逐项验证这三个对象。

现有 `PinnedCognitiveRanker::load_evaluated` 要求 `Policy` 和 `TabularPayloadPinV1`，并把 support 直接绑定评估 Dataset。3073 readout 的 `Model` 产物应复用现有 readout 冷解码器，并在其外层接入独立选择资格。

## 最小调用关系

```mermaid
flowchart TD
    T["原训练与真实发布"] --> M["readout 完整 manifest 与祖先"]
    H["前瞻冻结的独立任务与成本"] --> E["独立 Evaluator 与 Observer"]
    M --> P["prepare_self_evolution_selection_v2_unix_millis"]
    E --> P
    P --> S["FileSelfEvolutionSelectorV2.select"]
    S --> A["持久采用引用与原 operation 恢复"]
    A --> C["新 PID 冷读取已选 readout"]
    C --> U["当前 Memory 与新 ModelUse"]
    U --> X["有界动作执行与独立 Outcome"]
    X --> H
```

动作执行继续使用现有 `BoundedRegisteredSoftwareExecution` 的单次上下文、Evaluator attestation、FinalUse 和 Observer。模型采用资格绑定 readout artifact。动作层 Evaluation 的 candidate ID 则绑定当前软件动作。两份证据在下一任务收据中按各自真实对象关联。

## 普通入口的最小实现范围

1. 增加一个独立的 readout 采用请求。输入是已冻结的真实候选、独立评估原件和当前合法 owner 的配置，保存 create-only INTENT。资格 policy 和各阈值来自该轮已冻结评估计划。
2. 复用完整 Dataset 与 signed evaluation 的验证，调用原毫秒制 preparation 和 Selector custody。原签名一经产生即保存，后续 admission 失败独立记录。
3. 在原 readout owner 中增加带独立 floor/CAS 的当前选择引用。它绑定候选的完整 manifest、已核 Selector 原件和旧选择前驱。先写不可变内容，再推进当前引用，最后写 RETURN。
4. 新 PID 通过原 `ResearchDecisionReadoutV2` 冷解码，再核当前 Artifact、Dataset、角色、选择有效期与原签名。其后沿现有 owner-observed source session 和新 ModelUse 路径执行实际下一任务。
5. 保留原 Gen2、Gen3 的严格类型。续训继续消费其各自真实反馈来源，完整记录所用父模型与原 Dataset union。

Artifact 级独立选择签名可以复用 `SignedArtifactSelectionV1` 的现有完整字段和 verifier。其签发需要当前已激活的独立 Selector trust。实现时把真实现有 signer/custody 与该 trust 连接，并核对 selector、producer、writer、head 的原角色约束。已有生命周期模块如被调用，其每一阶段都需要实际对应证据。

## 恢复和回归范围

首个实现要覆盖下面的真实断点与负例。

- Selector 已签名、持久选择引用尚未提交时退出。恢复读取原签名并重验当前条件。
- floor/CAS 已提交、RETURN 保存前退出。同 operation 通过真实当前引用确认提交。
- 并发两份采用请求竞争同一前驱，只有实际成功 CAS 的候选成为当前选择。
- 选择过期、Dataset 撤回、Artifact 撤回、角色变化、旧 revision、错误 manifest 或候选 payload 分别拒绝。
- 同一已采用模型两次独立正常使用各自具有新 intent 与 ModelUse，重放和双消费控制保留。
- 新选择引用与完整模型由新 PID 冷恢复，下一任务实际读取所选参数，并保存实际动作和独立 Outcome。

采用成功的判据由独立任务的真实结果决定。当前三反馈开发轮及原两 oracle 开发诊断仍按各自冻结边界报告。任何候选在独立旧能力、校准或总成本条件失败时，保存完整拒绝与原模型的后续实际使用。

## 源文件固定值

| 文件 | SHA256 |
| --- | --- |
| `hepta-agentd/src/research_readout_decision_candidate.rs` | `ee7acaa837a3e795dc6d46f73c3f19dab73ea84d5b23ca61ea227dc1da5acbe6` |
| `hepta-agentd/src/research_readout_manifest.rs` | `d370504b0797506a42b2a2ff94846f9be97b8abc71f73d18b0a15be50b2afd9d` |
| `hepta-agentd/src/prospective_behavior_evaluation.rs` | `ce73ac51b576158be2030bb042e5b633b7f33e71b56938e5c8bc6c765de21f2a` |
| `hepta-agentd/src/file_self_evolution_selector.rs` | `1005a8ac03e5b437d7ce1dbd01dbee48ee93cd5142e87b57a7b7a2f06a9e5b54` |
| `hepta-agentd/src/intelligence_evaluation.rs` | `0d4b812c0d27ff096f0f33e3b23c65e3daf61d9b0e2471795b71bfa72079c81b` |
| `hepta-agentd/src/intelligence_evaluation_dispatch.rs` | `64081e9322ab653de72bb3831c454d455bf68520a0548ce6198f131bebd2816f` |
| `hepta-agentd/src/cognitive_readout_model_dispatch.rs` | `f9cb4501f8dfaa2894773d5f1c92ec9491bb16620065548cfff9efc1f5689802` |
| `hepta-learning-artifacts/src/selection.rs` | `c5b816f817bc20eef496ae43b0235865333975afaf2a86fb2d9ae5ad0325ffed` |
| `hepta-intelligence-eval/src/self_evolution_selection.rs` | `970984ec80fd5de3946bd5e86cd5588cac87c370141658d3aac07952c75740d7` |
