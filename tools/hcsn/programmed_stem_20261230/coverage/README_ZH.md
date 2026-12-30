# 从路径清单核到文档内容

以[历史分支索引](../history_audit/COVERAGE.json)的 264 个固定分支头为准。12 个一级目录范围、匹配名称和后缀沿用[原规则](../history_audit/HISTORY_ZH.md)。这次对索引中每个不同文档对象都取得完整内容，按 Git 原始对象格式重新计算对象号并严格解码，逐份运行[主题检索](catalogue.py)中的固定表达式。对象可能出现在多条路径或分支中，只计一次。

通过 4,665 / 4,665 个对象，共 29,615,338 字节。没有漏取对象。954 个未匹配任一表达式。以程序选择的首条路径计，31 个对象来自本研究目录在盘点时已有的版本，不能视为外部复现。本清单不自动跟随分支移动，也未覆盖所有仓库每次提交、历史源代码和二进制权重。[计数与表达式](COUNTS.json)和六份按对象号排序的 TSV 只记录字节数和命中主题，不重新发布原文。词法检索会命中否定句、旧方案、英文子串、文件名及引用，也会遗漏同义写法。全文经过机器检索，关键材料另行阅读。下列数量不是已验证模型数。

|主题组|文档数|与直接写入、编辑或闭式解同文|
|---|---:|---:|
|直接写入、编辑或闭式解|843|843|
|HIA 或对应数值格式|1,100|327|
|迁移或留出|914|256|
|保留或保护|855|223|
|Hepta 神经元与细胞|289|128|
|参数场|173|93|
|递归改进|193|89|
|隐藏层或内部写入|213|71|
|θ 记忆或理论|82|30|

## 五个主题的交集

[复核清单](CHECK.json)显示直接写入、θ、参数场、递归改进、神经元与细胞五组共同出现于六个对象。排除本目录的自引用后，三个来自同一 renewal_organ 目录，五篇不能视为五次独立确认。

- [事件器官的架构筛选](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fa872689f89d696e7b8da4b7a3a2803a63984a36/tools/hcsn/renewal_organ_20261229/ARCHITECTURE_ZH.md)与[实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fa872689f89d696e7b8da4b7a3a2803a63984a36/tools/hcsn/renewal_organ_20261229/README.md)明确了旧构造器绑定的模型版本和状态切分范围。新数值实现需独立验证。[三档复验](../TRACE804_ZH.md)在临时树核对精确版本，不移除来源检查。
- [θ 低通与参数场](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fa872689f89d696e7b8da4b7a3a2803a63984a36/tools/hcsn/renewal_organ_20261229/THEORY_ZH.md)的六个刻意构造的近阈值例子，粗模型判错后可据误差界拒答并重放细模型。全区间保持需要角色向量和时钟不变。历史低通的归一化和另一个积分端口不同。
- [参数场架构对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/research/hcsn_stem_field_20261229/ARCHITECTURE_AUDIT_ZH.md)分别列出已知转移的紧凑控制、完整首达核和高维骨干。选用其中一个推导前要确认任务所需的状态与核吻合。
- [跨日证据报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_evidence_20261228/PROGRESS_ZH.md)另有 720 段语音和 380,160 个 Q30 投影字等记录。大量地址被同一公式重写，和独立知识量没有一一对应关系。状态、字节和回报分别评分。
- 比对[角色和接口原文](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/audit/STEM_CONTRACT_SOURCE_AUDIT.md)后，本次保留[独立候选入口](../direct_owner/README_ZH.md)和分裂时的[未决反馈](../feedback_handoff/README_ZH.md)。这是额外的接口资料，不在上述五篇独立路径中。

## 复核

在本目录执行。第一条只利用仓内索引核对对象号集合、行数、字节汇总和所有组合统计，不能由摘要独立恢复内容。第二条需要用户已有 Git 对象存储或根据 manifest() 从相应公开提交取回每个原始 blob 后按对象号存放，重新核验全文摘要和命中。目录须覆盖原索引，取数不全时会报告缺失。

~~~sh
set -eo pipefail
python -B check.py | cmp - CHECK.json
out=$(mktemp -d)
python -B catalogue.py "$OBJECTS" "$out"
for f in COUNTS.json CORPUS_*.tsv
do
    cmp "$f" "$out/$f"
done
~~~
