# 固定复现数据上的事后组件删除诊断

本目录补充可完整回读的探索性诊断。它是新写脚本在 ROG 已封存复现数据上的复算，不是原离线脚本或原历史字节的恢复，也不是新独立确认。

## 做了什么

只读原24个case、4个更新臂、原checkpoint、原full-model alpha和6144个确认观测。MEM only保留联合训练后的MEM；PRED residual定义为保存的full margin减去重算的MEM，包含浮点相减误差。对每个分量分别计算raw与原full alpha下的指标，未拟合、未重新校准、未生成面板、未选择采用候选。

输入研究根的1165个文件在执行前后逐项hash相同。共2304个面板键、384个seed组，147456次评分复用6144个观测。每个seed内先平均3个rho与2个family，再平均8个seed。不能把重复评分当成独立样本。

## 可重复的主要数值

| 正则Jacobi，新任务 | full | jointly trained MEM only | PRED residual |
|---|---:|---:|---:|
| raw NLL | 0.6611299406171142 | 0.6493753524028173 | 0.6957431207747544 |
| 原full alpha下的NLL | 0.646859826789342 | 0.6394932073043165 | 0.6948164582232057 |
| 原full alpha下的accuracy | 0.6031901041666666 | 0.6106770833333334 | 0.5 |

full−MEM的校准NLL差，正则Jacobi均值+0.007366619485025552、sequential均值+0.007312207323937933，均8/8seed为正。完整其他臂、旧任务、raw、逐seed差值和RMS均保留。

这支持在当前固定任务上优先检查PRED学习与组合方式。它不支持删除系统中的PRED功能，不支持跨任务断言复杂模型更差，也不是MEM独立训练的对照。ordinary26仍保留为正式强基线。

## 正则化可能为何不均衡：一个独立的简化推导

对标量线性链c=∏a_i、L个参数、相同参数L2：
\[
\min_{\prod_i a_i=c}\frac{\lambda}{2}\sum_{i=1}^L a_i^2
=\frac{\lambda L}{2}|c|^{2/L}.
\]
当c非零时，由算术—几何平均不等式得到下界；令各|a_i|=|c|^(1/L)并选择正确乘积符号即可达到。c=0时各参数取0达到0。单层直接线性的对应惩罚为lambda*c²/2。

所以相同lambda不必对应相同的函数层惩罚。实际GRU含门、非线性、共享时间参数与多路径，不能直接套用这条简化链等式。本结果仅提出待检验机制：PRED多层参数化可能在统一L2下承担不同代价。下一固定实验应分别控制分支惩罚、直接线性时间读出、梯度/功能尺度和任务族，并使用尚未参与方法选择的新评价数据。

## 运行及证据

~~~bash
python3 -B COMPONENT_REPLAY.py \
  --study /path/to/regularization_v2_reproduction \
  --output /path/to/new-component-output
~~~

输出必须是研究根之外的新目录。上游source/fit/calibration/result pins写死为发布的ROG复现身份；其他研究不能静默代替。NumPy版本应沿用2.3.5。

INPUTS.json.gz记录全部1165个输入文件；RAW_COMPONENT_MARGINS.npz保存1152个raw分量数组；PANELS.json.gz/SEEDS.json/RESULT.json保存面板、聚合和计数。原完整研究输入在相邻已发布复现ZIP中，不重复复制。

MEM矩阵乘法为540672 MAC，公开feature构造另有36864个标量乘积；评分、bias加法、hash和I/O不计入这一MAC范围。记录wall0.415249363秒，涵盖输入检查、分析及raw margin保存，止于最终JSON文件压缩/序列化之前，不是模型性能基准。原脚本SHA-256为491f0f6366921ae0e478253ecf9a1909e9bc9911c778634b220d635d97fc36e9；RESULT SHA-256为321e416f3054beaccd5eb377e22d730da488ed439ebd35cb45b46bf2bfa5212b。

完整交付见 [component_reproduction_complete.zip](component_reproduction_complete.zip)、[RESULT.json](RESULT.json) 和 [ARCHIVE_MANIFEST.json](ARCHIVE_MANIFEST.json)。上游固定数据见 [formal_v2_reproduction](../formal_v2_reproduction/README.md)。
