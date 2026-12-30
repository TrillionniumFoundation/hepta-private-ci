# 直接编辑组与保留组实物对照

本批新增 22 个 Git 对象，压缩合计 5,227,752 字节。来自 [固定分支的编辑实验](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/04968cc615f6a8c86e3ce501bb37bf53e34e0823/qualification/hcsn_research_20261127/edit)，包含 21 个笔迹 ZIP 和一个语音物理误差 ZIP。只处理 84 个笔迹模型、拟合记录、预测、测试结果成员和三个独立物理误差数组包。笔迹 ZIP 另有 84 个非目标成员，只核所在容器的 Git 身份与目录结构，未解析正文。未读取个人标识数组、未反序列化 pickle、未执行历史代码或重训。

## 直接编辑没有被采纳

[原试验协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/04968cc615f6a8c86e3ce501bb37bf53e34e0823/qualification/hcsn_research_20261127/edit/pen/PROTOCOL.md) 包括有监督前缀教师、岭回归求解和开发集选择。direct 即使不依赖反向传播，也有训练数据依赖。

| 方法 | 107 命中 | 211 命中 | 431 命中 | 平均正确率 | 平均 Brier |
|---|---:|---:|---:|---:|---:|
| direct | 2,856 | 2,832 | 2,861 | 81.47% | 0.78956 |
| keep | 2,856 | 2,832 | 2,861 | 81.47% | 0.78956 |
| shuffle | 2,856 | 2,832 | 2,861 | 81.47% | 0.78956 |
| bp | 2,894 | 2,855 | 2,911 | 82.52% | 0.78049 |
| raw | 2,852 | 2,852 | 2,852 | 81.53% | 0.80228 |
| gru | 3,159 | 3,153 | 3,181 | 90.46% | 0.73917 |
| rbf | 3,208 | 3,208 | 3,208 | 91.71% | 0.76934 |

每格分母都是同一批 3,498 条官方测试轨迹。通过原始分数的最大值和 softmax 后平方误差逐例复算，21 份结果的正确率全部一致，Brier 最大差为 2.12×10⁻¹⁰ 以内。直接组和打乱标签组在三个种子上均选中与 keep 相同的保留候选，隐藏层变化量均为零。每对完整序列化文件的摘要不同，然而所有裸存储块的内容和 34,980 个分数逐数相同，预测压缩包摘要也相同。因此不能把这组成绩用作已接受有效编辑的证据。bp 在三个种子分别改变 171、185、184 个测试决定。

还用这 21 份预测中完全相同的类别序列，对照前批两个种子八个相位分支的最终存档分数。重算的 16 份命中数与各自记录相同。这一核对只使用分类数值，未接触训练数据或新增受试者。

## 物理误差降低，任务仍可能退化

[配对协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/04968cc615f6a8c86e3ce501bb37bf53e34e0823/qualification/hcsn_research_20261127/edit/publish_alignment/ALIGNMENT_PROTOCOL.md) 的另一个任务比较 1,000 个语音条目。以每个种子的 keep 为基线，从压缩的配对记录重新计算以下数字。物理指标是相对于真类物理模板的漂移均方误差。

| 种子与方法 | 物理误差下降数 | 错转对 | 对转错 | 净命中变化 |
|---|---:|---:|---:|---:|
| 107 direct | 1,000 | 37 | 17 | +20 |
| 211 direct | 1,000 | 29 | 23 | +6 |
| 431 direct | 0 | 0 | 0 | 0 |
| 211 unconditional | 1,000 | 3 | 4 | −1 |
| 431 wronglabel | 1,000 | 10 | 11 | −1 |

107 和 211 的 direct 改善了所有条目的物理误差，却分别破坏 17 和 23 个旧正确项。即使排除错误标签，211 的无条件候选还显示逐项物理误差下降不蕴含总命中数增加。物理指标适合作为诊断依据，编辑采纳门仍需在冻结任务上逐项检查新伤害，并保留回滚能力。

```sh
python3 -I -B history_penaudit_index.py ledger.jsonl history_batches_9366.json --output local-map.json --inventory gaps.json
node history_penaudit.mjs local-map.json cache output.json
```

脚本内还固定复用上一批十个测试分片的 Git 标识，只计入前批覆盖。