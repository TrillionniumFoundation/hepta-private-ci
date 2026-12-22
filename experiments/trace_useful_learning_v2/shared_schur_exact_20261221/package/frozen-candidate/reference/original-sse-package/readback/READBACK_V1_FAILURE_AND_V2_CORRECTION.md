# 只读核验 V1 失败与 V2 最小修订

科学事件 job 1a29dc7bf44-d253-a558 已 exit 0，源和133输出不变。随后只读核验 V1 job 1a29dcc30f5-d253-a5ba exit 1，错误为 AssertionError: noncanonical fraction。

V1 递归 walker 使用“字典同时有 numerator/denominator 键”识别分数，因而把 COUNTS.json.max_observed_stored_fraction_bits 中整数位数记录误判为 Fraction。实际规范分数使用十进制字符串；位数记录使用整数。此错误未触及源或科学输出，V1未生成成功读回报告。

V2 job 1a29dccabac-d253-a5c8 只把谓词改为 numerator/denominator 同时为字符串，输出目录从 independent-readback-v1 改为 independent-readback-v2；原字段/科学算法未变。V2 exit 0，606项读回检查通过。两份脚本与原始 tool start/status/read 记录均保留。没有重复 solver、矩阵、目标或模型执行。
