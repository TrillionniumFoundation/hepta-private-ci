# Cell 轨迹的信息增量

固定线性表示和正确条件 Gaussian 模型下，新增独立观测的分层 Bayes 风险下降可在结果曝光前计算。当前推导写明完整条件信息、可测设计、共享坐标、独立噪声和冻结评价分布；并发统计合并只计一次先验和一次原始曝光。

## 本次结果

原作业 `1a2d72f5392-2493-2884` 正常退出 0，64 个固定合成模型、512 次解析更新、1536 次分层风险差、512 次批量前缀对照、64 次独立误差协方差检查及128次同数据顺序重放。五类反例覆盖重复曝光、未覆盖方向、来源异质性、单次已实现损失和完整成本。它们是精确算术检查，不是实际用户训练或模型性能测量。

- [当前推导](Cell_Trajectory_Information_Value_20270102_R3_ZH.md)
- [参考实现](cell_information_value_reference.py)
- [完整规范化结果](canonical.json)
- [原始执行回执](ACTUAL_001.json)
- [独立数学及源码审阅](INDEPENDENT_REVIEW_R3_001.json)

从本目录运行 `python3 -B cell_information_value_reference.py --output /tmp/hepta-information-value.json` 可生成独立结果文件。依赖仅为 Python 标准库。发布过程中没有重跑实验，复现次数不计入原始 64 个模型。

## 与现有系统的关系

该计算可用于选择下一条观测和估计目标方向覆盖。模型内规划量不授予采用或支付资格；真实结果、原 owner 采用、新权重字节、不同未来任务、完整成本及原 V3 分层验收仍分别需要实际证据。真实用户轨迹、外部模型调用、生产采用和支付均为 0。

`ORIGINAL_EVIDENCE.tar.gz` 按 `ORIGINAL_EVIDENCE_MANIFEST.json` 保留12份原始文件，包括早期表述、R3、执行回执及完整结果。当前阅读入口为 R3。代码和既有数据保持原始字节；本轮 R3 只澄清独立审阅指出的条件信息假设。
