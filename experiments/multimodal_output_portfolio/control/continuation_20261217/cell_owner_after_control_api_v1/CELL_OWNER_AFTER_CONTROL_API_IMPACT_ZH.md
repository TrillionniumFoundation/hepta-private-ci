# Cell OwnerAfterControl：固定源 API 与消费者窄审

## 结论与固定身份

在下述固定源码、依赖闭包及实际阅读范围内，未发现因 OwnerAfterControl 新成员导致的仓内穷尽匹配、trait 派生、错误显示或缺失依赖的具体编译阻断。没有据此新增补丁；真实编译与测试仍由独立工程门裁定。

产品 source：3a8ad6dff4b1f2c38da2d84dd6f7c46475c26183；tree：a423ae90eff68fb5be8a2b07a9a3fa9bc75b09ea；parent：00da7b1316e0db5ba2db218314d1d927231971ec。本报告不把工程事件 HEAD 当成产品源。

本次只进行了正常 Git 读取、自身文本/JSON/哈希运算，以及审阅文档 create_blob 保全。没有 H、候选 AST/import/执行、编译、测试、fmt、Git tree/commit/ref 写入；没有变更任何正在排队或运行的门。

## 覆盖方法与可复核边界

默认分支搜索实际索引为 14454b96147fb56f24b9ac83fc61c0b08a2cc6d7，只用于发现候选路径。结论使用固定 3a8 树的文件字节，不把默认分支搜索结果混作当前产品证据。

固定 Cargo.lock f6e76802cbc4c30923a7324a28086d9860588155（419,825 B）中，按 package/dependencies 文本枚举到 codex-hepta-neuron 的三个直接反向依赖：codex-hepta-agentd、codex-hepta-infer-worker-host、codex-hepta-intelligence。各 Cargo.toml 与固定递归树亦已核到；这不是对外部未纳入仓库依赖的穷尽证明。

| 固定 crate | 完整字节取得并词法扫描的 Rust 文件 | 字节数 | CellExecutionError 类型命中文件 |
|---|---:|---:|---:|
| hepta-neuron | 103 | 1,161,941 | 28 |
| hepta-agentd | 185 | 2,778,102 | 0 |
| hepta-intelligence | 44 | 624,429 | 0 |
| hepta-infer-worker-host | 39 | 682,874 | 0 |
| hepta-ndu | 54 | 532,549 | 0 |
| 合计 | 425 | 5,779,895 | 28 |

425 文件覆盖表示按固定树取得原字、核 Git/SHA、搜索类型和调用上下文；不表示已逐件完成全部语义审计。三个反向依赖共 268 文件，相关递归树均 truncated=false。路径属性及 include! 也作了文本清点；本次没有使用 Rust AST 或编译器。

新增完整人工阅读为七件：cell_types.rs、cell_journal_history.rs、Agentd neuron_runtime.rs/neuron_chain_recovery.rs、Intelligence neuron_runtime.rs/neuron_observation.rs/cell_circuit_route.rs。另精读 cell_inference、cell_batch、Neuron lib/runtime_types、infer-core neuron_feature、worker-host neuron_microbatch 的相关范围。完整路径、40 位 blob、字节数、SHA256、行数和实际范围均在 SOURCE_READING_LEDGER.json；其中既有 AGENTS 指令以先前全文阅读和本次字节身份核验复用，不计入七件新全文。

## 枚举、trait 与仓内匹配

新 cell_types.rs 为 0debddfe0de6c80a7112ef95c605fca9be869d5d，392 行；父版为 712fe850d16abeea3dc859827e0082bf3343c780。该公开枚举原有 Clone/Debug/Eq/PartialEq，原本不是 Copy。

OwnerAfterControl 的 owner_error 为 Box<CellExecutionError>，打断递归尺寸；scope/request 亦装箱；returned 为 Arc<Result<Vec<NeuronFeatureReceiptV1>, NeuronModelError>>，批处理成员共享完整原返回。对实际 runtime_types79eb、neuron_feature03fab 及其字段闭包的阅读未发现不支持原派生或 Send+Sync 的新字段。Arc/Box 来自标准库，infer-core 已在现有正常依赖中，不需要新增 Cargo 依赖。

Neuron 内 28 个类型命中文件的 match/if-let 相关上下文已逐项看过。实际 cell_journal_history 的特殊 InferencePending 分支后保留 Err(error) 兜底；cell_batch 按 Result 的 Ok/Err 处理。新增错误保全及 lost-ACK 用例有相应新成员分支和其他值兜底；旧 matches! 断言不是遗漏成员的穷尽 match。未发现当前仓内必须补充 OwnerAfterControl arm 的生产匹配。

