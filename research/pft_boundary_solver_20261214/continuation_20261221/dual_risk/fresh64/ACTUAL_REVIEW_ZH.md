# Fresh64 冻结实际验收：完整运行，科学目标未通过

本次固定的三候选实际模型验收已完成，三个候选和最终状态均恢复到冻结父模型。**主候选 design951 未通过 fresh64 NLL 门槛，因此 `scientific_success=false`。** 没有修改候选、放宽门槛、根据 fresh64 重新选择或重试科学运行。

## 冻结与独立复核

- source/data commit：`ee85c4e1b2ebaaed3767d0fd8ae8e7ff9a083992`。
- seal commit：`72b654d35af87e3374f6376c51d6dd3853bbcddb`。
- manifest SHA256：`06a2484e613d533c1e82ea7d3dd4f96993f42e58ea70fe30a2e634387e5971eb`。
- Git 远端源码、数据和 manifest 与部署字节一致；默认 preflight 通过，模型导入、新面板分词、前向均为0，随后只有一次实际执行。
- 实际程序于 2026-12-21 07:09:03.468410 至 07:09:11.343042 UTC 完成，终态 succeeded / exit 0，日志完整且持久化。这个退出状态表示流程完整，不表示科学目标通过。
- 独立 NumPy/stdlib verifier 的 **1112 项检查全部通过**，重算所有面板指标并保留相同失败结论；没有导入执行 helpers、运行模型或拟合。见 [INDEPENDENT_ACTUAL_REVIEW_V3.json](INDEPENDENT_ACTUAL_REVIEW_V3.json)。

## 三个预先固定候选

|指标|design951（主候选）|LP（对照）|κ10（历史对照）|
|---|---:|---:|---:|
|完整目标路径概率|0.9509999797486688|0.9863461447489331|0.9500001262663561|
|greedy 直到 EOS|通过|通过|通过|
|理想原能量|12.19624941373063|56.03822541421397|0.8427859949552787|
|16行保护最大 logit 漂移|8.58306885e-6|1.39698386e-5|9.05990601e-6|
|保护最大绝对 ΔNLL|8.70021568e-7|1.08779546e-6|1.32719852e-6|
|保护 top1 变化|0|0|0|
|暴露96平均 ΔNLL|-9.54559914e-8|2.68157392e-7|0.2119490954|
|实际 risk96|5.97454551e-11|1.12876126e-10|53.9448530643|
|fresh64平均 ΔNLL|**1.4061762256**|**3.8580648769**|**0.3960946083**|
|fresh64平均 forward KL|1.3444158487|3.8546416360|0.4025841630|
|fresh64 top1 变化|33/64|45/64|26/64|

预注册路径概率门槛仍为 0.95；设计时使用 0.951 没有改变验收门槛。父模型对应目标路径概率为 `6.477002314498024e-58`。

design951 仅失败 fresh64 平均 ΔNLL ≤ 0.01 的门槛。LP 另失败保护最大 logit 漂移 ≤ 1e-5；κ10 另失败暴露96平均 ΔNLL ≤ 0.01，以及 effective/actual risk96 ≤ 2.5e-5。所有失败均保留在 [PUBLIC_RESULTS.json](actual_v1/PUBLIC_RESULTS.json)，没有用缓存预测替换实际 FP32 结果。

## 模型和证据完整性

这是 pinned Pythia14M、CPU eager F32、固定 backbone 和 28 个输出行的实验，不是全模型参数恢复或分布式训练效率验收。安装采用冻结的 `F64(parent_rows) + ideal_update.T → F32` 语义，直接写入计划行；未修改磁盘 checkpoint。

最终完整 state SHA256 为 `ebb22308c7b862665b14e718abd8c2e8d5552a48fbd00ce421dd05ea0aa19f51`，与父模型一致。每臂及外层恢复均完成，errors/integrity_errors 为空。旧 teacher/protection/calibration/transfer 的 hidden、selected logits、label logits 与既有缓存逐位一致；每臂所有面板 hidden 和不可写 logits 也保持身份一致。

固定 fresh64 上下文与原122行的精确重复为0，内部重复为0。它是预先固定的语料面板，不构成人群分布或所有任务泛化保证。父 hidden、完整词表配分函数、28个 logits、真实标签 logit、逐行 NLL/KL/top1 及每臂安装行均已保存；冻结词表逐位不变使这些压缩统计可在已记录的浮点精度内复算相应指标。

## 成本与保留内容

实际进程墙时 **7.8746280728 秒**，CPU **10.554258118 秒**，峰值 RSS **699076 KiB**。backbone 与 head 各276次，started/completed一致；共936个 prompt 实例、123504输入tokens。父模型45次前向，三个候选各77次；fresh64 为每状态4批、每批16行。新拟合、反向AD、模型文件写入、fresh64候选选择、自动重试均为0。工具传输等待不计入这些模型执行时间。

公共文件由 [PUBLIC_ARTIFACTS.json](actual_v1/PUBLIC_ARTIFACTS.json) 白名单绑定；该文件 SHA256 为 `3af3baede63192f27785f34910ab2fb9fed121c86c05f5c0106680f435658f1e`。发布目录只含6个白名单文件与 manifest。所有下载块、压缩包及各文件尺寸和 SHA 已核对。原始私有路径、任务会话身份、未净化 receipt 与日志另外保留，见无私有路径的 [PUBLIC_EXECUTION_RECEIPT.json](PUBLIC_EXECUTION_RECEIPT.json) 身份摘要。

## 已解释的失败机制

后续只读诊断证明，旧 `[P16; R96]` 的精确秩112在加入这64行后升至128；旧零风险16维子空间并不包含在新面板的零风险空间内。三个固定候选的实际 fresh logit risk 为174.7565、677.4704、62.1868。独立完整词表统计正确处理了44个不可写真实标签，复现原始逐行 NLL/KL。

这个诊断解释了“旧96近零风险”为什么不足以保护新面板，并未闭合泛化 blocker，也没有证明允许正风险或小 NLL 变化的方案不存在。完整数学条件、F64谱的适用限制与 `mean|ΔNLL| ≤ 2√risk` 上界见 [README_ZH.md](coverage_diagnostic_v1/README_ZH.md)。fresh64 现在已暴露，后续候选不得再把它称为未见验收面板。
