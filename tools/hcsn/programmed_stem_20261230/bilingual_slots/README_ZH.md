# 中英文闹钟与日历草稿

[冻结入口](__init__.py)消费上游已给定的六个标签，检查文本中的对象、动作和时间约束。返回的 `draft` 仅供离线查看。另有[纯内存沙盒](sandbox.py)可在虚构记录上模拟读写与撤销。没有日历服务、设备、网络、权限、消息发送或定时调度接口。所有回复均携带 `authority="DENY_ALL"` 和 `executed=False`。

本目录编写和自测只使用手工规则与构造句。未访问 MASSIVE 原始语料、分区或结果。[本地冻结记录](LOCK.json)绑定初始代码和权重。冻结后发现的一条反例、附加防错及其测试分别保留。

## 调用

从研究目录运行。`parse` 接任务标签，`consume` 接 [bilingual.cell.draft](../bilingual/cell.py) 的输出。后者要求上游明确拒绝授权且未执行，不能通过字段传入动作能力。这里的手工例子不涉及上游 HIA 实跑。

```python
from bilingual_slots import parse, consume

ctx = dict(now="2027-01-04T10:00:00+08:00", timezone="Asia/Shanghai")
a = parse("alarm_set", "明天早上七点叫醒我", **ctx)
b = consume(dict(task="alarm_set", hia_calls=0, authority="DENY_ALL", executed=False),
            "Set an alarm tomorrow at 7 am.", **ctx)
assert a["draft"] == b["draft"]
assert a["draft"]["start_utc"] == "2027-01-04T23:00:00Z"
assert parse("alarm_set", "Wake me in 15 minutes.", now=ctx["now"])["draft"] is None
```

|输入|处理约定|
|---|---|
|alarm_query、calendar_query|可无日期查询整个对应类别。指定日期或时刻时需要时区|
|alarm_set|明确日期和时刻，或给出相对延迟，不自动改成下一个早晨|
|calendar_set|日期时刻或相对延迟、标题以及明确时长或同日结束时刻|
|alarm_remove、calendar_remove|需要标识符、精确标题或完整日期时刻中的至少一项，沙盒还须唯一命中|
|其余标签，包括 weather_query|超出能力范围，直接否决|

`status` 可为 `draft`、`review` 或 `veto`。只有第一种返回非空 `draft`。`slots` 和 `spans` 是诊断信息，即使存在矛盾也可能包含部分数值，不能单独用作已通过的草稿。偏移采用 Python 字符索引，起点包含，终点排除。`review` 列出缺失或未决项，`veto` 列出冲突或不支持的请求。文本最长 1024 个可打印字符，标题最多 96 个 UTF-8 字节。

## 直接赋权

[编译器](weights.py)把 254 条中英短语编为 [254×11 整数矩阵](WEIGHTS.json)。每一列对应一种对象、操作或约束。命中的短语按列取最大权重，不靠同词重复抬高分数。门槛为 10。引号标题、标识符、日期、时区、时长和钟点依次识别并遮住，再核查其余词项。字段通道还有 10 个手工置信权重，低于门槛时转入核实。没有训练数据、梯度优化或概率校准。

[解析器](parser.py)要求请求和给定任务的对象、动作一致。识别到反向动作、否定、选择关系、其他外部任务或批量变更时否决。周期重复、约略时间、改期等未完整支持的约束要求核实。引号内文字不会再次作为操作信号。普通标题依赖有限的名称和会议短语语法，无法保证识别所有修饰语、条件或多重否定。

局部编辑不覆盖默认矩阵。以下两项分别把创建动作和时间字段从有效区降至 9 分。

```python
from bilingual_slots import Parser

ctx = dict(now="2027-01-04T10:00:00+08:00", timezone="Asia/Shanghai")
s = "Set an alarm tomorrow at 07:15."
assert Parser({("set", "set"): 9}).parse("alarm_set", s, **ctx)["status"] == "review"
assert Parser(field_edits={"clock": 9}).parse("alarm_set", s, **ctx)["status"] == "review"
assert Parser().parse("alarm_set", s, **ctx)["status"] == "draft"
```

## 时间语义

[时间模块](temporal.py)只使用显式参数及本机时区数据库，不读取主机当前时间或设备位置。

