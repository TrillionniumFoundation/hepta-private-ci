# 主报告、README 与模型索引：第二轮闭合复核

**原 R1–R6 六项文档及证据问题均已闭合，未发现新的实质性错误。** 此结论只针对下列文件版本，不把尚未完成的训练或质量任务记作完成。

| 审阅文件 | SHA256 |
|---|---|
| [总报告](../HCSN_Stem_Architecture_Audit_20261227_ZH.md) | `f6d9eaf5d8d7fbcbb355d270fc2643724c5a0fdff3873996a57fd01d80aeb2a8` |
| [模型索引](../MODEL_ARTIFACT_INDEX.json) | `9ce3bdf3416a72e85c0f9d95ec15366d1a8eb58445bfa86315d4a9d1bf02f6bb` |
| [实现 README](../../../tools/hcsn/rsi_stem_20261227/README.md) | `bf62d4b398c3d092c499a791ab8ffdd14928ba319e3a3960e3b3ed7fa93055aa` |

## 六项问题的闭合依据

| 原问题 | 本次核验 |
|---|---|
| R1：500M 成对证据缺口 | 两个实际容器、fit／selection／materialization 和全 135 窗口 GPU 回执齐备；尺度扩展 manifest 的 44 项 SHA／字节数全部匹配，并与 Git 提交 `d13bc7b378d4f770ebf219d2b02c0e165862b926` 的 blob 逐字节相同。1B all 仅声明实物及 8 窗口重载，成对完整资格仍待完成。 |
| R2：100M 父容器身份 | 正文、README、索引明确使用 last64 `dd205c…`；原 plan 和父参数审计确实绑定该 SHA。不同 best.pt 容器没有被当作同一文件或未经核验的等价张量。 |
| R3：仓库范围 | 41 仓默认树、主仓 5,915 heads 和 247 HCSN 分支分开表述，保留路径覆盖与逐行历史审阅的区别。 |
| R4：数学适用范围 | 固定特征平方损失／ridge、截距、全局正则和 mask 条件明确；logistic IRLS 单独限定。收缩明确要求相同逐层系数及区间长度；理论补充区分精确算术与浮点一致性。 |
| R5：执行快照 | 1B TRAIN PCG、未启动新 fit、未知采集终态、未确认 baseline 与 09:18:09 隧道错误分别记录；不会由传输错误推断计算失败或完成。旧 worker TEST 仍按回执声明未打开，56 项合成资格不替代真实评分。 |
| R6：索引可追溯性 | 18/18 项来源回执 SHA／字节数匹配；每个产物的 SHA、绝对路径和字节数都在同一来源记录中匹配。额外数值资格和父审计摘要全部一致，索引有时间及精确文件指针。 |

18 个条目是 **18 个文件容器**：8 个首轮 best／last、5 个 Predictor 分化、3 个 worker 分化、2 个共享 bundle；不代表 18 种架构或 18 个已获通用质量资格的模型。本审阅核验的是已有回执，没有重新加载或重算 GB 权重。

主报告的 74 个相对链接、README 的 7 个相对链接及理论文档的 1 个相对链接全部存在，均位于交付树内。唯一外部 PR 链接未重新联网查询。尺度证据已在本地固定 Git 提交核对，本次不重新查询远端分支状态；旧 remote-tracking 缓存不作为当前远端 head 的证明。

原 [MAIN_REPORT_INDEX_REVIEW_V1.json](MAIN_REPORT_INDEX_REVIEW_V1.json) 与 [MAIN_REPORT_INDEX_REVIEW_ZH.md](MAIN_REPORT_INDEX_REVIEW_ZH.md) 按原字节复制，旧审阅的版本、时间与结论未改。逐项来源摘要与检查记录见 [RESOLUTION_V2.json](RESOLUTION_V2.json)。本轮只写本目录，没有执行模型、fixture、真实 TEST、远端调用或 Git 暂存／提交；也没有向仍在选参的代理转发未来指标。
