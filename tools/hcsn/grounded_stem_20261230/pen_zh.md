# 手填权重识别真人八点笔迹

**十分类正确 2,763/3,498，准确率 78.988%。同一手绘库上的动态时间规整法正确 2,811 条，领先 48 条。** 已能从真人输入直接读出类别。这轮没有证据支持双状态与 θ 组合优于强手写基线。

## 数据边界

来源为 E. Alpaydin 和 F. Alimoglu（1996）的 [UCI Pen-Based Recognition of Handwritten Digits](https://archive.ics.uci.edu/dataset/81/pen+based+recognition+of+handwritten+digits)，[DOI 10.24432/C5MG6K](https://doi.org/10.24432/C5MG6K)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。官方独立测试集来自训练作者以外的 14 位书写者。原始笔迹已按弧长等距采样并归一化。只有八个有序二维点，没有物理时间、压力、提笔标志或作者编号。本实验再次逐轴归一化，不使用跨样本统计量。只保存代码、协议、摘要和汇总指标。

本轮分析者先查资料、输入格式和既有研究，再手画数字并冻结 [清单](pen_frozen.sha256)，SHA256 为 `3e4024d7eab3c6e6ae79c7f5860686276f85c5ca9d6e4f524add204cbf3df97b`。之后才下载官方 pendigits.tes。冻结评估器只把坐标传给模型，所有分支完成预测并计算预测摘要后才解析标签。未见过测试样本是本次编写时的限制，不能追溯语言模型预训练资料，也不意味着仓库历史未见。未读训练样本、未载入任何分类权重或优化器，CPU 执行。

[历史 HCSNPD01](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d055b89b582a6d303f315ab3dfe557a8c530f313/codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1.md) 已读过全部测试行，保存的 PEN8RAW1 输入摘要与本次相同。旧模型是另外的 24 单元首达时间和重置模型，本轮只兼容其输入包。[历史固定上壁实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d055b89b582a6d303f315ab3dfe557a8c530f313/tools/hcsn/fixed_upper_pilot_20261222/README.md) 用 128 条拟合、256 条开发，五种子平均联合训练 54.6875%、固定储层 60.6250%，样本、输入处理和训练预算均不同。[UCI 数据说明](https://archive.ics.uci.edu/ml/machine-learning-databases/pendigits/pendigits.names) 的欧氏 3 近邻报告 97.80%，它使用训练样本作为检索库。这些是既有记录，均未计作本次复测。

## 直接赋权和真实执行路径

[pen_shapes.py](pen_shapes.py) 写入 68 条折线。每类 6 至 8 种常见笔顺和形态，每条用三种宽度和三种倾斜绘制，按弧长生成 612 个八点原型。坐标逐轴归一化到正负 1，常数轴取零。方向为相邻位移除以位移平方和加 0.09 的平方根，首点方向取零。

[pen_cell.py](pen_cell.py) 让位置和方向分别投到六个等角方向，驱动为投影乘 1.15 加 0.3。用两组时钟预激活 1.4 和 −0.4 各运行 12 个双状态单元，直接调用本目录 scale_replay.flow。另用 θ 模块 from_tolerance(0.01, rho=1.1) 的 27 个正谱模式，按 0.6 单位模型时间低通位置和方向。卷积计算经逐步状态递推验证。每条轨迹重置状态。

每类分别取位置、方向、双状态边界序列、θ 输出与该类原型的最小均方距离。四个最优原型可不同。按 1800、1300、56000、3100 缩放并就近舍入至整数，恰好一半时取偶数。HIA Core v9 在 10 行 4 列上应用权重 (−4, −2, −4, −2)，取唯一最大值。3,498 次真实 VM 调用共 38,478 个输出整数与独立计算一致。该核对验证了末端点积和选择。轨迹计算、最近原型搜索及对照分支使用 NumPy。

## 结果

分母固定为 3,498，并列拒答计错。下表最后两列只计一方正确的样本数。宏召回对十个数字等权。

| 方案 | 正确 | 准确率 % | 宏召回 % | 拒答 | 仅主方法对 | 仅此方法对 |
|---|---:|---:|---:|---:|---:|---:|
| 冻结主方法 | 2763 | 78.988 | 78.948 | 0 | 0 | 0 |
| 每类一个原型 | 1739 | 49.714 | 49.863 | 1 | 1191 | 167 |
| 全库欧氏 | 2762 | 78.959 | 78.888 | 3 | 70 | 69 |
| 带宽 1 动态时间规整 | 2811 | 80.360 | 80.250 | 6 | 171 | 219 |
| 位置方向共用最近原型 | 2762 | 78.959 | 78.888 | 0 | 52 | 51 |
| 位置方向各自取优 | 2749 | 78.588 | 78.508 | 2 | 57 | 43 |
| 仅双状态 | 2748 | 78.559 | 78.647 | 15 | 105 | 90 |
| 仅 θ | 2754 | 78.731 | 78.684 | 18 | 47 | 38 |
| 移除双状态 | 2750 | 78.616 | 78.542 | 2 | 50 | 37 |
| 移除 θ | 2770 | 79.188 | 79.151 | 1 | 4 | 11 |
| 双状态逐步清空 | 2758 | 78.845 | 78.778 | 2 | 41 | 36 |
| 同钟 24 通道线性平滑 | 2760 | 78.902 | 78.824 | 0 | 34 | 31 |

扩展手绘库使欧氏方法从 1,739 条增至 2,762 条。主方法只比全库欧氏多对一条，比线性平滑多对三条，去掉 θ 反而多对七条。数字 0 的召回为 360/363，数字 9 仅 174/336。主要错误包括 4 判成 9 共 111 次，7 判成 2 共 95 次，9 判成 5 共 85 次，5 判成 3 共 84 次。全部混淆矩阵和预测摘要保留于 [pen_results.json](pen_results.json)。独立作者只有 14 位且无逐行作者号，不给出基于 3,498 个独立样本的显著性推断。此证据限于分割、规范化后的十类轨迹，不能外推到照片、连续文本或开放类别。

## 复现

使用 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0。按 [interfaces.md](interfaces.md) 准备固定的 Hepta 源，vm 指向该检出根目录。在仓库根目录执行。清单中的 theta_memory/memory.py 是逻辑名，评估器核对实际导入的 tools/hcsn/theta_memory_20261229/memory.py 和 26 份 HIA 文件。

~~~bash
dir=tools/hcsn/grounded_stem_20261230
export PYTHONPATH="$PWD:$PWD/$dir:$vm" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B -m unittest -v test_pen_cell
tmp=$(mktemp -d)
curl -fsSL https://archive.ics.uci.edu/ml/machine-learning-databases/pendigits/pendigits.tes -o "$tmp/pendigits.tes"
python3 -B "$dir/pen_eval.py" "$tmp/pendigits.tes" > "$tmp/result.json"
cmp "$tmp/result.json" "$dir/pen_results.json"
~~~
