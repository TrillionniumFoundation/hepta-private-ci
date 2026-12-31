# 逐轮、反序和双重核分的训练检查

这里是 [SQA 协议](SQA_PLAN_ZH.md)的 TRAIN 检查。只传入表和当前话语到每个推理状态。初版、主路径六次、严格首代各自带同组 7 条权重，逐一重建三档的 41 项浮点列和每列 4096 个读值。各问复用当前静态特征，状态和早先作答按臂隔离。第二遍将对话次序和各臂调用次序同时反过来，按原次序收回逐项输出。两遍字节完全相同。初版的四次预测及两路改写史中所有已经提交过的摘要完全匹配。

[18 臂预测封存](train18_predictions.json)中 seed 是初版，g6 为指定主版本，strict 是逐问无损要求的首代。static 不保留历史，previous 同时保留上一步的行与列，linear 用算术移位和系数点积，short 只取行二位列一位。带 seed_ 前缀的对照用初版权重，另有 rows 只留行历史、columns 只留列历史。所有对照按自身的预测推进。

|TRAIN|整段 / 4257|逐问 / 12276|
|---|---:|---:|
|初版|602|5033|
|第六代|659|5167|
|第六代无历史|417|4570|
|第六代上一轮|659|5163|
|第六代仅行|582|5036|
|第六代仅列|457|4729|
|第六代行二列一|659|5167|
|第六代算术|659|5167|

更改上一轮对照到第六代，42 问输出不同，4 问答对而原来答错，0 反转，整段无进步。行二列一和算术与相应完整版本逐字节相同。第六代有 31 问显示值多重集正确而坐标集合不正确，都算错。另见[应用回读](application/SHEET_APP_ZH.md)和[HIA 跨编码](SWITCH_TRAIN_ZH.md)。[JS 计分](train18_score.json)与[Python 独立复核](train18_review.json)核对 658 项，含转移、输出改变、整段或逐问改对改坏、精确符号检验及重复量。主检验需另待两区所有方案锁定、生成和封存。开发和测试区此时均未读。

## 复现

在本目录运行。WORK 和 TRAIN 用绝对路径，MODEL 为含代码的复现提交。这里只用提交身份绑定临时核算配置，不影响预测或计分结果。旧命令的输出目录须为空缺，原始材料留在私有工作区。JS 检查另含 120 项肯定、17 项预期拒绝。

~~~sh
node sheet_panel.cjs "$TRAIN/input.jsonl" "$WORK/output"
cmp "$WORK/output/predictions.json" train18_predictions.json
node sheet_checks.cjs "$TRAIN" "$WORK/output"
node sheet_lock.cjs seal "$MODEL" train "$TRAIN" "$WORK/output" > "$WORK/lock.json"
node sheet_lock.cjs paths "$WORK/lock.json" "$TRAIN" train "$TRAIN" "$WORK/output" > "$WORK/config.json"
python3 -I -B review/review_score.py "$WORK/config.json" > "$WORK/r.json"
node sheet_score.cjs "$WORK/config.json" "$WORK/r.json" > "$WORK/s.json"
cmp "$WORK/r.json" train18_review.json
cmp "$WORK/s.json" train18_score.json
~~~
