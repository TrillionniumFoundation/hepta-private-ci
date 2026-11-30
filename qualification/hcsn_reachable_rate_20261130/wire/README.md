# 层间边界能压到多少比特

对既有三个两层 HCSN 语音模型，分别截取第一层输出的六个连续边界。每一帧按指定方式编码成真正的定长比特串，第二层只接收解码器的输出。一条语音包括八帧。所有方法都沿用同一个时钟。分类头读取第二层的八帧边界，并在各自的压缩表示上使用相同的 1,152 次训练曝光重拟合。原先已经训练完成的骨干成本是各组的共同前置成本。

| 每帧比特 | 全部六路均匀量化 | 绝对误差最大的两路 | 固定循环两路 |
|---|---:|---:|---:|
| 12 | 82.79% | 78.26% | 77.59% |
| 24 | 84.33% | 78.41% | 77.61% |
| 48 | 84.35% | 78.36% | 77.61% |

无压缩均值为 84.36%。24 比特的全部六路使用每路 4 比特。自适应两路以 4 比特编码六选二的位置，余下的 20 比特发送两个数值。逐步提高单个数值的精度，难以弥补四路等待更新的损失。原始未压缩标记按 FP32 传输需每帧 192 比特，此处的 8 倍是有效载荷的比率。链路协议、设备时钟和功耗需要单独测量。三种子复用同一 22 名说话人、2,200 个发音的官方测试集。三条全精度的原神经头和既有边界岭读出，相对原档案各自逐条预测都一致，最大 logit 误差 8.41e-7。

[七臂原始父模型版本](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46325447697) · [既有边界读出及逐项基准](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46327460874) · [UCI 原始语料](https://archive.ics.uci.edu/dataset/195/spoken+arabic+digit)

## 复算

将第一份运行中的三个 hcsn-uci-speech-* 工件各解压到 parents/ 下的同名目录，将第二份运行中的 hcsn-uci-stream-* 各解压到 streams/ 下的同名目录。安装 NumPy 和 SciPy。下载官方 Spoken Arabic Digit ZIP，原样保留字节。脚本校验全部原模型、训练索引、语料和协议指纹。

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python study.py --parents parents --streams streams --corpus spoken_arabic_digit.zip --out replay
```

output/ 中保存各父模型、各干预和三个分类头的逐样本输出类别及聚合结果。墙钟项用于标识本次运行，计算精度为 CPU FP64。基线网络的耦合风险端口为原货币信用损失。此实验只更改层间边界传输，不比较 put 和债损本身；低精度/稀疏索引的反传也未纳入本协议。
