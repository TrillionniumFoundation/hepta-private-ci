# R4 实际结果索引

固定 `10b06c7bb48167d704bc54c218fcab846c08e8ccc92df3a512c4fe9d3737224f` 完成一次实际资格；两正常请求、一条独立进程恢复路径。113 源/17 输入前后身份保持，30 神经根调用、7,518,720 dense MAC、156,864 B 新输出，0 训练、0 terminal scoring、0 native。资格通过不等于质量提升或生产采用。

**三项关键限制：**两个请求都在 cell 0，价值差异来自 self-exclusion 支持数 10/11；崩溃点为 slot 0 提交后且输出字节仍为零；崩溃前两次 paid past 读取的逐次耗时没有持久化。所有路径仍选同一 `image1_video4`。

| 文件 | 用途与身份 |
|---|---|
| [ACTUAL_READOUT_ZH.md](ACTUAL_READOUT_ZH.md) | 实际响应、费用、生成、恢复及解释边界 |
| [ACTUAL_PUBLIC_EVIDENCE.zip](ACTUAL_PUBLIC_EVIDENCE.zip) | 完整 61 个公共原件；182,420 B；SHA `75bb54c5671596e44da8b599f40837c00a0d7cee3bf3c3b10417650ae9bce44c` |
| [PUBLIC_EVIDENCE_MANIFEST.json](PUBLIC_EVIDENCE_MANIFEST.json) | 原字节公共 manifest，记录每个成员 SHA/bytes；SHA `9f79359708b58b766819ee01e76372777b188dbeebbececd491f16716a95a294` |
| [INDEPENDENT_READBACK.json](INDEPENDENT_READBACK.json) | 读取封存证据的独立核账：243 个残差、完整十计划值及三路径账；0 新求根/模型/科学运行 |
| [audit/readback_actual.py](audit/readback_actual.py) | 纯标准库复核入口，位于子目录，不改变 R4 源冻结 |
| [SOURCE_FREEZE.json](SOURCE_FREEZE.json) | 113 源码原冻结，不含本次结果文件 |
| [PROTOCOL_ZH.md](PROTOCOL_ZH.md) | 本次实际执行所遵循的 R4 预声明协议 |

解包后的 `results/normal_0/PAID_VALUE.json`、`results/normal_1/PAID_VALUE.json` 和 `results/recovery/PAID_VALUE.json` 保存完整计划点值；三个同名 `RESULT.json` 保存生成/费用/恢复证据；`results/QUALIFICATION.json`、`RUN_RECEIPT.json`、`SUPERVISION.json` 保存完成状态和资源边界。ZIP 本身已核成员 SHA 与 CRC。

图像/视频及重放二进制没有进入公共包：公共 SHA 来自实际执行/收集侧。本地仅对公共字节重新散列，并核对其私有文件 manifest；不声称本地重新读取了私有 `outputs.bin`。外部投递确认仍为 false。所有结果须与上述限制一起引用。
