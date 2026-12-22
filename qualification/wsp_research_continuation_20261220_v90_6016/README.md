# V90：真实权重、互补见证与原生编辑接合

本增量延续已发布的 V89，主文仍在同一 [当前报告](../wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md)。用户日历为 2026-12-20 America/New_York；设备和上游研究目录日期保持原样。

## 可核验的新结果

| 主题 | 原件与结果 | 边界 |
| --- | --- | --- |
| Pocket4 | [只读状态](pocket4_readonly_v90/READONLY_FINDINGS_ZH.md) | 114 完成、2 失败、0 运行，内存不足；无生产修改 |
| 主线真实 Q 编辑 | [固定 781e41 整合](latest_main_781e41/INTEGRATION_FINDINGS_ZH.md) | 11 个 V3 候选通过实际 Actor；开发收益不替代独立确认 |
| Checkpoint | [完整原字正逆与精度审计](latest_main_781e41/qp_archive/STORAGE_AUDIT_FINDINGS_ZH.md) | 147 新 Q 均非精确 F32；未执行新 F32 模型 |
| 固定八槽 | [精确两行矛盾](neuron_dual_v91/RESULT_REPORT_ZH.md) | 排除固定 Q 的任意实数八槽幅度 |
| 权重定位 | [原 Q 的 96 坐标支持](neuron_two_row_v92/RESULT_REPORT_ZH.md) | 局部必要方向，不是完整修复 |
| 联合修复 | [互补见证与原中心预算](neuron_joint_v93/RESULT_REPORT_ZH.md) | q-only 与 z-only 均排除；联合必要界通过但无可行点 |
| 数学方法 | [容量修复](math/WITNESS_GUIDED_CAPACITY_REPAIR_ZH.md)、[价值目标](math/SAFE_POLICY_TO_WEIGHT_OBJECTIVE_ZH.md) | 同一父中心、真实占用和共同尾部阈值 |
| 最新公开研究 | [原文与固定源码](literature/NEW_PRIMARY_AND_MECHANISTIC_FINDINGS_ZH.md)、[表格原记录复核](tabular_saved_record_reanalysis/RESULT_REPORT_ZH.md) | 197 个数值匹配；0 新公开模型调用 |
| 原生 HIA | [同 owner 一字编辑和完整回滚](native_hia/owner_join_v7_v8/README_HIA_OWNER_JOIN_ZH.md) | 原 16,364 B 完整逆文件相等；3072 字写集仍待验证 |
| 8 子集消融 | [真实环境失败及费用](D8_environment_recovery/ACTUAL_SETUP_FAILURES_ZH.md) | 0 正式实验臂；保留完整下载和 partial 继续恢复 |

主分支 147 权重、四硬约束 NDU 和 SCAN 语法训练结果来自固定上游原件，本轮进行了来源、合同和 checkpoint 复核，未把这些上游计算计作本轮重跑。新的精确见证、预算核、保存记录重算和 HIA 生命周期各自保留实际原回执。

## 复核材料

`PUBLICATION_MANIFEST.json` 逐文件绑定 SHA256、Git blob 与大小。原模型、状态表、私有控制请求和大归档保持在原私有材料中，没有复制到此公开投影。需要重跑 checkpoint 存储审计时，按 `latest_main_781e41/qp_archive/PRIMARY_DOWNLOAD_READBACK.json` 的固定 Git blob 从原 `781e41` 版本取回两件归档，放在同目录的原文件名；不得用新的主分支文件替换原输入。

表格记录和天气脚本保留各自 MIT 许可及固定提交来源。表格重算是保存结果的统计复核，不是新的 LLM、训练或独立数据复现。历史失败、负结果和多重检验限制保留在报告中。

本增量不声明完整生产采用、全部 HIA 原生化、20 小时已持续运行或所有 blocker 关闭。下一步持续处理联合候选、完整 3072 字事务、精度下的真实 Actor 和 8 子集消融。
