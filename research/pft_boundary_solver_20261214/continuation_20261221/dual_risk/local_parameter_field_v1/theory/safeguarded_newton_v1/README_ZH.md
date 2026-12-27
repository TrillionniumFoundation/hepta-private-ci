# Safeguarded Newton 准备结果

源码/协议/证明及测试已在合成执行前冻结。source manifest SHA256：
916e546f6c5c6722f36c43b787fa216764617bc5cec4274d67a93e4bccb573b4。

一次预注册合成运行的四组检查全部通过：解析三 cell 的系数和 lambda 精确对应保存结果；异质四 cell 与独立纯标量二分的最大系数差 7.0611e-14，保存能量相同；零解正确；强制不足的倍增预算明确失败，四类非法输入被拒绝。完整失败点和负 gap 保存在 SYNTHETIC_RESULTS.json。内部墙钟 .0243454562 秒包括小型独立 oracle，不能用它与真实 33-cell 的计时比较。

源文件 231 行。接口 solve(s,q,alpha) 返回原始/对偶浮点诊断、严格保存 F64 可行标记、系数、乘子及各类实际计数。固定上限内的模糊残差区间、停滞或资源不足可以失败；没有自动重试或提升失败候选。两层 Newton 提案都带区间护栏，三轮一次强制二分；最终质量门与原 solver comparison 相同，并额外要求严格保存 F64 loss<=alpha。

当前真实 33-cell 求解次数为 0，FIELD 未更改，无模型调用、无新面板读取。该版本必须先由 root 审阅并发布，之后才能按一次固定真实对照协议执行。没有速度或全网络 BP 结论。

文件：PROOF_ZH.md 为数学推导；PROTOCOL.json 为冻结预算/门；SOURCE_MANIFEST.json 绑定执行前五文件；SYNTHETIC_RESULTS.json 和 EXECUTION.json 保留一次结果与权威终态；DELIVERABLE_MANIFEST.json 将绑定完整交付。
