# 可证明自适应停止增量

六个相同公开凸问题按预设 2 的幂检查，均在第 32 步首次通过严格 F32 舍入格条件：192 更新、36 检查，六个模型全部四张量与既有固定 1024 步 PGD / 同参数域直接解逐字节相同。0 新直接解、0 模型前向、0 测试数组读取。

请从[完整中文报告](../diagnosis_matched_adaptive_review_v1/README.zh.md)阅读方法、实际成本、质量复用范围、36 点独立验证和 `projection_inside_count` 的追加勘误。32 仅是最早通过的预定检查点，未检查 17–31 步。

本增量置于既有 `research/wsp_diagnosis_matched_pgd_20261225` 下，保留相邻目录名称。原程序依赖的 `diagnosis_matched_numpy_v1`、公开输入、固定 PGD 结果和既有停止界，已由前置 commit `6ef3fd2293772f93f3978711d4a3821199a37785` 与 `9b3374602f572f8534e65d7b30c05042cccc105c` 固定。本包不重复复制原数据，不应因解包而自动重新运行研究。重新执行属于新实验，必须使用独立结果目录和新的执行身份。

v1 只有执行前冻结，0 资格或科学运行。v2 修正保存检查点时的目录 fsync 后，一次运行完成。原 executed source / RESULT 不改，报告计数缺陷通过 append-only erratum 解释。公开包只含本轮原创程序、数学、协议、公开 checkpoint 的衍生状态、结果、审计和成本；不含 Hepta 私有样本、激活或 adapter。

根目录 Library 归档为 `Hepta_WSP_adaptive_PGD_20261225_v2.tar.gz`。它按本增量 manifest 收录文件，前置数据通过既有身份引用。完整报告的独立副本为 `Hepta_WSP_adaptive_PGD_20261225_report_zh.md`。Library 回执单独保存，不进入自指 manifest。
