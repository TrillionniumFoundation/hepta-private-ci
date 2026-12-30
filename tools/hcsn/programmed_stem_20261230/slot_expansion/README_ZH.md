# 以原始实体名寻址的七任务英文解析器

## 冻结与数据界限

本版将 Snips 七个 validate 文件的 **700 条有标注示例全部用作开发资料**。利用过标签分布、抽掉实体值的句法模式、部分示例和误差项，按这些证据更新词类、边界规则及整数权重。已有 700 条上的结果只说明开发拟合程度，不能当成独立泛化精度。作者在[冻结时](LOCK.json)未读取额外语料及其评估结果。其他人在冻结后进行的复核不反向写入本版。

来源沿用[前一轮数据说明](../intent/PROTOCOL_ZH.md)中的 [Snips 2017 公开基准](https://github.com/sonos/nlu-benchmark/tree/b86ac7f1577868c42158d0dec77db50956046696/2017-06-custom-intent-engines)，见[仓库许可](https://github.com/sonos/nlu-benchmark/blob/b86ac7f1577868c42158d0dec77db50956046696/LICENSE)。[文件校验](DEVELOPMENT_PINS.json)按任务固定开发文件字节摘要。此目录不保存原句、用原句检索的索引或逐句预测。词表包括人工扩展的国家和地区、时间、服务、饮食与媒体类别，部分词项来自有标注开发资料。没有建立艺人、书名、电影名、餐厅名或歌单名的样例目录。

## 接口

入口要求上游已经给出任务名。任务未知时传 `None`。不执行动作，所有结果固定为 `DENY_ALL` 和 `executed=False`。

```python
from slot_expansion import LABELS, parse, consume

task = "PlayMusic"
text = "Play “Dawn” and “Sunset”."
p = parse(task, text)
assert p["slots"] == {"track": ["Dawn", "Sunset"]}
assert p == consume(task, text, "weights") == consume(task, text, "dict")
for item in p["spans"]:
    assert item["slot"] in LABELS[task]
    assert text[item["start"]:item["end"]] == item["value"]
```

[标签表](LABELS.json)含 7 个任务、53 个任务和标签组合、39 个不同原始实体名。`timeRange` 等名称区分大小写。`slots` 每个键对应按原文顺序排列的值列表。`spans` 每条有 `slot`、`start`、`end`、`value`，偏移量为 Python 字符索引，起点计入，终点排除。`review` 为需核实的实体名。同一个实体名最多四个值，第五个会令该类全部待核实。每值最多 96 个 UTF-8 字节。输入上限 4096 个字符，空白、非法编码、嵌入零字符或未知任务返回空结果。漏提取仍可能不触发核实。

## 哪些部分是真正的权重编辑

[候选机制](field.py)使用 [20×53 的整数权重表](WEIGHTS.json)。六行是引号、词类、语法、位置、大小写和剩余片段的证据分，另十四行为歌单及播放候选的稀疏加分。候选按[饮食与天气规则](context.py)、[媒体规则](media.py)和[可读词表](lexicon.py)产生。先按规则次序遮住已占用的字符区间，保留原始偏移。词表内按权重、长度和位置处理重叠。不同槽对同一跨度的竞争以及输入线索的整数投票使用最小分差 2，接受阈值 9。

以同一音乐片段为例，默认艺人、专辑、曲目的底分分别为 10、5、5。后接署名时，`credit_follows` 再给专辑 12 分、曲目 8 分。保持其余线索不变，把专辑这一格降至 8 时打平待核实，降至 0 时由曲目胜出。恢复默认实例可恢复原输出。这种歧义由人工选择的先验决定，不能据此判断真实作品的类型。

```python
from slot_expansion import Parser

s = "Play Synthetic Sky by Demo Group."
key = ("PlayMusic", "album", "credit_follows")
assert Parser().parse("PlayMusic", s)["slots"]["album"] == ["Synthetic Sky"]
assert Parser({key: 8}).parse("PlayMusic", s)["review"] == ["album", "track"]
assert Parser({key: 0}).parse("PlayMusic", s)["slots"]["track"] == ["Synthetic Sky"]
```

[回读接口](__init__.py)为第 $j$ 个任务标签和第 $i$ 次出现分配整数地址 $4j+i$。因 $0\le i<4$，除以 4 的商和余数能唯一还原地址。共 212 个可用列。使用[已有 Q24 列编码](../task_memory/README_ZH.md)保存值，区间边界单独保留。普通字典对照按任务、标签和次序索引原字符串。此处是逐句临时回读，未将解析器称为 HIA 或 HCSN 隐状态模型，也未证明比字典更准确。

`legacy_plan` 将原版 53 个地址中的 29 个显式映射到旧记忆的槽名。其余地址列在 `unmapped` 中，有可投影子集时返回 `partial`。同槽多值、不同源映射到同一旧槽、存在待核实项时不生成事件。提议事件仅供本地旧接口依次试验，没有原子提交保证。完整精度按原始实体评估，不走有损映射。

## 开发结果与对照

将语料片段按顺序拼成原句，周围空白不计入参考实体区间。每个实体要求原标签与字符区间同时正确，每句要求实体集合完全一致且无待核实项。语料中的任务名直接给定，不含路由错误。无外部测试时不比较不同数据集、不同标签或不同意图来源的准确率。

|任务，每类 100 句|原始大小写整句全对|转小写整句全对|
|---|---:|---:|
|AddToPlaylist|92|87|
|BookRestaurant|98|35|
|GetWeather|98|57|
|PlayMusic|90|85|
|RateBook|100|77|
|SearchCreativeWork|100|86|
|SearchScreeningEvent|98|71|
|合计|676|498|

[原始统计](DEVELOPMENT.json)的 1788 个预测实体里有 1764 个精确命中，参考总数为 1794，微平均 F1 为 0.984925。全部转小写后 F1 降至 0.899712。餐厅和地点尤其依赖大小写。转写、小写输入和不同表述需要另测。

|同一开发组消融|整句全对 / 700|实体 F1|
|---|---:|---:|
|完整版本|676|0.984925|
|保留音乐底分，去掉音乐上下文加分|645|0.967364|
|将词类通道设为零|134|0.614470|
|将显式大小写读出通道设为零|607|0.965537|

消融在冻结后进行，未据此改写原模型。关闭某通道会改变后续可用片段。关掉大小写读出时，其他边界规则仍能利用大小写，因此应同时检查全小写输入。[验收](CHECK.json)还包括四个拒绝的非法编辑、1750 个随机拼接句的索引与后端一致性、五次重复超限、旧地址冲突、单格编辑及回撤。随机句没有真实语义标签。

## 复现

在研究目录运行。前两条不需语料。后两条的 `VALIDATE_DIR` 指向七个原始 validate 文件所在目录。检查程序拒绝不同字节的语料。

```sh
python -B slot_expansion/field.py | cmp - slot_expansion/WEIGHTS.json
python -B slot_expansion/check.py
python -B slot_expansion/develop.py "$VALIDATE_DIR" | cmp - slot_expansion/DEVELOPMENT.json
python -B slot_expansion/check.py "$VALIDATE_DIR" | cmp - slot_expansion/CHECK.json
```
