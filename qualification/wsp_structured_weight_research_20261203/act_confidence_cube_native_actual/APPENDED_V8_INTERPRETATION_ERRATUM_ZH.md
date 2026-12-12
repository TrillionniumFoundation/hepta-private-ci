# 追加勘误：raw ACT argmax 不等于当前 v8 研究建议

原 ACT 210 行报告中的 raw argmax、代理正确性/成本及表示实验数值保持不变。后续完整 candidate 和 resident 调用链审查确认，同一 current adapter 属于 v8 frozen-temperature 推理：T=2688.9150390625，ACT 需要 softmax(z/T)[0]>=5/6，另有 admission/OOD 分支。因此，原“210 行 raw argmax 都为 ACT”的诊断不应读成真实 v8 研究建议全为 ACT，也不表示生产交易行为。

新增的固定 stored-word 审计精确绑定原 candidate、adapter、温度 profile 与两套旧 RAW42 输出。qualified Torch 和显式 NumPy 各 42 行全部满足 2m<3T 与 |m|<10T；结合 log5>3/2，理想源码规则均为 ESCALATE。这是理想阈值谓词证明，不是新 Torch softmax 执行或后端误差证明。

ACT 训练标签来自冻结父模型 PRICE 正确性，原 42 行诊断标签来自当前 raw PRICE 正确性，后处理 calibrated PRICE 正确性又是第三个对象。它们必须分别报告。源码路由审查未发现 ACT/ESCALATE 标签倒置，但不替代全部闭合训练行的真值验证。

详细证据见本目录 REPORT_ZH.md 和 PUBLIC_RESULT.json。原首次审计 ENOSPC 失败及未知 CPU 完整保留；明确恢复 attempt 2 已完成，不将失败追认为成功。
