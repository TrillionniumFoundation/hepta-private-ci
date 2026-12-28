# 四组合计 96 个站代的事前记录

[原方案](METRO_DESIGN.md) · [历史重叠与四站复核](REG47_OVERLAP.md) · [采集](reg47_source.py) · [冻结](reg47_lock.py) · [总索引](reg47_lock.json) · [计分](reg47_score.py) · [测试结果](reg47_test.json)

本次还没有读取 ct66-47at 指定六条流的 C 计数。此前其他研究可能用过其中两站部分时间段，另报删除两站的结果。通过时钟过滤的前六站都入组。每站每代 A 有 336 题，B 有 504 题，未经遮蔽的总原始记录 129024 条，完整小时 32256。每个站代有 336 个定标差值。第一次采集由 Pocket4 完成，ROG 直接采集在缩短时间窗口后依然超时，采用同一份压缩传输的原始响应。两机均先核完整响应和规范化记录，再各做两次独立进程计算，全部 24 个文件共 646320 字节，逐份摘要一致。索引 SHA-256 为 `02dc2bb7191d335ea8964a18d656a99465627fee64825f92aa74f4aa2e5d12ff`。

|组别|可训练站代|混合块数 / 读标签|GEPA 块数 / 读标签|未取整混合在 B 验证段严格优于父本|第 2、3、4 代相对少一次更新有可见改变的站数|
|---|---:|---:|---:|---:|---|
|full 历史定标|24|1440 / 72576|1672 / 81648|20|5、6、5|
|fixed 固定 20|24|1440 / 72576|1644 / 80136|19|5、6、4|
|masked 历史定标加遮蔽|16|960 / 48384|1116 / 54504|12|5、2、1|
|both 固定 20 加遮蔽|16|960 / 48384|1088 / 52992|12|5、2、1|

完整两组每个站代均不超过外部方法两项访问成本。八个被遮蔽的站代有空块，保留父本和已有状态。遮蔽两组第 4 代在删去唯一产生改变的站之后，与少一次更新的 192 项映射处处相同，故继承严格改善已经不可能。其他两组只能说有机会改变预测。所有记录按日历保留，不能依 B 中已见的差异选组。历史尺度从 1 到 39。

|站点|四批阈值|完整历史|固定|遮蔽|固定加遮蔽|
|---|---|---|---|---|---|
|100009426|1、2、3、2|[记录](metro_full_100009426.json)|[记录](metro_fixed_100009426.json)|[记录](metro_masked_100009426.json)|[记录](metro_both_100009426.json)|
|100009428|22、24、33、33|[记录](metro_full_100009428.json)|[记录](metro_fixed_100009428.json)|[记录](metro_masked_100009428.json)|[记录](metro_both_100009428.json)|
|100047029|25、37、39、39|[记录](metro_full_100047029.json)|[记录](metro_fixed_100047029.json)|[记录](metro_masked_100047029.json)|[记录](metro_both_100047029.json)|
|100057316|3、3、3、3|[记录](metro_full_100057316.json)|[记录](metro_fixed_100057316.json)|[记录](metro_masked_100057316.json)|[记录](metro_both_100057316.json)|
|100057319|16、21、28、20|[记录](metro_full_100057319.json)|[记录](metro_fixed_100057319.json)|[记录](metro_masked_100057319.json)|[记录](metro_both_100057319.json)|
|100057320|17、16、19、17|[记录](metro_full_100057320.json)|[记录](metro_fixed_100057320.json)|[记录](metro_masked_100057320.json)|[记录](metro_both_100057320.json)|

主组、等权重置、少更新一次、旋转、无惩罚、两个单中心、GEPA、十块最优、六个单头、二选一及 Jeffreys 共 17 个映射。每个站每个设定，第 g 代都核对所有 1 到 g 代的映射，合计 24 × 10 × 17 × 192 = 783360 个位置。记录中的 validation 和 parent 是未取整的验证损失分子，除以 W²D² 才是 Brier 之和。独立合成核验覆盖 18432 个取整值和 194 个异常包或输入。逐位重放只保证存下的预测可读。

在本目录运行以下命令。MASK 指向[上轮](NYC_LOCK.md)含 AB 子目录的目录。NATIVE 和 EXTRA 分别存放[原 HIA](lineage_native.json)与[新 HIA](metro_native.json)构建产物，WHEEL 沿用冻结的 GEPA 安装目录。采集会受公开记录后来变更和分页影响。

~~~bash
set -eo pipefail
python3 -B reg47_test.py "$EXTRA" | cmp - reg47_test.json
python3 -B reg47_source.py "$AB" AB fetch > "$MANIFEST"
python3 -B reg47_lock.py "$AB" "$MASK" "$WHEEL" "$NATIVE" "$EXTRA" "$NEW" | cmp - reg47_lock.json
for name in metro_{full,fixed,masked,both}_1*.json; do cmp "$name" "$NEW/$name"; done
~~~
