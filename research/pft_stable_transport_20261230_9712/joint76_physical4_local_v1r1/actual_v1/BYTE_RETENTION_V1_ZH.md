# Physical4 Local R1：完整原字节交付

本次保存已完成实际的完整 ZIP、独立 OP 和 ZIP 全部 31 个成员。工作仅包括只读字节传输、SHA/CRC、UTF-8 无损转换及 Git 对象身份核验；没有再次调用 prepare/generate/merge、模型、solver、Fraction 算术或数组解码。

## 完整原件

- RESULTS_ARCHIVE.zip：8,080,791 B，SHA256 cb6137b0fd972b29225309b134f96b0f57ff8371e0591100f3ccb8977710de26，Git blob a6beb00bb7a23aa3f1d9fd49baff7c441de86b61。
- OPERATOR_RESULT.json：27,696 B，SHA256 7649cc6909309751bf10cd394f8b5108539f6a18c2b4f89227d5103d9fbb8983，Git blob 9b30a7e92d4b31e68a425de4a666c37125618706。
- 全部 ZIP 成员共 8,076,741 B，按原名置于 archive/。四 reply、common、四 packet、merged、trace/status、输入、源和运输记录均为完整原文，没有以摘要代替大文件。

完整 ZIP 已通过 create_blob(base64) 成功保存，返回对象 ID 与本地原字节计算的 Git 对象 ID 一致。本次没有再读取该 8 MB Git 对象全部正文；创建确认不冒称远端正文 readback。OP 与 18 个新成员对象均已完整 Git readback，逐字一致。原 source/input 及重复正文复用同一对象，范围逐项列在清单。

## 读取与身份

初次全 ZIP/OP 读取核固定长度、完整 SHA 和前后文件版本，并逐成员核 CRC、原 ZIP_STORED payload 字节。随后以每次最多 64 KiB、最多四并发，共 124 个不重叠范围收齐 ZIP；各范围版本一致，块 SHA、拼接长度、全 SHA 和成员 SHA 全相同。范围读取没有失败、未知或重试；OP 另一次完整取得。纳秒版本以十进制字符串保留，避免 JSON 浮点失真。

初次索引及正式传输各读取 ZIP/OP 一次，共返回文件内容 16,216,974 B。内存内成员读取另计。并行工具 wall 不能相加为总体时间；这些都是字节保存成本，科学实际成本由 Root 报告。

## 布局与范围

RAW_BYTES_MANIFEST_V1.json 保留每成员 offset、长度、CRC、SHA 和 Git blob；BYTE_TRANSFER_LEDGER_V1.json 保留每范围、读取终态和回读范围。完整原 ZIP 已保存原头与目录字节，不需要从成员猜测重建原归档。

没有写 Root 预留的 ACTUAL_RESULTS_V1_ZH.md、ROOT_COMPLETION_SUMMARY_V1.json、ROOT_POSTCHECK_V1.json，也没有移动 ref。本交付确认留存完整性，不代替 Root 对原实际数值结果的判断。

对象位于 TrillionniumFoundation/hepta-private-ci 项目仓库；文件名 .private.json 不产生私有访问权限。
