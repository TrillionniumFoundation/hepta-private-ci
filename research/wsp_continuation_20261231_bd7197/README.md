# Hepta Weight-Space Programming：当前研究入口

当前修订R42，日期2027-01-01（America/New_York）。

- [研究报告](REPORT_ZH.md)：完整DIRECT/BP128与各704次原始评分、三项精确负margin LP、原生379与云恢复。
- [机器状态](CURRENT_EVIDENCE_STATUS.json)：完成、失败、未知和剩余blocker。
- [完整索引](ARTIFACT_MANIFEST.json)：逐文件Git blob、长度和SHA256。
- [历史R41](history/R41_REPORT_ZH.md)：保留旧观察与失败。

原预算128步对照已完成，两字段704项动作全部相同，原joint主分析未改善。三项LP均精确为负，说明当前数学参数域不能同时修正30条未保护样本。HIA优化Core已生成，真实21案例继续；原Colab provider_open仍有IntegrityError。生产采用和真实交易均为0，全部blocker未关闭。
