# 缺件表与建议边界（供审阅，未发布）

本候选以 root 已完成的原件为截止，不等新实验，也不修改 04a。所列缺件限定为本候选未收录的全档；不声称整台机器上不存在副本。

| 项目 | 当前可用原件 | 本候选未收录 | 对本批结论的限制 |
|---|---|---|---|
| 旧 J R2 | 完整 request／START／STATUS／LOGS，RESULT／PROCESS／RECEIPT，19,008 B ARCHIVE_REPORT，root review | own ZIP 18,858,908 B，127 成员，SHA256 `04788a613497e01b4e479117fc226899c00da36629ba02d8e5067baba7e45ed5` | 可公布实际 saved reader PASS；不能称 root 本地已逐成员复核该 reader 自证档。 |
| F3 consumer | 完整 request／START／STATUS／LOGS，RESULT／PROCESS／RECEIPT，root review | own ZIP 12,167,550 B，146 成员，SHA256 `4d985bd5b63b06e017ba50980d4cdf8c943e1bf5177004be825fcd668031c778`；本地没有另一个完整 own ARCHIVE_REPORT 文件 | 可公布实际 consumer 对 producer 205 成员的完整消费；不能称本地已下载其自证档。 |
| 旧 J producer | 完整已保存终态 normal 与 64,082 B RESULT、PROCESS、RECEIPT；R2 的全档消费结果 | 207,359,477 B producer ZIP，SHA256 `ca4dff83194ef86f1247e936c79e22904cb5d17b2c9de0e0180402fc1d647b87` | 本次只引用真实 R2 全档消费，不新增一次本地 typed／科学复验。 |
| F3 producer | 本地完整 24,357,575 B ZIP，205 成员，SHA256 `40c14c255b3e3cdd20b1a9ef911c93e1a2461943eda0ef10eb7582a509b48b19`，全部小原件 | 本批需要的 producer 原件无缺项 | 完整 ZIP 原字压缩后纳入，205 成员已仅以标准库再核 SHA／CRC／EOF。 |

## 建议一次发布的边界

1. 纳入三个完整冻结源码 ZIP、source MF、原交付控制及已完成的 F3 source-only peer；不把历史 null 模板改为实际成功。
2. 纳入旧 J R2 完成原件、原 V1R1 失败原件、旧 J producer 的完整终态原件，以及 F3 producer／consumer 的完成原件。
3. 保留 F1／F2 已发布失败路径和确切原件哈希引用；不复制改写旧失败，不改变旧 checkpoint 的状态。
4. 完整大原件使用 ZIP 或可逆 gzip；候选文本行数以完整新增行保守计数，不以摘要替代原记录。所有新增路径只在新 04b prefix 内。
5. 不纳入本轮之后的新运行、J1 reader、two-scope extractor、R6 或后继实验；04a 中 J1 的实际 HOLD 与原件保持原字。

上述远端全档可在未来独立追加；它们不妨碍本批以明确边界公开已完成 normal、source 与实际保存消费者结果。本候选没有构造新的资格门，也没有把未取得的全档填成通过。
