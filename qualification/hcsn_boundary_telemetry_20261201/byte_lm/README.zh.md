# 用 He–Xiong 自由边界单元从原始字节学习语言

在 Tiny Shakespeare 全文的固定连续留出段上，真实触界、复位并传输光滑相位的原双证券语言模型可以用 BP 训练。观察相同的 262,144 个训练字节目标时，它的测试 BPC 为 3.49771，硬脉冲 LIF 为 3.57480，因果 Transformer 为 3.41006。统一实际拟合时间为 45 秒时，三者分别为 3.13559、3.15248、2.88002。BPC 表示每个真实后继字节的平均负对数概率，以 2 为底，越低越好。

## 本次比较使用的模型和数据

连续状态模型按原生权益和原有限债的信用损失控制恢复与招募。对当前字节嵌入投影出的合法裕度查两张价格表，确定单元驱动；使用真实首达时间在 token 内复位，向读出传输 $W+.2\phi(2v)$。$W=\mathrm{trace}+2v$，$\phi(s)=\exp(4-1/[s(1-s)])$，在端点延拓为零。普通双非线性对照只换掉定价函数，保留其余所有可调参数和运算形式。纯驱动对照保持原金融映射，取 $W$。硬 LIF 使用普通映射、离散末端触界、硬复位及代理导数。四头 Transformer 使用真正的因果多头注意力。所有模型都有当前字节的公共残差通路、位置表示、前馈层与共享输入/输出字节嵌入。只有跨时间的单元/注意力通道能从先前 token 接收信息。该实验是一层时序块的语言编码器，没有把同一数字宣称为深层、多模态或大模型结果。

