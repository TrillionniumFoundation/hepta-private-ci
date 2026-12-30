# 正式三档的直接权重包

[三份数据](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2b1f05826fd8c0a021207395bebfafc9646bc880)来自[实测分时模型](JOINT_SPLIT_ZH.md)的 child.npz 与四份 page_*.npz。每项为 F32 数值数组，含完整覆盖的零行，按 zlib 7 级压缩和 Base64 存放，带未压缩长度和摘要。**每个包必须与正式编译器产生的原尺寸基座一起使用**。大部分原权重并未改动。三份包不是独立的稠密大模型，也没有声称小包拥有与参数量相等的知识量。

|替换权重|包字节|实际改变的主干标量|单次独立重放耗时|
|---|---:|---:|---:|
|[0.1B](weights/stem_patch_01.json)|321898|9296335|[6.33 秒](results/patch_load_01.json)|
|[0.5B](weights/stem_patch_05.json)|436327|23082447|[26.41 秒](results/patch_load_05.json)|
|[1B](weights/stem_patch_1.json)|498830|34154055|[47.29 秒](results/patch_load_1.json)|

## 能恢复什么

[加载器](joint_checkpoint.py)先核对包的固定摘要、正式编译器、基座清单、内存参数，并在读取语料之前填完子代。主干按逐名参数的行前缀直接覆盖。四套读出使用独立只读权重页，每页输出 4 个分数，同一隐藏量做五次线性读出。第一套为手写单轮廓加全声学，第二套为手写多姿态加纯频谱，后两套分别包含 FSDD 一位反馈产生的第一与第四代编辑。不能把反馈版归入纯手写结果。

各尺寸均在新的进程加载，不重算体内驱动权重或读出页。每个模型的 4 套读出 × 120 份草稿 × 2 个字段的类别数组，与写入阶段字节摘要相同。切换读出前后全模型参数摘要相同。恢复母体、检查停用、重新写入并核对全部子代参数、复验 40 条隐藏向量、再恢复母体均成功。耗时含校验、装配、原始输入前端、推理和恢复，各次负载不尽相同。停用只是当前进程的状态约束，没有跨进程撤销权。不能把已读出的个人输出自动收回。

## 使用

取 [B01 固定源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b) 为 SRC。用 CPU PyTorch 2.9.1 和 NumPy 生成同一尺寸的正式基座，目录须新建。各尺寸在自己的目录重新生成。例如在 SRC 下执行
```sh
python3 -B -c 'from tools.hcsn.direct_stem_20261227.program import build; import sys; build("0.1B",sys.argv[1])' "$OUT/0.1B"
```
在本研究目录从权重包直接载入，无需任何样本
```python
from pathlib import Path
from joint_checkpoint import Stem
s = Stem(Path("SRC"), Path("OUT/0.1B"), "0.1B")
s.switch(True)
# z has shape (batch, 184). Use the published image and waveform front ends.
# scores = s.classify(s.hidden(z), "first")
s.switch(False)
```
替换路径为实际目录。要复验上述 120 份草稿，按[输入说明](JOINT_STEM_ZH.md)准备 DATA，执行 `python3 -I -B joint_checkpoint.py "$SRC" "$OUT" 0.1B "$DATA"`。git 提交中的正式包可直接使用。实验时另给了同字节文件的第五个路径参数。运行器要求的第一批次为 40。时间步数、维数和页面顺序与分时模型绑定。不得把原七个头当作已隔离的独立器官。
