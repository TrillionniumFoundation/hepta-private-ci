# 固定有限 NDU 近似改进：交付与单次检查

本目录是新的源码/证明包，未运行新检查。原 20-case、26 Rust 和条件预算 42 assertions 的源码与实际记录保持不变。

## 阅读顺序

1. APPROXIMATE_POLICY_IMPROVEMENT_ZH.md：条件、两个 rank 定理、资源证明、模型/机器误差分开、固定根非矩形反例及跨权重 epoch 条件。
2. approximate_ndu_bounds_v1.js：70 行有理数公式归约；输入是有来源的界，不会自行证明模型真实或目录可行。
3. approximate_ndu_fixed_checks_v1.js 与 FIXED_CHECK_PLAN.json：四个新的小例；14 次原 step，预期 74 个断言。
4. SOURCE_BINDINGS.json：已读取的父定义/源码、明确的复用范围，以及旧 actual 与本次未运行状态的区别。

## Root 可独立执行的入口

完整读回并核对 plan 的四个 source pin，依次装入同一个隔离 JavaScript 会话：

- ndu_exact_arithmetic_v1.js；
- finite_ndu_control_v1.js；
- approximate_ndu_bounds_v1.js；
- approximate_ndu_fixed_checks_v1.js。

唯一调用为：
`runApproxNduFixedChecksV1(makeNduRationalV1, makeFiniteNduControlV1, makeApproxNduBoundsV1)`。

原 finite_ndu_checks_v1.js 不加载。新调用不使用 solve、枚举、Q32、ReLU、exp/log、模型或训练，也没有 host/H/文件 IO。无重试。首次失败即返回完整 partial/原 API 记录与首错；不进入后续 actual 接线。

## 费用与边界

4 个装载源码合计 33,954 B。14 次 step 各有独立 reduce-only 算术帽；新公式归约另有一份帽。静态总预约：660,000 integer_ops、380,000 gcd_steps、80,000 rational_ops、80,000 comparisons、1,920 input_rationals，最多 4,096 位整数。完整上限与每例手算在 plan；不是已经观测的计数。

这些计数沿用原算术 API 的语义，不代表全部 CPU 指令、控制流、字符串比较、Git 运输或机器耗时。20 秒 wall 与 2 MiB 返回值帽是给 Root 的会话监督/运输要求，源码没有另造 Owner 或伪称内部硬时钟。真实费用只在实际执行后记录。

F1 的 5/12 是给定合成数据的保守根收益界；F2 显示概率系数相同仍可能因指定噪声尺度改变 backup；F3 的原预算门拒绝 risky，较高预算行明确是另一个数学任务；F4 给出 argmax 误差不可省略的紧例。它们没有代表任何新的实际 generator 收益。

正常结果预期 4 complete / 14 complete step / 74 assertions，所有原始请求/响应和按 API 计量的工作包含在返回 JSON。unexpected rejection、超帽或 oracle 差异均应保存为失败，不能改阈值后回写成同一次成功。

## 后续接真实训练时必须补齐

- 完整固定 law/状态与信息证明，或有效的模型误差包围；
- 真实 decoder/机器误差和全部 physical cost；
- 每个公开 child 的预算承诺及所有真实正支的 path budget；
- 同一可行菜单上的 critic residual 与 actor max gap；
- 若改参数，另外给旧 policy 的合法提升和跨 epoch 值/资源证书。

这几个条件缺失时，数值归约输出只能称条件界。一个 bool 或数值 0 不能代替来源证明。根固定 μ 的耦合不能由逐时刻独立 inf 替代。

## 建议发布分组

证明 289 行单组；两新 JS 合计 230 行单组；plan＋bindings 合计 408 行单组；本说明及最终 manifest/index 为另一组。每组实际新增行均小于 500。父两 JS 只按既存 immutable pin 复用。
