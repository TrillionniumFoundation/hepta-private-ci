# V51 checkpoint02：实际续步、失败与准备状态

本页固定在研究分支基线 `b61620ee94d4578b5f0a43f5d7515182f9f917a3` / tree `bf83a40409ad2984644e1b688ab9c2089cdb30ae`。它追加原件，不改写此前 42 阶段核心材料或 checkpoint01。max2 的终态补充在本候选冻结前收到并已纳入；后续状态不在本快照中。

## 已观察的执行状态

| 范围 | 实际结果 | 本次能支持的结论 |
|---|---|---|
| N1 `/data`，`1a2bf4879bf-49c7-eb15` | PASS，work 107.959177 s，whole 129.444678 s，user CPU 68.046191 s | 原 b01a 源、原 F02、CPU22、原 900 s 工作预算；4 common、1 conditional、0 unselected、16 q、3 active，完成四 payload。 |
| N1 home R1，`1a2bf365d10-49c7-e84c` | FAIL，work 900.040934 s，whole 927.658085 s | 已越过旧 identity 问题，在最终 compose 的 `codec.visible:return` 保全 / directory fsync 处到期；完整失败原件保留。 |
| max2，`1a2bf520619-49c7-ec5f` | PASS，work 119.717498 s，whole 144.642634 s，user CPU 79.895001 s | 1 root、1 common4、2 paid/decision、32 q、6 active、3 predecessor；V−→V− 后 horizon；0 unselected / intermediate codec。 |
| iterative J `/data` 源安装，`1a2bf3cd197-49c7-e96e` | PASS，25.004976 s | 完整 783 原件 / 342 AST、源前后同字；449871 B 报告的 7 块运输已逐块及全字核对。没有启动 J 科学候选。 |
| iterative J 环境 R1，`1a2bf3f6b97-49c7-e9be` | FAIL，420.213937 s | 资源观察通过，但完整 venv inventory 的 `os.read` 到期；`combined_environment=null`，0 模型/目标/native/候选。 |
| 环境 R2，`1a2bf498159-49c7-eb34` | RUNNING 快照 | 仅本轮指定的 STATUS01 / LOG01–03。观察器工作上限改为 1260 s，closing 60 s；不改变科学候选预算，不预填环境 PASS。 |
| fresh F，`1a2bf296dd1-49c7-e5eb` | FAIL，whole 1207.329523 s | video vision tower MLP `F.linear` 内达到 1200 s 工作截止；不能据此证明 CPU 分配是原因。 |
| provider 再观察 | Colab `AUTH_KEYRING_LOCKED`；Kaggle `HTTP_ERROR` | 正常查询进程完成不等于 provider ready 或算力分配；本次结果均未 ready。 |

N1 与 max2 的 PASS 指实际路径完成。两者均复用原已完成 F 的返回，未调用新 foundation、native、目标或权重更新；没有质量测量、随机分布认证或 Agentd owner commit。固定调用字选择的 V− 路径不等于统计抽样评估。四 payload 是实际小结果中的原始描述符，本 checkpoint 没有下载并独立消费这些大科学归档。

## 原件导航

- [N1 `/data` 小原件审阅](01_lazy_N1_data/ROOT_TERMINAL_SMALL_REVIEW.json) 与 [RESULT](01_lazy_N1_data/terminal_decoded/RESULT.json)。
- [N1 home 失败 PROCESS](02_lazy_N1_home_failure/terminal_decoded/PROCESS.json) 与 [RECEIPT](02_lazy_N1_home_failure/terminal_decoded/RECEIPT.json)。
- [max2 小原件审阅](03_lazy_max2/ROOT_TERMINAL_SMALL_REVIEW.json) 与 [RESULT](03_lazy_max2/terminal_decoded/RESULT.json)。旧 RUNNING 和新终态均保留。
- [iterative J 安装报告](04_iterative_J_data/INSTALL_RESULT.original.json.gz) / [完整安装读回审阅](04_iterative_J_data/ROOT_INSTALL_ACTUAL_REVIEW.json) / [环境 R1 失败](04_iterative_J_data/environment_failed_decoded/RESULT.json) / [R2 来源审阅](04_iterative_J_data/ROOT_OBSERVER_R2_REVIEW.json)。
- [fresh F 失败 RESULT](05_fresh_F_timeout/failed_f_decoded/RESULT.json) 与 [原字 receipt](05_fresh_F_timeout/failed_f_decoded/RECEIPT.original.json)。
- [Colab](06_provider_reaccess/COLAB.LOGS_01.original.json) / [Kaggle](06_provider_reaccess/KAGGLE.LOGS_01.original.json) 完整查询日志。

## 源码、理论和独立源审

- [max2 完整源码 ZIP](07_sources/lazy_max2/SOURCE_ORIGINALS.zip)、[推导](07_sources/lazy_max2/DERIVATION_ZH.md)、[协议](07_sources/lazy_max2/PROTOCOL_ZH.md)、[独立源审](07_sources/lazy_max2_peer/REVIEW_ZH.md)。
- [iterative J data-location 完整源码 ZIP](07_sources/iterative_J_data/SOURCE_ORIGINALS.zip)、[精确位置差分](07_sources/iterative_J_data/B60F_TO_DATA_LOCATION.patch)、[执行说明](07_sources/iterative_J_data/ROOT_SEQUENCE_DATA_ZH.md)、[独立源审](07_sources/iterative_J_data_peer/REVIEW_ZH.md)。
- [categorical→joint 理论](08_categorical_to_joint/THEOREM_ZH.md)、[实现边界](08_categorical_to_joint/IMPLEMENTATION_ZH.md)、[完整 ZIP](08_categorical_to_joint/delivery/SOURCE_ORIGINALS.zip)。该包仅源/证明，未执行本包数学函数；不能据此宣称连续 joint portfolio 已训练或已部署。

## 字节完整性与范围

[完整索引](INDEX.json.gz) 列出每个发布路径的原始 bytes/SHA256/Git blob、存储 bytes/SHA256/Git blob、原始行数和 gzip 对应。`.gz` 是完整原件的确定性无损压缩，解压后必须等于索引原 SHA；没有重排、截断或重新序列化工具内层 JSON，u64 原字保留。大于 490 行或 64 KiB 的文本采用 gzip；每个发布阶段新增文本不超过 490 行。

[保存元数据核验](ACTUAL_METADATA_REVIEW.json.gz) 记录 9 个 normal、1157 项原字/身份/运输关系检查，未运行候选或科学 reader。完整源码 ZIP 的 EOF/CRC/每个 manifest 字节已核。实际大归档只记录 receipt 描述符，本 checkpoint 不声称独立全档读回成功，也不把源审/AST 或理论条件当实际训练改善。

[声明清单](CLAIMS.json) 与 [排除清单](EXCLUSIONS.json) 给出固定快照边界。原 core 的十个控制文件在 [core_controls](../../core_controls/) 原字附入；其中历史状态保持历史，不被本页覆盖。