三个反向依赖并未引用 CellExecutionError 或本次 ClockCell 执行入口。其现存 Neuron 接线使用另一套 NeuronRuntimeError/tick_with_inference_control 等接口，不能把同名领域误读为直接消费本次错误枚举。NDU 的 54 个 Rust 文件亦无此类型引用。

control_theory 本轮独立重取 cell_types0deb、runtime_types79eb、neuron_feature03fab 和 identity/digest/bounded 实际字段，给出相同派生与递归尺寸结论；该互补复核没有编译或执行，也没有覆盖本报告的全部消费者字节扫描。

## 显示、错误链与耐久边界

Display 和 Error 两个 impl 与父版逐字相同：Display 始终委托 Debug，Error 没有覆盖 source()。因此结构化字段能够携带两层事实，但标准 Error::source() 默认仍为 None；下游仅遍历标准错误链时不会自动取出其中 owner_error 或原 control Err。

没有为 CellExecutionError 增加 serde derive 或稳定 wire 编码。现有 Cell journal 编码持久化 admission/queue/commit 事实，没有自动持久化本次内存错误对象。Debug/Display 能展开完整 request/returned 内容，不能视作稳定、精简、脱敏或可恢复的收据格式。本次没有改变这些显示承诺，也没有另造耐久成本账。

这里能证明 control 调用已经返回某个 Result。Err 不足以证明 native kernel 已执行或未执行；原 Ok receipts 尚可能未通过后续输出验证。该结构不授予 commit/redispatch 权限，不把未知费用填零，也不改变原 owner 的 pending、恢复读取及缺 queue 拒绝规则。

公开枚举未标 non_exhaustive；给它新增成员可能使未见的仓外穷尽匹配需要修改。因此本报告只给当前固定仓内结论，不承诺对所有外部源码 SemVer 兼容。没有为假设中的消费者加入 wildcard 或改变公开类型属性。

## 实际消费者与尚未接通的部分

AgentdNeuronOwner 的构造注释明确不自动激活 daemon 启动；当前神经链恢复走其原有 runtime 错误类型。Intelligence 的 group_cell_observation_from_evidence_v1 接收 CellEvidenceV1，转换价值/不确定性 Q24→Q32 并使用 execution/queue 资源事实，再进入既有 NDU 观察路径。它不接收 OwnerAfterControl。

因此，本次错误保全不自动把错误对象接成 NDU 的已结算费用，也不证明 F32 四模态生产入口已经被 daemon 调用。worker-host 的 microbatch metrics 写失败与 poison 是另一条已有路径，本次没有改写或宣称修复它。

## 正常 CI 观察与失败元数据

以下是独立正常 API 读取，读取完成后时钟为 2026-12-19 01:41:36 UTC；它们不是原子快照，不代表此刻状态永远不变。完整连接器返回正文/结构化结果在 CI_READONLY_OBSERVATION.json。没有 rerun、cancel 或 dispatch。

| 工程事件 | 固定产品 | run / job | 实际观察 |
|---|---|---|---|
| 3ab02f1b009bc71ccb839010b476541123ddcebe | 3a8ad6dff4b1f2c38da2d84dd6f7c46475c26183 | 50426317393 / 155588655119 | queued，结论 null |
| 3ff65987452f9772bb83a8f45b98141830a956a8 | 925d28ba8460d035da489a6ea8a583b942d1a0a7 | 50417917466 / 155560613819 | queued，结论 null |
| be456d9cdef0b96e3eaf74186ad04a779a609183 | fc46c116600bc1e40e1c3308d6c57624887a4213 | 50406283311 / 155521255293 | completed / failure |
| fce24774605f9db73032f501c27c46024afe3640 | ca42f670e3e2501363d22f952df578a314290b14 | 50410430082 / 155535200632 | completed / failure |

旧 Prompt/fc46 artifact 17281227780 为 1,844,841 B，平台 SHA256 6c5e309d67fc7c24a6555e23c74ec8c5bb7a7e1150191a82ed6ae6e2e17f0aba。旧 V3/ca42 artifact 17282666363 为 1,886,627 B，平台 SHA256 914988d53c39cd90603d61bd69c7f9660f1a92b31771ebc5cd52e9044efe7fab。其完整工程事件均由正常 API 取到；没有从缩写猜 SHA。

这两旧 job 均显示 checkout/工具步骤通过、组合 build/test/fix/fmt 步骤失败、原件上传成功。本轮没有下载 ZIP、读取实际编译/测试 stderr 或解析 JUnit，故不归因到某个编译错误、断言或后处理子阶段。平台 artifact digest 是本轮读取的元数据，尚不是本轮独立 ZIP 全字节核验。

## 交付判断

当前源不需要因本次 API 影响审查新增代码；统一门保持原 source/pins/限额，等待原件后再判断实际编译与回归结果。没有把静态无阻断、queued、旧门的结果或裸错误对象提升为生产授权、耐久费用结算或全模态端到端通过。
