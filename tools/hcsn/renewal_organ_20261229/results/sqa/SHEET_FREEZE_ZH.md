# 两个未读分区的最终封存方案

承接 [原方案](SQA_PLAN_ZH.md) 和 [初始 18 个版本](SHEET_PANEL_ZH.md)。本提交锁定 34 个版本的代码、权重、两份独立计分器、50 组配对以及下列判据。原始 ZIP 只用过其中的训练分区及其关联表。开发、测试两个分区在本提交写入并回读后一起准备，全程不查看行级问题或答案。其余随机划分不使用。

## 先固定主检验

主模型仍是训练反馈写入的 g6，初始版仍是 seed。开发和测试各自都要增加整段全对数和逐问全对数，同时合并两区按相同表内容合组后的整段双侧精确符号检验须小于 0.05。各表交换性和独立性是假设。同一表的多问不当作独立样本。只在合并分区改善不合格。更改既有正确答案的数目、未见表、历史深度、等效算术、静态及上一问对照另列，均不替换主判定。

在原 18 个版本上加入 16 个探索版本。typed 及 cross 各带只变行、只变列、静态、上一轮、普通位移算术、短记忆共六种对照。另外保留 typed2 和 protected。它们的比较表以 [训练回执](train34_predictions.json) 的 plan 为准。即使其中某个版本更好或对照更差也不替换主模型。多个探索检验未经多重性校正，不用作验证性结论。坐标完全相同才计对，非空交集不计全对。

## 训练集重放

训练集 692 张不同表，4,257 段对话，12,276 问。两个遍历方向同时反转版本次序和对话次序，逐对话核对预测字节。18 个旧版本的预测摘要均未变。两份独立计分器在 [Node 结果](train34_score.json) 和 [Python 结果](train34_review.json) 共有 1,293 项交叉检查通过。

|版本|逐问全对|整段全对|
|---|---:|---:|
|seed|5,033|602|
|g6|5,167|659|
|typed|5,565|800|
|typed2|5,655|820|
|protected|5,571|802|
|cross|5,579|806|

训练集上 cross 相比 typed 翻对 14 问和 6 整段，未翻错原来正确的问或段。相比 g6 翻对 814 问和 250 段，同时翻错 402 问和 103 段。无损结论必须同时指明被保护的版本和数据范围。跨头候选中两个分量在这组样本上没有超出各自收益之和。权重编辑需要本地训练答案反馈和手写特征，不能据此推断模型能自行获得新事实。

## 复核命令

从研究根目录用 `sha256sum -c results/sqa/CONTEST_SHA256SUMS` 核实 26 件直接依赖。下面工作目录为 `results/sqa`，A 是原始 ZIP 的绝对路径，D 是空的私有目录，REV 为含本文件的冻结提交。不要上传 D 中的题面、原答案或预测。每个输出目录只能新建一次。

```sh
umask 077
python3 -I -B sqa_data.py "$A" train "$D/train"
node sheet_all.cjs "$D/train/input.jsonl" "$D/outtrain"
cmp train34_predictions.json "$D/outtrain/predictions.json"
for p in dev test
do
  python3 -I -B sqa_data.py "$A" "$p" "$D/$p" > /dev/null
  node sheet_all.cjs "$D/$p/input.jsonl" "$D/out$p"
done
node sheet_lock.cjs seal "$REV" dev "$D/dev" "$D/outdev" test "$D/test" "$D/outtest" > "$D/seal.json"
```

先提交 seal.json 并回读逐字核实，之后才允许执行以下计分。分区准备器机械解析坐标并另存，不向推理程序提供答案文件。模型只能逐问访问表与当前问题及自己的状态。计分器按摘要验证所有输入再核答案，结果仅发布聚合。若任何验证失败，记录失败并解释，不能替换分区、版本或分母。

```sh
node sheet_lock.cjs paths "$D/seal.json" "$D/train" dev "$D/dev" "$D/outdev" test "$D/test" "$D/outtest" > "$D/cfg.json"
python3 -I -B review/review_score.py "$D/cfg.json" > "$D/review.json"
node sheet_score.cjs "$D/cfg.json" "$D/review.json" > "$D/score.json"
```

这里的外部提交次序提供可核记录，不是可信执行环境。满宽物理前向的隔离性与任务分数分开判断。只读表格任务也不证明实际用户接受或通用设备控制。
