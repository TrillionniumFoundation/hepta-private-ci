# Batch 28：真实消费者与训练链边界

## 1. 本批的中心判断

本批主要覆盖训练/推理任务周边的持久控制面、资源记账和现有测试。它确认了具体可调用的接口与文件持久化，也确认了多数“encoder/model/NDU”字样在这些文件中是由 fixture 或调用者提供的身份字段。不能把字段经过 digest 绑定、状态持久化或 release ID 冷恢复等同于数值 encoder/模型被执行。

本结论仅适用于这 50 个原文件；它不否认先前独立研究包中已有的训练源或 ROOT 正常执行的实验。已有结果仍需按自己的 source、checkpoint、law、菜单与实际回执解释。

## 2. 输入、消费者与结果逐层映射

| 层 | 本批固定源码与范围 | 实际消费与输出 | 仍待证明的连接 |
| --- | --- | --- | --- |
| HCSN 协议 | `hepta-automation/src/hcsn_job_tests.rs` 1–192；`src/hcsn_taskflow_tests.rs` 1–272；`tests/hcsn_taskflow.rs` 1–471 | 固定 command/observation、逻辑 effect key、process/target、receipt/candidate/handoff 标识，控制型 supervisor | 真实 backend 进程、artifact 字节收集及 numerical model consumer；这些测试没有运行 |
| TaskFlow | `tests/taskflow.rs` 1–984；`taskflow_execution_boundary.rs` 1–588；`taskflow_kernel.rs` 1–510 | 控制状态、durable history、执行资格边界；未接 executor 的节点不能因结构存在就执行 | encoder/forward 的具体执行 callback、训练任务 numerical output 与投影的连接 |
| 当前 cognitive read | `hepta-cognitive-read/src/authoritative_tests.rs` 43–390、`v2_tests.rs` 1–447 | supplied generation vector、exact cut、固定 provider 与 canonical shadow，shadow 无权限 | 原始文字/声音/图片/视频进入真实 encoder，所得 features 被实际模型消费 |
| Cognitive store | `hepta-cognitive-store/src/v2_tests.rs` 38–824 | supplied candidate 与固定 admission verifier；内存 store 的 image export/reopen、tombstone 与 reserve | 物理冷启动、数值 tensor checkpoint 写入/重载、更新后 forward 一致性 |
| 资源计算 | `hepta-fleet/src/allocation.rs` 1–271 与 model/validation/digest | 4 轴容量、调用者需求/权重，整数加权 max-min 公平结果，DENY_ALL | 根据动态 NDU 质量决定资源/输出组合、将四轴结果适配成真实三轴资源 grant |
| 租约记账 | `hepta-fleet/src/lease_ledger.rs` 1–356；`authority_port.rs` 1–329 | provided HostObservation、3 轴承诺、期满/代数和 issue witness | 持久 host observer、Renew 的正式授权消费者、跨节点物理执行；本批另确认两项账本修复 |
| Owner 当前视图 | `registry.rs` 245–379；`manifest_readonly.rs` 1–131 | 当前单 owner 的 manifest/lifecycle 读取或只读 bounded manifest | 当前 owner 与特定数值训练 checkpoint 的真实 loader 绑定 |
| Artifact release | `release.rs` 211–751、865–1092；platform helper | 复制和校验 agentd/matrixd 可执行程序包、当前 allowance/revocation、元数据 CAS | 将 numerical weights 作为模型 tensor 解析并装载，而非只恢复一个 release ID |
| KG query | `hepta-kg/src/generation_tests.rs` 1–898 | supplied nodes/supports、generation-bound query、index/full-scan 一致性测试、工作预算 | 学习出的 KG/embedding、NDU 训练目标、真实质量提升的实验回执 |

所有原 Git blob 与具体分段在 `SOURCE_IDENTITIES.json`，每项语义与范围限制在 `SOURCE_READ_NOTES.json`。表中测试的“验证要求”表示源中存在的断言，不表示本次运行通过。

## 3. 两种 resource allocation 不能合并成一个已完成 optimizer

`allocation.rs` 的结果来自有限、确定的整数公平分配。输入轴是 concurrent turns、memory MiB、tool processes、queue slots；调用者提供需求、minimum、weight 和 host capacity。它不是对生成内容质量、风险、输出相关性或 NDU 做动态效用优化。

`lease_ledger.rs` 的轴是 cpu_millis、memory_bytes、accelerator_millis，且仅存于内存 BTreeMap。它依据 host observation 与 grant 身份维护承诺。`FleetAuthorityPort` 为 issue 提供当前权威时间和 witness 验证，不能因为存在这个类型就断言 ledger 的每个生命周期操作已有相同的生产调用边界。

把研究中的 optimal output portfolio 接入产品，至少还需显式说明策略输出如何变成资源需求/质量合同、如何映射这些单位、如何获得当前 host cut、怎样保持失败原子性与授权，以及任务完成后哪些真实 observation 回流到学习目标。本批新增账本缺口正发生在这种接口应保有的不变量上。

## 4. 恢复证据必须分清三类对象

第一类是控制历史：TaskFlow、owner epoch、run/step attempt、reconciliation 和 current lifecycle。这些历史决定何时能合法继续，UNKNOWN 不能被 receipt 存在掩盖。B27 的三个后继修复将对齐正常恢复消费者，不生成额外执行权限。

第二类是可执行程序 artifact：release.json 绑定 agentd/matrixd 程序内容与参数。普通 CAS 可存一个 current ID，但 resolver 仍需在冷恢复后重新准入该程序。其文件格式没有承诺模型 tensor schema。

第三类才是数值模型 artifact：真实权重、架构、encoder/decoder 参数、优化器状态以及对特定输入的 forward 行为。前两类正确并不能代替第三类；某个 fixture 填入 model_digest 或 checkpoint_digest 也没有证明发生数值加载。

本批没有把三者混成“训练已闭环”。后续验收应分别保留控制历史、程序 release、数值 checkpoint 的来源与实际消费者，并在一条正常输入→forward→NDU→更新→保存→冷加载链上验证各自的合同。

## 5. 当前工作安排

ROOT 已安排先在新隔离目录修复 F27 的正常跨代恢复、有效 observation 读取和 qualification 回放差异。本批所有固定源保持原字节，F28 两项普通账本问题只交最小设计。后续完整源码队列仍独立保存，不以修复设计或未运行的测试增加语义覆盖或实际通过数。
