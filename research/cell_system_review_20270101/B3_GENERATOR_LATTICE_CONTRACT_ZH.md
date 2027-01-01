# 原 V3 generator 与 Q24 参数物化的格点合同

## 具体接口差异

原 `codex-rs/hepta-plasticity/src/generator_v3.rs` 对每个 signal 依次执行 Q32 的 eligibility × modulator × learning_rate × scale，再 clamp。`FixedQ32` 的原算术 profile 是 `fixed-q32-toward-zero-v1`；每次乘法向零截断，而不是最近偶数舍入。V2 提案保存所得精确 Q32 delta，并绑定完整候选集。

当前 sequence head 的参数为 Q24。精确物化要求 Q32 raw delta 能被 256 整除；把非整除的原 delta 舍入后仍沿用原提案身份，会让提案与实际参数不一致。因此适配器继续拒绝非整除值。原 generator 接受的 Q32 候选不必然能在这个 head 上物化。

最小反例是 Q24 raw eligibility 为 1，即 Q32 raw 为 256；modulator、learning rate 均为 1，scale 为 1/2，且 clamp 不生效。原 generator 得到 Q32 raw 128；这是合法 Q32 候选，但无法表示为整数 Q24 参数步。此差异必须在生成规约中处理，不能放到接受或物化之后悄悄修正。

## 保持原 generator 的一个充分条件

设原 Q24 eligibility 为整数 E，转换为 Q32 raw `256E` 不溢出。令 modulator 的值 σ 属于 {-1,0,1}，learning rate 和唯一 scale 均为 1；signal 的 Q32 clamp 边界为 `256L` 和 `256H`，其中 L≤0≤H 为整数。则原三次 toward-zero 乘法都精确，最终得到

`delta_raw_q32 = 256 * clamp(σE, L, H)`。

证明直接来自 Q32 的单位 raw 值 2^32。每次乘以 ±1、0 或 1 都能在缩放前整除 2^32，故无截断误差。乘法结果及两个 clamp 端点同属于 256 的整数倍，clamp 后仍在该格点内。δ=0 时原 generator 只保留明确 NoChange；δ≠0 时 materializer 得到完全相同的 Q24 整数步。该条件不改变原 generator、候选集合完整性或提案 digest。

这是一个可实施的固定信号 profile，不是唯一选择。真实 σ 必须来自原独立反馈和其 NDU 绑定；本文没有生成或认证该生产证据。若需要连续 modulator、不同学习率或多 scale，应另行规定可重放、可签名的格点生成规则，并同时更新原 generator 身份与 verifier。不能假设一般连续信号也满足上式。

## 同时满足原相对 norm 与 bias 边界

设实际完整 head 的 Q64 平方 norm 为 D>0，并记全部原 Q24 raw 参数平方和为 N。两者满足 `D=256²N`；原 bias 的 Q24 raw 为 b。当前单层 global 限额为 2500 ppm；将 Q32 delta 写成 256δ 后，其精确条件为

`160000 * δ^2 <= N`。

因此可用整数运算取 `B = isqrt(N // 160000)`；若直接使用返回 Q64 的原 norm 接口，必须计算 `B = isqrt(D // (160000 * 256²))`。两种写法相同，不能漏掉 Q64 到 Q48 的单位换算。再令

`L = max(-B, -8*2^24 - b)`，

`H = min(B, 8*2^24 - b)`。

只要原 head 合法，区间含零；每个 δ∈[L,H] 同时满足完整 head 的 global 相对 norm 和最终 bias 的原上下界。单层 5000 ppm 条件随之满足。端点转换为 Q32 后仍为 256 的整数倍。这里的 N 必须由实际 baseline bytes 重算，不能由调用者提供一个更大的分母。N=0 不满足现有原 norm 合同，需要明确拒绝，不能添加 epsilon 改写问题。

这一定理只保证候选可表示且满足已有数值约束。它不保证效用增加、优化方向正确，或产生可观察的输出变化。最终最近偶数舍入及逐行裁剪的实际影响仍遵循 [bias score 推导](evidence/sequence_bias_math/SEQUENCE_BIAS_SCORE_PROOF.md)，独立评价与正式采用继续由原 owner 完成。

## 新增真实代码组合检查

`codex-rs/hepta-agentd/tests/parameter_materialization_v1.rs` 增加两项 integration tests。第一项用原 `generate_parameter_candidates_v3` 和原 verifier，再通过原 `propose_v2`、新物化接口及原 canonical decoder，覆盖七种整数 eligibility 与三种 σ，共 21 个数值组合。它检查原完整候选集合的 NoChange／Update、精确 delta、原候选身份以及最终实字节。第二项让原 generator 实际产生上述 raw 128 反例，要求物化拒绝，保持原提案含义。

这些测试仍属于数值 fixture，未伪造生产 admission。写入本说明时尚未执行 Rust；实际执行状态必须由后续固定源码 gate 的原 JUnit 给出，不把理论推导或测试代码存在记作通过。

独立标准库程序 [verify_generator_lattice.py](evidence/sequence_bias_math/verify_generator_lattice.py) 已实际检查 24,612 个整数 profile 比较、30 组 norm／bias 边界，并重算 raw 128 反例，全部通过。结果见 [GENERATOR_LATTICE_ARITHMETIC.json](evidence/sequence_bias_math/GENERATOR_LATTICE_ARITHMETIC.json)。该执行只验证声明的整数语义；Rust、native、owner 调用和独立任务样本数均为零。

## 原件身份

数值语义对应已发布 `888694faf9757320134dd456e501762b01d1dd91` 中的 `codex-rs/hepta-plasticity/src/generator_v3.rs`、`codex-rs/hepta-types/src/fixed.rs` 和 `codex-rs/hepta-plasticity/src/parameter_v2.rs`。本轮没有修改这些文件、原算术 profile 或 global／per-layer 限额。
