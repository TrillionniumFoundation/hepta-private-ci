# SGD 相邻任务调用的完整参数评分协议

固定口径后再由独立流程评分。评分器在开发时只使用两份 schema、已有协议、清单和合成样本。它只比较离线字符串，不向服务发送请求，不操作设备，不把结果当作服务完成率。既有 test 和 dev 此前已经做过其他评测，冻结本轮输出不能使它们变成全新语料。

## 主分数和分母

按固定的 [SGD 版本](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/tree/e852981ae34990f4358979625854259302feaa78) 分区、文件编号、对话和回合顺序，每个 USER 接收一个预测。按 `dialogue_fields.py` 原口径，去掉 USER 中 active_intent 为 NONE 的 frame，仅一个活跃 frame 且位于本分区映射、紧接的 SYSTEM 含同服务同方法的 service_call 才进入主分母。重复匹配直接报错。首轮取该对话第一个 USER，后续独立统计，绝不将首次出现目标方法当作首轮。已有 test 口径为 42,297 条 USER 中 2,190 次调用，含 1,977 次非空和 213 次空参，代码核对这三个数。dev 分母由冻结后评分给出。

首报 `all.strict.exact / all.strict.calls`，另报 `nonempty_exact / nonempty_calls` 和空参子集。严格命中要求服务、方法、完整字典全部相等，键顺序无关，值逐字比较。保留大小写、标点、空白和日期格式，既不增补默认值，也不借用状态别名或服务结果。None 表示弃答，即使空参也不中。分母为零时不报告百分比。

## 仅供诊断的跨版本对应

| test 接口 | dev 接口 | 额外允许的字段名对应 |
|---|---|---|
| Restaurants_2.ReserveRestaurant | Restaurants_2.ReserveRestaurant | 同名 |
| Weather_1.GetWeather | Weather_1.GetWeather | 同名 |
| Music_3.PlayMedia | Music_1.PlaySong | track ↔ song_name，device ↔ playback_device |
| Music_3.LookupMusic | Music_1.LookupSong | 同名 |
| Media_3.FindMovies | Media_2.FindMovies | starring ↔ actors |
| Movies_3.FindMovies | Movies_2.FindMovies | cast ↔ starring，directed_by ↔ director |
| Movies_1.GetTimesForMovie | 无 | 无 |

依据 [test 定义](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/blob/e852981ae34990f4358979625854259302feaa78/test/schema.json) 和 [dev 定义](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/blob/e852981ae34990f4358979625854259302feaa78/dev/schema.json) 中歌曲名称、播放设备、演员和导演的描述，仅同一行内允许双向映射。Media 以类型为必填，Movies 可无筛选条件，两者不互认。播放设备可选值和默认值不同，字段角色对应不意味着设备、供应商、可用性或效果相同。单版本字段如播放专辑、Media 的导演不丢弃。语义分数也接受同一行混合版本键名，同时记录超出预测接口签名的 `off_signature_fields`。若多个键归一为同一字段，即使值相同也整组不计匹配，保留各自额外项和对应漏项。

## 计数与核验

每组含 `users`、所有非空对象预测数 `emitted`、按真值接口分组的 `by_api`、两种模式 `strict` 和 `semantic`。两模式的 `predicted` 仅计主分母中已作答的回合，`route` 要服务和方法成对命中。错接口的全部真值字段算缺失，预测字段全算额外。接口相符后才按键比较。键正确值错误只计一次错值。每组校验

- `calls = route + wrong_route + abstained`
- `key_overlap = matched_fields + wrong_value_fields`
- `reference_fields = key_overlap + missing_fields`
- `predicted_fields = key_overlap + extra_fields`

`outside` 按映射内无紧邻调用、多活跃、无活跃、未映射分别记录回合数、发出预测数和字段数。它们不增加主分数，也不能一概判为实际误调用。若把系统限定为仅识别上述紧邻目标，可另报 `strict.exact / emitted` 作为全部发出预测中的完整命中比例。

## 复算和封存

从含 `sgd_tree.json` 的目录运行 `python -B argument_score.py --specs "$SPECS"`。只核对 schema、清单和合成断言。合成 10 条中目标 6 次，严格命中 2 次，语义命中 5 次，只验证计数逻辑。

独立预测器按所有 USER 顺序提供扁平迭代器，每项为 `None` 或恰含 `service: str`、`method: str`、`parameters: dict[str,str]` 的字典。来源根目录应含 `test/dialogues_001.json` 或 `dev/dialogues_001.json`。模板如下。

```python
from argument_score import score
result = score(split, corpus_root, predictions, expected_uids_sha256=uid_digest)
```

先在内存逐项复制并冻结整批预测，再读取已固定的 34 或 20 个文件，核对 blob 和字节数，少行多行均报错。可选的 uid_digest 是所有 UID 按顺序无分隔拼接 ASCII 后的 SHA256。每个 UID 是 `COMMIT/path/di/ti` 的 UTF-8 SHA256 小写十六进制，di 和 ti 用原文件中从零开始的对话及原回合索引。若省略该校验，行数一致不能排除错序。结果附整批 UID 和预测摘要，后者逐行用紧凑 ASCII JSON 编码 `[uid,[[service,method],sorted(parameters.items())]]` 或 `[uid,null]`，每行加 LF 后整体 SHA256。只返回聚合计数和来源摘要，不输出原句、参数或逐条预测。调用方需独立隔离标注并封存预测，评分器无法证明外部预测器从未接触标签。
