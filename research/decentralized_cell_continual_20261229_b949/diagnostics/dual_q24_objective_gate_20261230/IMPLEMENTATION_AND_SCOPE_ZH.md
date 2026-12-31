# 原表示目标与实际 Q24 输出的可选双门

状态：**实现已冻结，Rust 编译与测试待执行**。没有新增依赖、派发 CI 或运行模型。源码固定于 [91736e53b9dd0ab76beb75dac4644eb1a590120d](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/91736e53b9dd0ab76beb75dac4644eb1a590120d)，以 e463ffa93e25a03931a617af736c31bf1a7fa04d 为基线。两个分阶段代码提交分别为 9ddc914084e08cb07230099a959cb2f72333fdad 与 91736e53b9dd0ab76beb75dac4644eb1a590120d。

本实现沿原 TrajectoryHeadBatchV1、CellHeadRidgeUpdatePortV1、CellHeadObservationHostV1 和 Native Replay 的真实调用路径增加显式选项。原始 generic HeadStatistics 数值接口、legacy constructor、new_strict_q24、旧 payload 和原始目标检查语义保持。新增的公开成本字段是 API 扩展：自行构造 CellHeadUpdateAttemptCostV1 字面量的调用方需填写 runtime_objective；仓内两处构造已同步。没有新增平行 owner。

## 1. 两个目标均需严格下降

记 \(Q=2^{24}\)，raw 参数 source 为 \(a\)、候选为 \(z\)，增广 raw feature 为 \(x=(x_1,\ldots,x_d,Q)\)，raw target 为 \(y\)。source prior 固定于本次 source head，\(\lambda=\lambda_{\rm raw}/Q>0\)。

原目标不变：

\[
Q^4L_{\rm represented}(z)
 =\sum(x^\top z-Qy)^2+\lambda_{\rm raw}Q\sum(z-a)^2.
\]

第二目标使用真正的整行有符号整数除法，而不是逐乘积除法：

\[
s(z,x)=\operatorname{trunc}_0(x^\top z/Q),
\]
\[
Q^4L_{\rm runtime}(z)
 =Q^2\sum(s(z,x)-y)^2+\lambda_{\rm raw}Q\sum(z-a)^2.
\]

同一批数据上实际检查

\[
\Delta_{\rm runtime}
 =Q^2\sum[(s(z,x)-y)^2-(s(a,x)-y)^2]
  +\lambda_{\rm raw}Q\sum(z-a)^2<0.
\]

因为 source 的 prior 成本为 0、候选的 prior 成本非负，这一严格不等式也推出同批实际 action 输出数据 SSE 严格下降。它没有推出独立评价、动作正确率、真实任务质量、NDU 增益或全系统性能改善。

两个目标均为单位行权重、全部 action 行的平方和，没有样本平均或 \(1/2\)。value/uncertainty 参数不参与编辑或目标，但它们照常由同一 native 算术求值并执行输出范围与 uncertainty 非负检查。abstain/routing 的语义和权限不因此改变。

## 2. 原始数据保留与绑定

现有准确类型是 TrajectoryHeadBatchV1。其 from_samples 原本已经从 Native/MCP observation 创建完整 HeadTrainingRowV1，再聚合为 HeadStatisticsV1。本次在这个原位置保留实际已创建的行，不从 G/RHS 或摘要恢复数据。

行按 sample ID 排序，保留原来的 permutation-invariant batch digest 和样本去重语义。只读行由私有 Arc slice 持有，克隆 batch 不复制原始 feature/target buffers。外部没有新增原始行 setter、替换接口或推理 batch constructor；Debug 保持原有 statistics/provenance/digest 字段，不增加原始行输出。

原 batch digest 同时绑定 statistics 与逐样本 provenance/projection，后者已经绑定真实 feature digest 和 one-hot action mapping。新 runtime 结果进一步绑定逐行 raw features/targets/sample IDs 的独立摘要、原 batch digest、原表示目标结果、source/candidate identities。相同 G/RHS 不足以交换原始行。

