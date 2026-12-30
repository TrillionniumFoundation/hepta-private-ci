# MultiWOZ 2.2 八字段盲评分协议

开发评分器时仅查看 [MultiWOZ 2.2 固定版本说明](https://github.com/budzianowski/multiwoz/blob/fe0c8e65cfcd8462bd33c86e35f21addc84ca82b/data/MultiWOZ_2.2/README.md)、对应 schema 和 `woz_meta.json`，使用手造状态测试。未读取真实 MultiWOZ 对话、预测、标注或外部评测结果。指标只衡量八字段状态重建，不代表完整对话状态、授权或服务完成。

## 固定目标

按如下次序投影每个 USER 的全部 frame.state.slot_values。同键原始字符串候选取并集，去重且忽略顺序。空列表没有候选。保留 dontcare 和其他原始写法。每个键只预测一个字符串，逐字等于任一候选即命中，不折叠大小写或做时刻换算。

| 域 | 纳入字段 |
|---|---|
| 餐厅 | restaurant-bookday、restaurant-bookpeople、restaurant-booktime |
| 酒店 | hotel-bookday、hotel-bookpeople、hotel-bookstay |
| 火车 | train-day、train-bookpeople |

主指标为 `panels.nonempty` 中完整字典命中数除以该面板 USER 数。预测键集合必须恰好相同，每个值都要命中。真值不在八字段内的键不参与，预测额外键一律计错。参考状态直接来自当前 USER，不从前轮补缺。每段对话开始把上一参考状态置为空字典。

| 面板 | 统计条件 |
|---|---|
| nonempty | 参考投影非空 |
| first_nonempty | 该对话第一次参考投影非空 |
| changed_nonempty | 参考投影非空且与上一 USER 的投影不同，包含首次非空 |
| changed_after_first | 上一项排除该对话第一次非空 |
| changed_any | 任意改变，含状态清空 |
| all | 所有 USER，空对空计正确 |
| outside | 投影为空，emitted 为报出任意键的回合数 |
| restaurant、hotel、train | 该域参考投影非空，仅在本域前缀内比较预测与参考 |

各面板可重叠。新增或删除候选写法也算状态改变，不能把改变次数直接解释为用户改意图。域面板分别投影，某一域完全正确仍可能在主指标上因其他域错误失分。搁置时输出空字典，保留该 USER 在分母中的位置。

## 字段核算与配对

每个面板提供 n、dialogues、arms 和 paired。arms 每臂返回 exact、accuracy_percent、keys_exact、emitted 及字段统计。真值字段数等于 matched_fields、wrong_value_fields、missing_fields 之和。预测字段数等于 matched_fields、wrong_value_fields、extra_fields 之和。键同值错只算错值一次。顶层 fields 对八个字段逐项统计全部 USER 的出现、正确、漏报、额外和错值。未知预测键另计 unknown_fields，并包含在额外字段中。

所有非 latch 臂分别与 latch 在同一批回合配对。improved 表示 latch 错而当前臂对，declined 为相反方向，另列 both_exact 和 both_wrong。差值 delta_count 为改善减退化，delta_pp 为除以该面板 n 后乘 100 的百分点差。

不把同一对话内的多轮视为独立样本。每个面板仅取其中有贡献的 D 段对话，用 Python Random(20261229) 独立初始化，重复 4,096 次，每次有放回抽取 D 个对话编号。各臂共用抽样权重。若对话 i 含 nᵢ 个入选 USER、配对净改善 dᵢ，抽中 wᵢ 次，则重采样统计量为 100Σwᵢdᵢ/Σwᵢnᵢ。按升序第 103 和 3,994 个值给出 95% 百分位区间 ci95_pp。空分母为 null。所有对话净差为零时区间直接返回 [0,0]。此区间刻画该面板按对话抽样的波动，未做多重比较校正，不能代替新来源验证。

## 固定输入和调用

从含 `woz_meta.json` 的目录执行 `python -B woz_grade.py --specs "$SPECS"`，只核对 README、schema、文件清单和合成断言。自测含 3 段合成对话、9 个 USER、6 个非空目标。脚本 CLI 没有对话目录参数。

模型预测应先另行封存。评分时采用以下内存接口。

```python
from woz_grade import grade
report = grade(split, root, arms)
assert report['uids_sha256'] == sealed_uids
primary = report['panels']['nonempty']
```

split 为 dev 或 test。root 下含 `data/MultiWOZ_2.2/{split}/dialogues_001.json` 和 `dialogues_002.json`。arms 为臂名到整批预测的字典，必须包含 latch，各臂每个 USER 一项完整的字符串字典，按文件编号、原对话索引和原回合索引顺序排列。评分器先在内存复制所有预测，再核对数据文件字节数和 Git blob 标识。行数不符即报错。每个 UID 取 `SHA256(f'{commit}/{path}/{di}/{ti}'.encode())` 的小写十六进制，path 为清单中的相对路径，di 和 ti 为各自从零开始的原始索引。逐个拼接全部 USER 的 UID 后再取 SHA256。调用方应与预测端封存摘要核对，仅通过行数校验无法发现错序。

输出只有聚合和来源摘要，不保留逐条状态、原话或预测，不执行设备及服务操作。独立预测流程仍需隔离标注并保证只使用当时可见的信息。
