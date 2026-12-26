# 三次实际配对实验：原始归档丢失后的已观察结果

状态为 **OBSERVED_TERMINAL_RAW_ARCHIVE_LOST**。Churn 与 Blood 原执行 exit0、科学完成；Credit-g 原执行 exit2，第二折 preprocessing 相等门拒绝，训练未开始。这些终态没有撤回或改写。

随后执行器替换原 /home/agent 卷。三份已逐字核对的 OUTPUTS.zip 及模型、预测、OOF 等完整工作原件没有及时进入 Library。持久 workspace 保留的三份完整 BYTE_REVIEW 包含全部311件文件的名称/大小/SHA、保存的 AUC 浮点字、实际调用与成本；它们已入 Library，但不能替代缺失原件。原 Library batch create 在第一个上传前明确 HTTP502，没有成功 ID。

RETAINED_ACTUAL_OBSERVATIONS.json 只重组现有 BYTE_REVIEW，没有模型或 AUC 重算。长报告列全部 fold/seed 结果与原计时边界。私包 Hepta_CoreWSP_Three_Observed_Terminals_Partial_Retention_20261221.private.zip 为41057 B / 3ced5a36b3e1418c1ec3a05e323e7c4142d57aebd061ff1796feeb19534a534c，12成员148350 B；Partial 是实质限制，不是完整原始包。

后继准备两个明示的新恢复性复现（Churn、Blood，同源同seed同数值步骤）及一项新的 Credit-g fold1 capture-first 诊断。旧数据已曝光，复现不构成独立样本，新增成本单列。Credit-g 整批不重跑，单折不作梯度/forward/AUC。所有新请求当前均 SOURCE_ONLY，科学0。新原始输出直接保存到 /workspace 持久任务目录；根节点审完整封套后唯一启动。

