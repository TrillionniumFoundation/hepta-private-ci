# 六次逐坐标改写与代际得失

预定的[训练内试探协议](SHEET_EDIT_PLAN_ZH.md)及代码在 [1ad2de31](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1ad2de3193372c7a9385a9ff4c92e1ec7b0ecd92) 固定后执行。仅 TRAIN，333 张提议表、359 张核对表。**主路径六代的训练内整段和逐问准确数连续增加，但逐问保护六次都没通过。** 不据此声称能在未见表或另一任务上稳定增长。保留[完整提议与两组得失](bounded/edits.json)、[每代参数与预测摘要](bounded/generations.json)及[严格路径](strict/generations.json)。各版本的真实浮点赋值在对应的 gN_weights.json，含三档投影和 4096 个地址计算的摘要。没有公开题面、逐条预测或位置真值。

|版本|写入的系数和增量|试探|逐问正确|改对 / 改坏|整段全对|改对 / 改坏|
|---|---|---:|---:|---:|---:|---:|
|seed|[父版](initial_weights.json)|0|5033|—|602|—|
|[g1](bounded/g1_weights.json)|scope.pronoun +8|168|5072|43 / 4|617|15 / 0|
|[g2](bounded/g2_weights.json)|answer.sort +8|166|5091|30 / 11|632|16 / 1|
|[g3](bounded/g3_weights.json)|ask.person +8|164|5118|29 / 2|638|7 / 1|
|[g4](bounded/g4_weights.json)|cell.ambiguity +8|162|5131|14 / 1|644|7 / 1|
|[g5](bounded/g5_weights.json)|measure.time −8|160|5137|8 / 2|647|3 / 0|
|[g6](bounded/g6_weights.json)|measure.order −8|158|5167|42 / 12|659|14 / 2|
|[严格首代](strict/g1_weights.json)|measure.predicate +8|168|5037|4 / 0|605|3 / 0|
|严格再尝试|[无合格改动](strict/edits.json)|166|5037|0 / 0|605|0 / 0|

表中改对、改坏均相对各自上一版。主路径第六代相对 seed 逐问 161 得、27 失，后续问 145 得、25 失，整段 62 得、5 失。按表的整段净增有 45 胜、4 负、643 平。六代共 978 次候选轨迹，每一候选评分 4,257 段、12,276 问，同一训练数据反复试探，不能将其当作独立证据。严格路径 334 次。两路每个接受版本均经物理投影和双态推进重放，与解析试探输出逐字节相同。重放是实现检查，不能将全部统计增益归因于双态单元。

在研究目录的 results/sqa 下准备好[固定 TRAIN](ROW_CLOCK_ZH.md)。重建的 seed_weights.json 与父版参数文件相同。

~~~sh
node sheet_edit.cjs "$WORK/train" "$WORK/bounded" bounded
node sheet_edit.cjs "$WORK/train" "$WORK/strict" strict
cmp "$WORK/bounded/generations.json" bounded/generations.json
cmp "$WORK/strict/generations.json" strict/generations.json
~~~
