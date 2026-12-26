# 原始 DATA_INPUTS.zip 字节装配

完整包为 1880780 B，SHA256 c29ad25be8a8148d15105b302a66519884355b5420990ad0f7ff53606e33f499。

本次仅在 functions.exec 的 JavaScript 内存中组装固定原始字节。未执行候选 Python、模型、资格或科学组，未启动 H、分配云资源、修改宿主或 Git ref。冻结 cloud 源与 AUTH 未改；原 source-only 文档中的 null 保留，由本独立实际字节装配附件补充。

## 原件身份

9 个原生文件经 27 次有界 binary_read 全文取得；每块独立 SHA、offset、next_offset、EOF、size 和固定 version 均核对。文件首末完整 file_info（含内容 SHA、版本和 POSIX metadata）逐字段相同。4 个 JSON 由已指定不可变 Git blob 取得，完整原文在两次读取间逐字相同。13 个成员原始总字节数 1,879,328；所有成员分别符合冻结 FIXED_DATA_INPUTS 的完整 SHA。

## ZIP 格式及独立检查

格式逐项对应冻结 cloud_packet.pack_data：ASCII 文件名按 Python 字典序排列；ZIP_STORED；1980-01-01 00:00:00；Unix regular 0600；version 20；seekable 输出无 data descriptor；无压缩、ZIP64、extra 或 comments。local records 共 1,879,939 B，中央目录 819 B，EOCD 22 B，总额外格式字节 1,452。

装配器以查表 CRC32 生成头，独立检查器采用逐 bit CRC32，另从 EOCD/中央目录读取每个偏移并核 local header、全部字段、连续无重叠、完整原始成员字节与 SHA。检查器不是调用候选 Python。相同固定格式的结论来自源码和字节结构核对，不表述为 Python pack_data 已实际运行。

## 运输

五个 base64 文本 blob 均已完整读回；去除各自唯一末尾 LF 后分别解码，再按 offset 拼接，整包字节与初始内存包完全相同。DATA_INPUTS.parts.json 列全部 offset、raw 长度/SHA、base64 文本长度/SHA 和 immutable blob。ZIP_INSPECTION.json 列 13 个成员的 local/data/central offsets 与 CRC32。

READ_IDENTITIES.json 保留完整首末身份及每个原生返回块的 receipt 字段（字节载荷由 ZIP 原样保存）。原生首末一致性是这些观测点的固定文件事实，不是全局无写者证明。COHORT 的既有 holdout=false 及原来源边界保持。
