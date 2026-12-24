# 连续流式编码和直接可用的活动分类器

[PyTorch 模块](roll_stream.py) · [重发方程与路径反演](ROLL.md) · [主干和读出权重](roll_spatial_roll_1_log.json) · [输入顺序和标准化](roll_transform.json) · [检查程序](check_roll_stream.py) · [重放数据](roll_stream.json)

只需本目录的 `roll_stream.py`、`roll_cell.py`、`roll_native.py`、`killed.py`、`strip.py` 和上面两份模型 JSON。推荐 Python 3.12、NumPy、SciPy 和 PyTorch。可选加速还需要 `roll_native.cpp` 和 C++17 编译器。在当前目录运行即可。

```python
import torch
from roll_stream import RollingNetwork, activity_model

net = RollingNetwork(13, 24, 3, 10)
sample = torch.randn(4, 147, 13, requires_grad=True)
early, carry = net.encode(sample[:, :17])
late, carry = net.encode(sample[:, 17:], carry)
loss = late.square().mean() + early.square().mean()
loss.backward()

classifier = activity_model(compiled=False)
raw = torch.randn(2, 256, 6)
with torch.no_grad():
    first, state = classifier.stream(raw[:, :97])
    next_scores, state = classifier.stream(raw[:, 97:], state)
    assert first.shape == (2, 0, 6)
    assert next_scores.shape == (2, 2, 6) and state is None
```

示例的随机输入只验证形状。实际活动分类器接收 UCI HAR 处理过的三轴总加速度与三轴身体角速度，顺序与类别见输入 JSON。用 `compiled=True` 启用 CPU FP32 原生核。参考路径可以调用 `.double()`，以及随模块移动张量设备。每次更新参数、调换样本顺序、开始新序列时应重置或相应重排携带状态。训练中保留状态的计算图会随长度增长。推理用 `torch.no_grad()`。

## 两种连续性

**保持时间分辨率。** `encode` 一帧一个输出，任意长度和分块，窗口边界处不主动复位。每层只把归一化边界送给下一层。每个样本每层每个单元保留边界和两个队列质量。

**固定窗口判别。** `forward` 接收恰好一个窗口，`stream` 接收任意数量帧，每满一个窗口发出分类分数并重置。训练时窗口独立。输入已经按重叠窗口分片的场景，必须照原窗口顺序逐窗重送重叠样本。单条连续输入默认按不重叠窗口分类。没有把重叠片段自动补回的功能。

同一分段内，已有 $n$ 个值及均值 $m$、离差平方和 $D$。新块有 $k$ 个值、均值 $q$、总体方差 $s^2$，用

$$
m^+=m+\frac{k(q-m)}{n+k},\qquad
D^+=D+ks^2+\frac{nk}{n+k}(q-m)^2.
$$

每段结束将均值与 $\tfrac12\log(D/n+10^{-6})$ 乘本段读出权重，累计到六个分数。半段状态由两层共 96 个动力学标量、32 个池化标量、6 个分类标量和两个整数计数构成。每样本 134 个 FP32 值占 536 字节，另有计数、模型、框架和当前数据块工作内存。层状态本身不存历史。

## 验证

全部 2,947 窗依次运行整窗原生、不规则分块、单帧、跨窗口连续输入和 PyTorch 整窗参考。每个路径均答对 2,614 窗，逐例与写入时的决定完全相同。相对整窗原生，最大分数差 $1.94\times10^{-5}$。三层短窗测试还比较分块与整窗的输入和所有权重梯度。FP64 最大绝对差 $8.44\times10^{-14}$，原生 FP32 为 $3.58\times10^{-4}$，来自分段矩的浮点归并以及对数对小方差的放大。底层单元自身的分块对照见[数值检验](roll_numeric.json)。改变时间采样、传感器位置或预处理后应单独评估。
