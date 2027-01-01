# 原训练射线最大 F32 端点的一次隔离验证

本目录为独立新作用域的冻结源码草案。两 proposal 参数完全来自已完成 TRAIN-only 射线最大 halfword，原保护与十二门不变。实际 1536 面板读出和 4 次原生 stage/restore 尚未派发；仅 root 可在实际元数据/独审通过后签新 admission。SOURCE_STATUS 描述创建时状态，后续真实产物另存，原字不改。

数学、工作量、失败语义见 PROOF_ZH.md 与 PROTOCOL_ZH.md。新证据不覆盖此前失败/UNKNOWN，不说明真实 checkpoint、训练对比或 NDU 质量提升。
