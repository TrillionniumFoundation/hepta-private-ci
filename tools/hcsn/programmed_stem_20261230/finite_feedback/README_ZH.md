# 总分提高 35 条，日历少答对 4 条，撤回 48 号子代

[六组权重](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b1bdc3f6ffed16e13e285424ddbe1033e164fe5f)、[动作权重及成对界](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a8ad7e405dd11aa1d9be238260313fa48741cd22)、[输出承诺与随机排列](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/85fc4ae3bfb0ee72af89f74863d096ce3730ad26)、[三批审查记录](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/aff107458f6db4c12b70d731017353ac2a003ccf)依次固定。公开文本与标签同文件，推理函数只接收文本，筛选只使用前缀标签。这是程序内分离，未提供独立盲审。许可和来源见[方案](PROTOCOL_ZH.md)。

## CLINC 对象级审查

六组 217 个地址有 63 个非空组合，经 HIA 合并 48,608 个标量。新动作场是候选 64。15,100 份输入有 312 份分歧。三次前缀 78、156、234 共用同一排列。前两次两种下界均保留父版。第三次各有五项通过初筛，都选 home 与 commerce。该版 43 项分歧已核 32 项，28 正、4 负。即使剩余全负仍增 13 条。[同时置信下界](BOUND_ZH.md)为 19 条。剩余 11 项实际全正。

点估计三次均选同一项。均匀随机选 64 项的全表净改进期望为 −31.09375。全表有 13 个候选同时满足净收益与五项保护条件，验证表为零。三批下界均未超出实测值。一次覆盖不能证明普遍有效。验全后不重选。按原类别只评三个对象和拒绝，动词不计分。

|清单和写入|闹钟|日历及提醒|天气|其他类别误收|范围外误收|总正确|
|---|---:|---:|---:|---:|---:|---:|
|train 父|91/100|535/600|88/100|98/14,200|1/100|14,915/15,100|
|train 48|91|531|88|59|1|14,950|
|train 新动作场|91|505|83|133|1|14,845|
|val 父|20/20|99/120|19/20|38/2,840|0/100|3,040/3,100|
|val 48|20|97|19|23|0|3,053|
|val 新动作场|20|99|19|37|1|3,040|

[全表](FINAL.json)含逐类损益。暂存版的 [HCF1 流](../closed_consumer/README_ZH.md)只编码独热 Q24，未向 Rust 传入请求、真值或分数幅度。15,100 条含 14,328 次拒绝、772 条提议，共产生 75,500 份原类型收据。在 7,550 处断开后只编码后缀 7,550 条。全程、恢复与独立核对一致。[索引](INDEX.json)针对随后撤回的版本。没有实际执行请求。

## MASSIVE 六个复用视图

[开发](../action_field/README_ZH.md)只用已见英、简中 test。以下六列已用于其他实验，三列 train 为相同题号的不同语言，繁中沿用旧 120 项预转换。按[原分区定义](../transport_eval/PROTOCOL_ZH.md)比较。

|分区|原时钟|新时钟|正例数|误收 / 负例|静态|手写 Transformer|去 θ|同一时间提取器下带标注整句全对|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|en-US-dev|323|353|470|11 / 1563|351|349|353|110→127|
|en-US-train|1752|1959|2651|62 / 8863|1944|1937|1959|599→679|
|zh-CN-dev|292|333|470|17 / 1563|333|332|333|94→110|
|zh-CN-train|1677|1973|2651|56 / 8863|1973|1966|1973|553→676|
|zh-TW-test|345|409|654|21 / 2320|410|409|409|79→95|
|zh-TW-train|1392|1608|2651|66 / 8863|1612|1613|1609|326→430|

三组满足覆盖至少 70% 且范围外误收不超过 1%。两组繁中均未达 70%，简中 dev 误收超标。五组去掉 θ 逐句判决相同，繁中 train 去掉 θ 多答对一项。无一组通过全部机制对照。三个 train 的域外日期时间误提由 9、10、11 到 16、14、26。详见 [ACTION.json](ACTION.json)。

## 复验

TMP 有[源文件 data_full.json](../cross_intent/SOURCES.json)，尚未生成判决文件。DATA 同[六视图](../transport_eval/README_ZH.md)。CHECKS 含[七个固定 Rust 模块](../organ_bridge/README_ZH.md)，按标准路径组织。环境为 Linux x86-64、Python 3.12、NumPy 1.26.4、原生 HIA 与离线 Rust。

~~~sh
set -eo pipefail
export OPENBLAS_NUM_THREADS=1
python -B weights.py | cmp - WEIGHTS.json
python -B test_bounds.py | cmp - CHECK.json
python -B propose.py "$TMP" train "$TMP/ff-train.bin" TRAIN_LOCK.json | cmp - TRAIN_LOCK.json
python -B propose.py "$TMP" val "$TMP/ff-val.bin" VAL_LOCK.json | cmp - VAL_LOCK.json
python -B partial.py "$TMP" | cmp - PARTIAL.json
python -B grade.py "$TMP" | cmp - FINAL.json
python -B action.py "$DATA" | cmp - ACTION.json
python -B index_cell.py "$TMP" "$CHECKS"
~~~

最后一项比较帧摘要、分桶、恢复及索引链，工具版本另记。若省略判决命令的最后一个参数，会生成新顺序，不能与原 PARTIAL 混用。
