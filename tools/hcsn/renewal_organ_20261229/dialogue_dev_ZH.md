# SGD dev 首轮独立验收预注册

冻结时仅查看原预测头、旧协议与评分器、固定 Git 树清单和 dev 服务定义。脚本与映射编制者没有查看 test 或 dev 对话，没有运行真实样本评分。旧标签跳转规则是在先前研究之后提出的，dev 用于验收这次修改。本协议没有新成绩。数据来自 google-research-datasets/dstc8-schema-guided-dialogue，固定提交 `e852981ae34990f4358979625854259302feaa78`，许可 CC BY-SA 4.0。

## 冻结映射

仅在恰有一个活动意图、该意图列于对应读出的主映射时计正确率。NONE 不算活动。无活动、多活动、近义和未覆盖意图都分别计数，并保留强匹配率。各列编号从零开始，空格用横线标出。

| 服务及意图 | 七类主标签 | 64 类主标签 | 64 类近义 |
|---|---:|---:|---:|
| Alarm_1.GetAlarms | — | 0 | — |
| Alarm_1.AddAlarm | — | 2 | — |
| Buses_1.FindBus | — | 59 | — |
| Buses_1.BuyBusTicket | — | 61 | — |
| Events_1.FindEvents | — | 52 | — |
| Flights_3.SearchOnewayFlight | — | — | 59 |
| Flights_3.SearchRoundtripFlights | — | — | 59 |
| Media_2.FindMovies | 5 | 54 | — |
| Movies_2.FindMovies | 5 | 54 | — |
| Music_1.LookupSong | 5 | — | 39 |
| Music_1.PlaySong | 3 | 44 | — |
| Restaurants_2.ReserveRestaurant | 1 | — | — |
| Restaurants_2.FindRestaurants | — | — | 53 |
| RideSharing_1.GetRide | — | 60 | — |
| Travel_1.FindAttractions | — | 53 | — |
| Weather_1.GetWeather | 2 | 63 | — |

dev 共 17 个服务和 30 个服务意图，七类有 6 条主映射，64 类有 11 条主映射。其余均列在 dialogue_dev_mapping.json。电影标题发现和歌曲查找属于作品发现，未映射到电影场次。航班搜索和餐厅查找只列近义。七类预测仍允许合法的场次强提名 6，即使 dev 中没有它对应的主标签。0 是合法类别。

## 先预测再对齐

- 沿用旧接口。metadata() 返回固定树及路径清单。plan(listing) 只返回 dev/dialogues_001.json 至 dev/dialogues_020.json 的有序路径、Git 对象号和字节数。input_stream(raw,entry,listing) 只向协调器给出 UID、是否首个 USER 及文本。模型输入只允许送文本，不送文件、服务、回合、标注或历史。
- seal.json 的 sha256 应等于 predictions.json 原始字节的 SHA-256。预测对象必须正好有 001 至 020 共 20 个键，每项只含 uids 和 rows。UID 由固定提交、相对路径、从零开始的对话序号和原始轮次序号以斜杠连接后计算 SHA-256。逐文件将所有 USER 的十六进制 UID 依次按 ASCII 拼接，再计算 SHA-256 对比 uids。rows 是每行 10 个字节组成的连续十六进制串。大小写十六进制可混用，UID 仅用小写。
- 验证原始预测字节、文件集合、记录格式和每条否决后，验证全部 dev 文件对象、顺序和 UID 摘要。此后才计算 test 的规范句集合，再读 dev 状态评分。test 只取 USER 文本，忽略标注和服务。输入身份、范围或否决公式不符一律中止，结果只出聚合数据。摘要用于比对字节，不证明预测者身份、生成过程或前九字节与另一份未提供的预测逐项相等。

## 四臂和否决

| 字节，从 1 起 | 内容 |
|---|---|
| 1 至 4 | 七类原版、反馈版、未保护新预测、强匹配标志 |
| 5 至 8 | 64 类原版、反馈版、未保护新预测、强匹配标志 |
| 9 | 共享的 5 位字段 |
| 10 | 64 类保护后结果 |

