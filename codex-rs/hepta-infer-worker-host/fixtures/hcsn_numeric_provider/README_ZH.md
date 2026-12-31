# 注册 numeric32 → 真实仿射 provider → leased HCSN

本切片增加一个实际执行 32×32 Q24 仿射运算的 provider，并将它接到已有 Unix FinalUse、Assigned control、worker/control WAL 和 Cell owner 生命周期。外部 provider 的权重、head、运行映像与本地 recurrent HCSN 的参数、readout、checkpoint 分开绑定。原注册 ingress V1 的 `BackendContractMissing` gate 保持原样；新路径是显式选择的新 `HcsnProjectedNumeric32KernelV1` 候选，构造它不会完成 adoption 或启动 Agentd。

本目录的 `RUST_PROTOCOL.json` 在首次 Rust 运行前冻结。首次运行结果、失败与后续规范化应另存资格记录，不能通过改写协议抹去失败。当前源文件本身不构成通过证据。

## 1. 数学契约

令 `Q = 2^24`，输入、权重、bias 都是有符号 Q24 整数。输入恰好 32 维且 `|x_j| <= Q`；权重恰好 1024 项，bias 恰好 32 项。每行要求：

\[
|b_i|+\sum_{j=0}^{31}|W_{ij}|\le Q.
\]

执行的是完整和的最近偶数舍入：

\[
N_i=b_iQ+\sum_{j=0}^{31}W_{ij}x_j,\qquad
y_i=\operatorname{RNE}(N_i/Q).
\]

bias 必须放在完整整数和内。例如 `W*x/Q = 0.5` 且整数 bias 为 1 时，结果为 `RNE(1.5)=2`，不能先把 0.5 舍入成 0 再加 1。实现先对 `N_i` 的绝对值做 quotient/remainder 与奇偶判定，再恢复符号；正负 half-tie 对称。

上述行约束给出 `|N_i| <= Q^2 = 2^48`，所以 `i128` 累加有明确余量，舍入结果仍在 `[-Q,Q]`，不需要 clipping 或 saturation。对于完整独立输入盒，这个行约束也是充要条件：选择各输入端点，使所有权重乘积同 bias 的符号对齐，则 `N_i/Q` 正好等于正或负的整数 `|b_i|+sum|W_ij|`；行和超界就会得到一个真正超界的顶点输出。

这只是仿射输入盒保持结论。它不证明带离散舍入的距离收缩，也不证明完整 F64 HCSN 严格收缩、任务质量、可学习预测或 RSI。`prediction_q24` 明确是 32 个固定零的 baseline；不能标成已训练 PRED。

每次 `project` 有 1024 个逻辑乘积和 32 次最终舍入，输出为栈上 `[i64;32]`。这不是机器指令计数或性能结论。构造器先验证长度和单值范围，再调用 `abs`/行求和，因此 `i64::MIN` 会在可能溢出的绝对值运算前拒绝。`project` 是纯数值机制，不发出任何执行授权。

## 2. 两个模型与注册输入

`HcsnQ24Affine32V1` 持有完整不可变 1024 权重和 32 bias，重新计算实际 tensor digest；head digest 同时绑定两个完整注册 profile 及整数运算契约。输入与输出可以使用分别冻结的 registry/normalizer，均保留无量纲 `[32]`、Q24 最近偶数和 box1 约束。固定 ingress schema 的 id/version 不变；两个不同 normalization 不能作为同键的两个定义放入一个 registry。资格 fixture 使用两个独立不可变 registry。

输入沿用已冻结 ingress 的 361 字节事件。原始 32 个整数、源 numeric profile、注册 profile、source fact、转换 evidence 都保留在 observation 中；即使两个原始值舍入成同一个 Q24 值，它们的操作内容身份仍不同。新 encoder 通过明确的 typed delegation 调用原注册 encoder，不以 request 中声称的 digest 替代重验。

