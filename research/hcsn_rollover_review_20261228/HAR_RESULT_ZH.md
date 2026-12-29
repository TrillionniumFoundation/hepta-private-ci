# 已完成 HAR 对照的回收、独立核验与完整结果

日期：2026-12-28，America/New_York。原训练源码来自基线
`6f9c1d5adba582098378573a56cee66a112c15ec`；本轮新增的是保存结果的独立核验。

## 结论

固定七臂实验已经全部完成。HCSN 全模型 BP 的平均测试准确率为
87.6485%，GRU 为 87.7616%，Transformer 为 86.5400%。本次 HCSN
完整拟合耗时高于 GRU 和 Transformer，不能据此宣布训练时间优势。
固定主体加解析 ridge head 提供另一个较快但较低准确率的工作点。

![所有方法的准确率与完整拟合时间](har/HAR_ACCURACY_COST.svg)

图、[CSV](har/HAR_SUMMARY.csv)与所有 seed 均由同一
[独立核验结果](har/HAR_SAVED_REVIEW.json)生成，没有挑选最优 seed。

## 原任务与本轮工作

原任务 `1a2bebf4f8a-49c7-d839` 在 pocket4 的状态为 succeeded、exit 0，
输出完整且持久保存。七种方法、每种三个 run，共 21 次拟合完成；原 suite
墙钟为 811.936443 秒。原 stderr 的 ROCm rocSHMEM/libnuma 警告为非致命，
没有隐藏这条记录。本轮没有将它重新计成新训练。

本轮编写 NumPy 独立检查程序 [review_har.py](review_har.py)，在原保存目录上
执行了 458 项一致性检查，全部通过。它不导入被评测的模型或训练代码，
没有新模型前向、反向或优化步骤，实际核验时间为 2.226300 秒。
对应新任务 `1a2bf9eca79-49c7-fd78` 退出 0，输出完整、持久保存。

检查包括：

1. 原训练的 13 个源码文件、固定协议、suite/data manifest、prepared splits、
   每个拟合的 TRAIN、全部 candidate checkpoint 和原始/选中权重文件。
2. 训练、验证与测试 subject 集互不交叉；声明的标准化拟合 subject 仅为训练集。
   后者是来源记录核对，没有重新由原始传感器数据估计均值和标准差。
3. 保存 test logits 与原 test labels/subjects 一致；独立以 NumPy 重算准确率、
   balanced accuracy、交叉熵、混淆矩阵、逐 subject 与 subject macro 指标。
4. 每个候选的 validation 指标、全部温度网格指标及 validation-only 选择。
   冷加载与训练时的 validation logits 按原合同 `atol=2e-5, rtol=2e-4`
   比较，并逐项保留实际最大差值。
5. 所有梯度臂记录的 675 个优化步骤、readout/body backward 预算与 15 个候选；
   ridge 的四个候选和四次 solve、零梯度预算；逐候选 epoch/lambda。
6. fit、冻结选择与 test 的 arm/seed、selected checkpoint、温度身份一致；
   suite 各阶段唯一、完成且退出 0；实际 selected body 参数变化与记录一致。

这些检查证明保存文件相互一致，不能还原为独立受信执行证明。
另将原任务的 13 个源码 SHA 与本地基线逐个核对，13/13 相同，见
[LOCAL_SOURCE_MATCH.json](har/LOCAL_SOURCE_MATCH.json)。

完整结果保留于 [TEST.json](har/TEST.json) 和
[SELECTIONS.json](har/SELECTIONS.json)。[SUITE.public.json](har/SUITE.public.json)
仅将两个绝对用户主目录路径改成 `<HAR_TASK_ROOT>` 与 `<HAR_PYTHON>`。
[PUBLICATION.json](har/PUBLICATION.json)同时记录原文件及公开投影的 SHA，
数值、命令参数、阶段和时长保持原值。原 logits SHA 为
`e978a7a8481211e8c101ab75faf263786b5dab00eda49126c64463acc532f4a5`。

## 固定协议与测量范围

