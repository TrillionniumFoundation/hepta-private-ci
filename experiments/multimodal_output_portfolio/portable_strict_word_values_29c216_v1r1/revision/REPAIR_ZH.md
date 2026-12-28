# V1R1：仅运行测量元数据的无损投影修复

V1 的 `words.canonical_json` 明确只接受 Word、Vector、Ratio、Ref、bytes、tuple/list/dict 和整数／字符串／bool／None。`journal.encoded` 直接使用该投影。原 outer 将 `math_wall_seconds`、`closing_deadline_offset`、两个 CPU 秒字段和 receipt 的 `elapsed_seconds` 作为普通 float 传入。因此前四项使 PROCESS 写入进入 closing error；最后一项使 RECEIPT 再抛 TypeError，不能正常成功。这是源级必经错误，不需要运行区间数学来复现。根与 repo_audit 独立全文确认；V1 没有因此被回写或冒称成功。

新 outer 加唯一 `measurement_word` 适配：要求原 Python 类型恰为 float，用 `struct.pack('<d', value)` 保存原八字节，再交现成 Word 的有限数门。五个测量字段得到 `{"f64_le":"..."}`，seconds 单位与原字段名不变，负零也不被归一丢失。NaN／infinity 明确拒绝。没有 float→decimal→float 或浮点→新数值区间转换，没有放宽科学输入的类型门。

PROCESS 和 RECEIPT 各加一句 `measurement_encoding` 明确这只是运行测量。原 `Word.ratio`、`canonical_json`、journal、dyadic、values、saved_input、experiment、verify_saved 逐字不变；profile 仅替换独立 run key，binding 模板同改。精度、项数、根二分、固定两 owner×48 行、计数、全部输入 pin、480/60/540 秒与原字节／AS预算均不变。

修复验证仅做完整源字节对照、AST／compile-only、五个字段的静态调用形状核对。没有导入候选，也没有调用测量 helper、区间核、CE、模型或 FD。下一实际仍是 root 统一准入和唯一启动的新区间数值评估，不是旧科学重跑或零科学只读。新 R1 未获实际通过结论。
