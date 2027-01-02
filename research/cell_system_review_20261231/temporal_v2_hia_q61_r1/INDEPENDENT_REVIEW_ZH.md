# HIA Temporal Q61 scalar：独立静态审查

审阅者 /root/phasepair_integration。本次只读核对 frozen HIA kernel、native_kernel.py、verify_native.py 与固定 747f Rust temporal_trace_v2.rs。没有运行 HIA、Python 数值面板、Rust、构建或原生执行，也没有修改对方源文件。

结论：在声明的整数输入域内，没有发现 Q61 尺度、wide arithmetic、整值 toward-zero 修正或完整前缀回放的阻断性源码缺陷。以下是静态范围确认，不是 R1 实际运行通过声明。输入清单的 execution_id 为 cell-rsi-d053-hia-temporal-r1-rog-001；R0 已丢失的完整输出未重建、未合并计数。

## 精确已审源码

| 文件 | 字节 | SHA256 |
|---|---:|---|
| hia_temporal_r0/work/temporal_q61_scalar.hepta | 17113 | 0d3aad0516afcd6f15dedb3a89029ed5929cf7d1c0f2f41bcf6a3b16b9332362 |
| hia_temporal_r1/runner/native_kernel.py | 7250 | 78f8772e7cf23df5afcef1879f0d6e2be14bc6e1dce812920d650fe51a162943 |
| hia_temporal_r1/runner/verify_native.py | 9160 | 1739ca34585bf0fcc98aa1d089882577871f54a1fdc2506371a808381f411f11 |
| source/temporal_trace_v2.rs | 10372 | bcda14a4b94051fb72caca2a7abc20e0bc9af5704b82e5ffbd7db385b5a284de |

四份实际文件 hash 与 R1 INPUT_MANIFEST 相应条目一致。该 manifest 还锁定 R2 合成输入结果 SHA256 f67020e949a4ba690a884dc265672e90614b19439eeafc53e2ad049c4298eacc。这里没有重新审阅已有 R2 ActionCredit 身份修复。

## 1. 整数域、尺度和 ABI

Rust 原值为 H=2^27、F=2^37、state_limit=2^64、tau_max=86400000000。HIA 与 Python 使用相同常量。驱动和 prediction 以 Q24 表示，状态等于 drive×2^37，因此是 Q61；输出投影只用于读出，下一步使用返回的完整16字节有符号 Q61 状态。

输入严格为64字节，8个 little-endian u64：version=2、previous 0/1、tau、dt、old 的低/高 limb、drive 与 prediction 的 i64 位模式。有效 old limb 被精确限制为 [-2^64,2^64]：high=0 的全低字、high=1且low=0，以及high=u64::MAX的全低字。其他正/负上溢表示拒绝。drive/prediction 的 unsigned magnitude 校验正确拒绝 i64::MIN 和超 H 值。

genesis 必须 previous=0、dt=0、old=0；有前驱必须 previous=1、dt>0。tau 在 [1,tau_max]。先检查源长度和全部数值，再检查输出容量；无效或容量不足均在 emit 之前返回，符合不写部分结果的设计。成功输出112字节，前64字节逐字复制原请求，然后返回 Q61 state、Q24 projection、绝对 prediction error、正激活标志以及实际固定 division rounds。

完整历史的原正 u64 时间戳最多产生 u64::MAX-1 的 dt；raw arithmetic 另覆盖 u64::MAX，是显式更大算术域，不应称为该时钟历史中实际可到达的间隔。验证代码已标出 full_u64_dt_is_raw_arithmetic_scope。

## 2. 有界 wide arithmetic 与整值舍入

对有效驱动 U=drive×F 与前态 X，|U|、|X|≤2^64。差值绝对值≤2^65，tau<2^37，因此 |tau×(X−U)|<2^102。分母 tau+dt 为正且<2^65。这正是 divide_102 扫描102个有效位和双 limb 分母所需的域。

乘法使用32位 limb 展开，输入幅度和高字额外乘积都在有界 u64 内。除法维护 remainder<denominator；每步左移后至多低于2×denominator，故其高字检查不会溢出。quotient 最终小于2^65，低字左移后为偶数，因此补一位的 checked add 不会在 u64::MAX 上再加一。所有 wrap 操作承担明确的128位模加减/取负作用，未用 wrap 隐藏越界的有效数值状态。

原 Rust 数学值为：

trunc0((tau×X + dt×U)/(tau+dt))
= trunc0(U + tau×(X−U)/(tau+dt))。

仅先截断分数项再加 U 会错一单位。HIA 先形成整数 base=U+trunc0(numerator/denominator)，保留非零 remainder 标志，再在 base>0且原分数余项为负时减1，在 base<0且余项为正时加1，其他情况保持。这与原 Rust 的 remainder 符号修正完全一致，包括 base=0、符号跨越和负数小于一单位的情况。

