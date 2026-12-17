# 19 个固定 checkpoint 的原生批接口：两张旧图资格与历史参考勘误

## 实际结论

独立核验已完成：原 19 个固定模型在 IID_003（334 状态）和 OOD_006（239 状态）上的全部 38 组结果，与原 Q 输出、原 JSON 策略及完整 exact value 向量一致。检查覆盖 32,661 个 Q 词、10,887 个 exact values、合法动作首索引 tie、完整 score/value trace、根 gross−fees、原 anchor 范数球与非 Q 参数保护。五个 metadata 负控、十六个 lossless codec 负控完整通过。

这是两张已消费 DEV 图的接口资格，不是样本外泛化或所有模型质量改善。下面保留全部模型的正、负和零结果，不按收益筛选。

## 已发生并保留的失败

第一次构建因 nested Cargo workspace 成员关系失败，尚未执行模型；仅显式增加六个 workspace exclude 路径后重新构建。第二次构建及原生 driver 完成全部科学计算，但原独立 checker 因历史参考内部不一致失败。原失败 owner 永久保留 FAILED。

历史 projection producer 先把正确 argmax 追加到 actions 列表，随后 `for i,a in enumerate(legal)` 覆盖 a，最后把这个变量写到 ACTIONS.i64le。实际 value DP 和 JSON 使用未被修改的 actions 列表。24 组投影参考中共 2,976 个二进制词污染，全部精确符合此规则；12 组 FULL 二进制正常。对所有 36 组的 10,314 个原 JSON 动作独立核旧 Q/原 mask 首索引 argmax，全部一致。

恢复仅执行一次新 checker，固定读取之前保存的 native 输出；没有重新构建、H/Q/B 读出、DP、模型修改或抽种子。专用白名单绑定 24 组完整原件及 producer SHA，严格验证坏 binary 的全部污染词，同时以原 JSON+旧 Q 为策略权威。未放宽 Q、完整 V、trace 或 G/C 一致性门。通用输入准入仍应拒绝这类自相矛盾旧包，不能把本次专用勘误转为一般容错。

## 真实计算与成本

原生部分每张图只计算一次共享 H；当前保守接口对每个完整模型重新计算 B，故 B 是 19 次，不是一次缓存。两图合计 H 573 行、Q 32,661 行、B 10,887 行、38 次 exact value DP、38 次根路径权重分解。0 新候选、0 梯度优化、0新 seed。

|阶段|实际 CPU 秒|实际 wall 秒|状态|
|---|---:|---:|---|
|首次构建 owner|0.098368|0.237575|FAILED，0模型调用|
|第二 owner：构建+唯一完整 driver+失败 checker|21.078824|21.732550|FAILED，全部 native 输出保留|
|仅 checker 恢复完整 owner|0.397885|0.489250|COMPLETE，旧 owner 状态不改|
|三次执行接受快照已知 CPU 合计|21.575077|不合并异步等待|非整个研究总成本|

恢复 checker 实际 waited CPU 为 0.313547 秒。另有源传输、冻结、打包、只读诊断等分别记录；原早期训练及未知远端恢复成本仍为 UNKNOWN，未补零。所有完整接受快照都含实质哈希/归档/读回，最终小收据的排除尾部单列，不把每次预算误当全研究总预算。

## 两张旧图的全部描述性结果

### IID_003

