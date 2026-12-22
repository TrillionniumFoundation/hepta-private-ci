# P15 gain-floor constrained SSE — complete evidence

这是一次已冻结、已实际执行、未重试的保存数据 SSE 诊断。4/4 Cell 的有限且满足原 gain 下限的23维候选满足精确 U_new < L_old；原 lambda=1 ridge 结果保持原状。无 native forward / 新目标 / 安装声明。

入口：[完整中文结果](RESULTS_20261221_ZH.md)。

- [冻结协议](frozen-source/PROTOCOL_GAIN_FLOOR_SSE_V1.md) / [推导](frozen-source/CONSTRAINED_SSE_DERIVATION_20261221_ZH.md) / [FREEZE](frozen-source/FREEZE.json)
- [完整 report](execution-v1/REPORT.json) / [四 Cell 汇总](readback/CELL_SUMMARY.json)
- [全部20,664检查](execution-v1/CHECKS.json) / [完整成本](execution-v1/COUNTS.json) / [真实 launcher 终态](execution-v1/LAUNCH_RESULT.json)
- [最终科学输出清单](execution-v1/FINAL_OUTPUT_MANIFEST.json) / [完整读回](readback/READBACK_RESULT.json)
- [原始 H 记录](provenance/RAW_RUNTIME_RECEIPTS.json) / [包清单](PACKAGE_MANIFEST.json)

包内 frozen-source 与 execution-v1 均原字节复制。独立读回 V1 的字段分类失败、V2最小修正和两次终态保留；科学 solver 仅执行一次。保存矩阵拟合收益不等同自由前向或任务 CE 改善。
