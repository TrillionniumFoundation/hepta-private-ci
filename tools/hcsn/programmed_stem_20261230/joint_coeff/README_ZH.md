# 第 34 层读回可展开的光学参数

将 joint_external 的 33 条手写中心线、198 行几何键生成参数和 90 个有符号 Q24 拓扑偏置直接编码成 **5960 位**。实际 visual34.u8 回读后，独立重建出相同的 198×384 递归键、198×128 像素键、198 行类址和 9×10 偏置。四项小端 int32 摘要见 PHYSICAL.json。所有 2000 行的四个分支首选、最高分、领先幅度和门判序列逐位复现。开发 411 正确、33 错收、56 拒绝，留出 1205 正确、130 错收、165 拒绝。这里复用旧划分，4 张图跨组精确重复。新数据泛化和开放集安全性须另验。

## 位段与约定

按第 34 层给定的 2560×28 数组行优先扁平，起点 50336，终点 56296 不含，原有 21344 位空位余 15384 位。解包时每字节最低位在前。压紧后 745 字节，SHA-256 为 f201e392678d865cbb4a3fadd215cbf8930bb3206f778c98c7375736a92193a2。读出时一位一个 uint8，共 5960 字节，摘要 d060c9b7f708afe55bfd7e9349bb97bb08c1e1ea7a5e1047c2c77a096d49bbb9。版本指纹为外部常数，任何位发生改变都要求重新核准。该检查只为回放归属，不提供身份或授权保证。

|压紧字节范围，右端不含|用途|
|---|---|
|0 至 4|JC01 版本标志|
|4 至 16|网格、归一图尺寸、采样框、孔洞最小像素等 12 项|
|16 至 90|37 个小端 int16 千分数，含阈值、2 种半笔宽、3 种倾斜、10 个宽度、方向与位置判据|
|90 至 475|按数字 0 至 9 排列。每组一字节形式数，每个形式一字节词元数，后跟十进制横纵坐标合成的 0 至 99，100 表示抬笔|
|475 至 745|9 个属性各向 10 个类别加偏置，逐项小端有符号 24 位，数值单位 2 的负 24 次幂|

这些参数按形状展开，不引用测试样本、行号或历史键表。宿主仍承担字节解释、笔段距离、坐标剪裁、双线性缩放、成对行列驱动、stem 与 theta 的 F64 动力学、Q24 量化、孔洞和方向特征的定义、点积打分、归类与拒答。F32 权重文件由上游完成投影，本目录只核其 SHA-256，读取实际投影位流。原 51 个旧光学键没有装入本段。原实验证实它们在这批并表结果中未改变最高分与领先幅度，故仅凭新增几何行能重现原判定。这不保证其他输入也一样。紧凑参数不包含执行程序、膨胀后的运行时缓存或主干模型。

## 接口与复验

实际读取只需 codec.py、optics.py、项目的 stem.py 与 hia_theta.py、NumPy 和 Pillow。encode() 从 PAYLOAD.json 提取待投影的一维 uint8 位流。open_reader(bits) 严格校验 5960 位。若已拿到整层投影，用 open_layer 直接切段。输入为 16 行 15 列 uint8，取值 0 至 6。read 返回数字或 -1，predict 批量返回分数，decision 过门。示例在本目录执行。

```python
import numpy as np
from codec import open_layer
layer = np.fromfile('../../work/binding/visual34.u8', dtype='u1').reshape(2560,28)
head = open_layer(layer)
print(head.digest())
print(head.read(np.zeros((16,15), 'u1')))  # 空图拒绝
```

评测沿用 [UCI Multiple Features](https://doi.org/10.24432/C5HC70)，R. Duin (1998)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。仅重排、归一化和打分。准备 joint_external 所述官方压缩包、环境、原 1B 镜像及 work/binding 下对应两份文件，保持项目结构。实际回读 physical.py 可单独运行，无需原 1B 镜像或字体。命令在本目录执行。

```sh
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
sha256sum -c SOURCES.sha256
python3 -B author.py
python3 -B replay.py
python3 -B physical.py
```

1. author.py 由明写几何常数和 Q24 加分表生成 PAYLOAD.json。replay.py 在零填本地测试层复验写读，先锁定全体预测摘要，才引入作者生成器及旧实验回放作独立比对，结果为 SHELL.json。5960 个单比特翻转与 5 类异常流均拒绝。把解码后的类别行地址循环错配一位，留出降为 198 正确、845 错收、457 拒绝，恢复地址后摘要一致。
2. physical.py 两次新进程回读实际层均得到 PHYSICAL.json。进程内 Python 文件审计限制本次项目读取，未允许旧键、旧模型、PAYLOAD.json、作者生成器进入。构造读头后才开放验证数据，两组预测完成后才读取 SHELL.json 作比对。这是依赖诊断，不能代替系统级隔离。配对语音、确认凭证和外部执行均不在本层参数内。
