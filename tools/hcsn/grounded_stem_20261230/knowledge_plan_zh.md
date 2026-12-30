# 关系权重的独立问答试验预案

本预案、代码、手填事实、开发结果和来源清单应在任何指定测试文件正文拉取之前共同固定提交。开发只读了两库的许可、说明、类型声明和 Git 元数据。未针对外部题目调整覆盖表。手填知识仅为作者的先验假设，无法排除语言模型训练曾见公开资料。独立性限于本轮固定后的读取和不反向拟合。

## 来源与分离

1. [uberspot/OpenTriviaQA](https://github.com/uberspot/OpenTriviaQA/tree/dcc1cdf36c2985ed5c849d1f2265c5041ffcdfb9)，`categories/geography` 和 `categories/world`。来源仓库 [CC BY-SA 4.0](https://github.com/uberspot/OpenTriviaQA/blob/dcc1cdf36c2985ed5c849d1f2265c5041ffcdfb9/LICENSE)。两个分类分开计算，保留顺序及重复。回答时只给 #Q 的首行问题，不给类别、选项、编号、正确项或其他问题。保留原语言，做空白、HTML 实体、字形等规范化。手填实体名称或固定别名与整条 ^ 标注规范化后精确匹配。额外报告只认首名称的结果。
2. [Annexare Studio Countries](https://github.com/annexare/Countries/tree/dde274bc50cd65f64d7b9fa92143cd7521f635ef)，`dist/countries.min.json`，[MIT](https://github.com/annexare/Countries/blob/dde274bc50cd65f64d7b9fa92143cd7521f635ef/LICENSE)。只作独立结构化真值，不写入任何预测参数。使用全部地区，不依据答题表现筛选。源将单一首府映射到地区，再分别询问主要大洲、一个币种和一种语言，外部目标为该地区的字段。问题是预先固定模板生成的，检验未写入的组合关系。不能把它标为外部自然多跳问答。

详细提交、路径、字节数、许可文件和 Git blob 在 `knowledge_sources.json`。只保留聚合结果，不能提交原始资料、对话、题目、选项、逐项标签或分项预测。若源文件缺失、身份或格式不符，保留失败，不换来源、减量或排除难题。两个来源的标签定义、时间和地理惯例可能不同，仍按各自来源判分。未经核验的现实真伪不作为结论。

## 预先固定的指标和开发判据

* 自然问句报告每个分类的全部 #Q、仅含 `capital(s), currency/currencies, continent(s), language(s), monetary, money` 之一的固定线索子集、该子集中参考答案未逐词完整出现在题面且格式有效的子集，以及系统计划两跳的诊断子集。最后一项不作为资格分母。固定线索用单词边界。重复按规范化题面计数，重复题照计。格式错误包括无唯一非空 ^ 答案或题面为空。格式错误在全量和线索集合内按未命中处理，单列数量并使该来源资格失败。未作选择题猜测。没有合规答案时拒答。
* 每个集合的 n 是问题数，given 是作答数，right 是精确命中数，canonical 只认主名称。覆盖率为 given/n，全量准确率为 right/n，作答精度为 right/given，零分母未定义。自然问句主判据在两个分类分别对去掉答案明示的固定线索子集要求至少作答 20 次，作答精度不低于 70%，全量准确率不低于 20%，正确数严格高于频次与移位两个对照。该线索集合可能含其他类型问题，是预设的宽口径，不能事后缩成“可解问题”。
* 结构数据按存在非空输入和目标的记录分别计算五种单跳、三种两跳，以全部可构题行作分母。缺字段按关系汇总。另列手填地区代码交集，交集不参与门槛。城市名按冻结别名比较，地区、大洲和币种语言按对应代码比较。来源多值币种或语言接受列表中的任一项。主判据要求三种两跳各自全量准确率不低于 70%，至少比同语义槽的频次对照高 25 个百分点，并严格优于移位对照。若两跳题实际只激活了一跳，则该题按拒答计。
* full 为带守卫的直接字段读出，raw 去掉额外语法守卫，single 禁止第二次读，majority 在相同解析后按最终关系槽选择全词典中最频繁的可解目标，平票取最小 ID，shift 把首地址循环移动一格后仍用原关系链。后两项不读测试答案。单跳上 single 与 full 相同。两跳上 single 必然拒答，只用于证明机制依赖，不视为强推理基线。多数类法使用模型中固定的边频率，不使用外部标注。自然题与组合题都过才建议继续做物理和外部复核。这是本实验自定门槛，不改变仓库的任何资格条件。
* 每条路径只读冻结表。外部答案不回写，不运行训练，不在线调参。两种纸面机制的合成检验见 `knowledge_design_zh.md`，没有把 HoReN、RLSEdit 原实现当成复现基线。合成 93 组交换不是自然知识演进的证据。

## 复算

选择 Node 18 以上，外部输入为 GitHub 固定对象对应的原始 UTF-8 文件。评分器先构建词典和预测器，再校验三件输入的字节数与 Git SHA-1。开发入口运行自造记录的端到端评分夹具。命令均在本目录运行。

```sh
node knowledge_cli.cjs dev
node knowledge_cli.cjs score GEOGRAPHY WORLD COUNTRIES
node knowledge_cli.cjs export NEW_SIGNED_INT8_FILE
node knowledge_cli.cjs score GEOGRAPHY WORLD COUNTRIES OPTIONAL_SIGNED_INT8_READOUT
```

默认评分使用理想投影的冷态模拟。最后一个参数仅用于匹配既有实体实测读出的矩阵，仍需独立的物理证据。V8 已执行开发核心、反例及合成评分夹具，尚未执行 Node 文件入口和实际外部打分。若出现环境引起的尾数差异，须报告差值及版本，禁止静默改写封存结果。
