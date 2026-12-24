# 可直接使用的 SHD 流式分类器

[输入和来源](SHD.md) · [进度时钟](CLOCKS.md) · [五折选型](SPEECH_WRITE.md) · [加载器](listener.py) · [三组模型检查](check_listener.py)

提供五个预先规定种子中第一个种子 11 的三套参数。均由公开的 [SHD](https://zenkelab.org/resources/spiking-heidelberg-datasets-shd/) 训练集拟合，原始数据作者 Cramer、Stradmann、Schemmel 和 Zenke，原数据许可 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。转换包括合并相邻通道、拟合进度时钟、标准化和学习参数。只发布数值权重和汇总信息，不含录音、原事件、逐条测试输入或优化器。

| 配置 | 载入材料 | 正确数 / 2,264 | 说明 |
|---|---|---:|---|
| `bp` | [网络](listen_bp.json) | 1,930 | 学习投影、合约和线性读出 12 轮 |
| `ridge` | [原写入](listen_ridge.json) | 1,833 | 监督投影和 .005 岭头 |
| `lda` | 同一原写入和[新判别头](listen_lda.json) | 1,900 | 仅替换读出的权重和截距，正则 .0005 |

三者共用[时钟和尺度](listen_front.json)。时钟 3,500 个 FP64 系数，通道均值及标准差 140 个 FP32 数。每套网络 6,260 个 FP32 数，完整加载后有 53,600 字节的模型、时钟和尺度有效载荷。另需共享解析场表、固定校正与运行状态，不能按这 53,600 字节估计总内存。数组采用固定形状和小端 Base64，检查每个张量的 SHA-256 和有限性。归档文件另由检查程序固定摘要。

## 不依赖训练数据的调用

从本目录启动，按[数值环境](REPRODUCE.md)设置 `PYTHONPATH`。只做推理无需 C++、训练程序、HIA 汇编器或生成文件。以下输入是合成的静默示例。真实数据每包有 70 个非负整数，原 SHD 通道 0 到 699 以 `unit // 10` 分组，时间按 `floor(100 * seconds)` 分包。即使无事件也必须推进时钟。一个录音窗口占 1.4 秒。这里的输入是听觉模型事件，原始 PCM 不能直接传入。

```python
import numpy as np
import torch
from listener import Listener

torch.set_num_threads(1)
packets = np.zeros((140, 70), dtype=np.uint16)
model = Listener("lda")
session = model.start()
for packet in packets:
    scores = session.push(packet)
prediction = int(scores.argmax())
torch.testing.assert_close(model(packets), scores[0])
```

每条录音都要新建状态。可以交错推进多条录音，共享参数。最后一个包之前返回 `None`。最后返回 1×20 的分数，类别索引沿用发布方标签。不同读出分数的尺度不相同。重新加载 `Listener("ridge")` 可回到原写入。[同正则 .005 的另一种编辑](SCORE_SPACE.md)从已有分数统计生成，见[回放及 HIA](HIA_SCORES.md)。

## 为什么默认高精度回放

[融合与普通批处理](listen_order.json)对相同输入检查了三套权重。FP32 的加法、插值和非线性运算次序改变后，判别头有一条分类不同。该条在融合实现的第一、二类相差 .002036，普通批处理中胜方改变，间隔 .000712。普通 FP32 逐包版本和普通同精度批处理在三套上均无分类分歧，判别头答对 1,899 条。若参照分数首二名间隔大于两倍最大分数误差，就能排除这一行翻转。小于该阈值的行仍需实测。

`Listener` 默认重新生成双精度表并以双精度执行，模型权重源文件不变。三套模型逐包重播和原融合预测共 6,792 次判断相同。与双精度批处理的最大分数差 $5.82\times10^{-11}$ 以内。单条逐包顺序循环测得各模型全部录音约 13 至 14 个 CPU 秒，不含初始化及事件转换。`wide=False` 可指定 FP32。结果支持这三个存档和该组输入，无法推出其他设备上所有接近打平的样本都保持类别。

[双精度逐包记录](listen_wide.json)中的原岭头换成 .0005 判别头后，215 条预测变化，114 条改对、47 条改错，另 54 条换成了别的错误类别。判别头切换至 BP 时有 359 条预测改变，164 条改对、134 条改错。保留总准确率不能替代对旧样本的逐条副作用分析。[普通精度记录](listen_live.json)同时保留。

## 重新生成并回放

完成[语音输入](CLOCKS.md)之后可重训和导出。只运行 `check_listener.py` 无需原数据。只重播需要原始官方测试 ZIP、h5py 和仓内权重。下列导出目录应当为空。

```bash
python check_listener.py
python export_listener.py "$out/shd" "$out/packets"
for tag in front bp ridge lda; do
  cmp "listen_$tag.json" "$out/packets/listen_$tag.json"
done
python play_listener.py "$out/shd" --wide > "$out/listen_wide.json"
python play_listener.py "$out/shd" > "$out/listen_live.json"
python listener_precision.py "$out/shd" > "$out/listen_order.json"
```

[导出](export_listener.py)先用训练集拟合，随后对照固定预测指纹。[逐包](play_listener.py)和[精度次序比较](listener_precision.py)均可传入 `--packets "$out/packets"`。最后一项需要已生成的融合程序。FP32 和线性代数版本改变时，请分别核验摘要及分数差。
