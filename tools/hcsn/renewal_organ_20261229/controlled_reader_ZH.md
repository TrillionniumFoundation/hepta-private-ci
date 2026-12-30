# 英文草稿核验的离线回归

**修正后的规则在 SNIPS 700 句中放行 150 句，均与类别标签相符。其余 550 句弃权。** 这组数字只衡量类别识别。另造的两个无连接词复句和五个歧义短句仍误放。各版本仅用于离线回归，均不进入执行包。

| 版本 | 放行 | 其中错类 | 正确放行占全体 |
|---|---:|---:|---:|
| 原第二意见 | 257 | 28 | 32.71% |
| 只接受完整句法和已列出词项 | 8 | 0 | 1.14% |
| 允许有限长度对象词组，含边界错误 | 160 | 1 | 22.71% |
| 相同词组规则，修正两个边界 | 150 | 0 | 21.43% |

原第二意见主要靠局部词命中，容易漏掉句尾反悔，也会把乐种内的并列词当成第二项指令。完整句法对已知的 9 个反悔误放和 7 个漏判全部修正，但几乎不接受未列出的专名。改用有明确结束标记的词组和单词地点后，修正版保留原有正确项 100 条，失去 129 条，新增 50 条。按句子哈希划分的 344 条开发子集正确放行 97 条，余下 356 条放行 53 条。此前已看过全体汇总，且修正前已跑过余下子集。这些均为复用数据，不能视为新盲测。

## 两个边界错误的影响

槽位版的两个正则表达式由相邻字符串拼接。首段是原始字符串，末段缺少 r 前缀，末尾的 `\b` 被解释为退格字符，导致否定词与第二条命令检测失效。修正版只补两个前缀。回归脚本检查逐行差异、单词边界和完整输入，12 个针对性反例全部由放行转为拒绝。

| 自编输入 | 错误版输出 |
|---|---|
| Add no songs to my playlist | 添加到歌单 |
| Play no more music | 播放音乐 |
| Reserve a table or book a restaurant | 预订餐厅 |
| Find a movie show me a painting | 查找作品 |

196 条组合测试中，槽位版误放 8 条，修正后仍误放 2 条。例如一条餐厅请求后面直接接 Will it be dry in Leeds tonight，句末时间仍能使前一请求匹配。另有 Book a pool table 被解释为订餐。这些错误来自词组边界和词义，修正正则转义无法覆盖。没有调用真实应用、发送提案或发放权限。

## 复核

将 controlled_regression.py、controlled_slots.py、controlled_checked.py、controlled_reader.py、second_reader.py 和 second_reader_test.py 放在同一离线测试目录。命令参数指定含 seq.in 和 label 的已有 [SNIPS 测试目录](https://github.com/monologg/JointBERT/tree/00324f60dda4a491b2913bc3065ae93966caea3f/data/snips/test)。脚本核对两个 Git 对象和四份实现的摘要，输出外部语料聚合数字与自编反例。记录见 controlled_regression.json。

```sh
python -B controlled_regression.py fixtures-snips
```
