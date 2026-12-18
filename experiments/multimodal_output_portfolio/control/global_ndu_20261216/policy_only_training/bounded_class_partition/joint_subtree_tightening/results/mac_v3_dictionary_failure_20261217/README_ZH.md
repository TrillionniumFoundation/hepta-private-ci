# Joint subtree v3：真实失败及完整保留结果

冻结源码见 repair_v3/；本次所有远端输入用 UTF-8 text create 写入新的 TASK，严格输入命名空间未放宽。Stage job `1a286a58f40-774e-3b9e` 实际 exit 0，12 份源码 171052 B 的原始 source_stage_receipt.json 随附。

计算 job `1a286a6b96a-774e-3bb6`，request digest `e3332850d9633fd63b0e06dfdf4680b7b803574700038d7f59024dbbea70877c`，实际 exit 1。外层完整 stdout 报 elapsed 0.788707541 s / new_output_bytes 732535；不是超时。原始父回执、子回执、产物清单、空子 stdout/stderr、两个完整 prompt 记录和 H 原始终态均保留。

- 真正子错误：`ValueError: per-prompt exact-word dictionary cap`，发生在 `joint_subtree_rows.py:55` 的 `ExactWords.put`，32 KiB 原有字典上限。
- prompt 00/01 已完整输出：51210 / 51211 B wire；完整 logical record 为 75584 / 75601 B。子回执记录这两项完成，prompt 02 构建中失败；不能将两个完成项当成 16 个 prompt 或全局 tightening 已完成。
- 8 个源码模块实际编译；CDF_calls_attempted=0。CPU soft/hard 为30/31秒；观察到 child peak RSS 40091648 B、parent 33685504 B，二者峰值之和73777152 B。Darwin 没有硬 AS/cgroup 声明，沿用回执的实际观测范围。
- 19 个原始输入、12 个源码的前后身份相同；输入5237853 B另存。父回执确认 child_reaped/group_absent，cleanup 0.000006833 s，未自动重试。

这次真实执行关闭了 v2 stage 的输入命名空间问题，并显示前两个记录通过无损64KiB wire门；没有关闭全体字典/输出尺寸门，没有产生新的全局效用区间，也没有运行 actor、训练或自然质量评估。后续修复须保留完整可复核 primal 信息、数值精度和失败记录，重新冻结表示与执行闭包；不能改写本次结果。
