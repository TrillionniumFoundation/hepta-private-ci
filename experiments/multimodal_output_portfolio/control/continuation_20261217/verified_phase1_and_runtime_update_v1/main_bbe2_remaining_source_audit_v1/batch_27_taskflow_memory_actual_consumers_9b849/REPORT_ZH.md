# Batch27：TaskFlow、记忆检索和目标消费者全文静态审阅

## 1. 交付结论与证据范围

本批固定 50 个路径已经全部逐段阅读全文，共 1,038,143 字节、28,111 行。119 个完整可见片段计入审阅；4 个截断片段全部记零信用，随后以相同范围完整补读。22 件是实现源码、27 件是测试或测试支持、1 件是示例。所有原始 Git blob 已正常完整读取，并在本地离线前逐字节落盘核验。文件清单、逐文件语义和完整区间分别保存在 SOURCE_IDENTITIES.json、SOURCE_READ_NOTES.json、READ_SEGMENTS.json。

固定基准为 main 9b849ab60cb26677831b3fcac409317093e9585e，tree 87bc796d1993c52fb13ebd1a45edd7b0cc446af2。ROOT 对上一批的正式回执为 39582841769a7c2687c8aa4ef8f038804ac3ef4d，已接受 1,293 路径；本批并集是待 ROOT 验收的 1,343，不提前写成正式覆盖。dd25ea192c1be82044066706d38d894f74865ee6 的正式前置为 1,295；本批 50 路径均不在已证明的四个变更叶子中，所以只生成明确的同 blob 迁移候选 1,345，仍由 ROOT 独立接收。全仓固定树共有 12,636 个 blob，本批候选之后仍有 11,293 个未计全文语义信用，不能宣称全仓审计完成。

本批只进行了静态阅读、字节/区间/集合等元数据检查和正常不可变 Git 保全。项目、模型、测试、H/HIA、科学计算、远端进程和 Git refs 的执行或修改次数均为零。已有测试中的拒绝与存储故障用例只作为普通防御性功能合同阅读；没有构造、运行或复现它们。普通签名/摘要调用只核既有库接线和序列化兼容，不研究密码算法或安全基础。

## 2. 与 encoder → forward → NDU → 参数更新 → checkpoint 的实际关系

### 2.1 已有数值记忆操作，边界是局部 FastMemory

本批最直接的数值入口是 hepta-memory-retrieval/examples/mem1_fast_memory.rs，全文 212 行。它提供 new、predict、update、checkpoint、restore、reset 等命令，将外部给出的 key/target 向量和支持身份交给 FastMemoryV1。固定 base 身份与 no-adapter 身份是合同字段；特征由外部 harness 提供，没有从文字、声音、图像或视频重新运行 encoder。

fast_memory_tests.rs 的完整 418 行定义了一个 2×2 的数值更新、预测变化和精确状态 checkpoint/restore 合同，也检查当前 anchor/config/snapshot、无效更新不改变状态、重复 stale 事件不再次学习，以及 rerank 只作用于已合格候选。这里有真实可定位的局部数值参数操作源码；本批没有构建或运行该示例和测试，也没有把这些数值状态等同于全模态基础模型的权重、NDU 训练目标或新的训练成果。

### 2.2 HNMF 的 recurrent forward 是给定参数的检索动力学

engram_tests.rs 全文 2,242 行，包括保留的 test-only reference 算法。给定 fixed-point 分数、阈值、leak、侧向抑制和 synapse 权重后，循环 settling 可以改变最终检索排序（276–329 行）。稀疏活动数、graph hops、settling steps、支持记录、当前 generation 和矛盾导致 abstention 都有明确合同；reference 与 indexed/streamed 实现的差分测试保持数值结果、身份和资源统计一致。

这支持“仓库已有受限递归检索 forward 算子”的结论。它没有在本批中学习这些权重，没有运行 encoder，没有接入全局 NDU 梯度，也没有证明随机控制下的最优输出组合。文件中的五个 target-host 性能 probe 明确标为 ignored；源码中写出的输出格式或循环次数不是实际时延结果。

### 2.3 候选生成与当前 owner 视图仍是硬前提

