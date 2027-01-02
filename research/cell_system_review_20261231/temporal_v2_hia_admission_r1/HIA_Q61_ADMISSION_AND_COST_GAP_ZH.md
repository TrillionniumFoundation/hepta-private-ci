# Temporal V2 Q61 原生回复接纳与 Cell/NDU 成本接口缺口

## 本次结论与证据边界

新增的 std-only Rust 数值接纳模块已经在 ROG Linux 编译并实际执行，读取此前已封存的 HIA R1 调用账本。它接纳 4,089 个原成功回复，保留 19 个原拒绝，并拒绝 81,738 个有意改坏的回复。Python 独立大整数 oracle、整数域边界和账本解析检查合计 100,583 项。两个程序消费的是同一份既有账本；这不是新增任务样本，也没有重新调用 HIA、模型或云端训练。

本次只闭合 **64-byte 请求 / 112-byte 回复的标量算术接纳边界**。生产 Cargo 链接、完整 typed Cell 原调用、持久化本地计量、NDU 价格/单位约束和采用收益仍未闭合。这里没有把本地 FFI 时间、固定 102 轮计数或预测 MAE 换成原 owner 的 NDU 费用。

输入来源固定为 hepta-private-ci commit 747f4508bd3147420d70e255229300176401e75d。SOURCE_BINDINGS_747.json 绑定 21 份原文件；COST_SOURCE_ADDITIONS.json 补充三份原 journal/owner 文件。旧 credit R1/R2、原生 Q61 R1 的源码、结果和 manifest 均保持原字节。

## 1. 原生执行与回读执行是两个身份

原生 HIA 身份为 cell-rsi-d053-hia-temporal-r1-rog-001，其 NATIVE_CALLS.bin 为 948,456 bytes，SHA256：

2adb0d33aaf031494a2dbde95b9bc617ff737ca902ab26889a1dfb48d6f26822

本次完成的回读身份为 cell-rsi-d053-q61-admission-readback-r1-rog-001，durable job 1a2d49509b3-5600-3fb6。原账本与输入源码在执行前后均按 SHA256 校验不变。Rust 工具链为 rustc 1.100.0，commit 0ef1bc386059596dada8fb65b50425aab2ea637a，host x86_64-unknown-linux-gnu；编译启用 overflow-checks=yes。

| 原记录 | 本次接纳结果 |
|---|---:|
| 原 HIA 成功回复 | 4,089 / 4,089 |
| 原 HIA 拒绝 | 19 / 19 均不接纳 |
| 改坏状态且同步修正读出 | 16,314 次拒绝 |
| 改坏请求 echo 的一个 word | 32,712 次拒绝 |
| 改坏 projection/error/active/rounds | 16,356 次拒绝 |
| 错误回复长度或 written | 16,356 次拒绝 |
| 新 HIA f0 调用、新模型调用、新独立前缀 | 0 / 0 / 0 |

Python 还检查了 2,376 个直接大整数分子 oracle 案例、严格零端点、整值截断与“先截断局部商”的差别、完整数值域极值及 bool/int/float 边界。所有检查计数不是独立统计样本数。

实际进程记录：Python 回读阶段 201,909,720 ns，Rust 编译 563,448,332 ns，Rust 回读进程 2,410,735 ns；总包装执行 863,725,253 ns。这些是本次验证开销，不是原 HIA 的性能测量，更不是 Cell/NDU 已结算成本。原账本保存的 FFI wall 12,539,392 ns 和 process CPU 19,959,255 ns 仅按原值读回。

RESULT_READBACK_R1.json 是 Python 原结果；它明确记录该脚本自身没有编译 Rust。Rust 的实际编译和执行由 EXECUTION_R1.json 与 RESULT_RUST_READBACK_R1.json 单独证明，不能把两个作用域的字段混读。

此前本地 R0 已运行到写结果时遭遇 ENOSPC，RESULT_READBACK_R0.json 为 0 bytes。R0_WRITE_FAILURE.json 保留该失败，R1 使用新的执行身份；没有重建一个虚假的 R0 完整结果。R1 的 verifier 与 R0 只改变执行身份字符串，数值模块不变。

## 2. 不计算替代宿主商的 Q61 接纳条件

记原 Q61 状态为 S，候选回复状态为 Z，Q24 drive 为 d，并令：

- F = 2^37，H = 2^27；
- T = dF；
- 1 ≤ τ ≤ 86,400,000,000 < 2^37；
- 1 ≤ Δt ≤ 2^64−1；
- S、T、Z 均在 [−2^64, 2^64] 内。

原 Temporal V2 的整值语义是：

