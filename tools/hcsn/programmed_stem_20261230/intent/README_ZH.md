# 用同一份手写知识比较七类英文任务分发

[预先固定的模型与程序](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d4aa43ea5dc14b7c03fd75b6d0d62ab55ebe3402)在本次获取七份文件前提交。上游来源和论文详见[协议](PROTOCOL_ZH.md)。[完整结果](RESULTS.json)包括各对照的混淆矩阵、拒答和配对检验。没有针对验证集拟合。这里衡量七类已知意图之间的区分，完全不包含新类别拒答、槽值、授权或外部应用操作。

**主版本 648/700，固定 Transformer 642/700，直接在同一组词分数上作无状态池化 657/700。** 主版本与 Transformer 有 27 项决策不同。16 项仅主版本正确，10 项仅 Transformer 正确，1 项均错。单侧配对检验 p=0.1635，未作校正也未通过 0.05。主版本没有达到预定优势要求。去掉 θ 的所有决定相同，提升可归因于手写知识与架构的程度不同。

## 权重及计算

[权重程序](weights.py)和[实际系数](WEIGHTS.json)有 423 个英文词语或短语地址、436 个非零词类连接。多词短语在最后一个词到达时生效。每词在七个任务方向产生 0 到 16 的强度。给两极输入分别乘以 ±0.05，步长 1，沿用同一[双状态流](../stem.py)。编码器以四倍边界差、负二倍就绪差和三倍 θ 记忆差为坐标。三路按 0.62、0.19、0.19 相加，乘以位置因子 1+0.08 exp(−t/4)，下标从 0 开始。最终读出为峰值的 72% 加全部响应之和的 28%。这是一个可由逐事件最大值与累加器实现的有界长度程序。现有[参考代码](route.py)为诊断保存了中间轨迹，未测得常数进程内存。

7 类各 100 条，顺序依次为加入播放列表、订餐、天气、播放音乐、给书打分、搜索作品、查放映场次。每行最后一列为拒答数，已计入未答对。

|读出|总正确|加入|订餐|天气|播放|评分|作品|场次|拒答|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|HCSN 与 HIA θ|648|97|85|96|97|99|99|75|3|
|去 θ|648|97|85|96|97|99|99|75|3|
|每词重置|656|97|87|96|97|99|97|83|3|
|反向读证据|656|94|88|96|97|99|97|85|3|
|原始权重同池化|657|97|87|96|97|99|97|84|3|
|直接相加|649|95|86|96|97|99|99|77|6|
|直接最大值|636|90|76|96|97|99|96|82|18|
|[手写 Transformer](../intent_control/transformer.py)|642|94|74|96|97|99|98|84|3|

[程序](evaluate.py)的 6,414 个词元，最长 22 词，调用 2,424,492 次 HIA 高位运算，浮点参考最大分差约 3.78×10⁻¹⁵，分类逐项相同。HIA 只承担 θ 路径的一部分。该 Transformer 包含三个注意力头、位置编码、归一化、残差与前馈块，用同一传感器和独立编写的参数，不代表大规模预训练 Transformer 的性能。

## 信息损失和优化方向

697 个不同文本映射为 593 个不同词事件矩阵，两种事件矩阵分别对应不止一个意图。对任意仅接收该矩阵的确定性函数，每种矩阵最多判对其中出现次数最多的类别。对所有矩阵逐项取最大再相加是 698，达不到全对。这个界依赖真值，不能用作上线分类器。另有 13 个订餐请求和 23 个放映请求被读成搜索作品，说明泛搜索词会压过具体对象。应单独验证改变作用域的读出，并在另一批未评分语句上复查是否引入回退。

## 复验

数据采用 Alice Coucke 等，[Snips Voice Platform: an embedded Spoken Language Understanding system for private-by-design voice interfaces](https://arxiv.org/abs/1805.10190)，2018，Privacy in Machine Learning and Artificial Intelligence，ICML 2018 workshop。上游 [CC0 1.0 语料](https://github.com/sonos/nlu-benchmark/tree/b86ac7f1577868c42158d0dec77db50956046696/2017-06-custom-intent-engines)的七个 validate 文件以原名放在 SNIPS 目录。仅第一条复核评分需要这些文件。单句入口不需要验证语料，始终不执行设备动作。在本研究目录执行。

~~~sh
set -eo pipefail
export OPENBLAS_NUM_THREADS=1
python -B intent/evaluate.py "$SNIPS" | cmp - intent/RESULTS.json
python -B intent/weights.py | cmp - intent/WEIGHTS.json
python -B intent/route.py 'Find a table for two at a restaurant'
~~~
