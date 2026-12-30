# 已有 checkpoint 结果的固定汇总图

`build_checkpoint_diagnostics.py` 读取三份完整SHA固定的原结果，绘制标签/预测计数、实际Torch CPU缓存PRICE分数、经验选项能量分解和两个不同数值目标的预算代价。没有模型前向、拟合、新观察或统计再抽样。

从仓库根目录执行：

```bash
python3 research/wsp_checkpoint_bridge_20261229_c072/figures/build_checkpoint_diagnostics.py --root research/wsp_checkpoint_bridge_20261229_c072 --output /path/to/output
```

本轮图像为 `Hepta_WSP_Checkpoint_Diagnostics_20261229.png`，352,274 B，SHA-256为 `43d340df9b95a34b37cf97033133d54c2ad68f306da81f83425d197b3f9f45af`。原图独立交付至Library，Git保存可重画源码与输入/输出摘要。环境为Matplotlib3.10.8、NumPy2.3.5；在其他绘图库或字体环境中，图像字节可以不同，科学输入仍须通过原SHA门。

根已实际查看图像，修正初稿图例与脚注重叠。图B的CE轴采用局部刻度，使用点图显示原数值；所有六配置仍为1/32命中。图D两项属于不同固定数值目标，均不能解读为最小分类翻转代价。所有32行历史已暴露，图中没有样本外收益或泛化结论。
