# 固定上游增量审计：typed Cell、持久信用与 BP-free 边界

## 结论与冻结范围

本审计比较 Hepta main 的 **b075c7ea4dfb2443656cb98576c0a12e247e7a59 → 380dc7fabb66e6516cfb79bb6a2a55d2039009fe**。GitHub compare 实际返回 **22 个提交、182 个变动路径、37 个 Rust 文件**，ahead 22、behind 0；不是约 185 个路径。本文只对这个固定增量及其相关接口、研究材料负责。当前 root 正在做的两父合并、R2 新源码以及后续测试不自动由这份上游审计覆盖。

新增实现真实缩小了三个工程缺口：**typed/mixed 状态贯穿现有 Cell owner、完整 runtime readiness 统一、已提交 credit 的只读历史回执**。它们可以复用在 R2，但仍不足以关闭普通用户轨迹→独立效用→所有 kernel 的学习/后继采用→未知语义的跨 Cell 组织这条完整链。当前有两种内置数值 kernel；七族/11 角色/17 种绑定是明确的责任与身份约束，并不是 17 个独立学习算法。

本轮还发现一项原文尚未覆盖的最新执行事实：此前 queued 的 HCSN GitHub CI 已完成且 **失败**。原 4 个 Torch long-duration 测试、HX renewal、HX readout 通过；theta-memory **39/42**，三个舍入负例未产生预期违规。旧本地 42/42 保留。此失败不是“实际漂移为 0 仍违规”；它暴露的是负例跨算术环境的构造不可靠，后续修复必须另冻源码、另存结果。见 [CI 原运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52471737049) 和本目录 `ci-observation/`。

### 本轮证据如何取得

- 从固定 GitHub 对象取回 **96 个 blob**，逐项复算 Git blob 身份，保存源文件和 JSON 清单；对 16 个修改过的 Rust 实现文件同时取回 baseline 以读完整差异。
- 阅读全部核心新增实现、相关接口/回归、六份指定研究文稿及附加原始执行记录；不能将“96 个文件已取回”改称所有文件逐行语义审计，更不能外推为整个仓库全量正确。
- 下载、解压并核对 **5 个历史 Rust stdout/stderr 流**的压缩与发布内容摘要，核对最终 37 个 Rust 文件与对应 manifest。
- 只读查询现存 Actions run，下载其 **40,450 字节 ZIP / 11 个文件**，核对 GitHub artifact SHA-256：`ac14e3ae33078417e0ad0b741504972a5fc7280449af1f06d31999246a03fac0`。
- 本审计新执行的是文件/记录身份核对和两个小型精确整数反例；**没有重跑 Rust、HCSN 科学实验、R17、大模型训练或 HIA**。其他人的成功记录始终标作既有执行证据。

可复算入口是 `verify_audit_records.py`；实际输出为 `AUDIT_RECORD_VERIFICATION.json`。关联发现和固定来源另见 `CURRENT_UPSTREAM_AUDIT.json`、`UPSTREAM_RETRIEVAL.json`。

## 1. typed / mixed Cell：状态贯穿已落地，学习贯穿未落地

### 已有实现

`CellKernelV1` 与 `CellCheckpointV1` 使用 sealed 内核/状态合同；关联类型 `K::Checkpoint` 已贯穿 definition、encoder 请求、snapshot、inference admission、prepared/inferred step、proposal、owner、journal replay 和 population。默认泛型是 `SparseConfig`，Sparse 实现仍调用原 `validate_sparse_frontier` / `sparse_tick`。这给现有 R2 Sparse 路径留出了兼容入口，同时允许新的审计过的状态布局进入相同持久 owner。外部任意实现不能仅靠实现一个公开 trait 安装未审查的 replay 语义。[kernel](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-neuron/src/cell_kernel.rs)、[types](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-neuron/src/cell_types.rs)

