# 连续脉冲模型的分层复核

[首次研究](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/010069a9574a328c8358e9f1c72dca55289f9641/experiments/continuous_spiking_network) 和 [后续研究](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/010069a9574a328c8358e9f1c72dca55289f9641/experiments/continuous_spiking_followup) 的阶段清单。新增 274 件 P，共 37,242,597 字节。另核对旧清册已有的 91 件清单 R，它们不重复计数。未运行原仓程序。每件 NPZ 均检查 Git 身份、ZIP 结构、CRC、NPY 类型和形状。

* 其中 178 件、36,182,016 个解包字节只有无符号字节数组。此次尚未用分片描述恢复其完整张量。报告将这些存储字节计入 numeric_words，不能将该字段当作参数量。
* 其余 96 件包括完整快照、训练数组、求值记录等。清单给出外包装和每个内部张量摘要时，按原偏移重组全部区段，再验逐项长度、形状、数值和摘要。成功还原 47 个检查点，合计 784,170 个在档数值，多次运行和不同候选不能累加成单模型参数量。均记录正的选中步数。标准宽度组主干存储 8,608 个值，其中名字带 raw_ 的物理变量为 224 个。重放仅证明存在对应字节及结构。
* 13 份前缀对照含 10,240 次前缀决策、62,464 个 logits。全序列和增量实现的在档输出逐数值相等，最大差 0，改判 0。它支持有限集流式一致性，不能证明连续动力学、跨设备等价、未见输入正确率或响应时延。
* 10 份已配齐的最终预测直接重算正确率、交叉熵及同序标签下的种子间分歧。后续研究多模态选择机制组 5 份预测平均准确率 18.83%，多数类约 10.16%，同题十对种子间分歧 77.56%。这与前缀计算一致性可以同时成立。合成机制组尚缺一份，此处 4 份的 49.02% 不能当作完整研究均值。未导出样本、个人或分组标识。

## 重放与合并

先用旧清册复算累计机器位图。第二行核对各类别成员的 Git 标识集合，重建本段无路径的 P、R 映射。第三行需这些原件的只读缓存和 history_probe.mjs。V8 运行的解析函数与重放脚本相同，Node 入口另经语法检查。原件仅按 Git blob ID 取用，输出文件须为新路径。

~~~sh
python3 -I -B history_batches.py "$LEDGER" history_batches_6495.json
python3 -I -B history_spiking_stage.py "$LEDGER" history_batches_6495.json --output /tmp/spike-map.json
node history_spiking_stage.mjs /tmp/spike-map.json "$CACHE" /tmp/spike-repeat.json
cmp /tmp/spike-repeat.json history_spiking_stage.json
~~~

累计机器 6,495，单独的 R13096 和 R17809 再加两件。旧基线 22,184，加 R 6,497、P 1,799、C 266、T 256，共 31,002／44,762。未核 13,760，分为 R 3,678、P 8,147、未入上述队列 1,935。数字按独立 Git 内容去重。计入的核查深度从归档外层到逐项结果复算不等，不能据此声称全仓内容已查完。
