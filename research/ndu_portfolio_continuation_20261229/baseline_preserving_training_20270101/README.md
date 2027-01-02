# Baseline-preserving structured-context training

本目录将当前已实际资格验证的零残差 `E_t+C` 接入原 image/speech 完整分布 mean/NDU 训练，增加预声明的 train 与 development-validation 逐模态保留门。它是新的四臂、每臂最多三次更新实验；所有候选拒绝、零次接受属于合法结果。

## 当前状态

- 最终科学源冻结：`fcc783be96f56f9b77e52b22c1038ecabc3aac6c3004d03a9e30ccd514223af1`，34 源 / 217,834 字节。
- 源码装配、身份、AST、最坏资源界和历史公开真实标量回放已完成；READONLY_VERIFICATION.json 明确新增模型/训练/根调用均为 0。
- v2 已实际执行一次：35.047920347 秒，768 预测 / 64 反向，四臂各六候选全部被 train 语音保留门拒绝，0 接受；原权重保持、最终质量门失败。候选 validation 分支未执行。详见 ACTUAL_READOUT_ZH.md；不回写为训练质量通过。
- 原始负结果与全仓审计见相邻 marked_event_cost_closure_20270101 目录。

## 文件

| 文件 | 用途 |
|---|---|
| PROTOCOL_ZH.md | 本轮三步、train/validation 约束、test 隔离、回滚、资源与解释边界 |
| BASIS_PINS.json | 完整历史 33 源及已实测 structured source 身份 |
| assemble_candidate.py | 在独立新目录装配；不改旧来源 |
| candidate_training_updates.py | 同代完整 law 梯度、六候选、逐模态门与付费回滚 |
| candidate_training_runner.py | 四臂、最多三步、初态保留与训练结束后 test 读出 |
| candidate_training_evaluate.py | validation 实际输出张量保留及准确 split 标记 |
| retention_gate.py | 固定容差和逐模态比较；标准库历史回放可单独调用 |
| SOURCE_FREEZE.json / ASSEMBLY_RECEIPT.json | 唯一执行源与装配回执 |
| CHANGES.diff | 相对完整固定训练来源的可审差异 |
| verify_candidate.py / READONLY_VERIFICATION.json | 不载入模型的可复核检查和实际回执 |
| ACTUAL_READOUT_ZH.md / ACTUAL_READBACK.json | v2 真实负结果、逐臂 U/MSE 与全部已发生费用 |
| inspect_actual.py / inspect_events.py / ACTUAL_EVENT_CHECK.json | 原 RESULT、ARM、EVALUATION、事件和源/输入身份的只读交叉核对 |
| ACTUAL_DIRECTION_AND_DATA_DIAGNOSTICS.json | 固定实际步长过冲与数据均方幅值差异的限定诊断 |

构建器要求原 33 源已按 BASIS_PINS 的路径和内容恢复，以及确切 structured_context_stream.py 原文件。运行入口在构建出的独立树，不是直接运行本目录的模板。执行前由 runtime 再核输入、解释器、整树上限及 freeze；没有自动科学重试。