`CellMixedKernelV1` 只有 Sparse、Temporal 两个分支；其检查点保留真实 variant。错误 variant 在 frontier / step 中明确拒绝，不能当成 `None` 重新初始化。每个分区的 kernel 在有序 admission table 中冻结；reopen 不能换类型、时间常数、宽度或 head。revision 0 的 Sparse 能力来自配置，而非“还没有 checkpoint”的猜测。[mixed](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-neuron/src/cell_mixed.rs)、[mixed regression](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-neuron/src/cell_mixed_journal_tests.rs)

`CellRoleKernelV1` 将 family、role、objective、scope、参数 bundle、state schema、generation、metric profile 纳入不可变 seal；Communication 可以由七族各自承担，但每次绑定必须选择具体 family。role 的 evidence owner 与 owner module 不得相同。角色 metric API 只检查身份和结构，外部宿主仍负责认证、独立测量与接受决策。现有七族实验用真实文件/witness和受控模型端口，不能称为独立自然语义任务。[role](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-neuron/src/cell_role.rs)、[17 bindings test](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-neuron/src/cell_role_journal_tests.rs)

### 对 encoder、head、轨迹与发布的新约束

| 接口 | 本增量的实际约束 | R2 接线含义 |
|---|---|---|
| encoder | `CellInputEncoderV1<K>` 收到真实 `K::Checkpoint`；`CellRoleEncoderV1` 保留底层类型。 | Sparse encoder 不能静默解释 Temporal 状态；混合 population 需要明确的 encoder 分派。 |
| head / 共享特征 | definition 固定 encoder、head、weights、tokenizer、preprocessor、normalization、runtime/device、calibration 与 OOD 摘要及维度。 | “共享 encoder”还需同一坐标和版本；换 backbone/normalization/clock 后，旧 readout 的保持约束必须重新取得。 |
| trajectory | request/operation 同时绑定 scope、objective、body、source frontier、原观测、feature vector、checkpoint 与成本。 | 重放不得把另一用户/另一 objective/新数据版本套进旧状态；保留分区的真实时钟 epoch。 |
| role metric | committed receipt 与观测 artifact 相连；population 的 current API 还要求当前 witness/checkpoint。 | 旧 operation 不能为更新状态提供当前 metric；digest 数据本身不是独立评价或授权。 |
| publish / 采用 | population 只执行固定表，不选择、推广、采用参数或产生 effects。 | 候选生成、独立质量门、版本发布、下一代消费及失败恢复仍需既有外部 owner 完成。 |

以上来源：[definition binding](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-neuron/src/cell_binding.rs)、[population](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-neuron/src/cell_population.rs)、[staged dispatch](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-neuron/src/cell_population_staged.rs)。

### 尚未覆盖的边界

当前 `propose_cell_update` 的 definition/owner 仍使用默认 Sparse 类型；它返回 bounded immutable candidate 并要求 DENY_ALL，既不改 live weights，也不采用候选。`CellOwnerJournalReadbackV1`、`CellHistoricalCheckpointV1` / `witnessed_history`、`NeuronRuntimeBindingV2` 仍有 Sparse 合同。typed 执行成立，不自动使旧历史查询、训练 API 或后继迁移支持 Temporal。[update](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-neuron/src/cell_update.rs)、[readback](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-neuron/src/cell_journal_readback.rs)、[history](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-neuron/src/cell_journal_history.rs)、[runtime binding](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-neuron/src/runtime_binding.rs)

本次未带入专用 MEM owner、split/CJ04/profile、decision-input 或 Agentd typed policy 接线。`cell_journal_export.rs` 中的一处 CJ04 条件性注释不能作为 CJ04 已安装的证据；当前整合仍是 CJ03。[候选范围与裁剪](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/cell_system_review_20261229/typed_integration/CANDIDATE.md)

## 2. CJ03：提交前复算补强，旧历史兼容有明确前提

