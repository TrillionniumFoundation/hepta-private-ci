# 只读提取 V1R1 最小修补

V1一次H过程1a2cf6aa15f-17916-a2已权威exit1。它已读固定OP/ZIP/完整源，尚未进入NPZ；因读取成功路径不保证存在的science["failure"]触发KeyError。原代码/冻结和780B失败stdout保持。

唯一Python变更：
- science["failure"] is None
+ science.get("failure") is None

原生产driver仅在exception时创建failure；缺省字段表示没有已记录failure，配合原completed/cleanups/restore门，而不是放宽科学负结果。source/input/预算/四NPZ及scope均不改。R1新固定key pft971240-retention64-readonly-gate-inputs-v1r1；这是保留原失败后的人工版本修复，不是后台自动重试，模型/科学运行仍0。最终必须累计两次只读过程成本，首轮NPZ0，R1第一次进入新四NPZ。

R1准备时0执行。源字节17355，SHA0fe89445d2371b0e93dc8aaec6a6067aa84548d80108cd6efaca4c73f9082f65。普通已有负科学结果仍completed_negative，保持原1/5000门。
