# 两组已完成的普通测试：two-moment 与 TV104 adapter

状态：两组原 ordinary unittest 均已完成，分别 8 / 8 通过；ROOT 已接受完整原件及 Library 交付。这里保留各自的一次实际调用，没有重跑，也没有新增通用资格、候选或参考。

| 任务 | 实际 named tests | 权威终态 | 原 ZIP |
|---|---:|---|---:|
| two-moment stitched core | 8 / 8 | ac7774，exit 0 | 93,003 B |
| TV104→P256 adapter | 8 / 8 | 629a2d，exit 0 | 70,311 B |

两次 supervision 均回收 leader、确认 ECHILD 和完整进程树静止。每份 ZIP 有 32 个成员和 31 个 manifest 原件，包含 22 个静态源、RUN、stdout/stderr、前后身份及终态。两套原代码、测试方法及原 Work/checkpoint 均未改写。

## 原字节与留存

`two_moment/originals/`、`tv104_adapter/originals/` 保持原 ZIP 的全部相对路径与字节。各自 `ORIGINAL_CARRIER_V1.json` 是首次工具执行的完整冻结载体，包含权威退出记录和原 ZIP 字节；不是根据摘要重新生成的结果。`preparation/` 保留原始准备包。`delivery/` 保留原 Library 留存回执。`reviews/` 保存 ROOT 独立接受。

- two-moment ZIP SHA256：`28017ed6e5e1c98dba51c477040e54be68725cba7b1087e52359a0bc5d0865ac`；Library `libfile_fde3_f-dcc20c55efb48191b06e7bdea7509154_8da960a3c0b48191a74898256d846263`，`ORDINARY_TEST_ORIGINALS.zip`，version 0。
- TV104 adapter ZIP SHA256：`0f1dd2aa668109192be94d35dd4c75f891d762a6921de24b3e1b077f4d21b17b`。Library `libfile_fde3_f-7d1e68d310388191bca26e5ed968454f_8da960a3c0b48191a74898256d846263`，`ORDINARY_TEST_ORIGINALS(1).zip`，version 0。

## 计量与边界

two-moment 的源计划有 51 个 API 位置：25 个成功、24 个域拒绝、2 个 checkpoint 失败，4 次 isqrt 尝试。TV104 adapter 的源计划为 21 个公开调用：5 个成功、16 个拒绝或停止，266 次 rational 尝试。实际明确测得的是原 named tests 的成功与进程/文件证据；没有追加动态逐调用计量，不能把上述静态计划伪装成新增实测 trace。

原限额保持一颗 affinity CPU、逐进程 AS 512 MiB、tree 20 秒、cleanup 5 秒和 outer 45 秒。没有 aggregate cgroup 证明或 host physical cost 测量。没有自然校准、真实模型质量、Rust MP1 全链路或完整生产管线完成的声明。

## 只读取回与历史

离线期间从首次持久载体解码两份原 ZIP，核对全部 64 个 CRC、62 个 manifest 原件身份、44 个静态源及原 stderr。最初一次可选比较预期 preparation 的文本行带有身份字段，遇 `SOURCE_ORIGINAL:ROOT_SOURCE_ACCEPTANCE_V1.json`；纠正后从同一保留原文计算身份。错误记录与更正留在 `recovery/ORIGINALS_READBACK_V2.json`，没有导入、执行或重造任何测试结果。

原 SOURCE_ONLY、archive_pending 等历史字段保持原样；当前完成状态由独立 ROOT 接受和原 Library 回执说明。新 Leaf9、Q32 等后续测试不属于本目录的两次实际结果。