新增纯 `validate_commit` 以原 tick 和前 checkpoint 重算完整下一状态，核对 receipt 的前后状态、scope/body、policy、deadline、成本等。持久 journal 在 append **之前**比较重算 checkpoint 与完整 proposal；冷 replay 调用同一纯路径，不执行模型。这样避免接受一个在线能 ACK、冷恢复却无法合法重放的 proposal。[transition](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-neuron/src/cell_journal_transition.rs)、[journal](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-neuron/src/cell_journal.rs)

旧 CJ03 的 lock、独立 witness、reservation、pending admission、queue cost、CAS、poison、lost-ACK readback 与 tail repair 次序未在本次 diff 中改写。合法 None-role Sparse 历史在相同定义、有序表、模型结果、时钟、成本和持久操作结果下维持数值与字节；这不承诺旧非法 proposal 继续被接受，也不承诺新增复算墙钟开销为零。原日志字节 fixture 与冷恢复回归已在归档 348 项中实际通过。[compat tests](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-neuron/src/cell_kernel_compat_tests.rs)、[完整状态拒绝回归](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-neuron/src/cell_journal_transition_tests.rs)、[条件性论证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/cell_system_review_20261229/typed_integration/ARGUMENTS.md)

对 R2，这关闭的是 typed state 的原 owner/replay 接入缺口；不能由此声称跨机器故障、独立 witness 托管、全局多 ledger 风险预算、模型质量或跨用户语义已解决。

## 3. TemporalTrace V1：真实时钟状态，但有已知量化停滞

新 kernel 宽度 1–256，时间常数 1–86,400,000,000 微秒，drive/state 限于 ±8·2²⁴。第一步状态等于 drive；之后：

`x_next = trunc_toward_zero((tau*x + dt*drive)/(tau+dt))`

它是实际整数隐式 Euler 语义。正 dt 下，未量化值为凸组合，向零截断后仍在整数端点区间；整个分子绝对值小于 2⁹²，i128 足够，256 维预测误差求和也在 i64 范围。[实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-neuron/src/temporal_trace.rs)

但它**不普遍严格收缩**。合法设置 tau=86,400,000,000、dt=1、前值0、drive=2²⁴ 时，下一值仍为0，归纳后每一步都为0。更小的 tau=dt=1、drive=1 情况，整数0和1都是不动点。本轮独立整数核对保存于 verification JSON。V2 高精度状态方案和误差界存在于研究论证中，本固定 head 没有对应实现；不能静默换 V1 公式并保持原身份。[数学边界与 V2 设计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/cell_system_review_20261229/typed_integration/ARGUMENTS.md)

`temporal_steps_match_native_hia_at_clock_and_rounding_boundaries` 这个 Rust 测试计算 3,888 个坐标并对比一个冻结摘要；当前测试本身没有调用 HIA。归档 Rust PASS 支持其与冻结摘要的一致性，不能算成本轮 3,888 次 native HIA 执行。[该测试源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-neuron/src/temporal_trace_tests.rs)

## 4. Agentd 与 historical credit：两个可复用的窄闭合

### readiness

`plasticity_admission_ready()` 现在直接复用 `automation_admission_ready()`；RunStart、RunAttachContext、RunMarkDispatched 使用同一完整边界。必须同时 Running、AppServer ready、critical stores ready、revocation ready、required ports ready、admission_open 且非 fenced。实际参数/拓扑 owner 的 queued producer 测试逐一关闭四个此前遗漏条件，确认拒绝且五个持久文件不变；Run 回归确认 query/cancel 仍可用于协调旧工作。[state](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-agentd/src/state.rs)、[run control](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-agentd/src/state_control.rs)、[queued owners test](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-agentd/src/plasticity_runtime_admission_tests.rs)、[run test](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-agentd/src/state_run_admission_tests.rs)

这缩小了“服务看似 ready 即接受新训练/运行”的缺口。它不是生产 provider 已存在的证明，独立 Observer 和真实业务材料仍需提供。固定增量没有修改原 `AgentdIntelligenceInvocationProviderV1` 接口；它仍要求宿主从真实 owner 取得各阶段输入。上游接线审计也没有将 mock 填充结构体视为生产 provider。[provider seam](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-agentd/src/intelligence_ingress.rs)、[实际接线断点](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/cell_system_review_20261229/INTEGRATION_PATH.md)

