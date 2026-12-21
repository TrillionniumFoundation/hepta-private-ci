# A5a affine head 的精确 HIA Q24 CPU 前向合同

日期：2026-12-21。状态：源实现与整数合同；必须由 root 使用固定真实 B3 编译器执行后才能宣称 native 通过。此切片不修改候选发布、选择、采用、普通 Agentd 或 RSI 结论。

## 1. 可复用内容与精确目标

目标是 `CellHeadV1::evaluate` 的有界数值部分：action logits、value、uncertainty 和 abstain。输入来自真实 A5a Completed→HEPTACH1→canonical native JSON handoff。身份、encoder、generation、cell membership、feature provenance 与权限仍由原 Rust owner/decoder 验证；HIA 原始数值 ABI 不生成这些证明，也不计算 action receipt digest。[原 Rust evaluate][head]

仅覆盖 HEPTACH1 的 profile：`1 ≤ input_width ≤ 64`、`1 ≤ action_width ≤ 16`。通用 native JSON head 允许更宽输入，本切片明确拒绝超过 64，不悄悄截断。所有权重、bias、features 为 signed Q24 整数，绝对值上界 `8·2^24`；threshold 位于 `[0,8·2^24]`。[HEPTACH1 codec][codec]

existing ordinary26 Q12 dot 的输入量化、power-of-two 缩放及误差界不能直接拿来替代本任务。既有 fixed temporal Q24 的 half-up 舍入也不同于本 head 的 toward-zero 除法。本切片复用的是已编译资格的 HIA checked integer、cast、compare/select、基本块/循环、buffer load/store、Linux x86_64 三 buffer ABI 和 B3 恢复链，新增一个精确 Q24 affine program。[ordinary26 合同][ordinary]；[temporal emitter helpers][ops]

`emitter.py` 是既有 `Function` 文本 emitter 类的逐字提取，原文件 SHA256 与类 SHA256 存在 `EMITTER_ORIGIN.json`。emitter 只写 SSA 指令文本，不接收实际模型或 feature 数值，不执行任何 dot 或推理。`generate_source.py` 仅组合既有 HIA 指令；不修改编译器、语法或 Cargo 依赖。

## 2. 累加界与除法一致性

令 `Q=2^24`，第 r 行完整累加器为：

```text
A_r = bias_r * Q + Σ_j weight_rj * feature_j
score_r = trunc_toward_zero(A_r / Q)
```

所有参数和特征先经过完整范围验证，才进入算术阶段。每个乘积绝对值至多 `64·Q²=2^54`，任意累加前缀满足：

```text
|prefix| ≤ 8·Q² + 64·64·Q² = 2^51 + 2^60 < 2^63.
```

因此原 Rust 的 i128 累加在此域内能由现有 HIA checked i64 add/mul 无损实现。这里的范围限制是证明前提；不能把结论直接推广到任意 4096 维 head。也不允许每个乘积先除 Q，再累加，因为那会改变原有舍入位置。

除法实现不依赖尚未单独复核的 HIA signed-div 舍入细节：先取安全幅值 `|A_r|`，以 unsigned shift-right 24 得到 `floor(|A_r|/Q)`，再恢复原符号。上述严格界排除了 i64::MIN，正负分支的 eager negate 也安全。这样负数小余量、负半单位以及累加抵消均与 Rust toward-zero 一致，没有 Q12 转换、半舍入或 saturation。

先完整计算并验证所有行，要求 `|score_r| ≤ 8Q` 且 uncertainty 行 `score ≥ 0`。只有所有行通过后才第二遍计算并输出。任意输出越界或负 uncertainty 均拒绝，所有 mutable buffer 保持原字节。成功时 abstain 为严格 `uncertainty > threshold`，等于阈值时为 false。第二遍是零写拒绝的明确成本：成功调用最多 `2·18·64=2304` 个 dot 乘积；本切片不据此宣称速度优势。

## 3. CPU ABI v1