|固定模型|根 ΔV 对 KEEP|负状态|相等状态|正状态|动作变化|
|---|---:|---:|---:|---:|---:|
|KEEP|0|0|334|0|0|
|FULL_RAW__DIRECT_KKT___FULL|0.01052692867|13|292|29|29|
|FULL_RAW__DIRECT_KKT___COMMON_ONLY|-0.008424842659|34|300|0|25|
|FULL_RAW__DIRECT_KKT___CONTRAST_ONLY|0.01857877614|7|291|36|30|
|FULL_RAW__PGD_FIXED___FULL|0.01052692867|13|292|29|29|
|FULL_RAW__PGD_FIXED___COMMON_ONLY|-0.008424842659|34|300|0|25|
|FULL_RAW__PGD_FIXED___CONTRAST_ONLY|0.01857877614|7|291|36|30|
|FIXED_B_RAW__DIRECT_KKT___FULL|0.01747767813|7|290|37|33|
|FIXED_B_RAW__DIRECT_KKT___COMMON_ONLY|-0.005616561773|30|304|0|21|
|FIXED_B_RAW__DIRECT_KKT___CONTRAST_ONLY|0.01857877614|7|285|42|38|
|FIXED_B_RAW__PGD_FIXED___FULL|0.01747767813|7|290|37|33|
|FIXED_B_RAW__PGD_FIXED___COMMON_ONLY|-0.005616561773|30|304|0|21|
|FIXED_B_RAW__PGD_FIXED___CONTRAST_ONLY|0.01857877614|7|285|42|38|
|FIXED_B_CALIBRATED__DIRECT_KKT___FULL|0.009161971|27|272|35|51|
|FIXED_B_CALIBRATED__DIRECT_KKT___COMMON_ONLY|-0.008424842659|51|283|0|35|
|FIXED_B_CALIBRATED__DIRECT_KKT___CONTRAST_ONLY|0.01857877614|8|274|52|48|
|FIXED_B_CALIBRATED__PGD_FIXED___FULL|0.009161971|27|272|35|51|
|FIXED_B_CALIBRATED__PGD_FIXED___COMMON_ONLY|-0.008424842659|51|283|0|35|
|FIXED_B_CALIBRATED__PGD_FIXED___CONTRAST_ONLY|0.01857877614|8|274|52|48|

### OOD_006

|固定模型|根 ΔV 对 KEEP|负状态|相等状态|正状态|动作变化|
|---|---:|---:|---:|---:|---:|
|KEEP|0|0|239|0|0|
|FULL_RAW__DIRECT_KKT___FULL|0|0|239|0|0|
|FULL_RAW__DIRECT_KKT___COMMON_ONLY|0|0|239|0|0|
|FULL_RAW__DIRECT_KKT___CONTRAST_ONLY|0|0|239|0|0|
|FULL_RAW__PGD_FIXED___FULL|0|0|239|0|0|
|FULL_RAW__PGD_FIXED___COMMON_ONLY|0|0|239|0|0|
|FULL_RAW__PGD_FIXED___CONTRAST_ONLY|0|0|239|0|0|
|FIXED_B_RAW__DIRECT_KKT___FULL|0|0|239|0|0|
|FIXED_B_RAW__DIRECT_KKT___COMMON_ONLY|0|0|239|0|0|
|FIXED_B_RAW__DIRECT_KKT___CONTRAST_ONLY|0|0|239|0|0|
|FIXED_B_RAW__PGD_FIXED___FULL|0|0|239|0|0|
|FIXED_B_RAW__PGD_FIXED___COMMON_ONLY|0|0|239|0|0|
|FIXED_B_RAW__PGD_FIXED___CONTRAST_ONLY|0|0|239|0|0|
|FIXED_B_CALIBRATED__DIRECT_KKT___FULL|0|2|237|0|2|
|FIXED_B_CALIBRATED__DIRECT_KKT___COMMON_ONLY|0|8|231|0|8|
|FIXED_B_CALIBRATED__DIRECT_KKT___CONTRAST_ONLY|0|0|239|0|0|
|FIXED_B_CALIBRATED__PGD_FIXED___FULL|0|2|237|0|2|
|FIXED_B_CALIBRATED__PGD_FIXED___COMMON_ONLY|0|8|231|0|8|
|FIXED_B_CALIBRATED__PGD_FIXED___CONTRAST_ONLY|0|0|239|0|0|

完整安全 JSON 同时保留 exact canonical scalar 与完整 checkpoint/trace SHA；表中小数仅作显示。模型选择、全图真值门和样本外估计均未在本资格任务发生。下一步是冻结实际 producer 与算术 profile 的既有样本资格，再为固定模型设定有信息量的前瞻配对评估。
