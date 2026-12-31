# CrossWOZ 取数规则，首次读取分卷之前固定

引用 Zhu, Huang, Zhang, Zhu, Huang (2020), [CrossWOZ](https://aclanthology.org/2020.tacl-1.19/)。使用 [原作者固定版本](https://github.com/thu-coai/CrossWOZ/tree/df82c9fdff91b9b130f2d6b89110d3870ba6260e/data/crosswoz) 原始 ZIP，按[候选冻结说明](cross_gate_zh.md)次序依次获取。只上传聚合计数。评的是自定义剩余会话长度预测。监督信号来自后续用户段数，原标注任务得分没有可比性。

只取 messages 的 role、content。按分卷内 JSON 记录顺序逐条处理。每个新 usr 连续段增加一次计数 n。只用最近的用户消息和当前系统消息标记收尾、提问及完成语义。保留四个进度区间，以第 2、5、8 段为分界。中文词表、空白移除、字面问号以及额外划分见 [cross_source.py](cross_source.py)。地址规则预先用中文定义，故可测算法跨语言复用，不能声称无词典迁移。完整角色和原文序列跨分卷按首次出现去重，去重结果从不进入地址。公式为

    i=8·(4·用户收尾+2·系统收尾+提问)+2·进度+细分

提问时细分为字面问号，否则为完成词。标签是全段结束后，累计用户段数相对当时数量增加至少一段或三段。分卷号、对话号、目标、系统状态和剩余长度不作为模型输入。训练九窗、开发两半、测试一次，分界和判据固定。文件长度、Git blob 摘要、消息字段或记录数不符则停止并另记偏差。亲代进度强度、固定子强度、候选与接受条件沿用 [dacf736](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/dacf7368d9cee044b1ef564ccd75224c1d1f0edc)。

```sh
python3 -IB cross_source.py --selftest
node cross_gate.cjs selftest
python3 -IB cross_source.py train "$RAW/train.json.zip" > train.json
# 训练表独立提交后
python3 -IB cross_source.py dev "$RAW/train.json.zip" "$RAW/val.json.zip" > dev.json
# 开发审查独立提交后
python3 -IB cross_source.py test "$RAW/train.json.zip" "$RAW/val.json.zip" "$RAW/test.json.zip" > test.json
```

本节点仅在同一台桌面 CPU 运行了人工合成的抽取与三阶段审查，两个程序均通过。生产测试需另用独立数据，且要检验真实计算预算和信息等价。
