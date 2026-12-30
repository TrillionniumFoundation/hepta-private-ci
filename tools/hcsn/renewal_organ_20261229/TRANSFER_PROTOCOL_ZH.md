# 冻结后的外部检验条件

在本次提交前只取得目标数据的路径、Git 对象标识、文件长度和 CLINC 领域名称表。没有在本轮下载外部测试文件的正文。基础模型、[反馈行](weights/feedback_cells.json)、[回看守卫](intent_retention.py)、[映射和评分程序](transfer_seal.py)都在读取正文前冻结。若文件无法取得或出现数据格式问题，单独记录偏差。

**主检验。** 选 [CLINC150](https://github.com/clinc/oos-eval/tree/828f8093932c8fe6ca7936c3d2e52903b1c523de/data) 的 data_full.json，用完整 test 及 oos_test 输入得到预测，输入端不接收真实分类或映射掩码。公开 JSON 将文字和标签打包在一起，因此评分前封存预测能约束后续流程，无法等同于第三方保密盲测。只考查在[名称表](https://github.com/clinc/oos-eval/blob/828f8093932c8fe6ca7936c3d2e52903b1c523de/data/domains.json)中已有直接对应或可并入明确粗类的意图。

- 七类模型对应 restaurant_reservation、play_music、weather 三类，使用完整的七路预测。仅比较反馈增量与 V2 得出主结论。
- 64 类模型对应 17 个源类，包含天气、音乐、家居查询、日期、时间、交通、餐饮、通用回答、会议等。完整映射固定为程序中的 M64。保留全部 64 个竞争结果。日期和时间合并到 datetime_query。该投影存在定义差异，单列每类结果。
- 两个主检验分别排除与前两个 SNIPS 分区及九个 HWU 批次规范化文本相同的行。判正需净增加正确数且双侧配对精确二项值小于 0.025。另报告是否零退化，只有两路均判正且都没有原正确变错，才将全条件记为通过。检验是在分歧可交换的假设下作的描述，两个面板有重叠，不按相互独立试验计算。
- oos_test 单报变化。两个模型会强制选类，不给出域外正确率，不将分类效果等同于执行资格。没有调用真实设备或服务。

**同源扩展检验。** 另取 [JointBERT 的 SNIPS train 分区](https://github.com/monologg/JointBERT/tree/00324f60dda4a491b2913bc3065ae93966caea3f/data/snips/train)，仅用来评价上述固定版本，不用作权重写入。先单独取得 seq.in，完成预测和封存后再取得 label。标准训练分区本身公开且与初始两批同源，不能作为独立来源。另报七类旧字段、选择及单调保护与 V2 的差异。

七类输入先用已验证的离散旁路给出双半段响应，64 类用手填规则与 HIA 读出，反馈行依旧使用 HIA。这个试验专门隔离响应和编辑机制，不据此宣称对全部样本都执行了大模型。

~~~sh
python transfer_seal.py predict clinc "$CLINC" "$OUT/clinc.json" --native
python transfer_seal.py predict snips "$FOLDER" "$OUT/snips.json" --native
python transfer_seal.py score "$CLINC" "$OUT/clinc.json" "$TEST" "$DEV" "$MORE"
python transfer_seal.py score "$FOLDER" "$OUT/snips.json" "$TEST" "$DEV" "$MORE"
~~~