入口：`f0(readbuf source, mutbuf output, mutbuf workspace) -> u32`；C 调用是三组 pointer/byte-length，共六个参数。目标仅 Linux x86_64。调用者持有、独占且保证三块内存互不重叠，整个调用同步完成。

|buffer|精确内容与长度|
|---|---|
|source|row-major weights，随后 bias；每个值 little-endian signed i32；长度 `4·(actions+2)·(width+1)`。|
|workspace|32 字节 header：`version:u64=1, width:u64, actions:u64, threshold:i64`；随后 `width` 个 little-endian signed i32 features。只读使用，长度 `32+4·width`。|
|output|`actions+2` 个 little-endian signed i64 分数，最后一个 u64 abstain=0/1；长度 `8·(actions+3)`。|

Q24 的允许闭区间为 `[-2^27, 2^27]`，需要 29 个带符号二进制位；28 位有符号整数的最大值为 `2^27−1`。因此使用 i32 存储是精确表示变化，尺度仍为 `2^24`，没有重定标或量化。算术以 i64 进行。所有参数、bias 和 features 都在 native 内检查；header 和尺寸先验证，任何实际数值循环前均已有有界地址范围。最大 caller tensor payload 为 `4680+288+152=5120` 字节，不是进程 RSS 或系统总内存。

返回码：成功为 output byte length；`0xffffffff` 为 header/shape/input/parameter/threshold 不符合此数值 profile；`0xfffffffe` 为输出范围或 uncertainty 不符合原 head 语义。两种拒绝均零写。caller source、workspace 与外围 guard 在成功和拒绝时都必须保持。这里的 typed status 只描述该数值 ABI，不替换上层 CellHeadError 或 owner 权限。

## 4. 编译恢复链

延用已有资格指定的 compiler revision `ef784f65c50bcc3c72ffffbb715caadcf0f96b44`；真实 B3 bytes 应为 679927，SHA256 `8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a`。原 `tools/qualify_hia_selfhost.py` driver SHA256 为 `09160d19c49d537af90df8f22e9649699e5b40f8bcade96556c4ed5cc62c800d`。恢复 source export、B3、driver、原 source、prepared header、ELF object 和最终 library 均单独封存；历史资格不等于这次新 program 已执行。[既有构建程序][build]

源码首行 module 为 `cell_head_affine_q24`；仅为既有对象输出约定把首行 module 改成 `selfhost_elf`，函数体逐字保持。通过真实 `compile_stage` 生成 ELF64 ET_REL，再按原无外部依赖流程链接共享库。不用 Python oracle、C 重写或 seed compiler 代替 native execution。

## 5. 必须执行的验证

1. 读本轮真实 A5a `native-head.json`、原 `completed/material.json` 与 `HANDOFF_EVALUATION.json`。使用原 baseline/candidate 和两行原 features，不生成新训练、候选或标签。
2. HIA 原输出逐位等于独立 Python arbitrary-integer reference，并与 A5a 原 Rust SSE、value/uncertainty/abstain 的可重算值一致。原生 raw trace 必须保留 before/after 字节及实际调用数。
3. 固定边界向量覆盖正负非整除、`-Q+1`、`-Q/2`、`-1`、零抵消、最大幅度权重及特征的抵消、最大合法 output、输出越界、负 uncertainty、threshold 等值及超阈值。正常输入与拒绝输入分开统计；这不是漏洞利用测试。
4. 声明每次 native dot 的实际双遍成本及 ABI 时间，保持输入、guard 和拒绝零写。保留失败结果；未通过时不能切换精度、替换实现或改 oracle 来取得 PASS。

数值通过将闭合“该固定宽度 Q24 head 可由现有 HIA CPU 表达并执行”的小切片；不会闭合独立评价认证、学习收益、publication、adoption、生产 owner 接线或通用 RSI。

[head]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/codex-rs/hepta-neuron/src/cell_head.rs
[codec]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/rust_cell_head_candidate/codec.rs
[ordinary]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/ordinary26_hia_native/CONTRACT.md
[ops]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/hia_temporal_identification_native/emitter_ops.py
[build]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/ordinary26_hia_native/build.py
