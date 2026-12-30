# 四事件词汇场的迁移验收条件

本次先看过 [SNIPS test](https://github.com/monologg/JointBERT/tree/00324f60dda4a491b2913bc3065ae93966caea3f/data/snips/test) 的全部标签和错误例子。它现在是开发依据。按英文词义补足气象、餐厅评价、播放列表、影视作品和放映时间等类别，避免使用作品名与样本编号。手填[增量](weights/intent_overlay.json)后只允许分别评估父代、这一个候选和直接加和对照。没有拟合权重。不会按后续数据的结果改写本次阈值。

第二批指定为同一仓库的 [SNIPS dev](https://github.com/monologg/JointBERT/tree/00324f60dda4a491b2913bc3065ae93966caea3f/data/snips/dev)。在提交这份文件前只查了第二批数据的树、对象标识与大小，没有在本轮读取第二批语料或标签。它属于公开老基准，与第一批同源，不是全新知识、跨来源或域外泛化的检验。

## 验收

- 两批分别要求净增加至少 14 条正确分类、使原正确答案变错的数量不超过 7 条，并且按原始顺序配成的两项全对数不得降低。每批都要通过，才作为新默认候选提交进一步验证。失败保留初始读出。该门槛是本次研究选择。
- 另报规范化后与第一批相同的行数及剔除后结果、逐类混淆矩阵、宏 F1、配对分歧精确二项统计。后者为描述量，不将等源语料当成实际用户的独立试验。
- 收到增量的表只改变词汇行。阈值、两个时间半段、父代、21 通道、时钟、HIA 两级投票和优先级全部固定。每条两段合计 28 个符号需逐项解回。若输入符号不变却改变输出、出现解码错误或与直接旁路不同，脚本报错。没有任何输入通向设备。

[运行程序](intent_patch.py)用 [工作台](WORKBENCH_ZH.md)的三个原始文件作为 ROOT。先只读 seq.in 封存预测，再用 label 计分。程序不会覆盖已存在的封存和权重文件。去掉 --native 可在同一工作台上使用解释器。

~~~sh
python intent_patch.py --root "$ROOT" --native seal known "$TEST" "$OUT/known.json"
python intent_patch.py score "$OUT/known.json" "$TEST"
python intent_patch.py --root "$ROOT" --native seal next "$DEV" "$OUT/next.json" --previous "$TEST"
python intent_patch.py score "$OUT/next.json" "$DEV"
python intent_patch.py --root "$ROOT" write "$OUT/edited.npz"
~~~
