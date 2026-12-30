# HCSN 仿射 cell 的不变域与 NDU 状态

本包状态为 **SOURCE_ONLY**；原始正文、代码与身份记录按已审字节保留。

## 阅读入口

[HCSN_INVARIANT_AND_NDU_STATE_V1_ZH.md](HCSN_INVARIANT_AND_NDU_STATE_V1_ZH.md) 是主稿。对冻结的 input-conditioned Erlang 上游实现，本文给出 [0,1]² 不变域、相同驱动下的收缩、near 三阶分支的实数截断界和递归 NDU 的确定内部核说明。source_history/model.py 与论文稿件所读源逐字相同。

## 结论边界

near 分支是三阶近似，实数截断界不包含 IEEE 舍入。单层相同驱动的收缩不能直接升级成任意多层网络或参数变化下的收缩；当前 forward 没有新增 Brownian、Poisson 或 reset 采样。本包为 SOURCE_ONLY，0 新模型、数值或原生运行。

## 原件与出版

本目录保留对应的源冻结、版本历史和已存在的独立审阅。

全部文件的原绝对路径、字节数、SHA-256、Git blob 与逻辑提交组见 [统一发布清单](../reviewed_conditional_sources_v1/PUBLICATION_MANIFEST_V1.json)。本次仅归档既有源与审计，不重跑任何已完成科学任务。
