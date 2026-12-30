# ProPara 预定的事后归因

## 输入和证据边界

本增量在训练投影、模拟输出和小型自建情形上编写，未读取开发或测试数据、输入与密钥。运行正式归因的先决条件是相同分区的程序、参数、盲输入与全部预测已封存，并且已经完成作者 JSON 与 TSV 两套评分。评分端重新校验程序标识、清单、输入、各臂的摘要和形状，核对已生成的聚合计数后再报告分层。只用于说明错误构成，不选择权重或调整评测口径。第一版的全格、终态、事件和配对统计仍是主报告。

propara_attribution.py 只输出汇总。没有原文、位置字面值、逐段编号、密钥、逐例状态、逐项相似度或模型内部日志。分组名称由事先写定的类别组成。若某组样本很少，解释时应同时给出分母，不对小组作外推。

## 分层方法

基本观察单位为第 1 至 T 句后的实体状态格。使用主评分器的大小写折叠与空白归一。每个分层轴分别对所有句后格作互斥划分。六个地点轴只对参考为具体位置的格作互斥划分。空分组省略，不将不同轴的数目相加。段数和槽数按组内去重，同段可以在多个时间组各出现一次。

- word 按段落英文和数字词元集合计算与训练段落的最大 Jaccard。去除少于三个字符的词和固定停用词，定义与训练检索对照相同。bigram 使用未去停用词的相邻词对，unfiltered 使用完整词集。分箱依次为小于 0.2、[0.2,0.4)、[0.4,0.6)、[0.6,0.8)、[0.8,1) 和等于 1。相同词集不必对应相同文本。
- near 是最大词集相似度至少 0.25 或最大二元相似度至少 0.15。text 用完整句子序列比较原文、仅归一后相同和未见。sentence_in_train 检查当前句归一后是否在训练句子中出现。相似性只是源重合线索。
- name_raw 与 name_fold 分别比较整个参与者条目的原串和归一值。name_alias 把分号拆开的别名归一，区分未见、部分已见、全部已见。name_seen 依次优先原串、归一、仅别名、全未见。near_name 将段落近似标志与主体覆盖合并。
- paragraph_slots 优先识别原名重复、仅归一名重复、仅别名重合、均不同。slot_tied 看同一段相同归一名槽的完整参考轨迹是否一致，slot_alias_overlap 看别名交集，step_name_conflict 和 step_alias_conflict 仅比较当前格。same_name_constraints 另按段、名和时步汇总强行绑定输出的最低损失，即同一键的格数减该键最多的标签次数。别名交集不具有传递性，不据此推导强制绑定损失。
- mention 以别名出现的归一句子为准，要求两侧为 Unicode 非词字符或文本边缘。区分一次未提、首次前、最后提及句、此前提及句、两次提及之间、末次后 1 句、2 句和至少 3 句。只提到一次时归最后提及句。horizon、mention_tag、last_change 分别汇总末次后、与标签交叉、与变化交叉的情况。end 单列终态。末次是整段事后定义，不能作为在线输入。
- location 只分析具体参考位置。按归一子串优先区分当句、此前、仅未来、跨句拼接、全文未写。location_boundary 额外要求词边界。location_after 按末次提及相对区域与来源交叉。location_label 将参考位置对照其他训练段句后标签，区分相同归一主体见过此地点、其他主体见过、未见。location_length 的第 4 档代表不少于四个空白分隔词。location_is_alias 标明地点是否等于本段任一主体别名。

## 读数

columns 存放各数组的列名，groups 以固定分组标识为键，all 为全量。每个组的 support 为段数、参与者槽数、状态格数、终态格数、各类参考数及变更与稳定格数。arms、pairs 和 triples 分别表示各臂、各个候选与基线对、以及指定的受保护输出与未保护提议及原始输出三元组。每列均为计数，net 为有符号净差。

各臂 post 统计归一后完全相同，raw_post 比较原字符串。tag 比较不存在、未知和具体三类，exists 比较存在性。named_correct 和 named_predicted 分别计具体地点完全命中数与预测具体地点数。changed_cell 和 changed_event 分开比较状态及事件。预测为空计拒答；问号是存在但位置未知，并非拒答。所有格可用以下互斥项对账。

1. post 为精确命中。
2. empty 为空输出。
3. false_absent 为错判不存在，false_existence 为实际不存在却预测存在。
4. unknown_as_named 与 named_as_unknown 分别为未知误写具体位置和具体位置被写成未知。
5. wrong_named 为两侧都是具体地点且不相等。

string_unsupported 是有具体位置输出但位置不在归一全文中的格数，不能单独视作语义错误。error_matches_previous_prediction 和 error_matches_last_prediction 在错答中检查非空输出是否等于前一步或末次提及时的预测。error_matches_previous_truth_after_change 和 error_matches_last_truth_after_change 检查其是否等于上述旧时刻的参考状态。error_was_prev_correct_stale 和 error_was_last_correct_stale 还要求原来确实答对。末次相关量只在末次提及之后可为正。这些指标相互有交集，仅描述输出一致性，不据此推定模型内部遗忘或覆盖原因。

候选/基线方向与预封存评分相同。每组记录改对、改坏、同对、净增、归一输出变化和原文变化，另列终态、具体位置、变化格、变化事件的改对改坏及进出空输出。正式归因将总体计数与主报告逐项核对。

可选三元组顺序为 guard/candidate/base。提议相对原输出变化后，受保护输出分成跟随提议、保留原输出、出现第三种值三类；没有提议变化时区分三者全同和受保护输出另有变化。重合计数满足 proposal_changed = followed_proposal + kept_base + different_third。accepted_gain 和 accepted_loss 仅表示受保护输出等于已改变的提议时的改对或改坏；missed_gain 和 avoided_loss 是保留原输出时错过的改对与避免的改坏。该判定只依赖可见输出，不能据此确认内部参数写入、拒写、回滚或其先后顺序。

## 复现

采用原预封存包中的 propara_grid.py 和 propara_score.py。训练自测以 373 段训练输入产生三套机械模拟预测，使用真正留一段的重合度计算，核对 30 个分层轴的计数、原文位置来源、同名冲突、空值和末次提及、维度错误与三元组异常。归因器只在授权的正式预测和双评分完成后对相应分区运行。

```sh
python3 propara_attribution_test.py train.jsonl dry.json
python3 propara_attribution.py train.jsonl corpus dev private_dev predictions "$SEAL" "$PROGRAM" "$INPUT" primary.json secondary.json attribution.json guard/candidate/base
```

正式测试仍须按独立协议等待另外的预提交、投影和预测封存。三元组按实际臂名给定，可省略或传入多组。
