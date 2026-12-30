# HCSN 历史机器记录扩查

以旧清册的 44,762 个不同 Git 对象为母集。清册已检查 22,184 个，本段独立增加 R 类 8610 个，共 223587983 字节。并入 [109 个已核数值载荷](history_numeric109.json)，共 30903 个已核、13859 个未核，其中 R 类未核 1565 个。同一内容出现在不同路径只计一次。其他轮次与此段有重叠，使用最新累计版和独立 P 类索引去重。

本轮逐项获取固定版本原始字节，复核 Git 对象摘要、UTF-8、JSON 或 JSONL 完整解析。R14469（3876 字节）、R17094（15496 字节） 字节身份成立，但未完整通过 JSON 解析。顶层对象 8122，数组 351，另有 135 个 JSONL 文件共 5175 行。顶层布尔资格肯定标志命中 637 件、否定标志命中 55 件、非零退出码 36 件。显式零步数字段 119 件、正步数 23 件。各类可交叠，字段仅用于后续查证，不给“已通过”“无需预训练”或“无反传”的科学结论。原生 JSON 解析会合并同名键。顶层可遗漏嵌套证据，同一文件可能声明多项相互独立的条件。

80 个优先目标包含 71 个机器记录和另页 9 个数值载荷，全部计入。经第二次取回复核的对象也只计一次。分批保留固定清册序号、位图、字节数、格式与标志、单批 Git 绑定摘要。R1 对应第一个字节最低位，序号按旧队列固定，非本轮排序。未收原文、设备明细、个人路径。单件读取大于 2,625,000 字节或内容身份不可证，不计新增。R17809、R13096 超过本脚本单件上限，分别由 history_task_value.mjs、history_clock_project.mjs 校验。其他汇总合并时各加一次。

## 复核

旧清册与缓存仅在本地使用，按 Git blob ID 命名缓存文件。首行可离线复算去重、位图和总计。后两行需原始对象，重放字节、格式与字段抽取。GitHub 只读核验采用同一 V8 函数，Python 汇总已复算。
  
~~~sh
python3 -I -B history_batches.py "$LEDGER" history_batches_8610.json --map /tmp/machine-map.json
node history_receipt.mjs /tmp/machine-map.json "$CACHE" /tmp/machine-fresh.json
python3 -I -B history_batches.py "$LEDGER" history_batches_8610.json --fresh /tmp/machine-fresh.json
~~~