* `now` 接受带偏移量或 Z 的 ISO 参考时刻。相对日期和延迟必须有参考时刻。传入参考时刻时，已过去或正好等于该时刻的新建请求会被否决。绝对时间未传入 `now` 时不判定过去或未来。
* `timezone` 取有限名单内的 IANA 时区、受支持的中英文别名、UTC 或明确的 UTC/GMT 偏移。参考时刻的偏移不自动作为目标时区。上下文和文本中不同的规范时区名一律按冲突处理，即使某时两者偏移量恰好相同。CST 等缩写要求核实，词表之外的其他写法仍可能漏检。
* 表达 `next Friday` 和“下周五”按周一开始的下一自然周计算。时间以冒号表示时按 24 小时制处理。未写时段的 1 至 12 点一般需核实，范围中可继承前一中文时段。不自动跨日解释反向区间。
* 对每个本地钟点分别尝试两个 `fold`，转换成 UTC 再转回请求时区。回转后不同于原钟点的候选无效。去重后无有效候选表示夏令时缺口，两个候选表示重叠。两种情况均不产生草稿。相对延迟和持续分钟数按 UTC 实际经过时间计算，最大延迟七天，最大持续时间一天。

## 离线状态转移

`Sandbox` 初始修订为 0。请求号必须是严格递增正整数，格式有效的新号即使遭拒也会消费。成功的添加、删除、撤销各推进修订。查询与拒绝不改变记录或修订。最多保留 64 个对象和 32 份可撤销状态。撤销会恢复先前内容，标识符分配计数不回退。`step` 始终重新解析原始文本，不接受调用者改写的输出草稿。

```python
from bilingual_slots import Sandbox

box = Sandbox()
s = "Create calendar event “Demo” on 2027-03-05 from 09:00 to 10:00."
r = box.step("calendar_set", s, request=1, rev=0, timezone="Asia/Shanghai")
assert r["status"] == "simulated_add" and r["record"]["id"] == "C1"
assert box.step("calendar_remove", "删除日程#C1", request=2, rev=1)["status"] == "simulated_remove"
assert box.undo(request=3, rev=2)["rev"] == 3
assert box.snapshot()["records"][0]["id"] == "C1"
```

日历冲突按归一化 UTC 半开区间检查，前一项结束与后一项开始相等时允许相邻。闹钟只有 UTC 时刻相同才算重复。两类对象互不排斥。查询和删除将标识符、标题、开始时刻等显式过滤条件取交集。日期过滤按开始时刻在指定时区的日期判断。没有匹配或匹配多个对象时都不会删除。撤销不是物理擦除，实例的历史记录可含此前标题。

## 开发验证与局限

[测试程序](check.py)保存了[结果与 14 步沙盒记录](RESULTS.json)。9 对中英文构造句覆盖六个任务，规范化草稿一致。240 个中英文日期、时刻和固定偏移组合与独立整数时差计算相符。另拒绝 5 个不合格的上游对象。未验证真实用户语音或独立自然输入。

**冻结版在 33 个预期拒绝样例中符合 32 个。** 其中 17 个需核实，15 个被否决。它在 `Create an event tomorrow at 9 am for an hour.` 中错误地把 `an event` 当作标题。冻结后新增的[严格版](strict.py)提供 `strict_parse`、`strict_consume` 及 `StrictSandbox`，只能将草稿降为待核实。它拦下了此例和四个通用名称变体，保留显式引号标题。该组的 33/33 属于针对已知反例的开发结果。另一项已知局限是有引号标题的部分中文句式会把“日历活动”当成第二个标题，触发保守否决。

状态机另以独立整数分钟列表为参照。对三种新增、按标题删除、查询、撤销六种操作穷举四步序列。1296 条路径、5184 个转移逐步比较状态、对象标识符和修订号，全部一致。其间有 896 次区间重叠拒绝、34 次删除目标歧义和 413 次成功撤销。该检查仅覆盖指定动作集和深度。

```sh
python -B bilingual_slots/weights.py | cmp - bilingual_slots/WEIGHTS.json
python -B bilingual_slots/check.py | cmp - bilingual_slots/RESULTS.json
```
