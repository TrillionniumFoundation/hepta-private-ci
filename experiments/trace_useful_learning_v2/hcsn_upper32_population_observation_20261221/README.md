# Upper32 原生人口观测

原 round 0 的全部 8 个候选、32 个固定样本完成一次原生观测：32 次 baseline forward、256 次 candidate forward、32 个 forced example，304 项一致性检查通过，已有的 features、logits、设计与 drive 记录逐位一致。新增人口、边界、速度与质量数组补齐后续分析输入，没有产生新训练候选或新确认集。[完整结果与成本](package/OBSERVATION_RESULTS_20261221_ZH.md)给出精确范围。

外层总 wall 为 6.147374 秒，包含编译、原生观测及独立 parity 审核；原生阶段为 0.985787 秒。后续只读分析不能把这些 288 次 forward 当作免费输入。新增人口文件没有旧对应物，因此不声称与不存在的旧人口记录比较过。

107 个原文件完整保留，包括[包清单](package/PACKAGE_MANIFEST.json)、[真实执行结果](package/execution-v1/RESULT.json)、[完整 parity 记录](package/execution-v1/OBSERVATION_PARITY.json)、二进制、数组及日志。冻结 README 的“尚未执行”属于历史准备状态，实际终态以结果文件为准。本次发布整理仅核归档、清单和字节，没有重跑科学计算；该观测也不证明任务效用提升、完整反馈收缩或通用 BP 替代。
