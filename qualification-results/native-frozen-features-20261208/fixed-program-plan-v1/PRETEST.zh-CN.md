# 冻结特征的固定程序计划：待原生验证

状态 PRETEST。本阶段没有运行 Rust、模型、程序或训练；新源码门交给同一原生源码 epoch 统一执行，然后再 fix/fmt。

`RegisteredVerificationPlanV1::for_frozen_features` 预冻结完整 public request、外部冻结 encoder basis 原字节和 feature/actor 共用的完整私有源码 manifest。输入合同与旧 trained checkpoint 分支强类型分离。实际模型观测必须逐字节匹配此 manifest；仅另传同一 basis SHA 不足以改换实现。

软件 actor 仍使用原 `software_action.py`。它导入旧 service 的请求校验函数，因此原 actor 依赖中仍保留 `software_readouts.py`、`model_heads.py` 源码；本阶段不隐瞒这些加载依赖。新 feature-only 服务不加载任何旧 readout/checkpoint/calibration 数据，也不调用风险评分。固定程序选择只依赖预声明 `program.left`，不读取已训练风险；新增独立计划 schema 记录这种精确范围。

一个待运行的普通测试使用明确人工、未执行的协议资料，真实构造固定计划，核原始完整特征输入通过，另一个 actor manifest、另一个 task、另一个 encoder basis 及旧 checkpoint 合同均拒绝。它不证明真实 Qwen 或程序已经执行。Controller 接线、正常 Generator 与 FinalUse、原始 Outcome → Dataset 和新 readout 训练仍是后续阶段。
