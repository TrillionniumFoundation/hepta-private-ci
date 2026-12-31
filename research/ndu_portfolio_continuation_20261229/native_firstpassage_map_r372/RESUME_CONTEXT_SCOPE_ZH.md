# Resume context 的两种等价范围

本补充不修改已封冻结的五件映射原件；采用时与 PHYSICAL_INTERFACE_CONTRACT 一起读取。
它精确区分“继续计算同一 logits”与“逐字段重现整个 Output”。

## 同一后续 body 与 features/logits

已有 State400、固定模型参数、下一输入游标、四个 accumulated_upper、
已累计 tick 数及最终 sequence_length 足以继续同一有限输入序列的 body 和均值/末值 readout。
外部初始/费用/预算/策略状态仍按主稿合同另行加入。
仅 tick count 不能代替最终 inputs.len()；forward 的均值分母在原源是完整序列长度。

## 同一完整 Output/Retain trace

还须保存并恢复：

- event_count[8]：截至 checkpoint 的期望 event mass 累计；
- maximum_mass_error：截至该点的运行最大值；
- minimum_probability：截至该点的运行最小值，保持原 active+age 范围；
- 已保留的 trace prefix 及 TraceMode；
- 若新增 min_full_marginal 或误差 ledger，其 prefix aggregate 也须保存。

这些诊断不反馈当前 body，但缺失时不能声称与原 Output 逐字段一致。
因此 proposed observation 的 end 字段不是可省略的装饰。
当前 capture.rs 使用 TraceMode::Omit，只提供 endpoint bits；
不能从这些端点重新生成上述完整 prefix，更不能生成未建模的连续首达时刻。

本包没有新增 resumable 实现或执行；这里是最小接口必须满足的明确等价范围。
