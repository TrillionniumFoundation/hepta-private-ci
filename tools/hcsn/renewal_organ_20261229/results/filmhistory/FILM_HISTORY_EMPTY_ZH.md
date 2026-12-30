# 补充命题：默认只填空的门在完整脉冲排序链上不会触发

设扩展候选 q 属于已冻结的 49 个程序。若 q 的首关系不可见，则门按定义保留现值。若首关系可见，Roles.rank 的 pulse 对源模板对应的每个程序都产生分数并作全排序。因为 q 在其中，Roles.parse 取首个合法程序时必然得到非空值。Edits.select 只可能保留上游或返回首个活动且合法的程序，故仍然非空。此时 only_empty=True 也保留现值。两种情况穷尽所有输入，结论适用于完整排序、同一首关系集合和同一程序词表。若上游有截断、额外拒答、程序表扩张或不同的合法性门，结论需另证。允许覆盖非空结果的开关具有新风险，不能沿用该命题。

核验程序 film_history_empty.py 在所有程序首关系掩码上枚举全部合法上游与活动选择，再用训练同意词序的 23 个未保护合成排列通过冻结 pulse 计算，逐一检查默认门。没有使用任何未见问句文件、答案或知识图谱。命令如下。

```sh
python3 -I -B -O film_history_empty.py SOURCE_DIR vanilla_train_templates.txt template_pairs.jsonl
```
