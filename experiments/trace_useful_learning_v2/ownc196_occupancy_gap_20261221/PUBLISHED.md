# 保存策略的 occupancy / masked-gap 分解：发布记录

日期：2026-12-21（America/New_York）。本提交发布经过 root 逐行审阅协议/处理程序并授权执行的新诊断，保留全部 31 个原始包文件。阅读 [完整中文报告](OWNC196_OCCUPANCY_GAP_REPORT_ZH_20261221.md)、[原始结果](outputs/RESULT.json)、[所有分组](views/ALL_GROUP_CHANNELS.md) 和 [动作类别全表](views/ALL_GROUP_TRANSITIONS.csv)。

唯一科学运行 1a29b68c749-d253-70ea 实际 exit 0，RESULT.completed=true 且无 error；最终 fsync 后 CPU 36.623463470 秒、wall 36.653931519 秒，峰值 RSS 165796 KiB。3356 个固定 CAS 逻辑资产、2135 个 world-arm、6405 个通道参考恒等式，以及每套 1878954 个 masked 状态通道恒等式全部检查。两种分配共用数据和验证函数，不能当作独立样本或重复实验。

joint196 continuation 总差为 -0.07434680789585786。E6 锚占用项 +0.009249198230593319、masked-gap 项 -0.08359600612645118；对称分配的占用项 -0.00789305304091243、masked-gap 项 -0.06645375485494542。占用项符号依赖锚点，这是一种代数分配。T_to_C 类别的 continuation 为负，但该类别两个通道合计为 +0.012022377714015918，不能据单通道负项给出统一禁止规则。

原六个科学输出共4866265字节，完整输入固定、exact fractions、189行通道显示表和252行动作类别表均保留。本事件没有重新运行Actor、拟合、DP、流量或Bellman，没有新增策略或世界。305个世界早已曝光；结论不延伸到因果credit、独立评价law、CVaR/NDU、新模型能力或训练速度。

[原包清单](MANIFEST.json)和[原封包回执](package-receipt.json)保留历史发布状态；[root发布前核验](ROOT_PUBLICATION_CHECK.json)记录逐字与完整性检查。原确定性归档SHA256为2685a4de51ba288f66749a4fafd29db6d27678fbd6a8f143547b3793a0963341，5341271字节，31个成员；本目录保留其所有成员，避免再复制同一完整归档。原152MB来源ZIP由[依赖清单](DEPENDENCIES.json)固定。

计算后的复制曾出现MCP timeout和SSH断开，最终通过既有rog-ts配置的普通SCP取回并逐字核对，科学计算没有因此重跑。原准备、执行、传输与封包记录均保留；这些等待和复制时间不属于训练加速结果。
