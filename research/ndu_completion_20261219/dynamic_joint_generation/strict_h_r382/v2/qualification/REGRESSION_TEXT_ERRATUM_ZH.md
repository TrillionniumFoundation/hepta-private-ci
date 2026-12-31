# V2 的旧42项回归：唯一保存字段差异

对完整V1输出与V2.regression对象逐字段比较，并将超出安全整数范围的JSON整数字面量保为十进制字符串后，只发现一个差异：零基索引 rows/32/rejection 从 `explicit Fraction required` 变成 `explicit external Fraction required`。

因此原 ROOT_COMPLETE_REVIEW.json 中“entire_42_case_report_byte_identical_to_v1=false”是正确的；不能改写为全报告逐字相同。这里补足的是差异的完整位置和内容：该已拒绝输入的文字增加了external，保存的其余42项回归对象字段相同。18项新增边界资格仍按其原实际单独保留。

本次只比较已保存JSON，没有重新运行风险、H逆、sqrt/isqrt、模型或原实验。它不增加原60项的执行数，也不把固定边界样本升级成穷举2048位输入空间。
