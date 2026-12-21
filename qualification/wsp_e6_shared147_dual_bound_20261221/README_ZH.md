# 固定保存对偶的精确原域检验

此前唯一共享 Q147 求解返回 `PrimalInfeasible`，没有生成候选。这里准备一个独立、一次性的精确后处理，使用保存对偶的正部恢复未收紧的原始比较，再核原 parent 盒、full196 R4 及固定拆分交集三个支持界。

该准备提交不表示已经执行或证明原域无解。实际准入、冻结协议、执行结果及独立复核将分别追加。原 key 不重放，没有新的 solver、head、Actor、DP、训练或数据选择。

程序保留原 H48、mask、terminal、B49 和全部旧门；放松新严格比较只用于扩大被检验的 exact-real 域。成功排除这个超集才可排除同时要求 exact 与 native 两门的原 stored-F32 合同族。它不等价于排除所有仅满足 NumPy argmax 的权重，也不涉及其他安全动作表或改变状态表示。

来源：`../wsp_e6_shared147_20261221/`；完整负结果私包为 `Hepta_E6_Shared147_Actual_Negative_Run_20261221.private.zip`，SHA `07034e24c85e51832a630fc6dd7ef69596f5ec25877d1b260ef6eb12b28d7fb1`，Library ID `libfile_fde3_f-6ee5743eb0488191948329133f011917_8da960a3c0b48191a74898256d846263`。

五个有限算术测试检查三界、平方比较的符号前提及跨动作块的精确分配律；它们没有读取模型或科学输入，不能充当真实 checkpoint 结果。

## 已完成结果

唯一精确分析及不同实现的独立整数重建均完成，三个原域支持界全部严格通过。固定227回退表在原exact合同、参数盒和R4内无解；其他动作表、表示、预算及native-only域不作该结论。完整范围和实际成本见 RESULT_INTERPRETATION_ZH.md。