这里的“真实行”指既有构造路径实际接收并保留的数值；样本类型本身不认证 teacher truth 或 source permission。原宿主继续以 opaque Replay/CognitiveStore/current semantic/Cell owner 准入来源与用途。撤销、到期、current 变化和 writable frontier 检查继续通过原 host 执行，纯数值结果 authority 仍为 DENY_ALL。

## 3. 共享原生算术，没有 generation 重标

CellHeadV1::evaluate 的整行数值运算抽到 crate-private evaluate_rows_q24。公开 evaluate 仍先检查 encoder、generation、cell membership 与 feature width，随后调用同一算术，构造原来的 action digest/output。

训练检查调用相同 private 算术，只对封闭保留的原始行分别计算 source 与 candidate。它不制造 SharedFeatureBatchV1，不把旧 batch 的 generation 改成候选代，也不返回可用于 serving 的 action receipt。原 public evaluate 对 source-generation batch 与 candidate head 的组合继续拒绝 GenerationMismatch，新增数值回归显式覆盖这一点。

所有平方、累计、比例放大和 prior 项均使用 checked i128；失败没有饱和或替代符号。native head 的输出范围/算术失败保留为错误，不当作零损失，也不使用 candidate-only 成功覆盖 source 的失败。

## 4. 最小接入 API 与执行顺序

- CellHeadRidgeUpdatePortV1::new_dual_q24(source, declaration, dataset, binding, solver)，其中 dataset 为现有 &TrajectoryHeadBatchV1；binding.dataset_digest 必须匹配它的完整 digest。该接口不接受可替代的 caller-supplied row 数组。
- CellHeadObservationHostV1::new_dual_q24 与旧 new_strict_q24 完全同参，内部使用输入自带的同一 trajectories。
- NativeReplayCellObservationV1::observe_cell_head/propose 不增加 DTO 或替代 owner。原观察对象继续把原 opaque Replay、实际 SharedFeatureBatch 与同一 TrajectoryHeadBatch 送进原 host。

顺序为原 scope/frontier/bundle/generation/数据/mask/budget 检查、原 ridge solver、原表示目标检查、实际逐行目标检查、原编码/retain。任何一个目标非负均返回 NoUpdate；runtime 溢出或输出失败返回相应错误。后续原 owner/source/current readback 仍执行，纯数值成功不等于 publication 或 adoption。

prepared.runtime_objective_change() 返回已接受候选的实际目标差，prepared.runtime_objective_attempt() 保留原计算记录。原 payload 字节不变，双门 Prepared binding 增加明确 mode domain 和 runtime result digest。旧 strict binding 不添加双门字段。


## 5. 已发生的成本、拒绝和重复请求

CellHeadUpdateAttemptCostV1 保留原 solver_invocations、objective_checks、elapsed_micros 和工作内存字段，并增加可选 runtime_objective。该 attempt 的新工作计数为 checks、rows_started、rows_completed、head_evaluations、elapsed_micros。

head_evaluations 在每次调用共享整头行算术之前增加，准确含义是“算术调用尝试数”。一次失败的调用可能在 action/value/uncertainty 的中途停止，不宣称所有分量均成功执行。rows_completed 只在 source 与 candidate 都成功、所有目标差及行绑定累计完成后增加。它们均不是 Encoder 调用、BP step、样本奖励或 proof-of-useful-work。

- 在原 preflight 或原表示目标阶段拒绝：runtime_objective 为 None，不能伪造一次零成本 runtime 检查。
- 原表示目标已通过、实际目标不降：保留 solver=1、原目标检查=1 和实际 rows/head 尝试/time，再返回 NoUpdate。
- 实际 head 范围失败或算术失败：保留已开始行、已尝试头和耗时，以显式错误拒绝。
- 完全相同请求的 retained receipt 重放：保留原结果身份，新增 solver、两个检查、rows、head 和 runtime elapsed 全为 0；原 host 仍重验当前 source/owner/frontier。
- 同一 proposal ID 的请求变化或 gate mode 变化继续拒绝，不以相同 payload digest 代替完整请求身份。

