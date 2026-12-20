# 宏观实验灾后恢复完成

恢复验证通过，原科学结论不变。固定Git源111文件逐字节核验后，原24案例/原namespace/原协议实际重放。对原1,088项工件，907项确定性文件全部原SHA相同，无意外差异；181项新运行时序或派生pin记录保持真实值。72份profile/校准/确认记录只在内存规范化身份后，其余完整数值也匹配原SHA，实际工件未改。

完整REPORT.json与原字节一致：db2d0632a01e01b085cb202f9289735ee947062d22856d4d9731576065b90057。primary仍为 -0.00021733259007201966，3好5差；统计单位仍为原八seed。恢复不是新的独立证据，不能关闭原新任务质量blocker。

新增训练MAC 2,913,900,768、校准MAC 12,298,240、确认MAC 23,537,664，合计 2,949,736,672；两次成功科学执行合计 5,899,473,344 MAC。12个fresh subprocess共user CPU 204.77s、system CPU 24.66s；并行wall相加不是总历时。controller CPU未单独计量，未知原平台费用不写成零，dense MAC不是总硬件FLOPs或账单。

新RESULT pin：8dee407757d77261480b362fc6b6fa627e05973c68bb943848b53e6becb06a3e。新ARTIFACT pin：5c5ac551fdb854c02e5f010a0758f62d689726c0f8e68e216ab59aed8ebca9b5。root已独立记录ROOT_RESULT_PIN.json。原时间与新时间不混用；全部argv、UTC、stdout/stderr、退出状态及源前后检查保留。

归档 original_formal_v1 是原11份发布封存JSON；original_independent_formal_v1 是原12份审计；recovery 是本次源导出、重放原数据/模型/trace、launches、比较与成本。原/tmp路径仅保留在历史记录，新实际位置在recovery。不把原进程历史伪装为新运行记录。
