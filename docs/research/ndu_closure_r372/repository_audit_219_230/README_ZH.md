# Canonical 219–230：Root 全文接合

固定原仓身份：85f378d4738b655294ff3b31647a2817ba87232c。原 canonical 分母 3898，selected hepta src 917 另列。
Root 已完整读取 12 个原检查点及全部 42 条新增语义记录，并独立接合旧/新 ledger 与原剩余集合。

|范围|新全文|Root 保存集合检查|域内累计|剩余|总支持账|
|---|---:|---:|---:|---:|---:|
|219–222|12|4163|1184|2714|1398|
|223–226|16|4175|1200|2698|1414|
|227–230|14|4169|1214|2684|1428|

12507 项保存集合/身份检查全部通过，不作为新测试或额外全文阅读数。
域外 214 不计入3898；旧行逐字段不变，原59条SHA256缺失仍为null。
检查点229的文字行数曾写76，原实际73；更正保留，不改原ledger。

## 本批实质边界

- ReverseJSONL 默认未设逐行上限；现有可选帽会跳过超长记录，不能当作无损修复。
- ready→pending→ack 的原接线存在；Closing期间的已发消息ack不是误清理证据。
- delegate cancellation 不等于底层I/O已经物理停止。
- stdio连接结束后registry shutdown已有；并发permit不能独自限制排队字节。
- TaskHead/Memory具备真实运行记录，但不能据此认定四模态原始输入encoder已经完整接入。

SNAPSHOT_230_ORIGINALS.json 无损保存最终原快照全部成员；NEW_42_FULL_TEXT_READ.jsonl 保留42条原语义记录。
ROOT_JOIN_RECORDS.jsonl 每行一个完整范围检查对象，包含全部12507条检查；无裁剪或抽样。
joinCanonical.function.js 是实际使用的严格集合接合程序；不执行候选模型。
后续同行已继续阅读更远检查点，但未在此处提前合并成Root已接合覆盖。
