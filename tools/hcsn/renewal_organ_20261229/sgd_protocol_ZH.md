# SGD 新来源资格预登记

**仅完成元数据核验，未读取任何对话文件，未得到新来源成绩。** 选择 [Google Research 的 SGD](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/tree/e852981ae34990f4358979625854259302feaa78) 检查相近意图和参数能否跨接口迁移。该仓库在读取时已归档。GitHub 插件返回 master 头 e852981ae34990f4358979625854259302feaa78，提交时间为 2023-08-07 23:10:44 UTC。完整根树 b0f4f6de5848756fe19a6f1bf04f6ea73a11581d 共 233 项。按路径、模式和对象号离线重建每层树，均与 Git 元数据相符。

[数据说明](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/blob/e852981ae34990f4358979625854259302feaa78/README.md#L58-L64)指出语料由模拟器和付费众包共同生成，不能充当真实设备行为记录。来源按作者要求归属 Rastogi、Zang、Sunkara、Gupta、Khaitan，*Towards Scalable Multi-domain Conversational Agents: The Schema-Guided Dialogue Dataset*，AAAI 2020。仓库标注 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。本次提案提供自定映射与元数据，未再发布对话。

| 仅有的四份正文 | Git blob | 字节 |
|---|---|---:|
| [LICENSE.txt](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/blob/e852981ae34990f4358979625854259302feaa78/LICENSE.txt) | e100aff6acc25dad98b144f76c4903419c5e99c1 | 20,139 |
| [README.md](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/blob/e852981ae34990f4358979625854259302feaa78/README.md) | 3a2413bbc56c00882d6c03187eb72091d851cd8f | 16,294 |
| [train/schema.json](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/blob/e852981ae34990f4358979625854259302feaa78/train/schema.json) | 4d5f81f28d15fbbd3d792dd14afc8e46cefb6e4b | 75,764 |
| [test/schema.json](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/blob/e852981ae34990f4358979625854259302feaa78/test/schema.json) | 6cb0fc131da22b43bb4672ec89755f19e7d278ff | 54,864 |

训练定义有 26 个服务、53 个服务意图和 215 个槽。测试定义有 21 个服务、38 个服务意图和 160 个槽。其中 6 个服务与训练定义逐字段相同，15 个服务名只在测试定义出现。已知测试 schema，不能称对服务定义完全盲测。语料能否独立评价还取决于预训练来源及后续是否严格隔离标签。

## 映射固定在服务名和意图名的组合上

| 测试服务及意图 | 七类编号 | 64 类编号 | 模式中的要点 |
|---|---:|---:|---|
| Restaurants_2 · ReserveRestaurant | 1 | — | 必填 restaurant_name、location、time。人数 number_of_seats 1–6，日期可选 |
| Weather_1 · GetWeather | 2 | 63 | 必填 city，日期可选 |
| Music_3 · PlayMedia | 3 | 44 | 必填 track，artist、device、album 可选 |
| Music_3 · LookupMusic | 5 | 近义 39 | 发现歌曲，未要求播放 |
| Media_3 · FindMovies | 5 | 54 | 线上影片，必填 genre |
| Movies_3 · FindMovies | 5 | 54 | 影片偏好检索，未规定必填槽 |
| Movies_1 · GetTimesForMovie | 6 | — | 电影场次，必填 movie_name、location、show_date |
| Movies_1 · FindMovies | 歧义 5 或 6 | 近义 54 | 按地点搜索院线影片，单独报告 |
| Alarm_1 · GetAlarms / AddAlarm | — | 0 / 2 | 新闹钟要求 new_alarm_time |
| Events_3 · FindEvents，Travel_1 · FindAttractions | — | 52 / 53 | 城市活动和景点 |
| Buses_3 · FindBus，Trains_1 · FindTrains | — | 59 | 行程查询 |
| Buses_3 · BuyBusTicket，Trains_1 · GetTrainTickets | — | 61 | 车票请求，仅测试分类 |
| RideSharing_2 · GetRide | — | 60 | 必填 destination、number_of_seats、ride_type |

七类主范围覆盖 5 个类别，缺歌单添加与图书评分。64 类主范围覆盖 10 个类别。餐厅检索不等于预订，购买电影票不等于查询场次，播放电影不等于播放音乐。近义、歧义和未匹配组合不得事后纳入主分数。sgd_protocol.json 列出测试侧全部 38 个组合。服务同名不保证槽名通用。训练餐厅的 city、party_size 在测试侧改为 location、number_of_seats。训练音乐的 song_name、playback_device 在测试侧改为 track、device。

## 后续独立评测流程

1. 冻结两个意图头、槽位提取、弃权规则、分词器和版本摘要。按清单顺序纳入 test 的 34 个对话对象，合计 113,463,906 字节。每个对象按大小和 Git blob 验证。缺一项就标为覆盖不完整。训练、开发、SGD-X 与既有任务样本不混入。
2. 主队列取每段首个 USER 回合，保留重复、未映射和多意图项。后续 USER 回合作单独的无上下文压力队列，不能把继承自历史的意图误当显式请求。协调器只把当前文本交给推理进程，隐藏来源序号、服务、标注、上下文与 API 结果。UID 仅供协调器对齐。
3. 逐项封存两个头的输出、弃权和候选参数。完整封存后由隔离评价进程按 [state.active_intent](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/blob/e852981ae34990f4358979625854259302feaa78/README.md#L173-L184) 读取参考值。仅一个活跃 frame 且属于主映射时计主分类。无活跃、多活跃、近义、域外分别报告样本量和放行率。服务曾见与未曾同名分别报告。两个头按各自分母分别报告正确数、总数、弃权、放行正确率和宏平均。保留全量与按规范文本去重的结果。
4. 对餐厅人数只按状态中明确出现的 1–6 打分，不填默认人数。天气日期分完整日期与五个可表达相对词两级，按状态等价值或当轮 date 字符跨度核对。单列未提供、不可编码、字段错误、类别正确且字段正确。叫车座位数不能套用订餐人数。缺失地点、对象、时间等任何必填项都不能记作完整参数恢复。API 默认日期不是当前日期。
5. 当前结果只验证元数据与选择设计。sgd_protocol.py 的 input_stream 与 reference_stream 是以后才使用的内存接口，本轮未用真实样本运行。它们本身不强制进程隔离或封存顺序。即使后续分类和字段完全匹配，也不授予设备、账户、付款或预订权限。

## 复核元数据

只需 sgd_tree.json 和 sgd_protocol.py 即可重算树身份和文件计划。若提供上表四份原始元数据，可按相对路径完整重建 sgd_protocol.json。

```sh
python -B sgd_protocol.py
python -B sgd_protocol.py --metadata "$SGD_METADATA"
```
