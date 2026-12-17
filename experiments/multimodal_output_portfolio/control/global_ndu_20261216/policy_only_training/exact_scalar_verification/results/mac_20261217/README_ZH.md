# 精确标量 NDU：Mac 原始工程验证结果

## 实际结论

一次原始 Mac 执行成功，五组数值与输入域检查全部通过。它验证 `executed_scalar_reference.py` 及静态基线辅助计算在固定合成输入上的实现；实际 teacher 首次训练没有在此执行，也没有读取其结果。

源提交：`4c874fea49a2f349fb2d8ee504240b77632683b2`。Host 为现有普通 operator `mac`，job `1a285d81cfe-774e-2fce`。执行时间为 2026-12-17 21:11 UTC（纽约 16:11）。没有重跑、随机数、候选筛选或科学收益接受。

## 覆盖和实测资源

| 项目 | 实际值 |
| --- | --- |
| 五组检查 | 全部通过 |
| Decimal 参照包围检查 | 50 |
| 固定合成 cohort | 1 |
| 保存的输入 F64 字 | 2,064 |
| 保存的配对索引 | 2,048 |
| 边界配对 | 8 |
| 正／零／负差值用例 | 3 |
| F64 编码用例 | 6 |
| 非法输入拒绝用例 | 36 |
| 同一 cohort 辅助比较 | 2 |
| child CPU | 0.622804 秒 |
| child 峰值 RSS | 24,264,704 bytes |
| parent 输出 summary 前 elapsed | 0.817491959 秒 |
| parent 峰值 RSS | 21,495,808 bytes |
| child 启动数／退出 | 1／0 |
| child 已回收／所属进程组不存在 | true／true |
| 原始阶段保留总量 | 495,695 bytes |

CPU soft/hard 为 45/46 秒，CORE=0，nice=15，Python 3.9.6、libmpdec 2.5.0。RSS 为 Darwin 实测峰值阈值检查，没有硬 AS、cgroup 或 CPU affinity 限制。完整阶段预算 60 秒、清理预算 2 秒，外层 runtime timeout 90 秒。以上 elapsed 不含工具传输及归档时间。

“正差值”用例只检查符号计算；所有输出的 `accepted` 仍为 false。最小 subnormal 只检验输入接受及精确编码，没有宣称对该微小参数执行指数运算。原 trial 的 lower word 保持 `-0x1.eb851eb851eb8p-3`，没有换成更窄的后续候选范围。

## 原件和身份核对

`run_01/artifact_manifest.json` 列出实际生成的 14 个 payload 文件，总计 333,316 bytes。保留 staging 155,537 bytes，加 manifest 3,275 和 receipt 3,567，共 495,695。归档同时保留 source bundle、协议和原始 source stage receipt；重复源码在 Git 中复用相同 blob。

14 个原始 manifest 文件均取回完整内容，GitHub 对重新提交的字节计算出的 blob SHA 全部与原 manifest 相同。72,994-byte 的 `module_result.json` 由同一不可变版本的 65,536 和 7,458-byte 两段恢复，最终 whole-file SHA256、版本和大小再次一致，其重新构建的 Git blob 也一致。其余 16 个取回文件使用完整 UTF-8 读取。root 未把服务端 SHA256 宣称为本地自行重算。

查看：

- `run_01/receipt.json`：资源、进程清理、实际 coverage、前后源码身份。
- `run_01/diagnostics/verification.json`：各组断言、拒绝记录及独立统计接受状态。
- `run_01/diagnostics/module_result.json` 与 `auxiliary_result.json`：精确分数计算结果。
- `run_01/diagnostics/synthetic_input_words.json`：完整输入字。
- `run_01/source_snapshot/`：此次实际执行的冻结源码。
- `runtime_terminal_status.json` 和 `runtime_output_read.json`：原 runtime 终态与完整输出。
- `recovery_verification.json`：逐文件传输版本、哈希与归档检查。
- `runtime_independent_review.json`：资源 supervisor 静态独立审阅。该独立审阅在此次启动之后送达；启动前由 root 完整审阅，未追溯声称独立审阅先于启动。

## 结果适用范围

工程验证闭合了精确标量模块的这一组实现检查。真实训练结果、实际浮点 sampler 的概率律、原始回报字的统计独立性、全世界失败语义，以及自然多模态任务上的收益仍由各自原件和后续实验判断。这里没有用合成数值正例代替这些证据。