\[
V=\frac{\tau S+\Delta t\,T}{\tau+\Delta t}
  =T+\frac{\tau(S-T)}{\tau+\Delta t},
\qquad Z=\operatorname{trunc}_0(V).
\]

取 a = τ + Δt，n = τ(S−T)，δ = Z−T，ρ = n−aδ = a(V−Z)。由于 a > 0，接纳条件恰为：

\[
\begin{array}{ll}
Z>0:&0\le \rho<a,\\
Z<0:&-a<\rho\le0,\\
Z=0:&-a<\rho<a.
\end{array}
\]

零分支的两端必须严格；把它变为闭区间会接受实际值 ±1 的错误零回复。该条件验证的是整个 V 的向零截断，不是 T + trunc0(n/a)。测试显式构造两种符号的后一种错误并拒绝。

### i128 不会错拒正确回复

直接构造 τS + ΔtT 在合法极值下可超出 i128，不能照搬 Q24 V1 的分子比较。这里改用差分残差：

\[
|S-T|\le2^{65},\quad |n|<2^{102},\quad a<2^{65}.
\]

对正确的 Z，|ρ| < a，故：

\[
|a\delta|=|n-\rho|<|n|+a<2^{103}.
\]

因此正确回复的 product 和 residual 始终落在 i128 内。非法远端候选可能使 aδ 接近 2^130；代码用 checked_mul / checked_sub 拒绝它，不发生 wrap，也不将 arithmetic failure 当成近似正确。输入域必须先验证，这一证明才成立。

初始状态单独接纳：previous=0、Δt=0、S=0，且 Z=T。原 kernel 仍要求合法 τ、drive、prediction。非初始请求要求 previous=1 和 Δt>0。

### 完整回复检查

temporal_q61_admission.rs 与 q61_reply_admission.py 检查：

1. 固定 version=2、previous∈{0,1}、请求64 bytes、回复112 bytes、written=112；
2. τ、Δt、old state、drive、prediction 的原整数域；
3. 完整64-byte source echo，不能用 dataclass 的宽松数字相等代替；
4. Q61 state 的域与上述残差条件；
5. Q24 projection 为 sign(Z)·(|Z| >> 37)，然后再计算 bounded error；
6. error、active、以及原冻结实现的 0/102 division-round 字段。

Rust 先检查 activation 等于有界 projection，才计算 activation−prediction；恶意 i64 极值不会进入该减法。Python numeric API 使用 type(value) is int，拒绝 bool/float 混入。

此模块不重新执行 transition quotient，不对失败回复产生替代值。Q24 位移只核验只读投影，不参与下一次 Q61 状态更新。

### 上游边界仍然存在

标量 ABI 没有 scope、sequence、objective、writer epoch 或权重版本字段。完整 TemporalTraceConfigV2::validate_frontier、typed checkpoint 的私有构造/摘要、原 tick 以及原 Cell owner 必须继续承担这些绑定。source echo 只能证明数字回复绑定了该输入，不能单独证明调用发生或授予调用权限。

完整正时间前缀的 Δt 最大为 2^64−2；raw Δt=u64::MAX 是扩大的算术域测试。候选 τ 改变 config digest，因此必须从 sequence=1 重放原始完整前缀，不能拿原配置最后一个 checkpoint 直接接候选参数。102 rounds 是固定实现字段，不是经认证的 CPU、墙钟或收费记录。

## 3. 原 Cell 成本的真实含义

固定源码 [cell.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/747f4508bd3147420d70e255229300176401e75d/codex-rs/hepta-neuron/src/cell.rs) 中，decide_cell 先取得模型输出，再调用 definition.native.step。随后构造的 [CellExecutionCostV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/747f4508bd3147420d70e255229300176401e75d/codex-rs/hepta-neuron/src/cell_types.rs) 只有以下七项：

| 字段 | 当前原值来源 |
|---|---|
| model_latency_micros | model output.runtime_receipt.latency_micros |
| queue_age_micros | 模型请求的原 measured queue age |
| resident_bytes | model runtime receipt |
| transient_allocation_bytes | 模型输出的原 transient observation |
| checkpoint_bytes | typed checkpoint 的 bounded encoded bytes |
| consumed_input_bytes | encoder 原消费字节 |
| truncated_input_bytes | encoder 原截断字节 |

没有字段记录 native.step、reply admission、commit validation 或 candidate replay 的局部开销。模型 request 的 durable admission 与 queue-age 恢复规则已经存在；它们不能被当成本地数值执行的许可或账单。未知 queue 成本保持未知，不能用恢复耗时或零替代。参见 [cell_inference.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/747f4508bd3147420d70e255229300176401e75d/codex-rs/hepta-neuron/src/cell_inference.rs)。

