# LocalAttempt 四阶段契约与接入边界

## 范围与实际状态

基于固定 main 7e675161a3c9c8c3b7985389c7c63d41de622323。本件包含独立 Rust intent／observation、内存记录状态机、独立 codec、10 项 Rust 测试，以及 Python 独立故障模型和跨语言 wire fixture。原 Cell V1 七字段及所有生产 owner 调用文件均未修改。原源码身份见 CURRENT_SOURCE_BINDINGS.json，项目工具链仍要求 Rust 1.96.0。

Python 实际执行 ID 为 cell-rsi-d053-local-attempt-python-model-r1-001，Python 3.12.16，用时 19,601,543,033 ns。完整枚举 1,512 个可达状态和 34,776 条转移；另通过 3,668 个全前缀截断、36 个结构错误、25 个严格类型／数域负例、8 个尾随及 2 个容量边界。44 条独立 wire 用例共 43,022 字节，SHA256 为 dd4164c8f86ea464e0df17af9046a923db565c7648a011b9c7cf960f86221cb4。实际原件见 RESULT_CONTRACT_MODEL_R1.json。

这是独立记录关系及 wire oracle 的结果，不是 Rust 执行。Rust 编译、10 项测试、44 条 Rust wire 对照尚未运行。初次容器写入明确失败，恢复后在新目录恢复保全字节；没有把新工作说成旧执行恢复。本次新增 HIA 调用、模型调用、独立科学任务样本均为 0。合成测试费用不是真实 Cell 计量。

最小范围是“本地计算、重复记录及未知成本的准确表示”。生产持久化、owner 授权、完整计量、HIA 调用接入、NDU 定价和净收益仍未闭合。

## 真实调用与阶段

| 阶段 | 固定源码事实 | subject |
|---|---|---|
| Decision | cell.rs::decide_cell 调用 native.step | 原 operation 与完整 snapshot |
| CommitValidation | cell_journal.rs::commit 调用 validate_commit；后者再次 step | 原 proposed_record 与 snapshot |
| ColdRecovery | cell_journal_codec.rs::apply_record 调用同一 validate_commit | 本次恢复 episode 与原 source_record |
| Candidate | Temporal V2 独立研究切片完整前缀重放；尚无本件生产接入 | 原 action、完整 prefix、候选定义 |

lookup/reconcile 返回原 receipt，不因此制造新 HIA 调用。构建、编码、日志 I/O 等不在四阶段 enum 内；完整经济比较仍须覆盖它们，不能当零。

CellExecutionCostV1 的 model_latency_micros、queue_age_micros、resident_bytes、transient_allocation_bytes、checkpoint_bytes、consumed_input_bytes、truncated_input_bytes 七项保持原语义和字节。checkpoint 大小不是重放累计内存，模型延迟不是本地数值时间。

## 身份与状态

Intent 绑定 scope、owner_epoch、owner 发出的 stable intent_id、类型化 subject、精确 request、实际 artifact、numeric profile、accounting manifest、reservation 和 clock domain。Subject 直接决定 phase。snapshot 须承诺原 scope、bundle、frontier、revision、writer epoch、checkpoint-before 等完整上下文；candidate 的 action／prefix 须由原 owner 验证原动作、反馈、权重版本及完整历史。本模块只比较摘要，不认证外部内容。

键为 (owner_epoch, intent_id, phase)，ledger 固定 scope、owner_epoch、accounting manifest。改同键的 request、artifact、profile、reservation、clock 或 subject 不会得到新合法 intent。Observation 携带整个 typed intent，与原件逐字段比较。另一次恢复或另一个候选需要 owner 发出新 intent；自己换 ID／phase 不是执行许可。本件没有执行、认证、额度预留或退款 API。

| 原状态 | 输入 | 结果 |
|---|---|---|
| 无键 | 合法 Intent | 新 Pending |
| 无键 | Observation | UnknownIntent，不变 |
| 已有 Intent | 相同 Intent | Identical，不增条目 |
| 已有 Intent | 同键不同 Intent | IntentConflict，不变 |
| Pending | 完整匹配 Observation | 封存原观察 |
| 已封存 | 相同 Observation | Identical，不重复累计 |
| 已封存 | 不同 outcome／evidence／usage | ObservationConflict，不变 |

Returned／Rejected／Unresolved 与各成本是否已测是两个维度。普通拒绝保留已发生成本。Unresolved 可能有实测 wrapper wall；Returned 不能自动补齐 CPU、内存或调用数。Pending 与封存 Unknown 是不同历史状态，但都令完整汇总未知。Unknown 不得用新读回耗时改成旧执行时间，也不能直接改成 0 或 Measured；未来补证需保留原件的版本化 adjudication。

归纳不变量：仅不存在的键可新增；没有删键或改写 intent 的分支。仅尚无 observation 时可设置观察；此后只接受完全相同值。所有变更都在身份检查之后，容量 128 满额仍允许已有 intent 获得观察。这是纯关系性质，不是磁盘、授权、跨进程或崩溃后互斥证明。

## 费用、Gaussian 映射与 wire

