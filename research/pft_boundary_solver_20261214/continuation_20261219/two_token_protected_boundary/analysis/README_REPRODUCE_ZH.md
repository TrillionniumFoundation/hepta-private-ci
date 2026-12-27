# 只读实际结果复现

`collect_actual.py`接收固定SHA的九份旧/新JSON，核对结果链、全部16行NLL/top1及已报告漂移聚合、恢复回执和6/36/4610计数。不导入Torch，不读取NPZ，不构造新候选或执行线性求解。旧保护失败保留；旧JSON缺失的全词表漂移不写成0。

在完整仓库checkout中，从本候选目录运行：

```bash
python -B analysis/collect_actual.py --old-dir ../two_token_boundary/actual_v1 --protected-dir actual_v1 --out /tmp/protected_two_token_reproduction
python -B analysis/plot_protected_comparison.py --out /tmp/protected_two_token_reproduction
```

输出目录必须不存在，图像也按create-only生成。当前audit备份的原文件名亦被明确支持，每份仍须匹配同一SHA。绘图需要NumPy和Matplotlib，不会加载模型。PNG为220dpi，SVG为矢量；全部16行不删减，NLL面板的symlog轴明确标注。

作者解读位于 `../actual_v1/ACTUAL_RESULT_ZH.md`。分析和图表不修改原科学SOURCE_FREEZE。构造计时包含F64完整词表参考读出与Gram；各嵌套时间不能相加。首次实际执行同时记录physical v7进程，不能据此建立训练速度比。
