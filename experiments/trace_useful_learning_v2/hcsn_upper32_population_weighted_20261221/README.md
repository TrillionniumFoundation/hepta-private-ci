# Upper32 人口加权与有序传播

人口质量与空间分布显著收紧误差界，但固定头下降充分条件仍为 **0/256 个样本对、0/8 个候选**。成功的恢复 attempt v2 使用全部 8×32 保存记录，7,935 项检查通过，没有新增模型 forward、原生 law 或训练。[结果与限制](package/recovery-v2/RESULTS_AND_LIMITS_20261221_ZH.md)区分后验误差重构、reference-only majorant 和另行完成的 sample-0 精确核验。

原 attempt v1 因 ENOSPC 退出，其完整与截断输出、traceback 均保留；v2 是另一个有授权的完整恢复事件。前六个候选 NPZ 两次逐字相同，不意味着旧 checks 曾完整保存。v2 核心 wall/CPU 为 4.516514/4.507262 秒，另有保存输出聚合；v1 完整成本未知且有重复工作，前置原生观测也另计。

51 个文件原字保留，见[失败收据](package/recovery-v2/ATTEMPT1_ENOSPC_RECEIPT.json)、[完整 REPORT](package/recovery-v2/execution-v2/REPORT.json)、[汇总](package/recovery-v2/execution-v2/SUMMARY.json)和[包清单](package/PACKAGE_MANIFEST.json)。充分条件未通过不等于实际损失必然上升，也不能推出普遍训练加速。本次只做字节与路径整理，原脚本的路径及外部输入绑定不变。
