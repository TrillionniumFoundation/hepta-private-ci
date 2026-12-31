# 六槽语音的普通算术对照

[事前方案](PLAN_ZH.md)中的开发组有 33 位说话者。对齐材料只用于拟合权重。推断器以每条录音自身提取的带符号 16 位 Q9 矩阵为唯一输入。输入为 24 个对数频带和 7 个附加量。每 10 ms 一拍，窗口宽 25 ms，整段估计通道中位数，不能作为流式延迟测试。共有 76 行不用于拟合。确切处置详见[前端清册](dev_manifest.json)，计分行不删减。

## 可复核的观测

- [拟合清点](inventory.json)中 3,224 条拥有完整词界和转录的录音总长 8,011.8 秒，共 1,598 种不同组合，开发集每次只用其中两组说话者的有效资料。另 22 条对齐超出末尾，47 条缺有效对齐或不是规范录制。其余 7 条包括 4 条缺失、2 条重复及 1 条长度超界。共 3,293 条可取波形，3,289 条具有可评分的六槽转录。这两个集合有交集。
- [独立半马尔可夫方法](SIX_DURATION_ZH.md)比较只用帧与帧加整词两路，均有词长和停顿分数。开发分组三折轮换，每条只预测一次。各折以说话者编号对 5 取余，三组各 1,100 条。所有缺失、拒答和真值无法解析均计为失败。没有反向传播和 GPU 训练。

|开发模型|余 2|余 3|余 4|六词全对|指定四词全对|字母|
|---|---:|---:|---:|---:|---:|---:|
|仅帧|402|382|423|1207|1519|1915|
|帧与整词|409|423|475|1307|1573|1937|

[逐槽及分条件汇总](duration_dev.json)中指定四词仅为命令、颜色、字母、数字的联合语义命中。尚未在设备消费。[合成压力](synthetic_duration.json)下整词项有时反而有害。此轮把帧与整词共同参与的版本作为正式候选普通对照之一。

## 重跑

在本目录运行。应先按[数据说明](../lombard/PLAN_ZH.md)准备 Lombard GRID 原始语料，保持私有输出目录。依赖上级 lombard 目录的 grid_sound.py 和 grid_catalog.py 及其导入模块。

~~~sh
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD/../lombard"
python3 six_data.py "$SOURCE" "$PRIVATE"
python3 -c 'from six_duration_dev import screen
from pathlib import Path
import sys,numpy as np
d=Path(sys.argv[1])
with np.load(d/"six_dev.npz",allow_pickle=False) as z:screen(dict(z),d)' "$PRIVATE"
cmp "$PRIVATE/duration_dev.json" duration_dev.json
~~~

原始观测、对应关系、逐项结果和身份不进入实验发布。开发集选择配置的结果不可视为独立留出证据。
