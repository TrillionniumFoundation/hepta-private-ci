# SGD 多轮服务识别与提交时机复核协议

## 数据与许可

数据采用 Google 的 [Schema-Guided Dialogue](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/tree/e852981ae34990f4358979625854259302feaa78)。引用 Rastogi、Zang、Sunkara、Gupta、Khaitan，2020，[*Towards Scalable Multi-Domain Conversational Agents*](https://arxiv.org/abs/1909.05855)，AAAI。原仓 [LICENSE.txt](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/blob/e852981ae34990f4358979625854259302feaa78/LICENSE.txt) 明示 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。保留署名与许可，发布改编语料时须说明改动并遵守相同许可条件。这里不分发对话、逐项预测或音频。聚合评测对原注释作目标服务映射与时间规范化。

模拟器运行服务实现并建立对话计划，付费参与者将计划改写为自然文本。任务检验英文对话历史下的判断，无法由此证明真实语音输入、长期用户记忆、日历写入或手机交互能力。SGD-X 对同一批语料更改服务描述，不计作另一批用户。

[源清单](sgd_sources.json) 记录固定提交、根树和文件 Git blob。读取器固定清单的 SHA-256，并按 Git 对象格式逐文件校验。标准分区为 train 127、dev 20、test 34 个对话分片，各有独立 schema。Calendar_1 只在 train，Alarm_1 只在 dev 和 test。原论文表 2 的 324 是两卷合计的闹钟相关对话数，不能当作 test 的分母。冻结前只核对 dev、test 的公开服务定义和文件清单，语料仅取 train。

## 输入与前置承诺

一个预测进程加载一个可信的本地 Python 文件，调用 `predict(history, utterance)`。两参数分别为以往轮次的说话方和原始文本对，以及本轮用户原始文本。说话方为 USER、SYSTEM。进程接收不到对话 ID、服务或领域、标注行为、槽值、动作结果、未来文本、总轮数和当前轮索引。允许模型缓存相同计算形状，禁止持有跨请求语义状态、读取数据目录或访问外部服务。独立进程隔离了参数传递，并非恶意代码沙箱。适配文件的依赖和 HIA 源须由模型方另行冻结。

- `history` 输入本对话此前每一轮，包含原记录的系统文本。
- `last` 只保留紧前一个轮次。
- `current` 历史为空。

三种模式都逐个处理全部用户轮。后两种用于衡量历史信息的贡献。系统回复沿用原记录，模型的错误不会改变下一轮的外部环境。这里测的是历史给定时的逐轮预测，不测自主干预后的反馈闭环。

先完成所有模式的预测，独立登记完整预测流 SHA-256，再开评分命令。模型端的预测文件仅临时保存。头部绑定协议、模型文件、读取器、进程入口和评分器各自的 SHA-256，尾部绑定有序输入摘要及对话、用户轮总数。评分先核验预先登记的完整预测流摘要，再按同一顺序独立计算参考并核对行数和输入摘要。单机上重新计算一个摘要不构成对外时间证明，需要保留独立的先后记录。

## 参考定义

输出只能含五个键，未识别目标服务时建议使用空意图、空时间、空回复和两个假值。

| 键 | 参考与判据 |
|---|---|
| intent | 本用户轮无目标用户 frame 为 null。有目标 frame 且 active_intent 为 AddAlarm 或开发集的 AddEvent 为 set。GetAlarms、开发集的 GetEvents 和 GetAvailableTime 为 query。其余目标轮为 other，包括 NONE。 |
| time | 仅 set 轮的非空 new_alarm_time 或开发集的 event_time 计入已绑定分母。返回 24 小时 ASCII HH:MM，其余为 null。午夜 00:00，正午 12:00。不把 12 小时模糊匹配算对。 |
| reply | 同服务紧前系统有 CONFIRM，本轮 NEGATE 为 reject，AFFIRM 为 accept。其余为 null。OFFER_INTENT 后的 AFFIRM_INTENT 不能直接授权。 |
| correct | 在活动设置中，用户对目标时刻显式赋值，新规范时刻不同于前一系统确认的提议或当前事务此前已绑定时刻。改写同一时刻记为复述。只检测时刻变更，不检测名称或其他槽的修改。 |
| commit | 紧接的系统轮实际调用同服务 AddAlarm 或开发集 AddEvent 才为真。调用和成功通知分别处理。 |

时刻参考先使用本轮目标时刻动作的规范值，再通过当前事务内同一目标字段已经出现的标注别名和规范值还原状态。值不唯一则不推测，仍计入已绑定分母，按未命中处理。提交后清除待改的旧时刻，保留别名以解码官方仍在持续的状态。切换服务或结束活动意图后清除。单独对提交轮检查后续实际 API 的时刻参数。闹钟服务并无稳定 alarm_id，也没有删除或更新 API。事务绑定只到本对话、本服务、相邻操作链与其时刻，不声称验证真实实体 ID 的唯一性。

## 读数与局限

`target_turns` 与 `nontarget_turns` 分别给出目标和非目标用户轮分母。按 set、query、other 分别报告参考数、预测数及命中，另列非目标误检。`bound` 含无法还原的时间。时间命中要求意图同时正确。`carry` 表示此前已绑定且本用户轮没有显式标注赋时；`distant` 还要求紧前系统轮没有目标时刻字段的规范值。它是标注上的远距条件，不保证原始文本完全没有提示。

`before_call` 是尚无下一轮提交、且不是紧随新增调用后的结束轮的活动 set，属于早放风险集合，不要求未来一定完成。`finished` 是同服务新增调用后的第一用户轮且该轮无新 INFORM 或 INFORM_INTENT。`commit_false_positive` 包含所有多余提交，另计否决后、非服务轮、完成后与过早提交。`binding_on_reference_call` 单独核验真实调用位置的时刻和 set；`commit_and_time_hit` 还要求提交。`exact_turn` 要求五项均对、有值时可解析、实际新增时与服务参数相同。`exact_target_dialogue` 仅检查含目标服务的各段对话的目标轮，`exact_target_dialogue_all_turns` 同时检查该段其余轮。按整段对话比较，不把重复轮视为独立实体。分母为零时只报无样本。

首批 train 前 16 片共 2,048 段全为单域，未遇 Calendar_1。此后将开发抽样改成跨卷系统抽样，每片编号为 1 + floor(127 j / 16)，j 从 0 到 15，最多读取 2,048 段完整对话。训练卷曾缓存全部文件以便选择分片，开发统计只按上述抽样口径计算。[开发统计](sgd_calendar_development.json) 中 20,846 个用户轮仅 324 个目标轮，73 个相关对话。240 个时刻均可还原，94 个延续轮中有 21 个远距轮。查询、拒绝确认、显式改时均无支持。总为空的预测也有 20,522 个整轮命中，目标轮零命中。正式 dev、test 不允许裁剪分片和对话数，不根据任何一卷调参。

## 命令

在本目录执行，数据和输出指向本机专用目录。下列第一组只操作训练分区。进程退出后只保留公开协议、摘要与聚合计数。

```bash
python3 -ISB test_sgd_eval.py
python3 -ISB sgd_eval.py fetch --split train --shards 16 --cache "$CACHE"
python3 -ISB sgd_eval.py stats --split train --shards 16 --limit 2048 --cache "$CACHE"
python3 -ISB sgd_eval.py predict --split train --shards 16 --limit 2048 --cache "$CACHE" --model "$MODEL" --mode history --out "$OUT"
python3 -ISB sgd_eval.py score --split train --shards 16 --limit 2048 --cache "$CACHE" --pred "$OUT" --sha256 "$SEAL"
```

正式冻结后将 SPLIT 指定为 dev 或 test。MODE 取 history、last 或 current，每卷每个模式使用不同的空闲输出名。在所有预测摘要登记后运行最后一条命令。评测脚本与进程入口只用 Python 标准库，候选模型需自行加载已冻结依赖。

```bash
python3 -ISB sgd_eval.py fetch --split "$SPLIT" --cache "$CACHE"
python3 -ISB sgd_eval.py predict --split "$SPLIT" --cache "$CACHE" --model "$MODEL" --mode "$MODE" --out "$OUT"
python3 -ISB sgd_eval.py score --split "$SPLIT" --cache "$CACHE" --pred "$OUT" --sha256 "$SEAL"
```
