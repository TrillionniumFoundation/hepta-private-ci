# ACT stored-matrix bridge 程序的完整静态审查

结论：**PASS_AFTER_COST_CORRECTION**。完整阅读了科学程序、整数舍入实现、独立 midpoint checker、owner 和协议；未执行这些程序或任何控制样例。

## 已核对的实质内容

- `rne32` 的指数定位、正常数 mantissa 最近偶数舍入、进位、最小正常数交界、渐进下溢、溢出 midpoint 都与其明确的 IEEE RNE32 定义一致。溢出边界的同距值进入 infinity；最大有限值的 midpoint checker 因奇数末位拒绝该上边界，与之匹配。
- 非零小负数下溢保留负零；精确零乘法使用输入符号异或；RNE 的精确加法抵消为正零，只有负零加负零保持负零。F16 扩宽通过精确数值和零符号处理，不引入额外数值误差。
- 独立 midpoint checker 不调用生产者量化器，而以相邻可表示数构造舍入区间并检查奇偶边界。两者共享精确 dyadic decoder，不能描述成完全没有共享代码的两套数学库。12 个量化控制、5 个零算术控制和 4 个非有限拒绝在源中固定；本 peer 没有运行这些控制。
- 原 current 参考矩阵严格使用 `RN32(W+RN32(BA))`，不是 FMA。128 个乘积和 128 个加法都安排独立 midpoint 核验；实际是否全部通过由后续唯一执行记录决定。
- 两中心分别使用精确 C、stored D 及误差 e_ref；每个 norm 的网格取整都用整数平方不等式证明是向上界。R* 中各替换项的符号与外包方向正确，没有额外添加 A/B 因子范数限额。
- 全部 42 行与两个中心均被计算。只有最终 remaining margin 严格为正才给对应行的条件 action-0 结论；总声明要求两个 family 所有行均通过。非正值保留 INCONCLUSIVE，没有按结果挑行或改变保护域。
- 科学主张保持 fixed H、rank one、指定 RNE32 factorized DAG、有限输出和新的精确 stored-word 球条件；明确不声称原 F64 norm filter 等价或 opaque backend 合规。
- child CPU 限制、30 秒 wall、35 秒外部 watchdog、完整 waited CPU 与 COMPLETE/FAILURE/exit 状态的组合判定正确。完整但 INCONCLUSIVE 的证书仍是有效测量，不伪装为肯定结论。

## 执行前发现并已修正的成本项

原 owner 的 `owner_start` 位于 import、协议读取和文件 SHA 核验之后，因而原 `owner_cpu_seconds_before_receipt_write` 实际只覆盖核验后的阶段。parent 已在科学执行前增加完整 `RUSAGE_SELF` CPU 字段，同时保留并正确命名 postvalidation phase CPU，以及 child+owner 的合计。child 的 10 CPU/30 wall 成功判定未改变。

旧 owner：3,311 字节，SHA `6341f0a037d322f3618e9e91ab6b75cf3d19d8f5271c45cc2587f2755e27f83f`。
新 owner：3,584 字节，SHA `a6a159b359a7af49d680ff68088f5d0de92d1735d39b1e958d078fa9ffa8c68b`。
原 draft 协议 `05784996cb566b827e1bc8866aeb576f6a03865163e11a5e101fa26e281a324c` 保留；冻结协议为 `dcbaba2fd1e62fab14c85292e29ec6e8e97ce6f0ce1e317d7fba5a7b413a3f7c`。

科学源码 `0c4504d93e9bcbbf4c3d46b6f9efb9ef47797e3bd181fa487c5c3d01f3a86433`、舍入源码 `e6f6e47b719ac83c7b0a794e955a233b0c215079f18241a5ee1ecf19f2e58e65` 未改变。没有发现其余实质数值或逻辑漏洞。

本 peer 仅为静态源级审查，不是实际 84 行 bounds 的独立数值复算，不证明源代码之外的 PyTorch/BLAS/CUDA 算子执行闭包，也不改变 production_eligible=false 的边界。