所有模型从随机参数训练，使用全部 256 个原始字节作为可能输出。全文共 1,115,394 字节，固定的训练、验证、测试各为 1,003,822、55,738、55,770 字节，相邻划分各丢弃 32 个保护字节。三个种子，五个架构共 15 个冷进程；每个种子的五种模型前 512 步训练起点清单摘要相同。每个测试字节从已见前缀预测，从第二字节开始，每个目标只被计分一次，共 55,769 项。55,738 个有完整 32 字节前缀的测试位置中，没有一个“前缀+目标”的 33 字节字符串逐字出现在训练段。训练、模型选择和权重全部封存后才评分。[原始来源与固定提交](https://github.com/karpathy/char-rnn/blob/6f9487a6fe5b420b7ca9afb0d7c078e37c1d1b4e/data/tinyshakespeare/input.txt) · [固定方案](PROTOCOL.md) · [已封存输入和模型摘要](validation_seal.json)。

## 两种真实资源预算

| 模型 | 相同字节目标测试 BPC | 45 秒预算测试 BPC | 45 秒内训练目标均数 | 相同字节目标冷拟合中位数 |
|---|---:|---:|---:|---:|
| 原生双价及复位相位 | 3.49771 | 3.13559 | 4.882 M | 3.407 s |
| 普通双非线性及同一复位相位 | 3.53828 | 3.10292 | 4.678 M | 3.597 s |
| 原生双价、纯滤波驱动 | 3.46843 | 3.06853 | 5.666 M | 3.562 s |
| 硬脉冲 LIF | 3.57480 | 3.15248 | 5.579 M | 3.001 s |
| 因果 Transformer | 3.41006 | 2.88002 | 6.054 M | 2.709 s |

循环模型有 18,144 项可训练参数，Transformer 有 18,080 项。45 秒包含价格表和网络/优化器构造、批次准备、前后向及实际更新，以不超时的最近 16 步检验点计。Python/PyTorch 导入、源码编译、模型复制、验证、保存和测试另外计时。15 个完成的冷进程共 730.81 秒，在共享 AMD EPYC 9V74 环境逐个使用一个 CPU 线程，每臂每种子只计量一次。有一个子进程曾被系统 SIGKILL；其测量未纳入结果，完全相同的输入和程序重试成功。设备的外部争用和精确终止原因无法由回执确定。[逐进程测量](runs/) · [重试记录](recovery.jsonl) · [测试与成本汇总](summary.json)。

在相同字节目标下，原双价相对普通几何低 .04057 BPC；相同时间时高 .03267。对三个固定种子和这一个测试段，预定的 1,024 字节成组重抽样给出的八项比较同时范围分别为 [−.0444,−.0367]、[+.0240,+.0415]。相同时间下原模型相对 LIF 和 Transformer 的差为 −.01689 和 +.25557 BPC，对应同时范围 [−.0273,−.0062]、[+.2280,+.2839]。个别种子上 LIF 略优，均值并不意味着每次拟合获胜。该分析保持训练种子和语料固定。[成组检验及全部字节损失摘要](block_results.json)。

仅按整个训练段计数，平滑 unigram、bigram 和四阶 Witten–Bell 插值模型测试为 4.85032、3.60084、2.55004 BPC。四阶模型在本语料优于所有受试神经模型，构造计数约 .220 秒，已读取完整训练段。其经验条件频数和神经模型的有限、重复抽样训练成本都单列。[计数实现](counts.py) · [计数结果](counts.json)。

## 真实事件、记忆及平滑性的界限

在匹配的 3,484 个测试目标上，将前缀截短为最后 1/4/8/16/32 个字节并保留原有位置编码。原生相位模型在 512 个更新后的 BPC 分别为 3.914、3.487、3.464、3.476、3.483；同一组 Transformer 为 3.998、3.604、3.469、3.455、3.440。原生细胞的真实触界占 21.14% 的单元步。冻结权重并移除相位校正后，原生模型在相同目标由 3.483 变为 3.473；把整个时序特征清零后为 3.952。这里的时序通路产生了预测收益，受试相位校正在这些样本上未给出额外收益。[逐模型干预](memory_results.json)。

恒驱动下给出了可长期保留一个标量相位的构造。两个合法的单 token 前缀后接完全相同的 8,192 个驱动；在最后的 1,024 步，两种可见输出的最大间距为 .19851。实际字节实验对一维相位的使用效果与其数学容量分别检验。另有一项关键反例：即使 P1 在某步触界两侧的值、斜率都匹配，下一步把驱动突然降到阈值以下会改变整段发放次数。早期输入改变 $2\times10^{-9}$，四步以后读出仍相差 .19999999。原压价单元的每一种驱动都可由实际权益与原信用损失反解。令物理驱动连续后，具体反例的同一扰动只产生 $7.72\times10^{-11}$ 的晚期差异。该修正的三个真实语言模型又独立进行匹配训练。[相位记忆推导](PHASE_MEMORY.zh.md) · [输入开关反例与修正](SWITCH.zh.md) · [连续驱动实测](continuous_drive/README.zh.md)。

## 加长上下文与局部权重编辑

另外 18 个预先固定的模型使用相同的 524,288 个目标字节和新种子。最大上下文 128 的模型接收一段完整历史；上下文 32 的模型对完全相同的字节与标签每 32 字节重置。该组统一使用固定正弦位置编码；与主比较中可学习的位置嵌入、训练初值和采样方式不同。两组模型在相同 55,657 个测试位置比较。

| 模型 | 训练/测试上下文 32 | 训练/测试上下文 128 | 固定长模型、测试时仅保留最后 32 |
|---|---:|---:|---:|
| 原生相位 | 3.35097 | 3.42615 | 3.42669 |
| 原生纯驱动 | 3.32800 | 3.32838 | 3.32707 |
| Transformer | 3.51713 | 3.62718 | 3.56370 |

该组中扩长上下文没有带来总体测试收益。原生长模型对较早 96 个字节的平均净收益约 .00054 BPC；注意力长模型截断以后反而改进。这个小预算下注意力也落后于两个固定位置的受试价格模型，架构排序随具体训练与位置设计而变化。[完全相同的训练标签摘要](long_context/seal.json) · [长短上下文结果](long_context/test.json)。

在首组原生模型上，用相同的 8,192 个真实后继字节编辑独立的 9×256 低秩读出。全局 softmax 曲率上界给出一次求解、保证训练正则交叉熵下降的实际方法。三个种子的平均测试 BPC 从 3.49771 变为 3.49088（一次，拟合中位数 .035 s）、3.48061（一次及线搜索，.213 s）、3.47645（八次，.278 s）、3.46669（Adam 40 步，1.178 s）、3.46657（L-BFGS，1.358 s）。三种直接法在所有种子均未达到预设的 L-BFGS 联合目标误差、测试质量和时间门槛。该类编辑使用冻结父模型，准备末端特征的三次实测用时 .109、.111、.347 秒；父模型前 512 步的训练时间另计。[更新方程](EDIT_DERIVATION.zh.md) · [全部拟合及输入身份](edited/seal.json) · [封存后的测试](edited/results.json)。

## 复现

依赖 C++17 编译器、Python、PyTorch CPU、NumPy、SciPy 和 scikit-learn。原生 He–Xiong 定价代码及源传感模型来自仓库同一研究栈。用上述固定 GitHub 版本下载 input.txt，在本目录启动。数值核验以独立普通 Torch 运算对比单核反向传播，双精度原相位输出误差不超过 3.56×10⁻¹⁵，路径反向误差不超过 4.89×10⁻¹³；增加未来 token 对前序 logits 的最大影响为零。[数值验证](numerical_checks.json)。

```sh
c++ -O3 -std=c++17 -fPIC -shared cell.cpp -o /tmp/hepta-byte-cell.so
OPENBLAS_NUM_THREADS=1 python verify_cell.py /tmp/hepta-byte-cell.so
OPENBLAS_NUM_THREADS=1 python experiment.py input.txt /tmp/byte-lm-results /tmp/hepta-byte-cell.so
OPENBLAS_NUM_THREADS=1 python counts.py input.txt /tmp/byte-lm-results/counts.json
OPENBLAS_NUM_THREADS=1 python summarize.py /tmp/byte-lm-results
OPENBLAS_NUM_THREADS=1 python memory.py input.txt /tmp/byte-lm-results /tmp/hepta-byte-cell.so /tmp/byte-lm-results/memory_results.json
OPENBLAS_NUM_THREADS=1 python blocks.py input.txt /tmp/byte-lm-results /tmp/hepta-byte-cell.so /tmp/byte-lm-results/block_results.json
OPENBLAS_NUM_THREADS=1 python adapter.py input.txt /tmp/byte-lm-results /tmp/hepta-byte-cell.so /tmp/byte-lm-results/edited
OPENBLAS_NUM_THREADS=1 python long_context/study.py input.txt /tmp/long-byte-context /tmp/hepta-byte-cell.so
OPENBLAS_NUM_THREADS=1 python long_context/study.py input.txt /tmp/long-byte-context /tmp/hepta-byte-cell.so --score
```
