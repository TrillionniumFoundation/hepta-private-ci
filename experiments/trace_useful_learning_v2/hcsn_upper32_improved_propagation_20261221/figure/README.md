# Upper32：实际训练与误差界

![三臂训练与传播界](upper32_training_and_bounds_20261221.png)

此图只绘制已保存结果，没有新增模型、训练、求解、递推或统计检验。PNG为300dpi，SVG保留文字；源码、输入SHA和软件版本齐全。

左图：原固定顺序单次三臂，24次更新、32可变参数、134冻结参数。BP加搜索17.048734187秒、Direct加搜索18.219592977秒、Plain BP 2.783270812秒，均含轮次记录。搜索臂各有6144次额外候选forward，Plain BP没有。单次结果不提供重复方差或最优BP成本下界。

中图：相对共同初始模型的fit和已曝光development平均CE变化。BP两臂最终参数相同；Direct两个端点CE均略升。development不是独立确认集。

右图：同一192候选×32样本。原线性界中位数2.1782×10^10，改进界7.0331×10^5，状态截断界2，实际保存feature误差0.007428。仍有0/192批次满足该充分CE下降条件。这是旧数据binary64诊断，没有原生舍入区间；后续新观测与精确分析另行交付。

## 重绘

在仓库根目录调用本目录 `render_upper32_results_v2.py`，参数如下。脚本核对原SHA后绘图。

| 参数 | 输入 |
| --- | --- |
| `--comparison` | `experiments/trace_useful_learning_v2/hcsn_upper32_comparison_d636_20261221/package` |
| `--residual` | `experiments/trace_useful_learning_v2/hcsn_upper32_residual_propagation_20261221/package/execution-v1/REPORT.json` |
| `--improved` | `experiments/trace_useful_learning_v2/hcsn_upper32_improved_propagation_20261221/package/execution-v1/REPORT.json` |
| `--out` | 尚不存在的新输出目录 |

`FIGURE_INPUTS.json`保留实际本地读取路径，重绘可更换路径但须保持输入字节身份。
