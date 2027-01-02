# 首次全仓扫描 137 条新增诊断：逐项源码分类

固定原件：merge `4a3f7d4fc96a4322a57325336eab805f56f52f32`。
原 run 53255111474 / job 164921074146 / attempt 1。
这是离线源码审查，不运行 scanner、模型、载荷或应用，也不接受任何新增诊断。

## 完整结果

| 类别 | 条数 | 核对与建议 |
| --- | ---: | --- |
| 明确 base64 载荷 | 114 | 每条匹配 JSON 中实际编码字段；保留载荷字节，按完整源 blob 和精确诊断审阅。 |
| JSON 内嵌源码标识符 | 3 | SOURCE_PACKET_R0 的 review_saved.py 文本与独立源逐字相同；都是局部变量 ot。保留原件。 |
| JSON 图符号 | 1 | SOURCE_CONSTRUCTION_R0 中 `["nd", "u64"]` 的符号名。保留图原件。 |
| 程序或数学标识符 | 17 | bU、bu、nd、ot 均有定义和实际引用；保留已冻结源码，逐项审阅，不加全局 ignore。 |
| 已发布作者网址 | 1 | people.bu.edu 是文献作者的链接域名；保留准确 URL。 |
| 普通注释用词 | 1 | collect_evidence.py 的 unparseable；可考虑改为 unparsable，但先确认该 first-execution wrapper 的外部冻结约束。 |

合计 137 条。分类不是接受决定，也不意味着既有 review 类别可以未经核对地扩张。
代码变量与数学符号属于不同语境；本清单保留各自具体定义和用途，供根代理逐项判断。
原始数据载荷不因 Codespell 的随机词匹配而改写；普通当前文字可在确认可修改后作精确修正。
尚未核实 collect_evidence.py 的周边 SOURCE_LOCK/执行清单是否要求该 live 路径不可变，因此本审查不把它标为已经可以修改。

## JSON 118 条的确定对应

以原文件的 JSON 语法逐层定位字符串值，绑定实际字段路径、编码声明、载荷路径及原始行/列。
同一行、同一 token 的重复诊断按原字节顺序保留为独立项。
118 条全部与该行中精确 token 的出现次数一致，没有无法归属或多字段歧义。
114 条位于字段名或显式 encoding 声明为 base64 的长字符串，且字符串满足 base64 字符形状。
此核对没有解压或执行载荷，也没有重新证明各载荷的科学结论。
其余 3 条是明确的源码 content 字段，1 条是 u64 图符号；不能把它们笼统称为二进制。

## 非 JSON 标识符的实际用途

- retention PROOF 的 bU（2）：binary64 可表示上界的字序端点。
- object_tasks/trace_repair/evidence.py 的 nd（3）：dispatch 在原 trace 中的行号，约束后续观测位置。
- temporal_secant 的 bu（5）：误差上界递推变量，参与断言与半径计算。
- fee_risk review_saved.py 的 ot（3）：原保存执行的 outer 记录局部别名，读 returncode 和 group-empty 标志。
- risk_boundary generate_hia.py 的 nd（4）：除法计数的 u64 节点及环境更新/预算比较。
- README 的 bu（1）：people.bu.edu 域名片段；不是待翻译的英文词。

## 可核对原件

`CLASSIFICATION_137.json` 含全部精确诊断、诊断 SHA256、原 log 行号、固定源 Git blob、源码窗口和字段依据。
JSON 大字段的窗口被明确标记为截取；完整源仍可由固定 commit 与路径读取。
`SOURCE_IDENTITIES_17.json` 含全部 17 源的 Git blob、实际 UTF-8 字节数及重新计算的 SHA256。
总计 10,006,691 字节原文均已读取；本轮没有修改任何原文、review、ignore、scanner 或阈值。
由于连接器出现限流报告，分类阶段仅使用已成功取回的 cache，不循环请求 GitHub。
