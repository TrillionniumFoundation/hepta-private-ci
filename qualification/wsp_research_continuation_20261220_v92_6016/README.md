# Hepta WSP V92：实际修复、全因子消融与原生参数事务

本次交付对应用户日历2026-12-20（America/New_York）。所有设备原时间戳、失败及负结果保留；版本号表示研究增量，不表示训练轮数或连续运行时长。

| 交付 | 实际结果 | 入口 |
|---|---|---|
| Q147存储余量修复 | 原Actor153,968调用、354完整PMF；双法则BAD=0；恢复旧F64端点分布 | [修复报告](quantization_repair/RESULT_REPORT_ZH.md) |
| 与Adam的全局价值比较 | 均值略低、风险与调用更少；给出整个κ/c边界 | [精确比较](quantization_repair/posthoc_actual/NDU_FRONTIERS.json) |
| 新GPT E3八子集 | 正常Colab8/8、1,248 forward、478项独审；Arrow退化保留 | [完整报告](fresh_gpt_D8/RESULT_REPORT_ZH.md) |
| HIA F64原生正逆 | 147字正向＋逆向、完整模型恢复、97原件闭合；0模型质量调用 | [HIA报告](native_hia/f64_v10/README_F64_NATIVE_TRANSACTION_ZH.md) |
| 联合Q＋八槽LP | 唯一调用达到1000次迭代上限，x=null；无可行候选 | [原返回与成本](neuron_joint_q8_v95/RESULT_REPORT_ZH.md) |
| 约束等价化与新确认 | 精确primitive约简和未曝光三端点协议；本版只交源码／推导，未执行 | [静态后继](neuron_v96_static_proposals/EXACT_ROW_REDUCTION_PROPOSAL_ZH.md) |
| 最新原始论文 | 两篇原文阅读与方法边界，区分外部结果和本项目实际实验 | [研究来源](literature/LATEST_PRIMARY_FINDINGS_ZH.md) |
| 资源失败 | 4060 V3依赖恢复失败及历史成本，没有被Colab成功抵消 | [失败报告](D8_environment_recovery_v3/ACTUAL_V3_FAILURE_ZH.md) |

## 关键边界

Q147修复是RN32参数保存、原F64 Actor推理，不是整网F32。177个世界是已曝光开发集，不能称独立确认；总体尾部改善仍伴随两处逐世界尾部上升。两种法则下的新收益分布与旧F64逐个相同，但仍有一个状态动作不同，本轮未计算其可达性。

D8作用于事先已知的三片参数，114个国家均已曝光。三片联合出现主要增益，不能据此声称自动定位全部网络电路；严格答案规则与Arrow负结果都完整保留。旧E3质量门仍失败。

HIA V10验证旧target_012 F64点的原生写回与恢复。模型binder、精确范数和事务owner仍有Python宿主，新的同事务Actor／PMF质量门是后继目标。普通恢复不等于断电或并发生产条件下的原子回滚。

## 原件与公开范围

GitHub目标仓库实际为公开。各支线由显式公开清单组装；完整私有checkpoint、状态数组、矩阵、数据库及控制回执保留在私有工作区。公开结果投影带原文件完整SHA及选择字段，不冒充未经删选的原文件。D8的公开模型、公开任务及生成记录按其来源许可保留；没有把操作凭据加入公开包。

Q147共有221件原科学文件、HIA97件原运行工件、联合LP37件原收集文件，完整私包均已逐字核验。公开源码的完整复跑需要对应私有输入；本目录不是这些私有输入的替代物。

`PUBLICATION_MANIFEST.json`绑定实际格式门前的全部待发布文件；`FINAL_PUBLICATION_MANIFEST.json`另加入实际格式回执与最终目录。实际`just fmt`运行范围是保留仓库原格式入口的隔离Git夹具，不是全仓格式化或新科学测试。格式器未覆盖的研究路径保持原字，不能把无改动结果宣称成全部语言已完成格式规范检查。

主报告继续使用仓库既有唯一当前路径：`qualification/wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md`。本版更新已执行状态，历史报告和失败保持可追溯。
