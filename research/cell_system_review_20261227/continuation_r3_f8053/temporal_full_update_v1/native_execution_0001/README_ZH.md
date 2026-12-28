# 全可写参数原生执行：完整原始证据

本目录补齐 `b6f53d4e409dc45beed9c743426395670b256411` 已发布的全参数更新结论所依赖的完整原生执行包。执行前设计、实现绑定、原始调用以及独立区间验证各自保持原始身份。归档与传输没有重新运行模型。

## 完整性

`FULL_UPDATE_RAW_EVIDENCE_HIGH.tar.xz` 为 8,678,304 字节，SHA256 为 `95485c53475c68757174c692c8381ffa1be13eb830c9f0f26869aad31618ba65`，Git blob 为 `da7ffe3a8017ef0b17d06f7ac73052fee3b9da13`。解压后的 tar 流为 117,401,600 字节，SHA256 为 `679f2b3dcd6b393d84af09f95a597fa19ccc221d792d7ae518cdfd71a82409ac`。其中 385 个常规文件的内容总计 117,096,874 字节；文件内容总量与包含头部、填充的 tar 流长度分别记录。

原始压缩包为 10,730,404 字节，SHA256 为 `97597c892338823d416f3429b9efeb526a9699f27f2b1f5f4803d76162220cf1`。本目录的更小压缩包通过无损重压缩得到，两者对应同一个完整 tar 流。`RAW_EVIDENCE_MANIFEST.json` 保留原始压缩与逐文件记录，`HIGH_TRANSPORT_BINDING.json` 绑定新压缩表示。根代理另行流式复核了全部 385 个成员、完整 tar 身份和 46 项交付文件，没有将 117 MB 原始树重复写入本地磁盘。

## 科学结果与原始记录

唯一原生资格执行 job 为 `1a2bad7b806-49c7-39ac`，实际 50 次调用、53 条检查记录。19 次接受包括 5 个正步和 14 个零步，31 次拒绝全部保留；no-reset 的预定后续步返回 status 4。原生输出与整数参考的 2,244,793 个输出词完全一致。执行时尚未完成独立区间求值，因此原始 `summary.json` 的 interval pending 状态原样保留。

之后完成的独立区间验证在 `../interval_review/result_0001/`，其输入在求值前发布于 `4a1c05d3a2dd1436fb91cbd54ad32de6778c7e43`。七个不同完整端点给出五个严格下降，另有十四个精确恒等；根代理复核了 11,020 项保存结果。合并判断见 `../COMBINED_ASSESSMENT.json`，数值结果和作用域见 `../RESULT_REVIEW_ZH.md`。

本包验证固定的 Q40、两层、37,212 参数有限事件模型，其中 36,992 个坐标可写。目标是明确的每事件平均半平方误差，不将其改称全局 NDU。普通请求中的有效学习、typed artifact 的实际采用、冷启动后的再次使用、任务迁移和 RSI 仍由各自的实现与实验验证。

## 阅读入口

- `ROOT_ARCHIVE_REVIEW.json`：根代理对完整归档的独立身份与覆盖复核。
- `RAW_EVIDENCE_MANIFEST.json`：完整 385 文件清单及逐项长度、散列。
- `DELIVERY_MANIFEST.json`：执行、资源、构建、传输等 46 项交付记录的身份。
- `science_process_start.json`、`science_terminal.json`、`science_stdout.jsonl`：原生资格执行的正式启动与终态。
- `summary.json`、`dispatch.jsonl`：原始执行汇总和全部调用索引。
- 归档内 `runs/rog_0001/qualification/`：全部请求、输出、初始/终态参数、拒绝案例及参考输出。
- 归档内 `runs/rog_0001/source/` 和 `runs/build_0001/`：冻结输入、源码、构建收据与原生 ELF。
