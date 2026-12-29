# MQuAKE 英文问题解析的预注册协议

## 输入边界

数据固定为 princeton-nlp/MQuAKE 提交 `fb43dadc2d8cd19d08ce81c63d957b59deb3f3cd`。文件按原顺序读取。仅使用 MQuAKE-CF-3k-v2.json 前 200 条开发规则。该开发集为 200 组双跳、600 个问法。MQuAKE-CF-3k-v2.json 后 2,800 条与 MQuAKE-T.json 全部 1,868 条分别留出。冻结文本规则和计分脚本，再访问留出问题并按原规则报告结果。不得据此调整词典、校正预测或挑选问法。

允许从两文件的 `orig.triples` 和 `orig.triples_labeled` 建立全局独立实体和关系词表。词表构建按列只保留单个名称与相应 ID，主语宾语合并，不保留角色、频数、相邻关系、行标识、数据集或原顺序。分别去重、排序，再用同一个固定种子 2077277 顺次打乱。共得到 5,420 个实体名与 ID 对、37 个关系名与 ID 对，摘要见 DEV.json。此设定使用了留出集的名称与 ID 覆盖，只能检验给定词表下的解析。禁用改写事实、答案、别名、目标对象、子问题、例号、真实深度、图邻接、外部查询及训练拟合。手工短语与组合规则参考开发问题及该部分原关系序列。评测程序没有答案字段解码路径。

## 机制和接口

Python 3.10 以上标准库。解析时唯一输入是一个英文问题。构造器的两张表仅供名称定位和允许的关系 ID 校验。单词经 Unicode 归一化，实体候选依次按词长、原大小写匹配、字符长择优。歧义或无名、无谓词、超出词表时弃权。词组按既定优先序占用互斥区间，部分上下文可消解歧义。介词所属、所有格、从句和并列后续问题按规则组合。输出起点 QID 和有序 PID 元组，允许单跳和重复关系。省略关系的问法可能少输出一步，未设下限纠偏。

```python
from tools.hcsn.mqtext_20261228.frontend import Parser

p = Parser.from_folder(source_directory)
trace = p.parse(question)             # (str, tuple[str, ...]) 或 None
reason = p.explain(question)["reason"]
vote = p.consensus(paraphrases)       # 仅供独立多问法实验
```

## 计分和冻结

主指标为每个问题的起点与完整有序关系序列同时命中，弃权计失。评分器在生成预测后才以原三元组首项的主语和按顺序取出的关系项作比较。另列覆盖率、给出结果时的精度、命中起点和关系及长度的次数。真实深度仅用于事后分组。按条另列首问、所有问法均中、至少一个问法命中三类计数，其中最后一项仅表示事后上界。多问法决策要求同一完整输出获得至少两票且超过所有输入问法的一半，弃权也占分母。没有足够票数则整条弃权。此口径与单问法分开。输出仅为汇总和按问题顺序计算的 SHA-256，无逐条预测或原始数据。以上均为解析指标，不能替代编辑后答案、记忆持久性或迁移效果。

```sh
P=tools/hcsn/mqtext_20261228
python -B "$P/test_frontend.py"
python -B "$P/evaluate.py" "$SOURCE" --dev
# 实现提交冻结后才可执行
python -B "$P/evaluate.py" "$SOURCE" --heldout
```

|冻结文件|SHA-256|
|---|---|
|dataset.py|1641811c3a95f0eb98817c0a3e0b2122e455c5d7e38c79cbeb26ea56bb731289|
|evaluate.py|ac5875f69ba241820ba8aac636a4f8dcd156aa43d71297303f3765e6e5327f52|
|frontend.py|d753f4e03141b1c7403516061ae059abf90c83a80111283b9fa3807d8d20b007|
|test_frontend.py|1932f10110ce24c99df6478fc5f219885b1ef2da2ef0800b4af779a9eb0995d4|
|DEV.json|77d5a17aec43c0708ac11390d00ef8a54f9f6577ef85663136da578a152554dd|
