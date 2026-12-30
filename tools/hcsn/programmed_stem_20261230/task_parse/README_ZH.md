# 英文明确槽位提取与离线表单草稿

## 冻结入口

主入口是 `from task_parse import parse, LABELS`。上游提供一个[七类任务名](LABELS.json)及英文原文。输出保留原文值与 Python 字符索引，起点计入、终点排除。`review` 表示有候选需要人工核实，未提到或没识别出的槽可能同时不在 `slots` 和 `review` 中。所有回复均为 `DENY_ALL`，无任何外部动作。

从研究目录调用。

```python
from task_parse import parse

text = "A table for twenty-five in Berlin on Tuesday at 7 pm."
answer = parse("BookRestaurant", text)
assert answer["slots"] == {
    "party_size": "twenty-five", "city": "Berlin", "time": "Tuesday at 7 pm"
}
for row in answer["spans"]:
    assert text[row["start"]:row["end"]] == row["value"]
assert answer["authority"] == "DENY_ALL" and not answer["executed"]
```

输入文本限 1 至 4096 个 Python 字符。每个接受值限 96 个 UTF-8 字节，匹配[槽位记忆接口](../task_memory/README_ZH.md)。引号、首尾空白、引导词一般不进入值。明确相邻的日期和时刻可包含中间的介词，例如 `Tuesday at 7 pm`。不会把 `twenty-five` 转成整数，也不推断时区、相对日期对应哪天、同名城市所在国家或具体人物。

[冻结记录](LOCK.json)绑定主入口、候选语法、权重、标签表及记忆实现。编写与开发自测均未读取 Snips 训练或验证语料及其标注。只借用了上游已定义的七个任务名，沿用手工设计的 31 个任务槽地址。作者对英语和任务类型有先验知识。词项不保证与外部实体边界定义一致。独立评测应只调用 `parse(task, text)`。下文的表单附加规则在冻结后编写。

## 规则及编辑

[候选生成器](rules.py)识别单双引号和弯引号，临时遮住引号内文本，再识别日期、时刻、人数、地点和命名短语。时间片段也会在地点和人数提取前遮住。这样 `"New York at 9"` 作为标题时不会再次作为地点和时刻使用。规则按线索给出候选跨度，不搜索真实联系人、地名库或媒体目录。

|任务|主要支持的线索|
|---|---|
|AddToPlaylist|引号标题、by 后的艺人、明确的歌单名|
|BookRestaurant|桌位或人数提示、城市、位置、日期与时刻、菜系、餐厅名称|
|GetWeather|城市或位置、日期与时刻、天气状况词|
|PlayMusic|引号或显式歌曲名、艺人、专辑、歌单、流派和服务名|
|RateBook|引号书名、星级或分数、明确给出的量表上限|
|SearchCreativeWork|引号或命名标题、作品类型、作者提示|
|SearchScreeningEvent|引号或命名片名、影院、地点与时刻|

[编译器](weights.py)把 36 个手写规则地址写成 [36×18 非负整数矩阵](WEIGHTS.json)。18 列是七类任务所用槽名的并集。每个规则行仅一列非零。候选跨度激活对应行，受当前任务允许槽名限制。同一槽的同一跨度取最大激活。实现只读稀疏非零项，权重取 0 至 16，与概率无关。

* 同槽重叠跨度先按高分、较早起点及较长跨度筛选。不同位置重复的相同字符串去重。同槽存在多个不同值时进入核实，时间短语在种类不重复、连接词符合约定时允许合并。
* 接受门槛为 10。不同槽的跨度若重叠，较低分者进入核实，差值不足 3 则两者均进入核实。语法明确发现的歧义也会把相应槽标为待核实。
* 不明城市大小写、标题未加引号且没有消歧提示、地名或日期二选一、部分无效日期与时刻等情形可能进入核实。空答不等于语义正确。

编辑只创建局部解析器。以下操作把引号标题的激活从 16 降为 9，保留艺人及服务名，其余权重不改。重新创建默认实例可恢复原读出。实验没有通过反向传播训练，也没有执行 HIA、HCSN 隐状态更新或宣称神经网络优势。

```python
from task_parse import Parser

s = "Play “Day 3” by Group X on Spotify."
old = Parser().parse("PlayMusic", s)
trial = Parser({"quoted_title": 9}).parse("PlayMusic", s)
assert trial["review"] == ["title"]
assert trial["slots"] == {"artist": "Group X", "service": "Spotify"}
assert old == Parser().parse("PlayMusic", s)
```

## 从文本到记忆接口

[表单适配器](form.py)的 `plan` 只产生建议的 `put` 事件列表。没有槽、存在待核实项、头部越界时不产生事件。调用方给定设备、会话、首个请求号、当前修订号及有效期。每项按“此前所有事件均已写入”计算下一修订号，若某次失败须停止提交剩余项。此列表没有原子提交保证，不能自动覆盖现有值。

```python
from task_parse.form import plan
from task_memory import Memory

scope = dict(device="desk", session="scratch")
memory = Memory()
memory.apply(dict(op="open", request=1, rev=0, **scope), now=0)
draft = plan("GetWeather", "Weather in London tomorrow", **scope,
             request=2, rev=1, ttl=20)
assert draft["status"] == "draft"
for event in draft["events"]:
    reply = memory.apply(event, now=1)
    if reply["status"] != "stored":
        break
```

冻结后的反例表明，基础解析器会接受逆序无效日期 `the 31st of April`，人数 `two adults and three children` 会漏掉儿童，`one hundred` 可能只取 `one`。开发期的 `plan` 为此加了保守拦截，拒绝这三个草稿。`parse` 仍保留原始行为。该修补只针对已观察到的表述，不能保证覆盖所有日历错误、否定、复合人数及歧义。另两个未解决的例子是缺乏命名线索的专辑 `Play the album Night Wind` 被漏掉，不在词表中的小写城市 `basseterre` 只进入核实。

## 可复验范围

[测试程序](check.py)与[数值记录](RESULTS.json)只描述手工开发检查。复验时不需要外部语料、网络或 GPU。

```sh
python -B task_parse/weights.py labels | cmp - task_parse/LABELS.json
python -B task_parse/weights.py | cmp - task_parse/WEIGHTS.json
python -B task_parse/check.py | cmp - task_parse/RESULTS.json
```

|检查|结果|
|---|---|
|七个手写例句，分别入权重和普通字典后端|均读回预期原文|
|四个人数、四个城市、四个日期、三个时刻的同一模板|192/192 全槽精确匹配|
|六个标题、四种引号|24/24 预期槽值一致|
|歧义或无效槽，另加无效输入及错误草稿头部|11 项待核实，6 个输入无槽，4 个头部拒绝|
|局部权重编辑与复原|原版读出恢复，拒绝 4 个无效编辑|
|六轮餐位表单|前四轮写入人数、城市、时刻和菜系。第五轮城市二选一未写入，第六轮不同城市与原值冲突，过期后读空|

生成的组合共用词表与模板，不属于独立自然输入测试。七任务均由上游给定，未验证端到端意图识别、事务执行、真实用户需求理解或任务完成率。
