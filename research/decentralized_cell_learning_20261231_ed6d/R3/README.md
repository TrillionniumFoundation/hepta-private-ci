# Decentralized Cell Learning — R3

本目录保存双仓固定源码审计、数学推导、实际合成检查、ordinary MCP 原生测试证据，以及对原 Chain 压力日志的只读再分析。

- [AUDIT_REPORT_ZH.md](AUDIT_REPORT_ZH.md)：完整中文总报告、当前研究结论、真实发布状态和验收条件。
- [CIRCUIT_SYSTEM_DESIGN_ZH.md](CIRCUIT_SYSTEM_DESIGN_ZH.md)：Cell/Circuit、HIA和统计交换设计；k*r*c只计逻辑调用。
- [wsp_research_notes.md](wsp_research_notes.md)：推导、一手论文及出版状态。
- [wsp_federated_stat_experiment.py](wsp_federated_stat_experiment.py) / [JSON结果](wsp_federated_stat_experiment.json)：固定种子的代数和反例检查。
- [WSP_EXECUTION.json](WSP_EXECUTION.json)：上述合成实验的真实执行身份。
- [callback_history](callback_history)：64/64 原生验证、六个最终源身份与发布读回。
- [confirmation](confirmation)：原两份 CI ZIP 的读取诊断，保持原4秒deadline。
- [confirmation/attribution](confirmation/attribution)：22页、87个phase edges、11项既有控制测试；原TID/逐线程归因仍缺失。
- [confirmation/attribution/REMOTE_PUBLICATION_READBACK.json](confirmation/attribution/REMOTE_PUBLICATION_READBACK.json)：10个原件远端逐字/逐字节读回。
- [integration](integration)：精确三方组合、4文件CI修改、实际局部验证范围和带时刻的远端状态。
- [chain/FINAL_CHAIN_STATUS.json](chain/FINAL_CHAIN_STATUS.json)：未发布V31候选、原job终态未知、Library交接身份和恢复顺序。
- [FINAL_REPORT_CORRECTIONS.json](FINAL_REPORT_CORRECTIONS.json)：最终措辞及状态更新，历史review和原实验字节保持。

## 发布边界

Hepta 整合候选为 [draft PR #8917](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8917)，源码head为 c92ddbb5e453d40f106c5c849eaf0cbaf9318a95。最后检查11项checks全部queued；没有main合并或生产资格。本文档续接没有改变该测试源码。

Chain的32文件V31候选尚未创建C/M提交或推送。原H作业需要恢复终态；本地执行器在曾恢复并保存交接包后再次502。已保存的 [chain_v31_unpublished_handoff.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-e0868e41ab588191b8a21abfcb4748b6_8da960a3c0b48191a74898256d846263&account_id=personal) 是244815字节、49文件的完整恢复包。

早期 wsp_circuit_design_review.json 的design hash对应当时原稿；后续逻辑调用措辞修正单列于FINAL_REPORT_CORRECTIONS.json，不改写历史review。所有测试数分别按执行范围解读，不累计成全系统通过数。
