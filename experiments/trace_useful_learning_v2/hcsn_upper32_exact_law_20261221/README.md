# 保存路径上的精确人口误差分解

固定 round 0 的 sample 0（数据索引 17、标签 2），对全部 8 个候选、4 个 upper Cell、80 步完成一次精确有理数核验。144,942 项检查通过；32 条候选 Cell 路径的累计项都严格小于 **6.926×10⁻¹⁵**。[完整复核说明](package/ROOT_RESULT_REVIEW_20261221_ZH.md)给出定义和原始身份。

该界只针对 e−s：e 为保存的候选与参考人口差，s 按保存候选转移与保存参考 forcing 有序递推。它不是两个完整理想反馈网络的误差，不覆盖未观测控制路径、全部 32 样本或 CE 下降。样本已在原实验曝光，不是新确认集。唯一执行 wall/CPU 为 21.511173/21.261660 秒，另有约 0.763690 秒的保存 CSV 读回；没有新增原生 forward、law 或训练，精确算术成本则真实存在。

13 个原文件完整保留，见[协议](package/PROTOCOL.md)、[执行结果](package/execution-v1/RESULT.json)、[逐步记录](package/execution-v1/EXACT_STEPS.csv)、[读回检查](package/READBACK_CHECK.json)和[包清单](package/PACKAGE_MANIFEST.json)。本次发布核验没有重新运行算子或科学程序。