[CellKernelV1::step](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/747f4508bd3147420d70e255229300176401e75d/codex-rs/hepta-neuron/src/cell_kernel.rs) 当前只返回 checkpoint/signal 或错误，没有携带 attempt usage；数值失败在该接口处也不会产生可持久化的本地 usage 记录。

### 一次 durable commit 会再次计算 kernel

[cell_journal_transition.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/747f4508bd3147420d70e255229300176401e75d/codex-rs/hepta-neuron/src/cell_journal_transition.rs) 的 validate_commit 再调用 native.step。

- 新 decision 在 cell.rs 运行一次 step；
- 正常新 durable commit 在 [cell_journal.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/747f4508bd3147420d70e255229300176401e75d/codex-rs/hepta-neuron/src/cell_journal.rs) 运行 validate_commit，比较原 checkpoint 后才 persist；
- 冷恢复在 [cell_journal_codec.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/747f4508bd3147420d70e255229300176401e75d/codex-rs/hepta-neuron/src/cell_journal_codec.rs) 重放同一 validate_commit；
- 已提交操作的纯 lookup/reconcile 可以返回原 receipt，不因此重新派发模型或伪称进行了 kernel 调用。

因此把 V2 step 直接改为 HIA 后，正常 durable 新提交不止首次 decision 一次数值工作。不得移除原 compare-before-persist 校验来改善成本，也不得给冷恢复重复收取原模型费用。应分别记录确实发生的本地校验工作。

V1 commit codec 恰编码七个原成本数，decode 后要求 finish。直接给 V1 record 末尾追加费用字段会破坏原协议。最小可行扩展必须有明确版本/新 record 规则，保留旧 receipt 原语义与旧读取拒绝行为。

## 4. 已有可复用接口，不需要虚构一个全新费用系统

### 本地 numeric attempt 模式

[gaussian_pairwise_native.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/747f4508bd3147420d70e255229300176401e75d/codex-rs/hepta-neuron/src/gaussian_pairwise_native.rs) 已有：

- FreshTransition / DeterministicReplay 目的；
- request_digest 与 elapsed_nanos；
- result 与 cost 一同返回的 LocalAttempt；
- 普通数值拒绝保留已发生开销，allocation trap 可能来不及产生 receipt；
- owner 在最终 current/deadline 判断之前承担费用，replay 不重用原外部 dispatch 费用，也不再发起一个模型 dispatch。

Temporal V2 应复用这一语义。实际 owner wrapper 还要区分 fresh decision、commit validation、recovery replay、candidate replay 的真实发生次数；该区分是本地 usage purpose，不应偷换成额外模型请求。

### NDU 已有的约束

[hepta-types/ndu_snapshot_ref.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/747f4508bd3147420d70e255229300176401e75d/codex-rs/hepta-types/src/ndu_snapshot_ref.rs) 明确是 digest-only reference，不含 projection/policy 字节，也不是 owner signature/grant 的证据。Cell tick 的 ndu_snapshot_digest 因而不能证明费用已结算。

[group.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/747f4508bd3147420d70e255229300176401e75d/codex-rs/hepta-ndu/src/group.rs) 的 GroupCellObservationV1.cost_micros 进入物理资源上限累计；候选 cost_q32 则进入效用比较。两者不同单位。preflight_bound_group_future_cost_v1 是对剩余预算的报价校验，明确不是 reservation 或 execution permit。

[information_action.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/747f4508bd3147420d70e255229300176401e75d/codex-rs/hepta-ndu/src/information_action.rs) 已有可复用的严格规则：

- 固定 owner epoch、intent、model/information snapshot、objective、theta 和 numeric profile；
- 明确 axis registry、normalization、price manifest、完整费用证据；
- 费用未知不等于零，预先已有费用/事件不能变成免费重试；
- phase reservation、Pending/Unknown/Measured、overrun 保留、禁止修改已封存观察；
- 同 owner+intent+phase 的事件身份不能靠换模型/价格变成新事件。

但该模块自身声明是纯算术/内存 journal，既不校准价格，也不认证证据或实现 durable owner。单一效用轴的 conditional pre-spend 规则也不能自动扩展成通用多轴 NDU 定理。把 FFI ns 乘一个自填常数写入 Measured 会绕过这些原义务。

## 5. 最小可落地接入切片

以下是接入设计，尚未合入生产；不要把它列作已实现接口。

### A. 独立 V2 native ABI 与 typed admission

