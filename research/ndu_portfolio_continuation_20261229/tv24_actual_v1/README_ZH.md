# TV24：精确有限律 CDF 资格与完整原件

状态：**ACCEPTED_ACTUAL_FINITE_CDF_AND_RETENTION_SCOPE**。本目录发布已经完成的一次固定资格、完整原始字节和独立验收；没有追加候选或参考调用。

## 实际结果

| 项目 | 原始记录 |
|---|---:|
| 候选公开调用 | 24 |
| 正常返回 / 拒绝 | 10 / 14 |
| 独立参考调用 | 10 |
| 参考保留的 active-set groups / vertex batches | 2501 / 45 |
| 参考质量转移 moves / checkpoint attempts | 510 / 10534 |
| 科学原件 | 122 件，1,751,458 B |
| 完整归档 | 189 成员，展开 2,935,934 B |
| 原 ZIP | 578,295 B |
| 权威外层终态 | chunk 1b0bf4，exit 0 |
| 全树终止 | leader 已回收，ECHILD，complete_tree_quiescent=true |
| 全路线科学派发 / 重跑 | 1 / 0 |

原 ZIP 的 SHA256 为 `059c043b7a62300ac09db313e3735b45db3b297d89b8daed7f0a774267640ecd`。原 source-generation 为 `a30785d1d907b075e2bdcd2af7c41d8111414e5fa0fba52f0fdb54369c9d48d3`。原 transport reader 完成 1040 项检查；ROOT 随后对同一原 ZIP 完成 740 项独立只读检查，包括全部 CRC、188 个 manifest 原件身份、47 静态源加 AUTH、前后源身份、48 个候选 intent/outcome 的封存、原存 CDF、参考计数及退出证据。ROOT 未导入或重跑候选和参考。

## 原件布局与交付

`originals/` 保持原 ZIP 内所有相对路径和全部 189 件原始 UTF-8 字节。`delivery/` 保留首次实际编排载体、原件转移交接和包含全部原文的冻结 packet；这些是证据副本，不能再计作科学产物或调用成本。`reviews/` 保留独立源码审阅、ROOT 两版只读 reader、完整 740 项报告及最终接受。索引逐项绑定 bytes、SHA256 和 Git blob，不把索引自身纳入自指清单。

原 ZIP 与原归档回执已在同一次编排中存入 Library，版本均为 0：

- ZIP：`libfile_fde3_f-815b2a094db081919e46222a68674c3c_8da960a3c0b48191a74898256d846263`，`TV24_COMPLETE_ORIGINALS_V1.zip`。
- 回执：`libfile_fde3_f-b5c233abf62c8191bcd74a42331278f5_8da960a3c0b48191a74898256d846263`，`ARCHIVE_RECEIPT_V1(3).json`。

两份 Library 创建响应及后续 id/version 读回留在原载体中。发表没有重新上传 ZIP，也没有重跑科学。

## 保留的修订历史

环境重置后，本次首次科学派发之前仅从冻结 47 文件恢复原字节，并核对原解释器和环境身份；没有重跑 BUILD。该恢复原件在交接记录中。

ROOT 第一版 metadata reader 未解码 P08 保留的 `$integer` 标记，原 chunk 9e6073 / exit 1 与 reader V1 均保留。reader V2 只修正存量整数表示的解码，在同一 ZIP 上得到 d9932a / exit 0。另一次 Runtime 可选 metadata 比较把前后资源计数也要求相同，随后仅对冻结环境身份字段比较；该错误与更正同样留存。原科学、ZIP、结果、旧状态字段都未改写。

冻结 packet 的旧 pending、SOURCE_ONLY 或 archive_pending 标签描述其生成时刻。当前接受以独立的 `ROOT_ACTUAL_ACCEPTANCE_V1.json` 为准；没有追改旧文件使其伪装成后来完成的状态。

## 结论范围

通过的是固定合成精确律/CDF 资格及原件留存。原 `global_coupled_row_extrema`、`natural_calibration`、`net_natural_utility_improvement` 仍为 null。原 512 MiB RLIMIT_AS 是逐进程限制，没有 aggregate cgroup 内存证明。没有模型 forward、训练更新、外部 native 调用，也没有把该结果提升为耦合非线性 NDU 全局最优或自然数据质量提升。

本批按可审源文件组发布；完整历史 patch、冻结 packet、原始 JSON/日志及身份表属于逐字机械保留。所有独立源文件组均保持少于 500 行，没有为拆组修改原件。
