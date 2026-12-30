# MTOP 复验否决了 5 个地址的跨来源增益

**在未用于该修改的另一个英文来源，五个额外地址只改变 9 次决策，9 次都把正确的提醒改成拒绝。** 其中 test 3 条，train 6 条。eval 无变化。三批分别有 3、8、0 条触及五项之一，部分请求本已拒绝。没有一批降低误收。拒绝自动晋级，保留原父。与[九组回放](../veto_repair/README_ZH.md)不同，这次作为预先指定的主候选单独检验。

使用[事前方案](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1512e72ff2606df4a2e111b3a42cad7a41fca0bc)约定的三个领域和拒绝。下表计三对象或应拒绝判断正确的总数。表层重叠是与先前 CLINC 和 MASSIVE 英文分词相同的行数。全部保留。

|分区|请求|旧表层重叠|父版|未修复|最大保护|一次支持|两次支持|新动作场|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|eval|2235|23|2143|2139|2143|2143|2143|2113|
|test|4386|46|4204|4190|4195|4201|4201|4159|
|train|15667|186|14952|14905|14920|14946|14946|14757|

test 中，父版在闹钟 397/418、提醒 565/613、天气 405/487 上正确，另有 31/2,868 个误收。两次支持版的提醒降到 562。新动作场则为 393、534、396，误收 32。相同动作词场下 HCSN、静态及手写 Transformer 三对象总数相同。这种粒度会隐藏动词差异。不能据此推断三者解决动作与时间的能力相同。

[代码](evaluate.py)逐条调用父 HCSN，仅在增量地址命中时重跑子版。每项触发都验证拒绝，未触发时沿用[局部等价证明](../veto_repair/README_ZH.md)。[分项与摘要](RESULTS.json)列出混淆表和触达数。许可按原包 LICENSE.txt 为 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。数据和出处见[协议](PROTOCOL_ZH.md)。只发布聚合结果，无原始请求。进入本目录，TMP 同九组回放，SOURCE 指向原始 MTOP zip 文件。

~~~sh
set -eo pipefail
OPENBLAS_NUM_THREADS=1 python -B evaluate.py "$SOURCE" "$TMP" | cmp - RESULTS.json
~~~