数据为 [UCI Human Activity Recognition Using Smartphones](https://archive.ics.uci.edu/dataset/240/human+activity+recognition+using+smartphones)，
DOI 10.24432/C54S4K。九通道、128 个时点、六类活动；使用原始惯性信号窗口，
没有使用发布的 561 个工程特征。训练/验证/测试为 5,646 / 1,706 / 2,947
窗口，分别来自 16 / 5 / 9 个 subject。验证 subject 固定为 3、8、17、23、29。

每种方法使用同样的数据、训练标准化及完整观测窗口。梯度臂固定 15 epochs，
batch size 128，AdamW；ridge 在四个预先指定正则参数中选择。checkpoint
先按验证准确率、交叉熵和候选顺序选择，再在固定温度网格校准，之后评测 test。
原数据集已出现于仓库历史，这不是全新盲测数据集。

梯度臂优化交叉熵，ridge 优化带正则的平方 one-hot 目标，目标函数不同。
全模型参数规模接近，但没有强行声称完全相等；解析 head 的优化参数远少于全模型。

硬件为 AMD Radeon 890M。Python 3.14.4，Torch 2.13.0+rocm7.14.0，
NumPy 2.4.1。`device="cuda"` 是 Torch 接口名，实际 HIP 设备不是 NVIDIA。
这些是 pocket4 的真实任务结果；本轮 Colab 用于独立金融算子复现，没有将 HAR
的硬件来源改写为 Colab。未测能量消耗，不能给出能效结论。

## 全部方法的结果

| 方法 | 总参数 | 平均准确率 | seed 样本标准差 | 完整拟合子进程中位时间 | 平均原始交叉熵 |
|---|---:|---:|---:|---:|---:|
| HCSN 全模型 BP | 35,078 | 87.6485% | 1.5296 pp | 112.9600 s | 0.50996 |
| GRU | 32,550 | 87.7616% | 0.7651 pp | 39.6110 s | 0.34673 |
| Transformer | 35,270 | 86.5400% | 0.7711 pp | 36.8572 s | 0.42201 |
| LIF surrogate BP | 36,614 | 84.3117% | 1.9423 pp | 54.5885 s | 0.42329 |
| HCSN 固定主体＋ridge | 35,078 | 84.3909% | 确定性重复 | 6.6309 s | 1.30170 |
| HCSN 固定主体＋AdamW head | 35,078 | 73.5098% | 0.3532 pp | 8.6859 s | 0.91456 |
| 输入统计＋ridge | 168 | 75.3648% | 确定性重复 | 2.4697 s | 1.42182 |

时间包含子进程启动、数据/特征处理、全部学习候选、验证与 checkpoint I/O；
最终 test 阶段单独记录。它是达到各自质量点的完整拟合成本，不是同质量
time-to-target，不是单个算子的 kernel 时间。

全模型 HCSN 的三个准确率为 88.4628%、85.8839%、88.5986%。固定主体来自
同一解析 DCT 初始化；仅训练 head 的三次 run 改变优化 seed，没有三个独立
主体表示。两组 ridge 是确定性表示与求解的成本重复，不能据重复次数增加
统计样本量。三 seed 的样本标准差不是置信区间或总体显著性结论。

## 解释与后续实验边界

HCSN 全模型较固定主体 ridge 高 3.2576 个百分点，支持继续学习该结构的
表示。但全模型约耗 GRU 的 2.85 倍、Transformer 的 3.06 倍拟合时间。
HCSN 比 Transformer 高约 1.11 个百分点，也低于 GRU 约 0.11 个百分点；
这里没有足够的任务、种子和优化搜索来宣布普遍排序。

概率质量须另看。HCSN 平均原始交叉熵高于 GRU、Transformer 和 LIF；
验证温度在 test 上未必改进：HCSN 从 0.50996 变为 0.52827，
GRU 从 0.34673 变为 0.42017。HCSN ridge 校准后为 0.50730。
完整 JSON 保留每种方法、每个 seed 的原始与校准指标。

本协议没有以下消融：同构随机初始化、Call-only、Risk-only、普通平滑激活替换、
固定/条件化边界、现代 SSM。不能把当前差异单独归因于自由边界、DCT 或双通道。
后续必须另立追加协议，并保留原七臂的结果；已查看 test 后再追加的结果应明确
列为后续研究。当前结果也没有覆盖图像/语音/视频生成、语言预训练、闭环工具行动，
或 0.1B/0.5B/1B 规模的真实语义训练。

复算图与表：

```sh
python3 research/hcsn_rollover_review_20261228/plot_har.py
```

在保留原运行目录的机器上重新做保存文件核验，应指定新的输出路径：

```sh
python3 research/hcsn_rollover_review_20261228/review_har.py \
  --task-root "$HAR_TASK_ROOT" --output /tmp/har_saved_review_new.json
```

脚本会拒绝覆盖已有结果；它不会重训模型，也不会改变原选择。
