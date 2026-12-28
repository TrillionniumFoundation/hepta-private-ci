# 唯一 F32 权重舍入消融

原 F64 成功点的147个Q字按精确RN-even舍入并提升回F64，原36364精确约束完成后7条比较失败，Actor/DP均为0。该点拒绝，原F64成功、原LP失败及全部旧成本保持。

- [研究报告](RESEARCH_REPORT_ZH.md)
- [原始结果](RESULT.json) 与 [保存索引分类聚合](ROUNDING_REJECTION_AGGREGATE_PUBLIC.json)
- [数学与范围](PROOF_AND_SCOPE_ZH.md)、[输入恢复](REPRODUCTION_ZH.md)
- [事前协议](PROTOCOL.json)、[原SOURCE_FREEZE](SOURCE_FREEZE.json)、[实际交付状态](DELIVERY_STATUS.json)

准备包先保存再首次科学执行。没有舍入重试、优化修补、Fresh结果选择或原生F32前向资格声明。新PUBLIC_DELIVERY_WHITELIST仅规定本次Git交付，不修改事前冻结的PUBLIC_WHITELIST。
