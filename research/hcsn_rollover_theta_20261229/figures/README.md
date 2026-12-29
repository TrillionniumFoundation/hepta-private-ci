# HCSN 数值研究图

三幅图分别保留原直接读出失败、后续独立选择与已知目标解析构造的结果。它们使用冻结源、参数和保存预测；绘图没有重新训练或选择候选。

## 实际 HX、renewal、正记忆与原无正则反例

![HX、renewal、theta 记忆与原无正则反例](HCSN_Rollover_Theta_20261229.png)

[源码](plot_hcsn_rollover_theta.py)与[来源 manifest](HCSN_Rollover_Theta_20261229.manifest.json)。四个面板为实际 HX 归一化特征、分段输入下的 renewal 读出／恢复状态／期望事件流、199 模态正核对照，以及原 40 点拟合与 81 点留出反例。

## 独立验证选择与新留出结果

![固定标量目标的直接读出选择](HCSN_Direct_Edit_Selection_20261229.png)

[源码](plot_hcsn_direct_edit_selection.py)与[来源 manifest](HCSN_Direct_Edit_Selection_20261229.manifest.json)。左图在各数据划分上使用 MSE，避免把 40、257 和 1,024 点的 SSE 直接比较；右图展示全部新留出点的绝对误差。原无正则失败仍在图中，所选读出的两个负系数也明确标出。

图片 SHA 及实际渲染脚本身份见 manifest。仓库内可复现脚本仅将输入改为仓库相对定位，其 SHA 与原工作脚本分别保存；复制后的脚本没有被用来覆盖冻结实验结果。新的渲染可能受 Matplotlib／字体版本影响，数值来源应按结果文件 SHA 复核。

## 已知目标的解析正权重构造

![解析正权重与固定网格误差](HCSN_Analytic_Positive_Weights_20261229.png)

[源码](plot_analytic_positive_weights_20261229.py)与[来源 manifest](HCSN_Analytic_Positive_Weights_20261229.manifest.json)。左图使用保存的 2,002 点检查网格，比较原基准与解析候选的绝对误差；参考线是理想实数 C0 界的数值尺度，未声称涵盖完整浮点舍入链。右图展示全部 151 个正权重和两个预定质量转移节点。零时刻单列；无限远处的相对误差限制保留。这是看到反例后的已知目标构造，不是新的盲测。

从仓库根目录可运行对应 `plot_*.py`；命令只读取保存结果并渲染图，不执行选择实验。完整数学范围与任务结论见[主报告](../README.md)。
