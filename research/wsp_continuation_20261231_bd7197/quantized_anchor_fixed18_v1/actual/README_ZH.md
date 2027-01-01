# F32 量化与锚点回退：18 个固定病例实际结果

独立源审通过后执行一次，外部 exec chunk `a6fc3f` 返回 exit 0。18 条记录包括 13 个返回与 5 个预定拒绝；7 个直接 nearest-even 返回和 6 个 path 返回。路径共记录 10 个候选、96 次 RN 调用、22 次已返回 decoded checks，3193 次二分比较。源与列出的 20 个运行时文件前后相等。

这些是精确有理与 F32 词组件的固定病例，不是实际 checkpoint 的两组新候选；完整 F64 消费、模型质量和 NDU 优化未在此执行。无模型、梯度或新 RNG 调用，生产采用与真实交易为 0。Root 保存件复核核对原字、18 个记录状态、manifest、终态和外部工具结果，未另做数学重算。

- [实际结果](actual_once/RESULT.json)
- [原始记录](actual_once/RECORDS.jsonl)
- [真实外部观察](external/EXTERNAL_OBSERVATION.json)
- [Root 保存件复核](ROOT_SAVED_REVIEW.json)
- [完整 Library 保管身份](COMPLETE_LIBRARY_RECEIPT.json)

完整 43 成员包保持原字。第一次 Library 请求在本地不支持字段检查阶段被拒绝，未进入 prepare；修正字段后的首次有效上传成功，version 0。此请求更正不重跑任何科学计算。
