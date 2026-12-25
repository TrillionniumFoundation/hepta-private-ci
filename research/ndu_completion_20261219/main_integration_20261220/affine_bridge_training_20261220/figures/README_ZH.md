# 单次 affine 训练结果图

本目录把已冻结的真实训练与评分结果整理为三面板科研图。绘图只读取 `SUMMARY.json`、`TRAINING.json` 和 `UPDATES.jsonl` 三个既有原件；脚本在读取前后核对其固定字节数与 SHA256。此次绘图的训练、生成、评分、真实参考标签读取、模型 checkpoint 读取和云调用数均为 0。它是结果展示，不增加独立科学实验或统计重复。

![affine_results.png](affine_results.png)

## 三个面板

- **A：训练期望 affine return。** `UPDATES.jsonl` 的第 1–100 条是各次更新之前的值，因此对应已经完成 0–99 次参数更新。曲线完整保留这 100 条数值，不平滑；`TRAINING.json` 的最终值另标为第 100 步菱形。初值为 0.7731956678497742，终值为 0.9169432274773569。纵轴固定为 0–1，包含全部观测值；这不主张 affine return 在其他参数下不可能为负。
- **B：完整条件分布的期望缺字正确率。** 四个模型均使用历史 `sealed_test` 的同一 32 个 context，按 context 等权。数值来自已通过原 sparse DP 与独立 dense DP 对照的 float64 评分；图中不把这些数值称为区间证明。
- **C：真实生成输出的缺字正确率。** 每臂保留 bridge 的 96 条抽样输出（3 seeds × 32 contexts）和 MAP 的 32 条确定性输出。实色表示 bridge，斜线表示 MAP。三个 seeds 来自同一个 checkpoint，不是三次训练。

B、C 的数值横轴均固定为完整 0–1 范围。四臂顺序固定为 initial、NLL、entropic、affine，不按结果重新排序。条形末端使用保留的 binary64 数值的完整 Python 表示，没有为显示而四舍五入。精确有理数抽样均值及 101 条训练值保留在 `FIGURE_DATA.json`。

## 图中数值

下表全部来自既有 frozen summary。`sealed_test` 已被评分和其他研究复用，因此是开发数据上的回顾性比较。

| 分支 | 完整分布期望正确率 | Bridge，96 draws | MAP，32 outputs |
| --- | ---: | ---: | ---: |
| Initial，历史冻结 | 0.4355630417382736 | 0.4347770421299833 | 0.4696185197563874 |
| NLL，历史冻结 | 0.44850822715130884 | 0.44094567435560084 | 0.47025931584755115 |
| Entropic，历史冻结 | 0.4594309650663552 | 0.46794452313753787 | 0.4648649706094559 |
| Affine，本次新增训练 | 0.4607018348123215 | 0.4546339621707269 | 0.46452835869196163 |

预定主指标是同一开发切分的完整条件分布期望 affine return。新 affine 为 0.3914879676248215，NLL 为 0.37929435996380884，差为 0.012193607661012684。相同 context 上费用相同，因此其平均正确率差与平均 affine return 差相同。

实际 bridge 抽样结果同时保留：affine 的 0.4546339621707269 低于 entropic 的 0.46794452313753787。MAP 中 affine 也略低于 entropic 和 NLL。没有根据这些次指标选择 checkpoint、调整主指标或省略对照。

## 文件与身份

- `plot_results.py`：可复现绘图脚本，仅有三个已固定数据输入。
- `affine_results.png`：160 DPI，3072 × 1152 像素。
- `affine_results.svg`：矢量图，固定 SVG hash salt、移除不稳定日期元数据，字体转为路径。
- `FIGURE_DATA.json`：图中全部数值、精确抽样分数、选取规则和数据身份。
- `PLOT_METADATA.json`：实际绘图源身份、三个输入身份、图和数据输出身份、环境版本、实际绘图耗时和执行范围。
- `MANIFEST.json`：本目录公开文件的字节数和 SHA256。

三个冻结输入：

| 原件相对执行目录的路径 | 字节数 | SHA256 |
| --- | ---: | --- |
| `scores_once/SUMMARY.json` | 326182 | `961c53e1b746520bfdad03d7a2f2de324639e31ff9fd99bc10ce84e8f3c2a8e8` |
| `run_once/TRAINING.json` | 1926 | `838c2f4c5bdbec72308544599eea53f408f25a4a3d54e0392c5d4f948647fdc2` |
| `run_once/UPDATES.jsonl` | 44314 | `35237c4873c1653fb4357d1ad92665379e48f460784803948b173d060768d68b` |

## 复现

从 `affine_bridge_training_20261220/` 执行：

```bash
python3 -B figures/plot_results.py \
  --execution-root execution_once \
  --out figures_reproduced
```

输出目录中的目标文件必须不存在，脚本不会覆盖已有图或回执。实际绘图环境为 Python 3.12.16、NumPy 2.3.5、Matplotlib 3.10.8，使用 Agg backend 和 DejaVu Sans。跨绘图软件或字体版本不保证图像字节相同；数据字节身份始终强制一致。

## 发布空白规范化

为满足仓库 whitespace gate，SVG 每行末尾的 ASCII 空格 / tab 已移除，文件以一个 LF 结束；`plot_results.py` 在 `savefig` 后采用相同规则。此次仅转换既有 SVG，未再次绘图；PNG 和全部科学数据保持原字节。

解析前后的 1928 个 SVG 元素、树结构、属性名及全部 text / tail 一致；只有 124 个 path 的 `d` 属性空白发生变化，其路径命令与数值 token 全部一致。`PLOT_METADATA.json` 分别保留原绘图源、原 SVG 身份与计时，以及当前复现源和发布规范化的身份、时间和 XML 等价核对；没有将新源码冒称为原绘图执行源码。

本图不使用误差条，不做总体显著性推断，不将开发数据表现表述为新前瞻验证，也不把单次有限文本模型训练扩大为 encoder、动态资源分配或四模态大模型的完成证据。
