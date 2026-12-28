# 正式 B1 原始失败：根代理复核

原 job 1a2a5ead068-d253-17847 于 2026-12-24 03:02:34.683 UTC 返回 exit 1；权威记录为 failed，非 timeout、非 cancelled，输出 durable/complete。研究状态 RETURNED_INCOMPLETE，原失败不可替换成成功或重试结果。

## 直接原因与真实工作

首个 hia_local seed 20261223101 的第二代 step.048 已完成该 phase 的 17 次 native 返回。phase 开始前留存量 134,099,498 B，结束观测 134,903,561 B，超过原 LIMIT_OUTPUT=134,217,728 B；envelope 收尾为 134,961,820 B。
原 phase 的 error=null，资源终检把状态置为 FAILED；unit 终态为 KNOWN_RETURN、预算 VIOLATION，随后 controller 按原规则停止。资源计数是单元目录下当时独立常规文件的逻辑字节总和，不是累计写入量或历史磁盘峰值。

根代理完整读取、解析原 GROSS_AND_SHARED_COST.json（285,890 B）和 COST_RECORDS.json（336,035 B），独立逐行计数：358 条，357 COMPLETE、1 FAILED；1,921 native、4,517 Reader，计数非精确项为零。两个原文件未重新序列化，按原字节保留。
八个 frozen 单元各 286 Reader；首个 hia_local 单元 2,229 Reader、1,921 native。未启动的其余单元没有提升为零成本成功结果。
已触及九单元各自时间不等式均为 within；失败单元 gross=533,651,085,122 ns，共享 science=2,739,326,130 ns。整个研究仍不满足完整56单元验收。
原 E_RELEASE_EVENT 不存在，尚无 E 模型调用。该结论与初始化 curator 的身份/哈希目录读取分别记录。

## 原件及解释范围

本目录发布原 controller 失败、终态、失败 phase 完整原结果、成本投影、两份完整成本账本、只读诊断和根代理核对。完整逐 phase、模型返回及运行原件正单独封存；本目录不冒充完整归档。
原 h stdout/stderr 均为零字节，错误通过 controller 失败文件留存。终态的全部输出已持久化；不能因外层 stderr 为空推断没有错误。
历史总成本仍为 null，原 raw-to-result 成本缺口没有闭合。此处无完成的 HAR 方法比较、完整模型收益或 RSI 结论。
后续只能使用单独冻结并审阅的新版本方案。本轮不修改原上限、不删除原件、不重启原 job，不新增模型或资格执行；存储体积分析与新方案另存。
