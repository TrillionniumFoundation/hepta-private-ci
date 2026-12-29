# F3→N1 完整保存证据：两段原字运输版

reader V1R2 作业 `1a2c12d442b-49c7-14279` 已 exit 0、输出完整耐久：stdout 223 字节，stderr 0，总耗时 22.17520330901607 秒。根端已完整核 reader ZIP 的 226 成员及内嵌 F3 的 205 成员。本交付只新增运输形式，没有重跑 reader 或科学实验。

## 完整 ZIP 的重组

连接器拒绝了完整 ZIP 的一次 create_blob：17,287,648 字符 base64 超过 MCP 的 16 MiB 请求体上限；标准 gzip 仍为 12,879,652 字节。原 v1 的 13 件候选与 HTTP 400 原封套保留。本 v2 在 Git 保存两个连续原字 binary part；**原始 raw ZIP 本身没有上传为 Git blob**。

将本目录完整取回后运行 `python3 REASSEMBLE_ORIGINALS.py --output ORIGINALS.complete.zip`。脚本以 create-only 写入，先核两段长度/SHA，再核完整 ZIP、226 成员、内嵌 205 成员、96 源 payload 及 source before/after 字节；它不执行其中的代码。输出已存在时拒绝覆盖。

重组结果必须恰为 **12,965,736 字节 / SHA256 `122514ea4040c87726607170fbe1d85b33ea31e70ccb97a7846b8f172c4159ff`**，与已准入原 ZIP 逐字相同。`ARCHIVE_TRANSPORT.json` 给出两段顺序、offset、完整 pins 和 raw ZIP 的预期 Git SHA；预期 SHA 不表示该 raw blob 已上传。

## 准入范围

| 层级 | 完整字节与成员 | 根端证据范围 |
|---|---|---|
| reader 原 ZIP | 12,965,736 字节 / 226 成员 | 已完整下载，逐成员核 SHA、CRC、EOF；本运输版可精确重组。 |
| 内嵌 F3 forward ZIP | 24,357,575 字节 / 205 成员 | 已在完整 reader ZIP 内逐字核验，包含 42 captures、44 frames、12 boundary calls。 |
| 原 F3→N1 producer ZIP | 96,877,479 字节 / 2,686 成员 | 实际 reader 已完整流读准入，根端另核全部成员描述符；根没有重新下载该 96.8 MB 全档。 |

已保存关系包括 283 个完整 typed graphs，另加 3 个 stencil；214 条 sampler CDF 整数/ACK 关系；paid_steps=1 的当前 parent、四输出与费用链接。不是 286 个独立 typed graphs。reader 的模型/native/H、codec、producer 数学及 Q192 重执行计数均为 0。

源 MF 为 `4ed8757eaaab8e2b2b8f7e95af6f67dac149cb84ea33d018034ab27f0fc54043`，96 payload 原字在 reader ZIP 的 `source/`，SOURCE_BEFORE 与 SOURCE_AFTER 完全同字。原资产凭据仅按保存字段关联，没有重建 live 15FD。历史资源观察不代表当前机器状态。

本结果没有质量改善、随机分布正确性、策略最优、硬件加速、反向图恢复或 Agentd commit 闭合结论。旧 d309 metadata 导入失败和未执行 4c57 的 key 缺陷继续在 source provenance 中；运输 timeout/broken pipe 原封套也保留，不改称科学失败。

## 完整原件导航

| 文件 | 内容 |
|---|---|
| `ORIGINALS.complete.zip.part00`、`ORIGINALS.complete.zip.part01` | 全部 ZIP 字节，按顺序拼接；不是重压或截取 ZIP 成员。 |
| `REASSEMBLE_ORIGINALS.py`、`ARCHIVE_TRANSPORT.json` | 有限的原字重组与 SHA/CRC/EOF 校验。 |
| `READER_RESULT.original.json.gz` | 完整实际 RESULT，无损解压为原 18,387 字节。 |
| `READER_RECEIPT.original.json`、`READER_PROCESS.original.json` | 原回执及过程记录。 |
| `ROOT_FULL_EVIDENCE_ADMISSION.original.json` | 根端 226+205 全成员准入，保留严格范围。 |
| `ROOT_COMPLETE_MEMBER_INDEX.original.json.gz`、`READER_SOURCE_MANIFEST.original.json.gz` | 完整原索引和源 MF。 |
| `ROOT_EXECUTION_EVIDENCE.original.zip`、`EVIDENCE_FILE_INDEX.json.gz` | 34 份根 source/normal/verifier 原件、打包脚本及索引，36 成员；内层原工具 JSON 不重排。 |
| `TRANSPORT_EXCLUSIONS.json.gz` | 198 份成功工具分片的完整本地 locator、原件 SHA、offset 和 chunk SHA。它们留在本地，不重复发布 base64。 |
| `V1_TRANSPORT_ATTEMPT.original.zip` | v1 README/manifest/控制清单、完整上传回执（含 HTTP 400）、原构建脚本及本地命名修正记录。 |
| `PUBLICATION_VALIDATION.json`、`FILE_MANIFEST.json` | 本版原字关系检查与全部文件索引。 |

所有 gzip 都保留完整原文；原工具封套未重序列化，u64 未转换。此版重组的是 reader 原 ZIP，不是未重新下载的 96.8 MB producer 全档。