generator_tests.rs 的 511–575 行以源码扫描方式约束产品候选构造来自 hepta-memory/src/cognitive_retrieval_adapter.rs，并允许其测试文件。该扫描表达了现有接线意图，不能提升为形式化调用图保证或已运行证据。完整的生成器与 generation-bound 测试区分来源 Exhausted、LimitReached、Unavailable，检查启用通道必须具备准确的 owner 回执、当前 snapshot/generation、顺序无关合并和总数界。

decision_tests.rs 的 generator-relative assignment 与确定性 propensity ONE 也没有宣称全世界候选已经穷尽。上下文中的 model_digest、encoder_preprocessor_digest 和 snapshot digest 是身份约束，不是 encoder 实际被调用的证明。不能从“有模型身份”和“有检索回执”跳到“已完成端到端多模态推理”。

### 2.4 上下文与目标编译器提供合同，不提供数值训练

hepta-context-compiler 的五个新测试文件完整覆盖真实序列化 payload 字节、最终 framing 后的 token 预算、mandatory provenance groups、交付绑定和 current generation。其主要 tokenizer 是受控的 ByteTokenizer；验证器与 provider receipt 是测试构造。不能将这些接口断言当成线上 provider 实际输出或真实 tokenizer/encoder 的计量。

hepta-objective 的六个测试文件区分了原始结构解码、受认证来源 admission、精确语义映射和 native compile。资源项、风险和软偏好都被保留；unsupported、overflow、stale 与 Exhausted 不被伪装成成功。feasibility 的受限 scalar/enum/action grammar 做可行性和有限冲突提取，小型枚举 oracle 是普通功能验证。它没有求解连续 NDU、HJB 或 Merton 式动态策略。

hepta-prompt-optimizer 的两个文件使用预先给定的 expected_gain 和 cost，检查预算、最大数量、图上的 conflicts/substitutes 和 registry 视图。finite portfolio 这个名称不代表已经接入本研究的连续随机多输出组合最优化。

### 2.5 prompt payload、HCSN receipt 与模型 checkpoint 必须区分

durable_payloads_tests.rs 真正定义了 prompt realization 原始字节分离存储、manifest 原子选择、冷恢复和 unknown durability 合同。这些 payload 是提示词字节，model_digest 等是绑定元数据，不是数值 weights。

hcsn_job.rs 与 hcsn_taskflow.rs 定义任务起止、payload 上限、状态身份以及成功时必须具备 candidate/handoff digest。返回两个 digest 不等于这些候选数值权重已被消费者读入、验证和采用。authorized_effect.rs 确有授权 provider 边界、持久 attempt 和之后的 observation/reconciliation 接线；它是任务与外部效果的执行基础设施，不直接实现模型 forward。

独立 hepta-taskflow-runtime 二进制在 7 行源码中主动关闭并退出，说明要使用 Agentd 所有的现有运行面。taskflow_execution_boundary.rs 的结构评估返回受限 unavailable/deny-all；可选 taskflow_kernel.rs 也明确没有 provider、model、scheduler 或生产调用权限。后者不能作为新科学执行器。

## 3. 新确认的普通功能缺口

以下是源码可确认的条件性不一致，没有现场复现，也不归因于任何历史实验失败。具体证据、原 blob 和行号在 FINDINGS.json，最小修复及正常冷恢复回归在 MINIMAL_FUNCTIONAL_FIX_DESIGN_ZH.md。

### F27-01：过期接管比较了两种 generation 表示

automation_taskflow.rs 850–875 行将 TaskFlow generation 编码为：

    (lease_generation - 1) * 1_000_000 + step_attempt

同文件 78–81 行已经计算 current_fence。可是 131–142 行对过期 Running run 的分支使用原始 lease.lease_generation 与存储的 run.generation 比较。两边不在同一表示空间；在较后的 owner generation 或同一 owner 下新的 step attempt 中，合法的编码 fence 可能已经严格变新，而 raw generation 比较仍失败。

正常调用链是 scheduler.rs 150–173 行先 claim_due、materialize_occurrence，再 prepare_occurrence_taskflow，之后才记 uncertain 并越过 App Server admission。store.rs 531–545 行允许没有 uncertainty witness 的过期 lease 走正常 reclaim；lifecycle.rs 337–397 行在 claim/token 改变且已有历史 step 时推进 attempt。这说明该条件属于正常恢复链，而不是任意放宽接管的理由。