### 已提交信用的只读历史回执

`historical_credit_receipt` 查找既有 batch record，核对原 predecessor、角色/allocator、canonical batch、原 evidence 完整身份，再走既有 pure `prepare` 的精确 IdempotentReplay 分支。新写入仍经当前时间和 trust；历史查询不重新写 ledger/witness，不发放再分配权限，不把 LedgerCommittedUnacknowledged 升格成 WitnessAcknowledged。poisoned witness 和非法回退仍拒绝。[historical append](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-learning-ledger/src/historical_append.rs)、[共享 canonical 比较](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-learning-ledger/src/credit_canonical.rs)

七项新回归覆盖过期/撤销后恢复、absent/type/order、batch 结构/守恒变化、原 evidence、unacknowledged commit、poison 和 witness rollback，并比较持久状态不变。它关闭 lost-ACK 后查询 credit 的窄接口缺口；没有新增可用于 PoUW 的效用统计证据，没有产生全局候选 alpha 账本，也没有证明独立 ledger 之间不重复领取信用。[tests](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-learning-ledger/src/historical_credit_tests.rs)

## 5. 真实测试证据：不能把 472 和 348 合成同树总数

| 记录 | 已核对的实际结果 | 源码绑定和范围 |
|---|---|---|
| Stage A 首次 scoped Rust | 469 passed / 3 failed / 7 skipped | 三项 native-terminal integration 缺少同源 codex CLI；失败日志保留。 |
| Stage A 补齐 CLI 后 | 472 passed / 0 failed / 7 skipped | ledger + Agentd；七个 historical credit 测试及两项 readiness 测试均见 PASS 原行。 |
| Stage B typed neuron | 348 passed / 0 failed / 0 skipped | 原日志、命令、集合摘要已核对；全部25份 final 文件与 main380一致。 |
| Stage B consumers | cargo check all-targets exit0 | Agentd、infer-worker-host、intelligence；这是编译，不是全部消费者测试。 |
| Stage A / B fix+fmt | 归档 exit0 | 仓库要求下未在其后重跑同批测试，不能隐去这个区别。 |

Stage B 测试前24/25文件与 final相同；仅 journal header 签名换行，本轮重建该换行前文本并复算出原 tested SHA。Stage A 测试前11/12文件相同；`historical_credit_tests.rs` 的格式与最后一次冗余 clone 删除按原 postprocess 回执记录，本轮未拥有前格式化原件而重新证明其完整 diff。Stage A final12/12 和 Stage B final25/25均与 main380逐字相符。[A initial](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/cell_system_review_20261229/validation/RUST_TEST_INITIAL.json)、[A pass](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/cell_system_review_20261229/validation/RUST_TEST_PASSED.json)、[A final](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/cell_system_review_20261229/validation/RUST_FIX_FMT.json)、[B pass](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/cell_system_review_20261229/typed_integration/TEST_RESULT.json)、[B final](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/cell_system_review_20261229/typed_integration/FINAL_SOURCE.json)

因此不能写“本轮820项在最终合并树全通过”。R2 与 main380 的实际两父整合仍需要 root/owner 的独立兼容验证。

## 6. 最新 HCSN / theta：有用的受限数值进展及新 CI 失败

指定六份文稿均已读。原 census 绑定26b5，而新 Cell/PFT附录另有明确固定身份；原 census 不是 main380 的语义审计证明。[README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/README.md)、[数学](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/MATHEMATICS_ZH.md)、[实现审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/IMPLEMENTATION_AUDIT_ZH.md)、[Cell 增量](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/LATEST_CELL_DELTA_ZH.md)、[PFT/HIA 附录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/LATEST_PFT_HIA_ADDENDUM_ZH.md)、[R17](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/parameter_field/RESEARCH_PROGRESS_R17_ZH.md)

