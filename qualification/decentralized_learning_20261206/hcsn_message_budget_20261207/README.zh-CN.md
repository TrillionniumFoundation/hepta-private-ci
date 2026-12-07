# HCSN 消息误差预算：有限 40 步、原实际来源、精确充分位宽

本研究接在 [native population PR 8077](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8077) 和 [真实闭环 PR 8078](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8078) 后。只新增独立 qualification 证据，不修改 native kernel 或旧证书。

**实际完成：**63 个冻结量化 / age profiles；独立核验 241,920 个状态上界与 756 个读出上界。实际原 forward 的 y/raw 来自 line observer，6 次 plain/observed 调用保持全部原 trace / anchors 位相同。没有新增数据、训练、目标数组解码或任务评分。

**可用范围：**初始候选集中无过期 20 / 24 / 32 位及 abstract exact 通过。单独冻结的精确 Fraction 后续推导证明同 12 条序列上所有 b≥18 足够，独立 9×9 矩阵幂复核相同结论。18 位三分量为 54 bit / 7 padded bytes，相对原 12 semantic bytes 减少 41.67%，仍需每 tick 送达。

**保留失败：**所有 P≥2 或最大 age D≥1 的已测上界均未通过两项误差门限，连 exact 模式也不通过。它只表示当前证书未认证，不证明真实反事实必然失败。

比较是旧实际 FP32 稠密轨迹与新**精确实数语义通信参考**。旧 η 仅作为旧路径缺陷使用，未冒充新 rounded 原生通信运行的统一舍入界。没有物理网络吞吐、训练加速、无限时域稳定或 PoUW 资格结论。

阅读顺序：

1. `PROOF.zh-CN.md`：完整数学、来源、位宽和增长公式、失败与范围。
2. `RESULT_SUMMARY.json` / `PROFILE_TABLE.md`：完整机器结果索引及 63 行表。
3. `PROTOCOL.json`、`ANALYTIC_PROTOCOL.json`、`GROWTH_PROTOCOL.json`：原研究与后续分析分开冻结。
4. `capture.py`、`budget.py`、`independent.py`、`analytic.py`、`growth.py`：实际运行源。
5. `MANIFEST.json` 与 `EVIDENCE_MANIFEST.json`：逐文件和压缩证据成员哈希；所有日志与二进制账本在确定性 archive 内。
