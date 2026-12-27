# 原始 PMF 语义补充审计

来源：执行冻结已绑定的 policy_flow.py，8,465 字节，SHA-256 5a3dd88f85fdef864d1bb1d8372141367da5a891bbd698f82901beea81d70282。这里记录源码事实，补充一般的 FOSD 证明合同。

1. 单步费用不是直接把公开价格字符串转换成有理数。原程序先执行原始 successor，再计算二进制浮点 child['charges']−state['charges']，把这个实际 F64 结果转为精确 Fraction，沿路径累加。局部 guard 与评估必须共用这项语义。重新推导一个理想十进制费用公式可能改变实际执行分布。
2. 原始边的 F64 概率转为 Fraction 后，以同一行的精确总质量重新归一化。因此“模型条件证明”的模型是这套明确定义的规范化有限概率核，不是理想解析连续过程的自动证明。
3. 原 calls 为每个被访问决策节点计数，包含终止节点；最终 joint PMF 的 n=tick+1，范围 1..7。它不等于单纯外部工具调用数。guard 辅助模型推演不能混入该原始 task-decision 指标，也不能用该指标的下降声称总计算量下降。
4. 原动作缓存键是 label 与完整物理 state 的序列化字节，未包含当前评估 law 或累计精确 fee。物理 state 仍包含原始 F64 charges。guard 若采用不同缓存，应证明其 state/public/父模型/own-law 绑定足以保持条件分布。
5. 原评估器持有 learned 与 independent 两个 oracle，但传给策略回调的只有 label、public、state、合法动作和 state key。新 guard 的依赖隔离必须保持这项边界；策略不能拿整个双 law 评估对象后再动态选择概率来源。

附带的 check_law_mismatch_example.py 使用精确 Fraction 复算本文前一合同中的反例。它没有模型调用、训练、采样或 holdout 读取，仅校验“own-law 的 FOSD 不能推出不同 law 的质量改善”这个逻辑限制。