project_q24 对状态绝对值右移37位，再恢复符号，等同有符号向零除 F。prediction error 的差值最大2H=2^28，不会发生 i64 差值溢出；width≤256时求和再整数平均也保持原 Rust 范围。正激活标志对非零正投影返回1，与原核 active_fraction 的分量谓词一致。当前 replay 输出没有声称生成原 Cell 的完整校准/动作/成本 receipt。

## 3. 独立 oracle 与完整前缀

native_kernel.expected 直接使用 Python 无界整数计算 tau×old+dt×drive×F，再一次有符号向零除法。它不调用原 HIA 差值展开、limb 运算、102位除法或余数修正，也没有复用 Fraction/shadow derivative。该 oracle 数值表达式与 HIA 路径独立。

每个调用比较全部112字节，包括原始输入前缀、完整 Q61 state、投影、error/active/rounds；不只比较最后一个标量。宿主下一步使用已比较的 Q61 state。由 genesis 起逐步核验，能够支撑该完整回放的数值归纳；没有把投影后的 Q24 当下一步状态。

validate_history 在任何 native call 前遍历整个 bounded prefix：width、连续 sequence=1..N、严格递增的正 u64 时间、精确向量宽度和每个原始 Q24 元素均采用 type(value) is int，bool/float 不被当整数接受。前缀长度为1..1024；没有内部截断。四个故意损坏前缀控制要求 kernel.calls 不变。raw packet helper 只是固定数值域的编码器，不应升级为生产身份/权限验证接口。

R2 原始文件按完整 SHA 锁定；相同16条合成历史和78个候选即使新执行，也不是新增独立任务样本。finite-edit 比较核对新执行的最终 activation 差与 R2 原 response，结果中的 action_subject 来自固定原件。该 raw HIA ABI 本身没有 generation、scope、objective、clock epoch、checkpoint digest 或签名；不能据112字节数值回包直接产生原 Cell checkpoint 或 NextUse 权限。

## 4. 执行器与失败证据范围

研究执行器建立一个 RW 映像后切成 RX，再对每个物理调用分配新 source/output/workspace 和 canary。它检查 source、workspace、前后 canary、成功回包及未用输出 suffix；失败请求要求输出完全不变。这是分配缓冲区 canary 检查，不是 guard-page 隔离或所有读越界的证明。

build result 必须明确通过且声明 fresh B1/B2/B3 与锁定字节相同，读取 image 后再次比较 image SHA。R2 原件独立校验 SHA。当前静态审查未重新运行原编译链，也没有独立确认远端 R1 build/call receipts；该部分以新执行真实保存的报告和 exit status 为准。

observer 显式标为复用 RX image 的 research batch observer，非原官方 fresh-child observer。每次 native call 的原始 source/output、返回码和 wall/process CPU 数据写入 ledger，结果保存 ledger SHA 和源码 SHA；失败校验会留下失败状态而不改成 passed。异常之外的进程资源信号可能没有完整 RESULT，应保留外层进程退出记录，不能据缺失 JSON 推断成功。

## 5. 成本和预算的精确口径

- scalar_native_calls 是物理标量调用数；source_bytes_passed=64×calls、reply_bytes_written=112×calls 是有效载荷量，不含 guard、Python分配、ledger记录或进程映像。
- ffi_call_wall_ns / ffi_call_process_cpu_ns 覆盖进入/返回 FFI 的计时，包含该边界的调度开销；不含后续复制、oracle、ledger写入和校验。它们不是纯机器指令数或原 owner 的延迟 receipt。
- replay_host_wall_ns 从 validate_history 完成后开始，所以包含回放期的 packet/分配/调用/比较/记录与宿主循环，但排除完整前缀预验证、文件加载、编译和 image 初始化。报告若使用“完整端到端成本”一词，需要明确这些未计入项；当前该字段只能按这一实际边界解释。
- 每个有前驱标量固定102轮除法，genesis为0。候选 break-even ratio 使用该候选完整重放的标量次数，不摊入已复用 baseline、其他候选或构建成本，且指标是同一历史的 prediction error units，不是真实业务收益。
- original_owner_charged_ndu、original_cell_cost_receipt、future_net_benefit 等仍为 None，real_owner_adoption 为 false；这个边界正确，不能用研究 CPU 计时补造原 owner 扣费。
- 1024×256 是验证器的输入形状上限，不保证每个合法最大前缀都能在10秒 CPU、16 MiB ledger等整个批次限制内完成。超预算须作为实际执行失败/资源限制记录，不能降低检查或缩短原前缀后沿用身份。

## 未闭合的生产边界

此切片是带实际机器执行计划的限定整数 primitive。它没有把 HIA 静态 build seal、原 runtime tuple、完整 Cell owner epoch/checkpoint、真实 source admission、原 NDU 账本和任务收益连接成生产闭环。数学和 raw ABI 的本次静态核对没有发现需改动冻结数值核的问题；后续接入仍必须通过这些原 owner，而非用已验证的数值结果替代它们。