`HcsnProjectedNumeric32KernelV1::bind_definition` 先验证原 leased definition，保留其候选、calibration、resource limits、scope 语义与 checkpoint 类型。它要求输入预算原本就能容纳 361 字节，绝不扩大预算。新 bundle 绑定原完整 definition 的 semantic digest、新 affine head、完整外部 runtime tuple 和原 HCSN config；输出 normalization 必须等于 HCSN 配置期待的 normalization。

外部 request 的 model/weights/head 指向 affine provider。本地 HCSN 原权重、readout、normalization、normalized 15-mode 动力学仍由原 kernel 独立验证和执行。返回 state 仍是原完整 `HcsnLeasedCheckpointV1`，通过新 bundle/body/input 与 owner journal 绑定到新候选。旧 body 的 checkpoint 不能因此被改名为新 body。原 28 个 probes 加 4 个 MEM 读出坐标语义保持不变。

实际运行使用原双时钟：Cell 事件 `u64` monotonic epoch 不得因重启重置，HCSN 的内部 renewal 每事件推进，physical elapsed 从原事件时间形成；Unix 时间只用于 source/FinalUse 的到期检查。累计 F64 physical time 不是整个历史整数时间差的精确替代。新 provider 不改变这些原 kernel 约束。

## 3. 运行身份、来源与授权边界

`HcsnNumeric32RuntimeV1::bootstrap` 复用已有 bounded `/proc/self/exe` 读取与独立 selected-image pin 比对机制，但计算自己的 affine runtime/device domain。runtime 绑定实际 executable、两个 provider/runtime 源文件和独立数值契约；device 是 OS/ARCH/usize 软件目标描述，不是物理硬件证明。当前仅 Linux 支持实际 image bootstrap；不承诺任意环境执行等价。

`HcsnNumeric32SourceV1` 保存原 bound event、subject、非零 authority epoch 与 Unix expiry。source snapshot 绑定 subject、epoch、expiry、scope、source frontier、source fact、转换 evidence 和原 observation。它是数据容器：构造器、registry digest 和 source fact 本身均不认证 principal、来源权限或新鲜度。宿主仍须独立选择合法 profile，认证 subject 与 principal/epoch/source 的对应关系，并通过现有控制 owner 完成 reservation/assignment 和 FinalUse grant。

`freeze_plan` 保留原 Cell operation 作为 request `input_digest`，把独立来源身份放入 snapshot `source_digest`。它允许重建历史 plan，以便只读恢复既有执行事实；这不会续租 source。实际 backend 在运算前再次检查真实 Unix expiry。

## 4. 真实 owner / WAL 顺序

新 bridge 是已有 `sequence_reader_host_v2` 的私有 child module，只取得现有 host 能力，没有增加一个授权 owner，也没有扩大旧内部方法可见性。

1. 重验完整注册 event、实际 provider tuple、head/weights/encoder、source/context 与 opaque `CellPreparedDispatchV1`。
2. 在 Cell pending 和任何 grant acquisition 之前，读取原 control/worker 事实并验证原 Assigned binding。已经尝试、已有 receipt、已有 intent 或状态不适用时返回 reconcile-only/error，不再次 dispatch。
3. 通过原 `admit_deferred_step` 写 witnessed Cell pending，等待成本保持未知。
4. 原 host 持久化 acquisition fence，并通过真正的 Unix issuer 协议获取 FinalUse；原 worker 是唯一 claim owner，并写原 control/worker WAL intents。
5. backend 的同步 pre-compute callback 在实际数值运算前采样同一 Cell monotonic clock。随后执行真正 affine 运算和 RSS 采样；原 worker 写真实 observation/receipt。
6. bridge 持久化实际等待样本；若成本写入不确定，保留 pending，不把未知值填成零。随后原 Cell recovery/decide/commit 路径执行本地 HCSN 并提交完整状态。

恢复读取既有外部事实，不再次执行 affine、acquire 或 claim。对于只有外部完成 receipt 的 pending 操作，恢复仍可能执行本地 HCSN decide/commit 和状态验证，不能称为“没有任何计算”。对于 Cell 已经完成的精确重试，原 owner 直接返回原 receipt，先于 source/worker readback、clock sampling 与 issuer 联系。缺少成本、双 WAL 不一致或仅有不确定 intent 时保持未解决；本切片不增加盲目重试规则。