1. **HX/renewal 条件性数学。** 固定模型与非负系数条件下，实数非自主 renewal 有 [0,1]² 不变域、固定输入收缩与输入增益界；本组常数给出收缩率至少1/2、增益至多2。正性、小增益、时钟下界、固定坐标各有明确假设。原卷积 theta kernel 与单位 DC low-pass 是不同算子，前者不能冒称全时间域增益1。上述性质不能直接移植到整数 TemporalTrace 或任意自组织反馈图。

2. **长时域真实修复。** Torch affine-flow 从易出0×inf的表达式改为基于较慢衰减和绝对 gap 的稳定形式，并保留近相等率 Taylor 分支及未选分支保护。归档 adapted Torch2.9.1 CPU 49/49 与原4方法 unittest不同；新读到的 GitHub pinned Torch2.7.1+cpu 真正执行原4测试，4/4通过。这缩小了跨版本长时域数值资格缺口，不扩张为 CUDA/HIA/大模型质量或加速。[model](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/hcsn/direct_stem_20261227/upstream/model.py)、[原测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/hcsn/direct_stem_20261227/test_long_duration.py)、[adapted receipt](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/torch_qualification/EXECUTION.json)

3. **固定特征编辑。** `preserved_readout_proposal` 已对实际物化 candidate 检查 update norm 和旧行输出，而非只检查理想 delta；同时拒绝不可达目标/满秩保持冲突。HX readout 对错坐标和 dynamics drift 有明确失败。该接口不生产未知内部训练目标，不保证未给出的旧输入，也不改变模型准入。[materialized gate](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/hcsn/theta_memory_20261229/memory.py)、[HX readout](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/hcsn/hx_readout_20261229/qualify.py)

4. **theta 选择研究。** 14个冻结候选、257验证点后锁定ridge1e-8，再评1024点；保存结果 MSE≈2.03305e-14，原无正则≈1.27968e-2，原正谱≈6.88994e-6。这是已知合成标量目标、151固定指数特征和2保留锚点的有限结果。其424项独立复算是上游记录，本轮没有重新拟合/评价。当前源码没有强制读取 PREREGISTRATION；once-only marker只约束当前目录；带符号的新 readout不能继承原正谱完全单调性。它与 R2 全局候选预算、跨目录/跨ledger重复评价正是不同层级。[独立审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/SELECTION_INDEPENDENT_REVIEW_20261229.md)、[冻结选择源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/hcsn/theta_edit_selection_20261229/qualify.py)

### 新读到的 CI 事实

观察时间 **2026-12-29 02:59:31 America/New_York（07:59:31 UTC）**：

- run52471737049 / job162324806304，固定源1466940，依赖NumPy2.2.6、SciPy1.15.3、Torch2.7.1+cpu，完整 artifact 已留存。
- theta三个失败名称为 materialized_retention_rounding_scale_1e+12 / 1e+14 / 1e+15；其 `independent_materialized_drift=0.0`、`linearized_drift=0.0`、rejection为空。原负例要求漂移>1e-10且指定拒绝；在该算术环境中前提没成立。
- 当前 main380 的 memory.py 和 qualify.py 与该 CI 的 SHA **完全一致**；还有5个已取回 HCSN source hashes匹配。这不是在看一个早已修复的旧负例。
- main380的 blocking-ci / postmerge-ci 当时均 cancelled，combined statuses为空；不能写“当前 main380 CI 全绿”。

正确修复方向是保留原失败，独立构造实际物化值在被声明数值语义下确实违反原门的 witness，验证正负对照和异环境。不能删失败、把零漂移当违规、放宽阈值或改变 workflow 来改绿。root 已把该资格修复作为本审计后的独立增量授权；它不属于本文固定 main380 源码。

## 7. PFT / BP-free / HIA：原目标还缺什么

