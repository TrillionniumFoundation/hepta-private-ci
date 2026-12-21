# 原保存数据的只读可视化

两幅图均来自原 fair-budget 已保存 CSV，不重新拟合、生成数据或执行 native。第一幅完整展示冻结协议的 10 个基础候选、5 个 erase-memory 消融和1个固定 routed 对照；颜色只变换显示尺度，数值仍是8个 seed 的算术均值。精确零为固定 routing 直接输出，用灰色 0* 单列，不将零改写为正值。

第二幅展示预声明主比较 pred6_mem2 − pred8 的三个动态目标，8个点是配对 seed；菱形和误差条为配对均值±1个样本标准差，不是置信区间。正值意味着候选误差更大。全部均值、标准差和 better-seed 数均从原 seed_summary 重新汇总并与原 summary/paired_contrasts 核对。统计单位为 seed；family、前缀和多个 horizon 不充当独立样本。

原协议已明确数值槽位、metadata、参数和操作成本差异，本图不把8槽与10槽比较称为等资源，也不从误差图推出 runtime 优势。原执行尾部 schema 失败及只读恢复仍以 ../recovery_v1 的报告和原进程回执为准；绘图不改变原运行终态。

可复现命令：python render_figures.py --source 原 evidence_v1 --protocol 原 source/PROTOCOL.json --output 新空目录。所有原 CSV 的 SHA 固定在脚本中。
