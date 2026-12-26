# 真实停止阈值与 HIA 数值算子的范围

从[前一版](MAIN21_ZH.md)至 [6676030d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/6676030d85cabd2f1ea0a691e264920f0113d78e)，新增 41 条路径，修改 2 条，均在 WSP 研究目录。独立读取全部 41 个不同文件对象，共 785,843 字节，重算 Git 标识。[清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6676030d85cabd2f1ea0a691e264920f0113d78e/research/wsp_continuation_20261225_3b67/MILESTONE_22_PUBLICATION.json)以外的 42 项路径、长度、对象和 SHA256 全部匹配。

[Colab E6](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6676030d85cabd2f1ea0a691e264920f0113d78e/research/wsp_continuation_20261225_3b67/e6_bias_threshold_colab_v1/RESULTS.zh.md)记录 128 个训练世界中 1,386 个有正占用的状态，886 个原继续状态与 500 个已终止状态。886 个正阈值互不相同，770 个继续动作排序比较均有统一舍入间隔保证。该步骤未重算模型、新分布或 TEST，机器预算不应记入本研究新开展的条件树试验。

[HIA 停止阈值核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6676030d85cabd2f1ea0a691e264920f0113d78e/research/wsp_continuation_20261225_3b67/native_stopping_threshold_v1/RESULTS.zh.md)报告了 40 个合法案例、20 个非法案例、120 次 Core 与 120 次原生调用。两层 binary64 加法分别舍入，比较对象要求在 0 至 1 之间。固定案例拒绝时输出保持不变。该核处理单个参数方向上的首次停止。

本研究在[一次文字修改](../continuation/event/METHOD_ZH.md)中对一个偏置的可实现值做单次加法比较，其余三句保持不变。新的采购临界价格作用于终端指数和嵌套效用，随计价变化不同采购树的排序也可能改变。主线的两次舍入阈值、单词胜出阈值和费用临界值是三个不同的问题。因此分别检查真实算术和策略，未用主线固定案例代替交付验证。上述两项主线研究均为阅读存档结果。
