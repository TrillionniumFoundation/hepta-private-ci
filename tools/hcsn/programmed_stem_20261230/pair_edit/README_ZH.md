# 双语自编辑选中一组，验收后撤回

**自动筛选选择了天气字段，未通过繁体中文验收。** 在只做字形转换的基础上，支持类正确数由 345 到 355，但额外误收 6 条。静态池化同样能使用新增知识，正确数还多 3 条。只凭两种语言之间的输出一致性无法证明可以上线。

[事前程序和指标](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/50a3cc5ebaafabb09d435d8e27a9fb0591780293)先于本轮获取分区。[子代和完整权重](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/db8cc9c5d6240c613b4b0efd7cd0b35452c73c9b)在评分文件传给评分器前固定。两个派生视图彼此分离，选择器只读取没有标签的中英配对。开发数据是 2,033 对，按固定顺序分 1,016 和 1,017 对。保留了八次判定及[所有提议摘要](CHILD.json)。编辑路径只选中天气一组的 64 个地址，1,998 句驱动不变。其他 7 组被筛除，全部子代参数可从原权重加该组重建并按版本清单撤回。没有用测试成绩挑选版本。

|繁体中文 test|支持类正确 /654|错分|拒绝|范围外误收 /2,320|八组平均|
|---|---:|---:|---:|---:|---:|
|原始字段|259|71|324|16|55.20%|
|父版，仅字形转换|345|109|200|27|62.95%|
|自动筛选子版|355|109|190|33|63.72%|
|全部写入|386|104|164|89|66.15%|
|子版去 θ|355|109|190|33|63.72%|
|子版静态池化|358|106|190|33|64.11%|
|子版手写 Transformer|355|109|190|33|63.31%|

[全表](RESULTS.json)另含已参与筛选的简体开发样本。开发时中英配对效用共提高 45，揭开标注后支持类正确数从 292/470 提高到 304/470，误收从 14/1,563 升到 16/1,563。繁体测试有 19 句字形转换后与开发句词元完全相同，全部计入。同编号 test 的其他语言已在先前观察。不能将 2,974 条翻译等同于独立的新任务。

## 复核、撤回与错误成本

[逐代程序](../lineage_risk/README.md)把两个公开面板固定为已见模式，逐一登记改变的非空草稿，按逆序送回同一标注，对照发起顺序结算。没有转为拒答的改变。开发组 15 条中改对 12、改错 2、错误变为其他错误 1。繁体组 16 条中改对 10、改错 6。每改对一条得 1，每改错一条损失 c，仅看繁体时净值为 10−6c。若 c 大于 5/3，同一编辑即为负收益。

[复核程序](review.py)复原两份日志，确认拒绝提升，然后撤回候选。[工作与获准版本](REVIEW.json)均保留父系。按已见模式不累积新证书，数值不代表真实用户风险估计。这里展示模型在人工指定修改空间内选择、应用、检验和撤回一次修改。没有修改执行策略、真实日历或改善筛选器本身的证据。

## 复现

进入本目录。SOURCE 指向 [MASSIVE 1.1](https://amazon-massive-nlu-dataset.s3.amazonaws.com/amazon-massive-dataset-1.1.tar.gz) 原包，TMP 指向新建的空目录。作者、许可和处理边界见[协议](PROTOCOL_ZH.md)。

~~~sh
set -eo pipefail
export OPENBLAS_NUM_THREADS=1
python -B edits.py | cmp - PATCHES.json
python -B views.py "$SOURCE" "$TMP" | cmp - SOURCE.json
python -B select_fields.py "$TMP/inputs.gz" | cmp - CHILD.json
python -B grade.py "$TMP/inputs.gz" "$TMP/grading.gz" | cmp - RESULTS.json
python -B review.py "$TMP/inputs.gz" "$TMP/grading.gz" | cmp - REVIEW.json
~~~
