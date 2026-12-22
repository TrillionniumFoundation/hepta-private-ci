# Exact online Schur qualification V1

完整中文结果见 [RESULTS_20261221_ZH.md](RESULTS_20261221_ZH.md)。唯一科学作业1a29e90df19-d253-b800在ROG exit0；12,066 checks、171 stages、31全状态/58,987精确标量对照。22个预期拒绝原字保留，0新目标/0模型。

- execution-bundle-v1/ 保持原106文件freeze、自身freeze与原execution-v1结果的相对结构；已有执行目录保证原launcher不会静默重跑。
- readback/ 是0求解的字节、序列化、计数读回与原阶段计量汇总；227项读回通过。
- preparation-evidence/ 保留先前30文件准备包原字，包括有别于完整科学运行的metadata成本与原资源发现失败。
- authority/ 保存真实H request、权威终态、stdout和此前T终态，按原唯一key，无自动重试。
- PACKAGE_MANIFEST.json 为全部成员的SHA256/Git blob/mode清单（自身除外），没有把运输归档嵌入Git。

完整source/runtime闭包、实际成本与范围见中文报告和冻结合同。这是固定保存数据的数值资格，不是生产安装权限或新泛化/BP速度结论。