最小修复是只让这个分支比较 current_fence.generation；其余过期条件、owner/token、不可变 occurrence/client identity 以及 claim_taskflow_run 的权威写入检查全部保留。不能删除 UNKNOWN、历史 fence、provider contact 或取消检查。

### F27-02：新 claim 忽略已追加的最终 reconciliation

effect_dispatch_ledger.rs 159–191 行的正常 getter 使用 COALESCE(r.observation,o.observation)，保留原始 observation，同时读取后来的最终 reconciliation。236–305 行明确允许原 Indeterminate 追加一次终态事实。authorized_effect.rs 1143–1178、1373–1461 行将注册 owner 提供的 ProvenAbsent 证据保存，结清旧 step 并将 run 重新放入 Queued。

但 taskflow.rs 1037–1046 行的 unresolved_effects 查询只连接原 observation o，没有读取 reconciliation r。于是原 Indeterminate 行不可变这一正确设计，反而让已经完成合法 ProvenAbsent 恢复的 run 继续被计为 unresolved。

最小修复是让该查询使用同一 owner/run/step/attempt 键连接 r，并把原来的 null-or-not-proven_absent 条件应用到 COALESCE(r.observation,o.observation)。必须继续要求 run 已经被正常 durable requeue 为 Queued，保留 event-chain、epoch/generation、cancel 和 owner 检查。没有最终证据的 Indeterminate 仍然禁止接管；Succeeded/Failed/Cancelled 也不能冒充 absence。

### F27-03：可选结构重放器遗漏基础状态机的合法恢复转换

taskflow.rs 1490–1526 行允许有证明的 RequeueProvenAbsent 和 CancelProvenAbsent 从 Queued、Running 或 Indeterminate 状态转换。taskflow_kernel.rs 412–442 行对同两个 transition tag 只接受 Queued 或 Running，因此会拒绝基础写入器合法产生的一类已恢复历史。

此模块开头与 28–35 行明确是可选 qualification-only、只读、无生产权限。因此本项是 qualification 兼容性缺口，不声称默认生产执行失败。最小修复只同步这两个重放状态集合和诊断，不新增任何调度或外部效果权限。

## 4. 未提升为确认缺陷的问题

AutomationTaskId 的透明 Deserialize 与显式 v7 parse，以及 draft.validate 的范围，值得继续核对 typed-contract 一致性。初始 migration 0001 也作为补充全文读取，但本批没有重读全部后续 migrations 和外部 ingress。因此 Q27-01 仅保留为普通接口问题，未声称现网写入坏行、未提供无效输入构造，也没有计为第四个已确认产品缺陷。

## 5. 与先前发现、实际执行回执的关系

本批三个发现不是 F16 federation revision、F18 supervisor slot、F19 checkpoint/loader、F21 task ownership、F25 source typed-contract 或 F26 Servo child ownership 的重复补丁。它们新增定位在 TaskFlow generation/effect reconciliation/structural replay 的生产与 qualification 连接处。FastMemory 与 HNMF 的正面证据补全了已有记忆模块的源码层面，不抵销此前真正模型权重加载、训练采纳或候选质量门未过的记录。

ROOT 报告 memory full original gate 已完成 311 passed、8 skipped、1 flaky，并已将 PR8686 置为 ready；nextest 窄组配置已经提交 63f9244ba11143fa54192c003119209b1c6dd8b0。它们属于 ROOT 独立收集的实际结果。本批没有接收这些完整原日志，不把它们加入自己的测试计数，也不据此声明 B27 的修复已实施或通过。B27 没有生产 patch、没有测试回执、没有 ref 更新。

## 6. 交付保全与下一范围

本地发生一次元数据命令参数过长，进程未创建；随后拆为四个独立 JSON 文件并正常写入。最后一次本地只读元数据命令被 exec-server transport disconnected 拒绝，此后没有重复本地写入。50 原源与 119 段的完整中间记录此前已正常保存；最终交付通过正常 Git create_blob/full-fetch 字节相等冻结，本地最终文件若尚未落盘会在 DELIVERY 中逐项如实标注。

下一批固定 50 个尚未计入的路径，优先完整审 automation/HCSN 恢复测试、fleet 分配/lease/release 的实际 producer 消费链，以及 cognitive read/store 和 KG generation 视图。只准备来源清单，仍无语义信用；不把当前的正常恢复设计改写成执行成功。
