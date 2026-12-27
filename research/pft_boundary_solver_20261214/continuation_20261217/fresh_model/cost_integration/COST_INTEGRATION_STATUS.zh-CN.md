# 成本整合状态：保留原校准尝试的未知成本

已完成的原 fit、原独立审计、Newton 训练与独立审计基线保持不变。新校准的第一次尝试现在单列为 **historical execution unknown**；其 wall、CPU、wrapper 和传输成本均为 `null`，没有使用 0 代替。已授权的第二次校准和后续两套最终评估仍须以实际终态原件并账。

来源是 [ORIGINAL_ATTEMPT_UNCERTAINTY.json](../pft-confirmation-recovery02/ORIGINAL_ATTEMPT_UNCERTAINTY.json)，4726 字节，SHA256 `6b471812e557b6e00bd7014fe50d67deaa0cd1ec30dea8363cb57fca93015acf`。独立新增账见 [ORIGINAL_CALIBRATION_ATTEMPT_UNKNOWN_COST.json](ORIGINAL_CALIBRATION_ATTEMPT_UNKNOWN_COST.json)。

## 已知部分与未知部分

原尝试 job 为 `1a28816c5c5-774e-49a3`，request digest 为 `b961bb91cd5a50e677099873eebd939cb2ed622fb879cbe9c1aeede3670e5e8f`。恢复文件记录后续原 identity 已加 fence，但 `retirement_receipt_current_process_quiescence_verified=false`。找不到原 named unit 或输出目录不能证明历史未执行、零成本或不存在计时重叠。

前一成本基线中的 769.7707608381752 秒仍只是四个已覆盖且不重复记账窗口之和。完整历史成本现在必须含一个额外未知项：

`已覆盖旧窗口 + 之后实际收到的阶段 wrapper 窗口 + 原校准尝试未知窗口 + 其余未测量设置/发布/传输`。

这个表达式没有可据以宣称精确端到端速度优势的全量数值。未来收到第二次校准的真实耗时，也不会使第一次的未知成本消失。工作数量上界不构成 wall 或 CPU 时间上界；不能用新校准的速度反推第一次未知耗时。

## 固定源码允许的额外工作上界

| 原未知尝试项目 | 已知实际值 | 最多可能工作 |
|---|---:|---:|
| installed CE 检查 | 未知 | 每候选 1，共 9 次 |
| 共享 parent objective/gradient 检查 | 未知 | 2 次 |
| 缓存 hidden 的 head readout | 未知 | 5760 行，360 个 16 行 batch |
| loader 合成资格探针 | 未知 | 1 次调用，32 input-token visits |
| 新科学 backbone input-token visits | 0 | 0 |
| wall / CPU | 未知 | 没有经观测认证的秒数上界 |

这些上界来自同一冻结源码和单次原请求的工作范围，不意味着该工作已经全部发生。故 head readout 的额外历史范围是 0–5760 行，loader 是 0–32 probe tokens，而其实际字段仍为 null。

## 加入第二次校准后的预算

九候选已知训练混合 oracle 208 次，加独立候选审计 9 次，共 **217 次已发生候选工作**。第一次未知安装检查最多 9，第二次计划安装检查最多 9，所以两次校准都计入的保守总上界为 **235**，单候选最多 **37**，原每候选 10000 上限保持不变。

只有第二次校准的九个安装检查都实际完成后，已知候选工作才成为 226；连同原未知尝试，总历史范围为 **226–235**。共享 parent 检查另列，不混入候选计数。HVP、gradient、directional projection、line difference 与原 CE postcheck 的单次工作不同，仍不能把这些混合计数当作等代价调用量。

若第二次校准全部 head readout 完成，则该次实际 5760 行、360 batch；加原尝试后的历史范围为 **5760–11520 行、360–720 batch**。若原 fit、第二次校准、原四臂和新两臂的四次 loader 都各成功 32 probe tokens，正常路径为 128；加原未知探针后的全历史范围为 **128–160**。旧 final 的累计 64 或新 final 的正常路径累计 128 不再重复加账。

原未知校准和第二次校准均没有新增科学 backbone 前向，原始科学 token 上限 **1200512** 不变；上述 loader 探针和 head 计算仍必须分开报告。最终实际科学 token 仍按 observer 和实际生成序列重算，不能把上限当实测量。

原尝试如果以后恢复，必须保留并独立审计。不能从两次 calibration 里挑更好结果，也不能据恢复结果改变候选、门槛、源代码或最终测试工作量。这份新增成本账不修改任何科学源码、封存或选择规则。

## 待并入

下一优先级是第二次 calibration 的真实 selection/failure 与 wrapper receipt，然后原四臂、新两臂的实际结果和对应包装成本。仍按 [ACTUAL_STAGE_COST_INTAKE.zh-CN.md](ACTUAL_STAGE_COST_INTAKE.zh-CN.md) 的包含关系去重，并额外保留这里的 unknown 历史项。科学结果、失败尝试与未知历史成本各自保留。
