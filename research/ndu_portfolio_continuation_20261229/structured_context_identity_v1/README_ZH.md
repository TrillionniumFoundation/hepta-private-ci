# 保留 E_t 的结构化上下文初值

本包状态为 **SOURCE_ONLY**；原始正文、代码与身份记录按已审字节保留。

## 阅读入口

[METHOD_AND_IDENTITY_V1_ZH.md](METHOD_AND_IDENTITY_V1_ZH.md) 是主稿。本包封存保留原逐时刻投影 E_t、增加零初始化残差 C 的实现与条件性恒等命题。原 context_stream.py、逐字补丁和新 structured_context_stream.py 均保留；旧实现每步仅注入 C，与 E_t+C 不同。

## 结论边界

实数算术下的初始内容函数及原参数梯度恒等，不等于 IEEE 逐位相同、收费 NDU 恒等或免费计算。head、保留投影和每步加法有实际成本；梯度可能弱或为零。本文档与源码的 SOURCE_ONLY 状态保持，不回填后续独立资格结果。

## 原件与出版

本目录保留对应的源冻结、版本历史和已存在的独立审阅。

全部文件的原绝对路径、字节数、SHA-256、Git blob 与逻辑提交组见 [统一发布清单](../reviewed_conditional_sources_v1/PUBLICATION_MANIFEST_V1.json)。本次仅归档既有源与审计，不重跑任何已完成科学任务。
