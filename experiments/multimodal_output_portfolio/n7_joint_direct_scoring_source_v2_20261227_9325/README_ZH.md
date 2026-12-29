# 新七窗口固定候选评分包装器 v2

本目录保存目标开放前冻结的评分源码、实际源代码资格运行及两份独立审查。源清单 SHA-256 为 `b5d505caa296524028fa8638a149f7960a04a0fc87645b6d59f892cad98d0395`。本目录是执行前源码交付；实际 T/S 及其完整归档成功另行记录。

v1 在最终检查中发现合并全部恢复证明会超过既有 300000 节点投影上限。v1 未执行评分。v2 保留 14 份逐行恢复证明和 16 份逐阶段评分读回证明的完整文件，总表只存逐文件大小与哈希。独立读回逐项关联实际 typed admission、score receipt、原始 native 返回、目标及加权汇总。上限不变，完整证据不丢弃。

候选权重、评分 helper、目标、固定费用、七窗口权重以及调用矩阵均未改变。原始 v1 文件和失败诊断保留在 [v1 源码目录](../n7_joint_direct_scoring_source_20261227_9325/)。新候选 G/R 已在 [实际结果目录](../n7_joint_direct_GR_actual_20261227_9325/) 保存。

实际资格检查 `1a2b90201c2-49c7-d5b` 正常结束，exit 0、stderr 0：9 个源文件字节验证；canonical cohort 转换及拒绝检查；真实 ABI；14 份既有 R 元数据证明共 11,445,711 字节逐文件原样往返；旧合并投影失败、新哈希索引通过。没有读取新目标或公共 payload，没有模型、codec、native 或评分调用。详细结果见 [RESULT.json](source_api_qualification_v1/RESULT.json)，根独立 normal/status 见本目录 `ROOT_QUALIFICATION_*`。

[正式独立审查](REVIEW.json)与[审查说明](SOURCE_REVIEW_ZH.md)均已通过，绑定同一精确源清单。后续执行仍须满足完整 G/R 与原始 T 成功绑定；源代码资格和审查通过不等于评分已完成。