R17的新文件是研究进展快照；固定完整概率读出逆解和可合并 QR 摘要分别早于本增量，后者已在 baseline b075。不能把新文稿当成本22提交中新完成全部 PFT 实现。完整概率+已知 H 的读出问题有可识别部分，token/top-k/未知 backbone 的轨迹没有自动提供这些信息。R/G/e 合并必须共用特征坐标、词表顺序、版本、观察定义；当 d=128、V=50,304时完整摘要约51.6MB，不能仅凭“可合并”认定高效。[R17 §§3–5](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/parameter_field/RESEARCH_PROGRESS_R17_ZH.md)

R17构造119次更新/120次评估没有调用autograd/backward，但用手工梯度迭代。独立64文档留出仍失败：ΔNLL +0.01101750、tail CVaR ΔNLL +0.07173769；KL门通过不抵消两个质量门失败。两种实际跨机分片协议均慢于单机；没有同质量端到端训练优势。完整raw R17外仓证据未在本轮全部取回，以上严格标作已读的上游研究报告，未算本轮重跑。[R17 §§5–6](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/parameter_field/RESEARCH_PROGRESS_R17_ZH.md)

HIA有价值：固定数值语义、受检查的内存/ABI、可测执行计划与局部 kernel 优化。上游软件F64配对约1.261x、SSE2显式profile等报告均有具体域；它们不解决观察不可辨识性、隐藏目标、层间信用、有限保持集耗尽或新轨迹质量。此次typed Rust摘要测试、上游旧HIA结果、root当前u64/u128预算核是三份不同的源码/执行证据，不能串成“完整BP已被原生权重编辑取代”。[PFT/HIA边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/LATEST_PFT_HIA_ADDENDUM_ZH.md)

## 8. R2 剩余 blocker 的更新

| 具体项 | 固定增量后的状态 | 可关闭条件 |
|---|---|---|
| typed checkpoint 接入原owner/CJ03 | 窄范围已补齐，R2整合待其新树验证 | 37文件+R2实际合并后的编译、回归与原历史行为。 |
| 新工作完整readiness | upstream窄修复已有实际记录 | R2宿主复用同边界，并保持查询/取消/协调可用。 |
| credit lost-ACK只读恢复 | upstream窄修复已有实际记录 | R2实际调用原历史入口，原意图不变、不升级未ACK状态。 |
| Temporal长常数/短步长 | 开放；有合法V1停滞反例 | 版本化高精度状态、误差界、反例回归及真实owner冷恢复。 |
| typed训练、历史读取、采用 | 部分接口仍Sparse | 每个被接纳kernel都有状态/参数迁移及下一快照消费合同。 |
| 普通Agent/MCP轨迹完整闭环 | 未由本增量关闭 | 真实provider、选后执行交接、独立Outcome/Credit、候选门、采用和跨进程恢复。 |
| Neural Circuit的未知语义对齐 | typed责任与状态更清楚；质量仍开放 | 不靠给定类型标签获得答案，测未知坐标、漂移、异步、通信成本和未来任务效用。 |
| BP-free训练优势 | 固定特征线性特例成立；一般命题未证 | 真实新任务、内部目标、保持/容量、同质量完整成本和强基线。 |
| PoUW全局风险与跨ledger重复 | historical credit和目录marker均未关闭它 | 复用权威账本的全局候选支出/不重用评价证据；明确单owner与独立托管边界。 |
| theta跨环境负例资格 | **新增确认开放**，旧CI39/42 | 原允差下可独立核对的真实物化违规witness、正负对照、新源码独立执行。 |
| 20小时/人数增长→foundation | 不构成完成证据 | 逐项数学/工程/质量/成本验收；运行时长和用户数本身不推出结论。 |

本审计未修改源仓、门禁、准入、账号或工作流，未推送共享分支。后续资格修复、R2合并与root实际HIA/owner结果应以各自冻结commit和原始成功/失败证据附加，不能回写成本次固定上游已经通过。
