# 从两组视听特征到可改写的连续边界

[PyTorch 模块](av_boundary.py) · [归一化](roll_view_stats.json) · [直接写入的权重](roll_field.json) · [测试](check_av_boundary.py) · [4,096 帧记录](av_boundary.json)

模型使用 1,152 个可学习的配对权重，六个位置各有八个重发单元。地址由两组输入共同确定，内容由来源侧另行携带。保持器只收连续驱动。记每个分量最后的输出为 $m$，对应自由边界比为 $\exp(.09m)$，对数安全裕量为 $.2-.09m$。$J$ 是该帧新首达质量，可另行读出。在推理时保留 `state` 可以继续处理输入块。附带实现为统一接口保留了未开启反馈的慢状态。

## 调用示例

在本目录设好上一级模块路径，如[复算说明](REPRODUCE.md)。下例演示接口和梯度。随机特征没有配对语义。真实样本用 [media.py](media.py) 中 `decode` 的第一个与第三个返回值，分别把每组六个声音和六个运动特征堆叠。留出的实际代码传送例子见 `check_av_boundary.py --data`。推理只需 NumPy、SciPy、PyTorch 与本仓依赖的 Python 模块和两个 JSON，已有特征时不调用解码器、HIA 或 C++ 编译器。

```python
import torch
from av_boundary import AVBoundaryMemory

torch.manual_seed(211)
net = AVBoundaryMemory()
audio = torch.randn(2, 6, 8, 36, dtype=torch.float64)
video = torch.randn(2, 6, 8, 32, dtype=torch.float64)
old = torch.randint(0, 2, (2, 6, 8)).double() * 2 - 1
new = -old
noise = torch.zeros(2, 8 + 64, 6, 8, dtype=torch.float64)
with torch.no_grad():
    m, state, hits = net(audio, video, old, new, noise, direction="V_to_A", power=64)
    scale = (.09 * m).exp()
    hold = torch.zeros(2, 16, 6, 8, dtype=m.dtype)
    more, state, more_hits = net.advance(hold, state)
assert more.shape == (2, 16, 6, 8)

# An identity assignment is the example training target.
p = net.route(audio, video, direction="V_to_A", power=1)
loss = -p.diagonal(dim1=-2, dim2=-1).log().mean()
loss.backward()
assert torch.isfinite(net.weight.grad).all()
```

- `prepare` 用保存的拟合集统计把解码后的特征变成上述输入，含与原模型一致的截断和单精度特征转换。已经标准化时直接调用网络。准备阶段的硬截断与浮点转换在训练接口之外。
- `V_to_A` 代表输入视频位置上的字节写入声音位置，`A_to_V` 反向。两种模式的输入次序始终是声音在前。`forward` 固定前四帧写入、接下来四帧改写，随后只加噪声。`power=1` 适合位目标，`power=64` 适合互异的候选字节。业务使用时还要决定哪些输入组成候选集、何时执行覆盖。
- `advance` 的第一项为各帧连续消息，第三项为新首达量。当前低层状态形状为 `[4, batch, 48]`。`chunk` 限制单块临时输出大小。训练期不切断梯度时仍保存各块的计算图。
- 实数模型对标准化输入、矩阵和连续值均可反传。枚举 720 个配对的权重全程连续，普通使用时无阈值比较。长延迟训练可按[目标位实验](ROLL_BITS.md)监督写入位置，避免让优化器仅依赖饱和末态。

## 覆盖

在两种幂次下，将整张矩阵、两侧特征与两次写入值分别按随机方向扰动，对同一个末态标量损失做联合差分检查。另验两方向、四种幂次、候选独立重排、分块和尺度。真实外测中，Torch 与 NumPy 的配对分数最大差 $1.07\times10^{-14}$。4,096 帧后，两个方向、两种幂次共 28,992 个符号，FP32、FP64 和原分量参考全部相同。真实输入的最终准确率见[矩阵实验](ROLL_FISHER.md)。

同一小组合成样本取符号码，用固定种子生成各时长的扰动。幂次 1，0、8、64 和 512 帧后对配对权重的最大绝对梯度分别为 1.652、.00486、$1.83\times10^{-21}$、$1.48\times10^{-156}$。这些是示例，不能当作一致上界。独立验证见[保持区的收缩与不稳定静息点](ROLL_PHASE.md)。

## 让两侧的键也经过连续边界

[双极性子类](av_bipolar.py) 复用本页接口。两侧每个输入通道发出两份相反驱动，经各自的 Call、Put 和首达队列，再由两条连续边界之差重建补偿键。没有从原始特征直通评分头的分支。换用这个类即可运行相同示例。键的逐块接口用 `encode_key(x, state)`，其中 `x` 形状为批次、时间、通道，`state` 默认为空。四个时钟步骤的两轮写入和保持仍沿用上面的强反馈单元。

```python
from av_bipolar import AVBipolarMemory
model = AVBipolarMemory()
```

[写入器](write_bipolar.py) 仅从 168 个对齐训练组求解矩阵，正则与尺度由 24 个验证组确定。训练误差方程相对残差为 $9.41\times10^{-16}$，加载[矩阵](roll_bipolar.json)后外测分数与最初选择计算最大差为 $2.85\times10^{-14}$ 以内。复现所需的通道统计与原版相同。两种权重对应不同特征，不能跨类替换。

[部署核对](check_av_bipolar.py) 还覆盖 19 帧异长分块的前向与反向、反号、非法队列和新旧值的联合梯度。[二次写入后 4,096 帧](av_bipolar.json)，原边际两个方向分别正确 460 和 451 个字节，64 次幂分别为 527 和 537 个。两种精度共比较 28,992 个符号，无差异。对随机小输入做的有限差分通过。在另一组饱和写入上，延迟从 0、8、64 增至 512 帧，最大的评分矩阵梯度绝对值依次约为 5.83、.00104、$6.96\times10^{-22}$、$9.64\times10^{-157}$。训练能否利用这个通道取决于损失位置。