原版为 V2 和 home，反馈版为 V3 和 adapted。未保护版沿用以原版为回退的新词汇投票。七类保护版直接等于第三字节。64 类仅在第五和第七字节依次为 0→2、59→61 或 52→53 时，强制第十字节取第五字节，否则取第七字节。不开启强匹配时新预测必须等于原版。三条规则分别计数，列出全部提名、可判定条数、不可判定条数、保住原正确、放弃有效修复、两者皆错及净变化。净变化按保住数减放弃数，并与保护前后总正确数差核对。

强匹配指原预测头提名标志为 1，可能与原判相同。保护后接受的强匹配排除被否决的记录，另外给出该子集的覆盖率和正确率。任何未提名的记录仍有原版预测，不能把强匹配子集等同于全部可映射记录。

## 主检验

首个 USER 与其余 USER 分开评估。每段独立保留 all、dedup、fresh、fresh_dedup。规范化为英文小写，提取连续 ASCII 字母或数字，再用一个空格连接。按文件编号、对话及原回合顺序保留每个规范串的第一次出现，去重发生在筛选可映射意图之前。fresh 排除 test 全部 34 个文件任意 USER 位置出现过的同规范句。fresh_dedup 再做段内去重。每个规范串是否在 test 中是固定属性，因此去除 test 重叠与段内首次保留可交换。

主判定只取 first.fresh 中对应头可映射的行，保护版相对于原版逐行配对。每个头分别要求以下条件全部成立。

1. 正确数净增严格大于零。
2. 令 $G$ 为纠正、$L$ 为退化，计算单侧精确符号检验 $2^{-(G+L)}\sum_{j=G}^{G+L}\binom{G+L}{j}$。以整数交叉相乘比较，要求 $p\le0.025$。没有不一致对时 $p=1$。两头各分配 0.025。
3. 在有观测的每个服务、每个服务意图内，正确数均不低于原版。未观测组单列，不作通过声明。
4. first.fresh_dedup 的正确数净增也严格大于零。

两头都通过才允许进入研究复核。否则保持父版。服务不退化指该组总正确数，逐条回退另报。后续轮、未剔除 test 的结果、反馈版、未保护版和其他分组均为诊断，不得替代主判定。旧协议名称分组只表示服务同名，不能由此推断训练中见过该服务。重复或有关联的文本会影响独立性，检验值按既有配对模型解释。

## 字段

同一记录四臂共享一个字段。餐厅人数只接受显式单一值 1 至 6，不把可选槽默认值写成参考。天气必须先有显式 date，随后合并状态值及本轮合法 date 片段。相对日期 today、tomorrow、tonight、this weekend、next week 分别对应 26 至 30，只有唯一匹配才可判定。另计缺失、不可表达、错值、错族、无对应意图时的输出以及必要槽参考完整性。各臂联合命中要求意图和字段同时正确，分母为该头可映射且字段可判定的记录。变化只能归因于意图。没有单独的旧字段或新字段预测可供比较。

## 复算与冻结

预注册阶段只运行 dialogue_dev_synthetic.py。它在内存构造合成轮次、否决和字段，检查全部 30 个映射条目、231 组精确概率及文件摘要和 UID 错位拒绝。真实评分须等所有 dev 预测封存后执行。根目录下分别应有 dev 和 test 子目录。

~~~sh
python -B dialogue_dev_synthetic.py
python -B dialogue_dev_score.py DEV_CORPUS_ROOT DEV_SEALDIR TEST_CORPUS_ROOT
~~~

| 固定文件 | SHA-256 |
|---|---|
| dev/schema.json | `8fee8b1211500a4a1fb071765150e3267d20148bcad72a22c04bb1fdcd649366` |
| dialogue_dev_mapping.json | `b3b22e5daf598702e3fdc24526224aed2b2b804befdd9bfa2c34fafd576c56cd` |
| dialogue_dev_score.py | `34f91e5acad8d1556033282735fb9749598718762d2869b378b8d83dee3247d3` |
| dialogue_dev_synthetic.py | `6c1ae92f2c4993f5749af3c297d3bed0fb072ff5432d1f4b1386b75311fc6cee` |
