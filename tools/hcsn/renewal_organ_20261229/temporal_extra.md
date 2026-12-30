# HCSN 在真实语音流中的因果丢包补偿

**结论。** 直接赋权模型在 120 条录音的 591 个模拟丢包位置得到说话人等权 NMSE 0.608116，优于静音与上一包复制。保留最近一次观测而重置时钟历史的对照达到 0.566131，误差更低。让历史参与周期选择使六位说话人的误差全部增加。这项实验不支持把该记忆策略纳入语音输出默认路径。

## 来源与范围

- [Hepta 公开 HCSN 分支的序列规范](https://github.com/TrillionniumFoundation/Hepta/blob/da1756d9ee9a7b60e6418c8b63ab43edc07a093d/docs/HIA_HCSN_FULL166_SEQUENCE_V1.md)针对 166 参数 QVI，输入为外部归一化的五特征序列。该版标为 SOURCE_ONLY。[主线 632c7a9](https://github.com/TrillionniumFoundation/Hepta/tree/632c7a928a762b2de842fed56f4d658ad07ff675) 的 benchmarks、experiments、docs、examples、hepta、tests、research 七棵子树未发现含 hcsn、fsdd、speech、audio 或 renewal 的命名路径。这里只能据此限定路径检索范围。
- hepta-private-ci 已有 [FSDD 波形重建](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f8348ee430fcb6ec201c673b10bda82125c4d060/research/ndu_portfolio_continuation_20261229/natural_inputs/speech_reconstruction)、[有标注支持集的口语数字识别](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_spoken_graph_20261229/PROTOCOL_ZH.md)和[惯性传感器分类](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/research/hcsn_rollover_review_20261228/HAR_RESULT_ZH.md)。此次复用第一项的真实波形来源，另定义因果丢包补偿，不能直接比较原任务分数。
- 原素材来自 [Jakobovski 等，Free Spoken Digit Dataset](https://github.com/Jakobovski/free-spoken-digit-dataset/tree/26eb9aaf76e81b692f806f9140c2d2777410d7a1)，[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。从 3,000 条录音中按[原排除表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_spoken_graph_20261229/EXCLUSIONS.json)去掉 600 条识别、384 条重建与 720 条原型任务。对剩余 1,296 条按说话人和数字分层，各取路径加固定前缀后哈希最小的两条。复验了 120 个音频 Git 对象。核查范围外的其他研究可能接触过同一素材，六位说话人也未完全留出。
- [程序](temporal_extra.py)和[输入标识](temporal_extra_index.json)在取回 WAV 前冻结。索引记录抽样次序及每个 Git 对象，未重新分发原音频。只用 CPU、NumPy 2.3.5，未训练、查表复用样本、按数字标签或测试效果调参。

## 动力学与因果约束

8 kHz 单声道 16 位 PCM。将每段音频切为不重叠的 80 ms 窗口。每窗独立以头 70 ms 的 560 个值预测后 10 ms 的 80 个值，不足一窗的尾部略去。每次调用仅传入过去样本的副本。前向得到所有方法的波形并做摘要后，再从头读入真值评分。说话人与数字只参与抽样或分组，推理不接收文件名。

对每个滞后 $l=20,\ldots,133$，每 5 ms 对最近 15 ms 片段 $x$ 及其历史平移 $y$ 计算 $h_l=\max(0,2\langle x,y\rangle/(\|x\|^2+\|y\|^2))$，分母设置极小下限。每个滞后对应一个双状态神经元，初态 $(a,b)=(1,0)$，每窗从 35 ms 到 70 ms 推进八次。取 $c=p=h_l$，按分段常输入精确解推进半个时间单位。

$$
\dot a=1/2-(1/2+h_l)a,\qquad
\dot b=3/4\,(3h_l/4+h_la/4-b).
$$

将 $1.5(1-a)$ 和 $1.2b$ 分别限于单位区间后取平均 $s_l$。这两个缩放来自 $h_l=1$ 时的稳态。选最大化 $h_l(1+s_l)$ 的候选，重复其最后 $l$ 个样本。第 $j=1,\ldots,80$ 个样本乘以 $h_l[1-j(1-s_l)/80]$。意图是在历史和当前周期均一致时减少衰减。六组常值流与 200 子步 RK4 核对的最大差为 $2.88\times10^{-13}$。本实验执行的是小型浮点算子，没有复用 QVI 权重或宣称 HIA 后端资格。

## 评分与反例

主指标先将每人的误差平方和除以其真值能量，再对六人等权取平均，越低越好。全局信噪比是另一种加权，越高越好。[全部 21 个方法的结果](temporal_extra_result.json)包括按说话人分解、实际波形差异、各文件的计分窗口数及预测摘要。

| 方法 | 等权 NMSE | 全局信噪比 dB |
|---|---:|---:|
| 静音 | 1.000000 | 0.000 |
| 原样复用上一包 | 2.147738 | −3.413 |
| 相关最大周期直接复制 | 0.759149 | 1.004 |
| 复制并乘当前相关度 | 0.620082 | 2.129 |
| 当前相关度控制周期与衰减 | 0.588119 | 2.403 |
| 同稳态双 EMA | 0.607973 | 2.324 |
| 半衰期八步 EMA | 0.592273 | 2.395 |
| 完整 HCSN | 0.608116 | 2.332 |
| HCSN 只控制增益，周期由当前观测选择 | 0.575481 | 2.498 |
| 只由最后一步输入推进初始时钟 | **0.566131** | **2.539** |

完整模型与只控制增益的模型有 84 个窗口选择不同周期。其余窗口预测相同。加入历史选周期后，在 20 条录音上改善、35 条变差、65 条持平，按人聚合六人全部变差。与重置时钟比较，完整模型只在 1 人上误差较低。实际作用和正向收益必须分别评估。该结论限于固定间隔单包遮蔽、当前时钟与读出、六位说话人，未测连续丢包、多人对话或感知质量。

## 复验

按输入标识中的固定提交准备 FSDD 目录，使其下含 `recordings/`。将程序和输入标识放在同一目录，用新结果路径运行。

```sh
OPENBLAS_NUM_THREADS=1 python3 temporal_extra.py /path/to/fsdd "$OUT/replay.json"
```

冻结程序 SHA-256 为 `27519e7cca911019591f9ede4103b15e9871faab289a3401db92d45c5ef359f8`，输入标识 SHA-256 为 `9852481557faeab150a3e12024b8689f2ca7bbe71d3020c6915c2bf66b783d15`。程序逐项核对音频、计算波形摘要并报告原始误差。不同 NumPy 实现的浮点末位可能变化。
