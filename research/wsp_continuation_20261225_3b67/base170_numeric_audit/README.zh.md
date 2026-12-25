# 实际底座 170 张量数值审计：公开资料

一次已冻结的只读扫描检查了同一 643,835,514 字节 checkpoint 的 170 个张量，共 321,908,998 个存储数值，全部有限。实际扫描与 SHA 使用同一顺序读取，未调用模型、GPU 或梯度，也未改写参数。全量逐张量表及数值解释见 `TENSOR_STATISTICS.csv` 和 `RESULTS.zh.md`。

## 文件身份和去敏边界

`SOURCE.py` 是原执行源码的逐字副本，SHA-256 为 `b10e817d89f4af7c5aa1ae0ced6cd3cae9867a31d1945b1618a336e5bc7b56a2`。`PUBLIC_RESULT.json`、CSV、报告和冻结记录也按已审查字节发布；本次发表没有重扫 checkpoint。

`PUBLIC_PROTOCOL.json` 是明确标记的公开派生文件，不是当时执行的冻结协议。它将原协议的 `/input/path` 与 `/interpreter` 两项私有主机路径替换为占位符，并增加公开派生标记与原协议身份。其余原字段保持相同值。原 `PROTOCOL.json` 为 2,271 字节，SHA-256 为 `18ee5cc59a4aed381e0d32e6e08acbd50307142d8ada3a1d23b703c162d65f5f`，保留在私有交付中。公开派生文件不能冒充原协议的字节或哈希，也不能直接用于恢复原执行身份。

原 360,481 字节 `results/RESULT.json`、原远端请求、完整采集包及主机日志保留私有。公开摘要删除实际解释器路径，其余公开环境字段逐项与原结果核对。`PUBLICATION_DERIVATION.json` 列出原件、公开件和精确变换。

## 独立审查

`RESULT_AUDIT.json` 记录对保存结果、全部 descriptor、精确矩关系、旧选定张量身份及输出档案的独立核验。`PUBLIC_DERIVATION_REVIEW.json` 另核对公开摘要与全部 170 行 CSV 的对应关系。审查只读原统计工件，没有再次读取底座或执行模型。可重用脚本为 `audit_saved_result.py` 和 `audit_public_derivation.py`；要重做完整历史核验，需要授权私有包中的原协议、原结果和来源回执，公开目录本身不含这些私有输入。

首次公开派生检查把环境字典要求为整体相等，因公开摘要故意删除私有 `executable` 路径而拒绝。随后检查改为确认恰好省略该键、其余字段逐项相等；原科学结果未改动。该审查失败记录作为 `PUBLIC_REVIEW_ATTEMPT1.json` 保留。

`PUBLIC_EXECUTION_RECEIPT.json` 汇总原持久终态与来源哈希。CPU 100%、内存 256 MiB、nice 19 和监督超时 180 秒在提交参数和远端 durable request 中一致。没有保留运行中的 cgroup 属性快照；完成后已卸载 unit 的默认值不构成实际运行约束证明。实际最大 RSS 为 46,432 KiB，affinity 为 `[0]`。具体范围见 `RESOURCE_REVIEW.json`。

## 结论范围

这关闭了全部 170 张量是否含 NaN/Inf 的存储数值证据缺口。有限参数不保证任意输入的输出有限，更不证明语义电路正确、交易收益或泛化能力。矩阵地址映射和温度调用链是独立源码证据；统计摘要没有将幅度或 shape 当成可直接编辑的故障诊断。
