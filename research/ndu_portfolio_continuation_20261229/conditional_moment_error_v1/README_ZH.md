# 终端条件 NDU：矩误差与 capture 采样

本包状态为 **SOURCE_ONLY**；原始正文、代码与身份记录按已审字节保留。

## 阅读入口

[MOMENT_ERROR_AND_CAPTURE_SAMPLING_V1_ZH.md](MOMENT_ERROR_AND_CAPTURE_SAMPLING_V1_ZH.md) 是主稿。本文给出非正有界终端收益的两个原始矩误差界、固定 cell 与有限评分族的同时概率界，以及确定内部生成链对终端误差的传播。它保留每条 capture 的联合视频误差，不用模态拆分或窗口复制制造独立样本。

## 结论边界

独立 capture、固定模型和评分族、同分布校准等是假设。当前 21 条训练 capture 也参与 decoder 训练；此稿没有把它们认定为独立校准，也没有为完整过去输入的真实条件律给出已实测误差界。没有新增模型、求根、训练或统计实验。

## 原件与出版

本目录保留对应的源冻结、版本历史和已存在的独立审阅。

全部文件的原绝对路径、字节数、SHA-256、Git blob 与逻辑提交组见 [统一发布清单](../reviewed_conditional_sources_v1/PUBLICATION_MANIFEST_V1.json)。本次仅归档既有源与审计，不重跑任何已完成科学任务。
