# Baseline-preserving structured-context training

本目录将当前已实际资格验证的零残差 `E_t+C` 接入原 image/speech 完整分布 mean/NDU 训练，增加预声明的 train 与 development-validation 逐模态保留门。它是新的四臂、每臂最多三次更新实验；所有候选拒绝、零次接受属于合法结果。

## 当前状态

- 最终科学源冻结：`fcc783be96f56f9b77e52b22c1038ecabc3aac6c3004d03a9e30ccd514223af1`，34 源 / 217,834 字节。
- 源码装配、身份、AST、最坏资源界和历史公开真实标量回放已完成；READONLY_VERIFICATION.json 明确新增模型/训练/根调用均为 0。
- v2 已实际执行一次：35.047920347 秒，768 预测 / 64 反向，四臂各六候选全部被 train 语音保留门拒绝，0 接受；原权重保持、最终质量门失败。候选 validation 分支未执行。详见 ACTUAL_READOUT_ZH.md；不回写为训练质量通过。
- 独立 v3 已实际完成 8 次受约束更新，全部最终模态指标较初态改善；NDU 相对配对 mean 仍略差，最终基线门仍失败。详见 [step_window_v3/ACTUAL_READOUT_ZH.md](step_window_v3/ACTUAL_READOUT_ZH.md)，v2 全部负结果保留。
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
| ACTUAL_PUBLIC_EVIDENCE.zip / PUBLIC_EVIDENCE_MANIFEST.json | 30 个原字节科学成员、显式环境投影及全部来源 hash；先解包到本地 actual/ |
| UNRUN_DRAFTS.json | 两个未运行装配草稿的身份与历史；不将静态检查计作训练 |
| step_window_v3/ | 新独立步长协议、最小差分、freeze 与实际结果，不是 v2 续训 |

构建器要求原 33 源已按 BASIS_PINS 的路径和内容恢复，以及确切 structured_context_stream.py 原文件。运行入口在构建出的独立树，不是直接运行本目录的模板。执行前由 runtime 再核输入、解释器、整树上限及 freeze；没有自动科学重试。

## 解包 v2 的公开原件

[ACTUAL_PUBLIC_EVIDENCE.zip](ACTUAL_PUBLIC_EVIDENCE.zip) 为 442,295 字节，SHA-256 为 `70cc07a408bd5b760c6c31dee83230165d820945a951dc99556b720076231a73`。[PUBLIC_EVIDENCE_MANIFEST.json](PUBLIC_EVIDENCE_MANIFEST.json) 记录每个成员身份及 archive 身份。31 个成员中，30 个是逐字科学原件；`ENVIRONMENT.PUBLIC.json` 是明确标识的公开投影，含私有路径的原件留私有区并由原 hash 绑定。私有 PT、原始媒体和外层私有环境/命令不入包。

在本目录执行：

```bash
python -m zipfile -e ACTUAL_PUBLIC_EVIDENCE.zip actual
python inspect_actual.py --result actual/RESULT.json --output /tmp/hepta_v2_readback.json
```

这是公开结果读回，不运行训练。actual/ 是解包后的本地审阅目录，不作为已发布原件路径。四臂零更新、全部拒绝原因、ARM、EVALUATION、事件和已发生费用均保留；原始文件没有被替换成摘要。完整解释见 [ACTUAL_READOUT_ZH.md](ACTUAL_READOUT_ZH.md)。