六项量均为 Unknown 或 Measured(u128)：wall 纳秒、CPU 纳秒、单次 attempt 的峰值临时分配、实际 native 次数、实际 request／reply 字节。实测 0 与缺失不同，没有 float 转换。accounting manifest 必须承诺单位、计量器、起止范围、包装／日志开销和共享工作去重；clock domain 不替代这些定义。

非峰值指标返回已知之和、缺失数、条目数；缺失非零则完整结果 Unknown。u128 溢出返回 Arithmetic，原条目保留。wall 之和不是并发关键路径。峰值明确名为 LargestAttemptPeak，只取单次峰值最大值，不是峰值相加或全局进程峰值；常驻内存、并发重叠及未覆盖分配另需证据。128 条的形状界限不证明真实 CPU／内存预算。

本模块不把纳秒写入 cost_q32，不生成价格、不退款。原 NDU information_action.rs 的 Pending／Unknown／Measured、上下文、价格和 normalization 约束继续有效。只有原 owner 验证完整工作集合和费用证据后才能建立经济观察。

Gaussian native 的正常返回保留本地 wall，包括普通拒绝，并非 CPU、scheduler receipt 或 dispatch permit。本件复用结果与原观察一起保留的方式。需准确区分：worker 内部 observation() 初始化 elapsed=0，但 public execute 正常返回末尾统一更新总 wall，perform 保存完成前也更新时间。因此正常公开返回的 wall 不能一概当 Unknown。缺失完成事实时，当前 wrapper wall 仍可能已测，但 fallback 空字段不证明子进程范围、native 次数或全部输出。

take_completed 返回原保留测量，不用当前回读时间替代。None 不授权重试，unreaped 会阻止 prepared handle 继续使用。stdout_bytes 可能仅是超过上限后的保留前缀，不能无完整性证据就当全部 reply 字节。计划 request 大小不等于失败后实际传输大小，child_pid 不等于 f0 次数；未测项目保持 Unknown。Gaussian 两个 purpose 不足以区分四个 Cell 阶段，必须由真实调用点绑定。

实验 codec 独立使用 HCLA + version=1，Intent 长 391 字节、Observation 长 526 字节。Observation 重复完整 intent。Measurement 为一字节 tag 加 16 字节 little-endian u128；Unknown 只能 tag=0 且 payload=0，Measured 为 tag=1。Unknown 的零 payload 是编码占位，不是实测零。拒绝截断、尾随、错误版本／类型、非法 phase／outcome／measurement tag、非规范 Unknown、空身份及非 Candidate 多余第三 subject 字段。

HCLA 未登记成 Cell V1 record tag；原 read.finish() 保持严格，不能在旧 receipt 后附加本件数据。codec 不自带认证、witness、文件事务或 durable ack。Python 生成 8 条有效完整值和 36 条负例，verify_wire_vectors.rs 将按完整 typed record 和原字节对照；Rust 这一步仍未执行。

## 生产最小缺口

Decision 的纯 decide_cell 当前无费用 owner 参数。真实调度层需要冻结并持久预留 intent 后再数值调用，正常返回后保留观察，再做原 current／deadline／owner 检查。后续 CommitValidation 不能删掉。

CommitValidation 处在 CellOwnerJournalV1 独占 &mut self 下，原 CAS、checkpoint 比较、文件 sync、witness 和 owner commit 顺序不能放松。最终状态提交应绑定实际使用的本地观察；历史费用记录不延长旧 owner authority。

ColdRecovery 有具体依赖：recover() 先 healthy=false，再 replay_journal→validate_commit；persist() 又要求 healthy。不能在同一个尚未恢复的 Cell journal 内先写这次恢复的 LocalAttempt。外层恢复 owner 必须提供独立且已见证的费用 sidecar／预留入口，或正式升级恢复协议。只在 step 外加 Instant 不能闭合此门。

sidecar 还需要真实的先持久 intent、后执行、观察 durable ack、lost-ack 原件读回、未知隔离、最终状态绑定和跨进程验证。记录前缀测试不等于磁盘 crash 测试。费用日志自己的建立／读取／写入应纳入外层完整 envelope，不能声称日志以外免费。

## 验证顺序

10 项 Rust 测试源码覆盖四阶段与拒绝保留、Pending 重放、全部 intent 字段错绑、Unknown／实测零、封存后修改、无原 intent 观察、容量和溢出、完整记录前缀、非规范 wire、全宽整数。固定输入脚本仅接受项目 release 1.96.0，在新目录单次编译运行；不联网、不安装、不调用 HIA／模型、不自动重试、不覆盖旧结果。旧 Q61 admission R2 的未知远端任务不属于本次，不重放。

下一步先完成固定工具链编译、10 项 Rust 测试和 44 条 wire 对照，再实现真实 owner 的持久 sidecar／meter，最后接入原调用点及 NDU 完整转换。在这些门通过前，不宣称费用完整、生产接入完成、RSI 净收益或全部 blocker 闭合。

## 独立静态复核澄清

identity 的完整命名空间含 phase；同一 owner_epoch 和 intent_id 可以对应四个不同阶段条目。账本不能识别把同一次物理调用换 phase 重复登记，实际 owner 必须绑定真实阶段并去重。同样，空账本 complete=Measured(0) 只表示已登记集合为空，不能证明四阶段或整个经济工作集合已经覆盖。非零摘要不认证原 source、witness 或计量事实。