## 5. 实测成本的含义

backend `Instant` 实测区间含真实 affine、两个输出 Vec 的分配及 `/proc` RSS 采样。写回的 microseconds 可以因为分辨率截断而为零，不能人为抬高或解释为零实际时间。`observed_memory_bytes` 是当时实际整个进程的 RSS，既非单独模型增量，也非峰值。

`transient_allocation_bytes=512` 只表示两个 32×i64 数值 Vec 的已知 payload，排除 Vec header、sampler 字符串、通用 host/WAL 临时分配与总峰值；它不是完整进程瞬时分配资格。同步 provider 没有内部等待队列，内部 queue 为零；Cell admission→issuer→backend 的真实等待另由原 queue sample 持久化。FinalUse、WAL fsync、本地 HCSN decide/commit/replay 的 CPU、总时延和临时内存尚未分别完整计量，不能用本字段替代这些未知成本。

资格只报告实际输出与原 receipt 保持的 latency/RSS/queue，不设置性能获胜阈值，不宣称已证明资源包络或生产 SLO。fixture 中宽松 calibration 和 resource envelope 仅允许测试既有 owner 路径，不能作为质量或部署依据。

## 6. 冻结的九项资格

neuron crate 的四项独立数值资格覆盖完整和的正负 half-tie、1024 项非零 dense matrix 的精确盒顶点输出、输入/参数形状与范围/L1 拒绝、实际 tensor 与两个 profile 的独立身份。

worker-host 的五项资格使用真实 affine、真实 HCSN W4/L1、FileAnchorWitnessStore、Cell journal、durable control、worker metrics WAL、acquisition fence 和实际 Unix transport。grant issuer、subject admission、控制选择与 calibration 是明确 fixture。它们覆盖：

- 两组符号相反的真实输入，外部输出不同于输入；完整 b/a/q 等于原 HCSN 对实际 projected drive 的运行；state/receipt cold reopen 后精确重试且 issuer 零联系。
- source fact 改变、实际 affine 权重不匹配或未 Assigned 时，在 pending/clock/issuer 前拒绝，完整 owner snapshot 与所有既有常规文件字节不变。
- affine 已完成、Cell clock 随后回退时保留 pending；晚到 readback 使用原 receipt 和原成本完成本地 HCSN/abstain，外部执行计数仍为一。
- 真实 grant/WAL 后、实际 affine 前的 monotonic 到期拒绝，缺失 queue cost 保持未解决。
- 在真实 Unix issuer 请求发出后取消 future，原 acquisition fence 留存，冷重开不二次联系 issuer，也不执行 affine 或写 HCSN state。

本轮 cold reopen 是同一测试进程内关闭并重新打开真实文件 owner，不是新进程启动资格；此前 leased core 的新进程测试不自动扩展为本新 provider 的新进程证明。没有改旧 gate，没有 fake NumericControl，也没有把 `ReferenceNeuronBatchBackendV1` 重命名成 production backend。

## 7. 尚未闭合的生产距离

目前是实际生产库机制中的显式 provider 切片和针对性资格。它不接 Agentd 默认启动；没有自动选择 numeric 源、训练/采用 affine 权重、生成 production grants、迁移旧 live cohort 或证明当前 calibration 适用于新 task。接入前仍需真实 source authentication、主体/epoch admission、正式候选 profile 和 calibration、资源与完整本地 HCSN 成本资格、进程级恢复/崩溃覆盖，以及原更新/adoption owner 的授权生命周期。整个模型并非 HIA；此处新增 affine 是 Rust 整数实现，本地 leased HCSN 是既有 Rust F64 实现。

文件按可独立审查的阶段分为：neuron 数值/双模型 binding；worker runtime/provider；typed bridge；数值与 owner fault qualifications；最小 module exports/BUILD compile-data 与本协议。原 HCSN 核心、冻结 ingress V1 和通用授权流程均不在这些新增阶段中改写。