原 executed_steps 仍表示这次 ridge solver 调用，未把新 head 算术伪装成旧 step。原 elapsed deadline 仍为工作后检查，没有声称能在长行中途抢占。这里不新增计时器线程或后台任务。

新行存储在所有 TrajectoryHeadBatchV1 中保留，因此相对旧 batch 有实际内存增加；旧 constructors 的数值与权限语义保持，不表示它们的 batch 存储量不变。retained_rows_bytes 计入原始行 slice、一个 Arc handle、feature/target Vec capacities，不计 allocator/Arc 控制块、statistics/provenance、构造峰值或总 RSS。dual port 的工作上界在原保守式上加这项，即使 dataset 是外借的也明确收费；它不是整进程的精确峰值测量。

数据边界沿用现有约束：最多 4096 行、64 个 feature、16 个 action。正常成功的实际检查至多 8192 次整头算术调用，每次覆盖 d(a+2) 个乘加和 a+2 个整行除法；目标累计为 O(na)，prior 为 O(a(d+1))。这里没有 Encoder 重算、模型反向传播或新增数据读取。实际行与 tuple/hash 的额外工作仍存在，不能报告成 zero-forward 在线训练。

## 6. 合法 one-hot 四行反例

十行通用例使用 raw ±1 target，属于通用数值行而不是当前 Native/MCP one-hot 输出。本次另以现有 Native record → TrajectoryHeadSampleV1 构造四行合法轨迹，两个 action 的 target 均为 (Q,0)，第二 action 参数固定为 0：

- 第一 action 的 source raw 参数 (w,b)=(3,Q)；
- 四个 raw feature 为 Q/4、−Q/4、Q/4、−Q/4；
- lambda_raw=Q，固定 source prior，其他 head 行保持原合法 fixture。

连续 ridge 第一 action 的最优 raw 权重为 12/5，bias 为 Q；现有 ties-even rounding 给候选 (2,Q)。原表示目标在 source 的 Q^4 loss 为 9Q²/4，候选的拟合项为 Q²、prior 为 Q²，故变化为 −Q²/4。

实际整行 accumulator 分别为 Q²±3Q/4（source）与 Q²±Q/2（candidate）。除以 Q 后向零截断；这些 accumulator 都为正，因此四行实际输出均为 Q、Q−1、Q、Q−1，source 与 candidate 的 raw data SSE 都是 2。候选新增 prior Q²，实际 regularized objective 变化为 +Q²。因此旧严格门可以接纳、双门必须 NoUpdate。不得把 bias 先分离后分别向零截断；那会错误地把负 feature 行的输出算成 Q。

测试直接调用真实 ridge solver、原表示目标函数、共享 native 行算术和真实 TrajectoryHeadBatch 构造。上述数值是冻结的数学期待；本提交没有执行这些 Rust tests，不能据源码断言实际测试已通过。

## 7. 已写回归及实际执行状态

新增 8 个 Neuron 测试和 1 个 Native integration 测试；另强化既有 batch permutation 测试为完整 batch equality。所有新测试在本提交时均为待执行。