保留已有 Q24 V1 neuron_temporal_trace，新增独立 V2 Q61 feature/module/source entry 和相应 buffer contract。当前 Cargo hia-native feature 只列既有 temporal-trace/credit，原 utils wrapper 文档明确 Q24 V1。本次独立 f0 ELF 不能直接冒充 Cargo 原库。必须通过固定 compiler pin 的原 B1/B2/B3 / source-bound build 路径产出新库，再由新增 wrapper 调用。

标量结果经过本次 admission 后，仍由 Temporal V2 原 step 代码构造完整 checkpoint 和 signal，保持 typed Q61 state、config/scope/objective/body/predecessor/input 摘要及原时间/sequence 规则。不能把它转换为 Sparse credit。

### B. 返回一次本地 attempt，而不是只返回成功 state

建议的最小概念接口是：

- owner 提供已接纳的原 request binding；
- wrapper 返回 LocalNumericAttempt { purpose, request_digest, measured_usage, result }；
- result 是完整 numeric batch 或失败；usage 对普通失败仍存在；
- width 个标量调用中的部分失败不发布部分 checkpoint，但保留已发生调用数与时间；
- kernel artifact/profile、原 operation、writer epoch、source frontier、candidate/prefix 身份由 owner 外层绑定；64-byte scalar digest 不足以单独承担这些身份。

计时范围必须显式声明是否包含编码、分配、native invoke 和 reply admission。所有“总成本”主张还需覆盖该范围以外的 admission、journal、build 与候选评估。64/112 bytes 只表示 ABI payload；它们不是进程全部内存或实际峰值分配。

### C. 原 owner 的持久化 attempt 与恢复边界

在调用前持久化本地工作意图/预算预留，在正常返回后保存原 usage。返回失败、候选变旧、最终 deadline 超限都不能删除已经发生的费用。trap/crash 使 usage 不可确认时，保持 Unknown / pending，原 readback 决定后续行为。

对 committed lookup、fresh decision、commit validation、cold replay 和 candidate replay 分别建明确规则。不能把读取已提交 receipt 的行为计成新的 HIA 调用；也不能因为候选选择 KEEP 就抹去已完成的搜索费用。研究批次的 baseline、全部候选、验证、构建和实际采用成本必须按物理发生去重。

### D. 单位/价格与剩余预算保持原 NDU 约束

物理时间、process CPU、resident/transient/checkpoint bytes 和效用 cost_q32 分开保存。任何转换都需原 accounting/price/normalization profile；微秒舍入、共享物理工作的去重、并行 wall/CPU 的口径也必须属于该 profile，不能默认使用一个比例。

已有 information-action 的 phase 上限与 intent 规则要求把多候选批次作为明确声明的批次计费，不是为每个神经元临时制造一个独立费用事件。Group preflight 成功后，仍由真实执行 owner 预留并计量。

### E. 必须发生的生产验证

1. 同一真实 typed Temporal V2 Cell 通过原 model admission、原 HIA wrapper、原 journal commit 和冷恢复，逐整数等价；
2. normal decision 与 commit validation 的两次实际数值工作分别可观察；lookup 不凭空增加调用；
3. 普通数值拒绝、部分 batch、trap/uncertain、stale frontier、late deadline 的费用不丢失；
4. V1 receipt/codec 保持原语义，新的费用记录有版本与 witness/readback 测试；
5. 同一原 action/feedback/权重版本的候选完整前缀重放，独立未来目标与全成本通过后，才能讨论 adoption 或净收益。

当前交付可进入 A 的 numeric-admission 小切片；B–E 仍有真实实现与 owner evidence 缺口。局部数值证明不能推出“通用学习已完成”“所有 RSI blocker 已闭合”或“超越现有 agent 范式”。

## 6. 复现

本回读不需要再调用 HIA。使用固定 ledger 的原 bytes，先验证其 948,456 bytes / SHA256，再运行：

    python3 verify_saved_native.py --ledger /absolute/path/NATIVE_CALLS.bin --output RESULT_READBACK_NEW.json
    rustc --edition=2024 -C overflow-checks=yes -O verify_saved_native.rs -o verify_saved_native
    ./verify_saved_native /absolute/path/NATIVE_CALLS.bin

RESULT_READBACK_NEW.json 的内容仍使用冻结 R1 execution label；真正新执行必须由新包装记录赋予新的身份，不能覆盖 R1。Rust runner 本身只核验账本尺寸和记录内容；实际完成包装另外验证 ledger SHA256 和所有 source SHA256 前后不变，因此单独运行 Rust runner 不能代替完整 provenance 检查。

本报告的原始执行记录、源码、编译日志与完整 binary 均保存在 ROG 任务目录；最小 GitHub 交付保留源码、原结果与 pins，避免重复提交旧 native ledger 和构建二进制。
