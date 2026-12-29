# 视频 V2 的独立逐窗口核算

[主线固定输入](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f778b75abdfa0d370d7958394f1b8ece5211d77e/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/actual/results/QUALIFICATION.json)含四个训练臂、各五个验证点及六套测试读出。我们在独立的 JavaScript 进程复算 11,968 个单窗口单时距 MSE 项，逐组匹配连续 17 个窗口的四时距指纹与 capture，核对最早最小验证点、同 seed 批次摘要与报告中的功能检查。单项汇总最大偏差为 6.94×10⁻¹⁸。未重新解码、执行上游模型或读取私有权重。

上游用 AdamW 训练 4 组模型，每组 400 步。两个 HCSN 选中第 400 和 200 步，两组 MLP 均为第 400 步。这项结果更新 V2 的资格，保留 V1 在 step 0 结束的历史。不能将这些检查点当作三档直接填写权重的结果。

| 两个 seed 等权 | 相对差值 | 获胜片段 /6 | 去掉任意单段后 MSE 差值范围 |
|---|---:|---:|---|
| HCSN 减复制末帧 | −6.87% | 6 | −0.000765 至 −0.000643 |
| HCSN 减 MLP | +2.53% | 1 | +0.000126 至 +0.000342 |
| MLP 减复制末帧 | −9.16% | 6 | −0.001052 至 −0.000769 |

四个预测距离上 HCSN 的平均误差均低于末帧复制，也均高于 MLP。HCSN 在 libby 上胜 MLP，其余五段落后。以六个片段为单位翻转两两差值的符号，共 64 种，HCSN 对末帧与对 MLP 分别有 2 和 6 种绝对均值不小于观测值。此为补充敏感性检查，样本选取及成对可交换性没有独立证据，不给出总体推断。102 个重叠测试窗口不能计作 102 个独立片段。

对干细胞设计的影响是保留低成本残差基线，分别考察时间顺序、前帧的因果作用及状态续算。V2 没有同时比较已完成的三档直写模型，数据拆分也不同，不能从两个任务的百分比推导排序。

在研究分支根目录，以 FILE 指向上述固定输入的本地副本。脚本中先核验 SHA-256。核心复算在 V8 中直接运行，Node 入口供离线读取。

```sh
node tools/hcsn/video_v2_arithmetic_20261229/review.mjs "$FILE" | cmp - research/hcsn_video_v2_arithmetic_20261229/RESULT.json
```