| Target / filter | 已写检查 |
| --- | --- |
| hepta-neuron lib: cell_head_runtime_objective::tests::general_ten_row_counterexample_calls_shared_native_arithmetic_and_serving | 冻结十行通用数值例，原目标 −11Q²/32、实际目标 +3Q²；共享算术与真正 public evaluate 一致；候选不能使用旧 generation batch |
| hepta-neuron lib: cell_head_runtime_objective::tests::equal_moments_cannot_replace_actual_rows_or_their_runtime_result_binding | Native one-hot A=(0,0,3,3)、B=(0,1,1,4) 的 G/RHS 相同，但实际 SSE、原 batch/projection 与新 row/result digest 不同 |
| hepta-neuron lib: cell_head_runtime_objective::tests::runtime_binding_failure_does_not_claim_any_row_arithmetic | 其他原样本、lambda 或 source head 不匹配时在 rows/head=0 处拒绝 |
| hepta-neuron lib: cell_head_update_port::tests::dual_q24::legal_one_hot_native_rows_reject_runtime_nondecrease_after_original_decrease | 合法四行 one-hot 反例，原 strict 接受而 dual 拒绝，真实已发生工作保留 |
| hepta-neuron lib: cell_head_update_port::tests::dual_q24::dual_acceptance_and_exact_replay_preserve_payload_and_report_only_new_work | lambda=Q 与 Q/2 两合法下降例、旧 strict payload 等同、dual binding 独立、精确 retry 零新增工作、冲突请求拒绝 |
| hepta-neuron lib: cell_head_update_port::tests::dual_q24::pretruncation_no_update_does_not_claim_runtime_head_work | 原目标零变化时 runtime 未运行 |
| hepta-neuron lib: cell_head_update_port::tests::dual_q24::runtime_output_failure_preserves_work_already_performed | source 输出 16Q 超过 head 范围，已发生 solver/check 与一次 head 尝试保留，失败不被当作零 SSE |
| hepta-neuron lib: cell_head_update_port::tests::dual_q24::dual_uses_original_dataset_identity_and_charges_retained_rows_before_work | 同矩不同原行不能交换完整 dataset；内存不足在 solver 前拒绝 |
| hepta-agentd integration target native_replay_cell_head: actual_native_replay_dual_objective_reaches_same_current_and_writable_owners | 原 Native/capture/Replay/CognitiveStore/current artifact/semantic/writable owner 真实调用，单行双门、retry、frontier/source 撤销与到期原路径 |

十行例通过原有两 action fixture 表达；第二 action 的 target、参数与变化恒为 0，对两套损失均贡献 0。它没有把通用 ±1 raw target 伪装成 one-hot 轨迹。

Native 集成使用明确的 mock response provider、initial weights、ByteMean backend 与测试 keys；覆盖真实 owner API/数据流与拒绝路径，不能替代真实 teacher、真实选中生产 Encoder 或部署质量实验。另一个独立集成工作负责 selected base/adapter Encoder 的组合，本分支不把该工作提前算通过。

### 本次实际做过的有限检查

1. GitHub 14/14 Rust 文件全文读取与源文本精确一致，固定各 blob 见 SOURCE_SCOPE.json。
2. 恢复的 /tmp 环境以 Python 标准库读取这 14 个本地文件，对预期文本逐字节比较并计算 SHA-256，实际 exit 0、14/14 一致；完整记录见 SOURCE_BYTES.json。
3. git diff --no-index --check 对两个局部源码目录返回 exit 1、空输出。该模式会因目录存在差异返回 1；这里仅记录未输出 whitespace diagnostic，不把它写成普通 git check exit 0 或 Rust syntax pass。
4. 未找到 rustfmt；未安装 tree_sitter / tree_sitter_rust；没有 Rust AST、编译、原生测试、模型执行或新 CI dispatch。未安装新依赖。

/tmp 的 source/base 目录只是精确文件快照，不是完整 Git/Cargo 工作树。原 AGENTS 的 just test → just fix → just fmt 顺序仍由最终原生验证工作树执行；上述 byte readback 没有替代该门禁。

## 8. 保留的边界

该可选门闭合的是“同批原表示目标下降不保证实际整行 Q24 输出目标下降”的具体数值缺口。它没有解决数据授权、训练历史完整性、教师正确性、独立评估泄漏、跨请求分布漂移、withdrawal 后目标改变或生产 reward/adoption 的完整性。

source prior 固定于本次 head，仍是单代比较。它没有改 campaign 固定 anchor 重算、withdrawal 更新或旧 codec；不能在撤回后保留含已撤回来源的旧参数作为目标不降时的 fallback。拒绝 dual proposal 表示本次候选未通过，不能声称完成了 unlearning。

严格双目标门可能拒绝某些仅在一个目标上改善的候选，也不保证总能生成通过候选。现有连续 ridge、浮点求解与 Q24 rounding 保持，未新增整数全局优化、BP replacement 定理或全系统收敛保证。原 source/current 生命周期和真实发布权限必须仍由宿主验证；数值摘要不是授权。
