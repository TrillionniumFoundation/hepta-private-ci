# 历史架构的配对证据与反证

本批新增 145 个图表和表格外层对象，合计 20,690,584 字节。Git 身份、长度和 SHA256 均已核验。59 件 PNG、40 件 SVG 仅查签名或封装标记，46 件 CSV 中选取九件做内部核算。累计去重 40,993 / 44,762。图表、聚合表和同一实验的不同序列化结果不能当作独立重复实验。

## 架构判断

固定 [free_boundary_v1 的研究表](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/010069a9574a328c8358e9f1c72dca55289f9641/experiments/hcsn_free_boundary_v1/results/study001/analysis001) 包含 48 个任务和模型组合，每项报告 3 个种子。另一个 [历史尖端](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0294c524762bb135630487b17df621b5bd38ed07/experiments/hcsn_free_boundary_v1/results/study001/analysis001) 解析后的两份表完全相同，故只计一份数值。按任务等权计算平均准确率。每个任务取当项最高分减当前分，按模型取这些差的最大值，得到最差差距。数值越小表示最不利任务离当项最佳越近。

|归档模型名|六任务测试均值|三任务分布外均值|测试最差差距|分布外最差差距|完整子进程 CPU 秒均值|
|---|---:|---:|---:|---:|---:|
|transformer|0.6327|0.4871|0.4211|0.6390|43.8739|
|mamba1|0.5905|0.5186|0.4940|0.3761|43.9149|
|two_gates|0.5703|0.6171|0.6532|0.4175|43.6060|
|continuous_rnn|0.4620|0.4328|0.6943|0.5588|43.6818|
|legacy_hcsn|0.4500|0.3805|0.7052|0.5591|44.4767|
|free_dual|0.3930|0.3733|0.7186|0.5158|46.9358|
|lif_snn|0.3196|0.3364|0.8730|0.6886|43.6001|
|cfc|0.3158|0.2783|0.8747|0.7010|43.5533|

测试包括 selective_copy、mqar、irregular、mnist、fsdd 和 multimodal_select。分布外只保留所有模型都有值的前三项。未用空值补零。每行均检查前端、主干和读出参数总和一致。历史 CPU 数字含训练及其他子进程工作，不是在线延迟，也不是本轮设备实测。

- 若以这组旧测试的等权均值为唯一标准，transformer 领先。分布外均值由 two_gates 领先，分布外最差差距则是 mamba1 最小。不存在单一排名能覆盖这三项指标。
- legacy_hcsn 在六个测试任务上都高于 free_dual。two_gates 也在六个测试任务及三个分布外任务上都高于 free_dual。这直接限制了对复杂双分支普遍增益的主张。
- 这些是旧训练预算下的描述性数值。用户要求的无梯度直接赋权、逐例保持、以 HIA 更新和可逆分化需独立评价。适合保留 two_gates 作为简单门控对照，并分别审计 HCSN 主干在相同词项、输入、写入和宿主规则下带来的增量。

## 机制比较与重复证据

机制表含六项比较，每项 8 对种子。按上游平均优势、样本标准差及自由度 7 的 t 临界值重算 95% 区间，按六个上游原始符号翻转 p 值独立复核 Holm 校正。唯一校正后低于 0.05 的记录是 two_gates 对应行，原表优势为 −0.35010，区间 [−0.39315,−0.30704]，校正 p=0.046875，原表明确未通过。六条均非通过。未取得逐种子差值，故不能独立重算原始符号翻转 p 值。

另查 [distributional_v2 的增补](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/010069a9574a328c8358e9f1c72dca55289f9641/experiments/hcsn_distributional_v2/results)。两个尖端的原表和增补表分别一致。增补前后共 84 个键，完整行从 62 增到 63，唯一变化是 fsdd 的 transformer 测试项。没有将两个版本或其他 81 行再生实验合并计分。

## 复验

```sh
python3 -I -B history_panels_index.py LEDGER history_batches_9366.json --output map.json --inventory gaps.json
python3 -I -B history_panels.py map.json CACHE --receipt
python3 -I -B history_panels.py map.json CACHE
```

本批 I 编号为固定历史清单的第几行，从 1 起算。记录模式仍需 I897、I5501、I24807、I32382、I37096、I38304、I39472、I42725、I43015 对应的真实字节。完整模式额外读全部 145 个外层对象。仅用标准库，未运行历史程序。
