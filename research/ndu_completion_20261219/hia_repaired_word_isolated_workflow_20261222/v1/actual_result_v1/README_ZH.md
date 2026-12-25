# HIA 字值提案：普通 worker、SMT 与 Native 实际结果

本批在固定的独立 Hepta V3 源树和已核 Z3 4.15.4.0 上执行原 35 步流程。实际 H 作业 `1a2a6d41e46-d253-19274` 退出 0，输出完整、持久且终态确认，stdout/stderr 均读到 EOF。

## 已实测结果

- 12 个正常字值案例；baseline/candidate 合计 24 次 Reference 和 24 次 Native 调用。
- 负数、超出 u64 上限、浮点数字、布尔值四种非法 ABI 输入均以 `E_HIA_ARGUMENTS` 拒绝。
- 4 个实际 Reference/Native 子进程均退出 0，8 条逻辑原始输出流完整；相同空流或相同内容可共享一个归档文件。
- 5 个固定 SMT 查询分别返回预期结果；6 份真实构建记录包含 12 条 linker 命令。
- 66 条外层 worker 命令、29 次 artifact 读取；RESULT 写出前约 32.411 秒。运行时、源码和完整固定源树首末身份一致。

## 结果适用范围

`ndu_f64_word_proposal_v1` 处理 u64 编码的候选字值。它通过了本批完整工作负载与声明的 unsigned acyclic Safe Core 模型验证；模型的 ABI、loader、Python checker 和 Z3 信任假设保留在原 lowering receipt 中。此次没有进行浮点 continuation 运算、神经模型 forward、共享内存硬件 CAS 或整批原子权重更新。

baseline 与 candidate 使用同一 Core 和相同机器码，评价为 `unchanged`。这闭合执行与拒绝行为的回归问题；NDU 目标提升、完整原生策略和性能收益仍需各自的实验。前缀 cost ledger 保留未知外部费用，没有将其计为零。

## 完整文件

`archive/HIA_REAL_WORD_COMPLETE.zip` 保存全部 499 个原始文件，共 2,826,663 字节的未压缩原文。原 OUTPUT_MANIFEST 覆盖 498 个 payload，包中另含该 manifest 自身；字节归档作业完整比对所有成员并再次读取原件，新增模型/HIA/Native/solver 调用为 0。

外层 RESULT、OUTPUT_MANIFEST、关键证明和测量 receipt、五份 SMT 查询及原始流另作逐字展开，便于审阅。`archive/CONTENTS.json` 给出完整集合；原始 u64 大整数从未经过 JavaScript 数值重写。
